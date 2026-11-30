import os
from datetime import datetime
from io import BytesIO

os.environ['APP_ENV'] = 'testing'
os.environ['SUPABASE_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret'
os.environ['ITHINK_ENABLED'] = '0'

import pytest

from app import app
from models import BlogPost, Category, Product, ProductVariant, Setting, User, db
import routes.blog as blog_routes


@pytest.fixture(autouse=True)
def isolated_database():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.create_all()
        yield
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def admin_client(client):
    admin = User(email='blog-admin@example.test', password='unused', role='admin')
    db.session.add(admin)
    db.session.commit()
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    return client


def post_form(**overrides):
    form = {'title': 'Oud Guide', 'content': '<p>All about oud.</p>', 'status': 'published'}
    form.update(overrides)
    return form


def test_guests_cannot_manage_posts(client):
    assert client.get('/admin/blogs').status_code == 302
    assert client.post('/admin/blogs/new', data=post_form()).status_code == 302
    assert client.post('/admin/blogs/1/delete').status_code == 302
    assert BlogPost.query.count() == 0


def saved_post(slug, **values):
    entry = BlogPost(title=slug.title(), slug=slug, content='<p>Text</p>', status='published', **values)
    db.session.add(entry)
    db.session.commit()
    return entry


def test_new_features_need_an_admin(client):
    assert client.get('/admin/blogs/page-settings').status_code == 302
    assert client.post('/admin/blogs/page-settings', data={}).status_code == 302
    assert client.post('/admin/blogs/images', data={}).status_code == 302
    assert Setting.query.count() == 0


def test_post_options_are_saved_and_shown(admin_client):
    first = saved_post('first', published_at=datetime(2026, 1, 1))
    saved_post('second', published_at=datetime(2026, 2, 1))
    response = admin_client.post('/admin/blogs/new', data=post_form(
        title='A Winter Oud Story', new_category='  Seasonal   Picks ', highlight_word='winter',
        takeaway='Wear it <b>lightly</b>.', publish_date='2025-12-24', related=[str(first.id)],
    ))
    assert response.status_code == 302

    saved = BlogPost.query.filter_by(slug='a-winter-oud-story').one()
    assert saved.category == 'Seasonal Picks'
    assert saved.related_ids == str(first.id)
    page = admin_client.get('/blog/a-winter-oud-story').get_data(as_text=True)
    assert '<em>Winter</em>' in page
    assert '24 December 2025' in page
    assert 'Wear it &lt;b&gt;lightly&lt;/b&gt;.' in page
    assert '/blog/first' in page and '/blog/second' not in page
    listing = admin_client.get('/blog?category=Seasonal+Picks').get_data(as_text=True)
    assert 'A Winter Oud Story' in listing and '/blog/second' not in listing
    assert admin_client.get(f'/admin/blogs/{saved.id}/edit').status_code == 200


def test_article_images_must_come_from_the_store_library(monkeypatch):
    monkeypatch.setattr(blog_routes.cloudinary.config(), 'cloud_name', 'store', raising=False)
    own = 'https://res.cloudinary.com/store/image/upload/v1/zuhraan/blog/a.jpg'
    html = blog_routes.sanitize_content(
        f'<p><img src="{own}" onerror="x()"></p>'
        '<p><img alt="a > b" src="https://tracker.example/pixel.gif"></p>'
        '<p><img src="https://res.cloudinary.com/someone-else/image/upload/b.jpg"></p>'
        '<p><img src="data:image/png;base64,AAAA"></p>'
    )
    assert html.count('<img') == 1 and own in html
    assert 'onerror' not in html and 'tracker.example' not in html


def test_editor_image_upload(admin_client, monkeypatch):
    monkeypatch.setattr(blog_routes.cloudinary.uploader, 'upload', lambda *a, **k: {
        'secure_url': 'https://res.cloudinary.com/store/image/upload/v1/zuhraan/blog/a.jpg',
        'public_id': 'zuhraan/blog/a',
    })
    good = admin_client.post('/admin/blogs/images', data={'image': (BytesIO(b'image'), 'a.png')})
    assert good.status_code == 200 and 'c_limit,w_1200' in good.get_json()['url']
    bad = admin_client.post('/admin/blogs/images', data={'image': (BytesIO(b'<svg/>'), 'a.svg')})
    assert bad.status_code == 400


def test_page_settings_change_the_public_pages(admin_client):
    saved_post('first')
    form = {
        'cta_show': '1', 'cta_heading': 'Visit us', 'cta_button_1_label': 'Open',
        'cta_button_1_link': '/shop', 'takeaway_heading': 'Remember',
    }
    assert admin_client.post('/admin/blogs/page-settings', data=form).status_code == 302
    page = admin_client.get('/blog/first').get_data(as_text=True)
    assert 'Visit us' in page
    assert 'post-follow' not in page and 'class="post-share"' not in page
    assert admin_client.get('/admin/blogs/page-settings').status_code == 200


def test_list_page_banner_text_and_image_are_editable(admin_client, monkeypatch):
    monkeypatch.setattr(blog_routes.cloudinary.uploader, 'upload', lambda *a, **k: {
        'secure_url': 'https://res.cloudinary.com/store/image/upload/v1/zuhraan/blog/hero.png',
        'public_id': 'zuhraan/blog/hero',
    })
    before = admin_client.get('/blog').get_data(as_text=True)
    assert 'hero_bottle.webp' in before and 'New Articles Are Coming Soon' in before

    response = admin_client.post('/admin/blogs/page-settings', data={
        'hero_heading_before': 'Our', 'hero_highlight': 'Scent', 'hero_heading_after': 'Diary',
        'hero_text': '<b>Fresh</b> stories', 'topics_show': '1', 'topic_1_title': 'Gift Ideas',
        'topic_1_category': 'Gifting', 'soon_heading': 'Stories on the way',
        'hero_image': (BytesIO(b'image'), 'hero.png'),
    })
    assert response.status_code == 302

    page = admin_client.get('/blog').get_data(as_text=True)
    assert '<h1>Our <em>Scent</em> Diary</h1>' in page
    assert '&lt;b&gt;Fresh&lt;/b&gt; stories' in page
    assert 'c_limit,w_1600' in page and 'hero_bottle.webp' not in page
    assert 'Gift Ideas' in page and 'category=Gifting' in page and 'Perfume Care' not in page
    assert 'Stories on the way' in page and 'Explore Articles' not in page


def add_product(name, category, price=999, **values):
    product = Product(name=name, slug=name.lower().replace(' ', '-'), category=category, **values)
    if price:
        product.variants.append(ProductVariant(size='50ml', price=price, stock_quantity=5))
    db.session.add(product)
    db.session.commit()
    return product


def test_related_products_follow_the_article_then_come_before_related_articles(client):
    extrait = Category(name='Extrait De Parfum')
    other = Category(name='Gift Sets')
    upcoming = Category(name='Upcoming Collection')
    add_product('Plain One', other)
    add_product('Deep Night', extrait)
    add_product('Future Scent', upcoming)
    add_product('No Price', extrait, price=None)
    saved_post('second')
    saved_post('first', category='Fragrance Guide', excerpt='x')
    BlogPost.query.filter_by(slug='first').one().content = '<p>All about Extrait de Parfum.</p>'
    db.session.commit()

    page = client.get('/blog/first').get_data(as_text=True)
    assert page.index('post-content') < page.index('class="post-products"') < page.index('class="post-more"')
    assert 'Related Products' in page and 'Related Articles' in page
    # The product matching the article comes first; unavailable ones are left out.
    assert page.index('/product/deep-night') < page.index('/product/plain-one')
    assert '/product/future-scent' not in page and '/product/no-price' not in page


def test_editor_can_pick_related_products(admin_client):
    chosen = add_product('Chosen One', None)
    add_product('Skipped One', None)
    response = admin_client.post('/admin/blogs/new', data=post_form(related_products=[str(chosen.id), '9999']))
    assert response.status_code == 302
    saved = BlogPost.query.one()

    page = admin_client.get(f'/blog/{saved.slug}').get_data(as_text=True)
    assert '/product/chosen-one' in page and '/product/skipped-one' not in page
    editor = admin_client.get(f'/admin/blogs/{saved.id}/edit').get_data(as_text=True)
    assert f'name="related_products" value="{chosen.id}" checked' in editor

    admin_client.post('/admin/blogs/page-settings', data={'products_heading': 'Shop'})
    hidden = admin_client.get(f'/blog/{saved.slug}').get_data(as_text=True)
    assert 'post-products' not in hidden

    admin_client.post(f'/admin/blogs/{saved.id}/delete')
    assert Setting.query.filter(Setting.key.like('blog_products_%')).count() == 0


def test_too_many_related_products_are_rejected(admin_client):
    ids = [str(add_product(f'Item {number}', None).id) for number in range(5)]
    response = admin_client.post('/admin/blogs/new', data=post_form(related_products=ids))
    assert response.status_code == 200
    assert BlogPost.query.count() == 0


def test_every_banner_topic_box_has_an_icon(client):
    page = client.get('/blog').get_data(as_text=True)
    assert page.count('journal-topic-icon') == 3
    assert 'd="None"' not in page and 'd=""' not in page


def test_preview_needs_an_admin(client):
    response = client.post('/admin/blogs/page-settings/preview', data={'panel': 'banner'})
    assert response.status_code == 302


def test_preview_renders_the_real_page_without_saving(admin_client):
    saved_post('first')

    def preview(panel, **form):
        return admin_client.post('/admin/blogs/page-settings/preview', data={'panel': panel, **form})

    listing = preview('banner', hero_highlight='Draft Word', preview_new_hero_image='1').get_json()['html']
    assert '<em>Draft Word</em>' in listing and 'blog-card' in listing
    assert '#preview-hero_image' in listing
    assert '<script' not in listing and '<noscript' not in listing
    soon = preview('soon', soon_heading='Soon Heading').get_json()['html']
    assert 'Soon Heading' in soon and 'class="blog-card"' not in soon
    article = preview('follow', follow_show='1', follow_heading='Follow Draft').get_json()['html']
    assert 'Follow Draft' in article and 'post-takeaway' in article

    assert Setting.query.count() == 0
    assert BlogPost.query.one().takeaway is None
    assert preview('bottom', cta_button_1_link='javascript:alert(1)').status_code == 400


def test_preview_works_before_any_article_exists(admin_client):
    response = admin_client.post('/admin/blogs/page-settings/preview', data={'panel': 'article'})
    assert 'A Sample Perfume Article' in response.get_json()['html']
    assert BlogPost.query.count() == 0


@pytest.mark.parametrize('link', ['javascript:alert(1)', '//evil.example', '/\\evil.example', 'data:text/html,x'])
def test_page_settings_reject_unsafe_links(admin_client, link):
    response = admin_client.post('/admin/blogs/page-settings', data={'cta_button_1_link': link})
    assert response.status_code == 200
    assert Setting.query.count() == 0


def test_publish_sanitizes_content_and_uses_3_2_cover(admin_client, monkeypatch):
    monkeypatch.setattr(blog_routes.cloudinary.uploader, 'upload', lambda *a, **k: {
        'secure_url': 'https://res.cloudinary.com/example/image/upload/v1/zuhraan/blog/a.jpg',
        'public_id': 'zuhraan/blog/a',
    })
    content = (
        '<p onclick="x()">Safe</p><script>alert(1)</script>'
        '<a href="javascript:alert(1)">bad</a>'
    )
    response = admin_client.post('/admin/blogs/new', data=post_form(
        content=content, category='Fragrance Guide', cover=(BytesIO(b'image'), 'a.jpg'),
    ))
    assert response.status_code == 302

    saved = BlogPost.query.one()
    assert saved.slug == 'oud-guide'
    assert saved.published_at is not None
    assert '<script' not in saved.content and 'alert(1)' not in saved.content
    assert 'onclick' not in saved.content

    listing = admin_client.get('/blog').get_data(as_text=True)
    assert 'c_fill,g_auto,ar_3:2,w_720' in listing
    article = admin_client.get('/blog/oud-guide')
    assert article.status_code == 200
    assert 'ar_3:2,w_1500' in article.get_data(as_text=True)
    assert admin_client.get(f'/admin/blogs/{saved.id}/edit').status_code == 200
    assert admin_client.get('/admin/blogs').status_code == 200


def test_drafts_are_hidden_and_slugs_stay_unique(admin_client):
    admin_client.post('/admin/blogs/new', data=post_form(status='draft'))
    admin_client.post('/admin/blogs/new', data=post_form(status='draft'))
    assert {post.slug for post in BlogPost.query.all()} == {'oud-guide', 'oud-guide-2'}
    assert admin_client.get('/blog/oud-guide').status_code == 404
    assert 'Oud Guide' not in admin_client.get('/blog').get_data(as_text=True)


def test_invalid_cover_is_rejected_and_input_is_kept(admin_client):
    response = admin_client.post('/admin/blogs/new', data=post_form(
        cover=(BytesIO(b'<svg/>'), 'a.svg'),
    ))
    assert response.status_code == 200
    assert 'value="Oud Guide"' in response.get_data(as_text=True)
    assert BlogPost.query.count() == 0


def test_delete_removes_post_and_cover(admin_client, monkeypatch):
    removed = []
    monkeypatch.setattr(blog_routes, 'delete_asset_from_cloudinary', removed.append)
    entry = BlogPost(title='Old', slug='old', content='', cover_image_pub_id='zuhraan/blog/old')
    db.session.add(entry)
    db.session.commit()
    assert admin_client.post(f'/admin/blogs/{entry.id}/delete').status_code == 302
    assert BlogPost.query.count() == 0
    assert removed == ['zuhraan/blog/old']
