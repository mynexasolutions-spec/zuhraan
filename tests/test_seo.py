import json
import os
import re

os.environ['APP_ENV'] = 'testing'
os.environ['SUPABASE_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret'
os.environ['ITHINK_ENABLED'] = '0'

import pytest

from app import app
from models import BlogPost, Category, Product, ProductVariant, Review, db, utcnow_naive
from seo import build_description, optimise_image

SITE = 'https://zuhraanofficial.com'
PUBLIC = [
    '/', '/about', '/contact', '/privacy-policy', '/terms-and-conditions',
    '/shipping-and-delivery', '/cancellation-and-refunds', '/shop', '/shop?cat=1', '/shop?cat=2',
    '/product/oud-night', '/product/rose-day', '/blog', '/blog/first-guide',
]


@pytest.fixture(autouse=True)
def catalogue():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SITE_URL=SITE)
    with app.app_context():
        db.create_all()
        extrait = Category(id=1, name='Extrait De Parfum')
        parfum = Category(id=2, name='Eau De Parfum')
        db.session.add_all([extrait, parfum])
        for slug, name, category in [('oud-night', 'Oud <Night>', extrait), ('rose-day', 'Rose Day', parfum)]:
            product = Product(
                name=name, slug=slug, category=category,
                short_description=f'{name} is a warm | layered scent.',
            )
            product.variants.append(ProductVariant(size='50ml', price=999, stock_quantity=3))
            db.session.add(product)
        db.session.add(BlogPost(
            title='First Guide', slug='first-guide', content='<p>Words</p>', status='published',
            published_at=utcnow_naive(), seo_description='A first guide to choosing a perfume.',
        ))
        db.session.add(BlogPost(title='Hidden', slug='hidden-draft', content='<p>x</p>', status='draft'))
        db.session.commit()
        yield
        db.session.remove()
        db.drop_all()


def fetch(path, **options):
    response = app.test_client().get(path, **options)
    assert response.status_code == 200, path
    return response.get_data(as_text=True)


def meta(page, name):
    found = re.findall(rf'<meta name="{name}" content="(.*?)">', page, re.S)
    assert len(found) <= 1, name
    return found[0] if found else None


def schemas(page):
    return [json.loads(block) for block in
            re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]


def test_every_public_page_has_unique_metadata_one_h1_and_a_canonical():
    titles, descriptions = {}, {}
    for path in PUBLIC:
        page = fetch(path)
        title = re.findall(r'<title>(.*?)</title>', page, re.S)
        assert len(title) == 1, path
        assert page.count('rel="canonical"') == 1, path
        assert len(re.findall(r'<h1[ >]', page)) == 1, path
        assert meta(page, 'robots') is None, path
        assert any(item['@type'] == 'Organization' for item in schemas(page)), path
        titles[path] = title[0].strip()
        descriptions[path] = meta(page, 'description').strip()
    assert len(set(titles.values())) == len(PUBLIC), titles
    assert len(set(descriptions.values())) == len(PUBLIC), descriptions
    for path, text in descriptions.items():
        if not path.startswith('/blog/'):
            assert 100 <= len(text) <= 165, (path, len(text), text)


def test_filtered_shop_addresses_share_one_canonical():
    page = fetch('/shop?cat=1&sort=newest&search=')
    assert f'<link rel="canonical" href="{SITE}/shop?cat=1">' in page
    assert 'sort=newest' not in page.split('<body', 1)[1]
    assert 'About our Extrait De Parfum' in page


@pytest.mark.parametrize('path', ['/cart', '/account/login', '/account/register', '/shop?search=oud'])
def test_private_and_search_pages_stay_out_of_search(path):
    page = fetch(path)
    assert meta(page, 'robots') == 'noindex, follow'


def test_product_structured_data_uses_real_values():
    product = Product.query.filter_by(slug='oud-night').one()
    page = fetch('/product/oud-night')
    data = next(item for item in schemas(page) if item['@type'] == 'Product')
    assert data['name'] == 'Oud <Night>'
    assert data['offers']['price'] == '999.00'
    assert data['offers']['availability'].endswith('InStock')
    assert 'aggregateRating' not in data

    db.session.add(Review(product_id=product.id, customer_name='A', rating=4, comment='Good'))
    db.session.commit()
    data = next(item for item in schemas(fetch('/product/oud-night')) if item['@type'] == 'Product')
    assert data['aggregateRating'] == {'@type': 'AggregateRating', 'ratingValue': 4.0, 'reviewCount': 1}


def test_sitemap_and_robots():
    xml = app.test_client().get('/sitemap.xml')
    assert xml.status_code == 200 and xml.mimetype == 'application/xml'
    body = xml.get_data(as_text=True)
    for path in ('/shop?cat=1', '/product/rose-day', '/blog/first-guide', '/contact'):
        assert f'<loc>{SITE}{path}</loc>' in body
    assert 'hidden-draft' not in body and '/cart' not in body and '/account' not in body
    robots = app.test_client().get('/robots.txt').get_data(as_text=True)
    assert f'Sitemap: {SITE}/sitemap.xml' in robots and 'Disallow: /admin' in robots


def test_www_visitors_are_sent_to_the_single_address():
    client = app.test_client()
    response = client.get('/shop?cat=1', base_url='https://www.zuhraanofficial.com')
    assert response.status_code == 301
    assert response.headers['Location'] == f'{SITE}/shop?cat=1'
    assert client.get('/about', base_url='https://zuhraanofficial.com').status_code == 200
    # Form and webhook posts are never turned into a redirect.
    assert client.post('/contact', base_url='https://www.zuhraanofficial.com', data={}).status_code == 302
    assert client.get('/about', base_url='https://www.example.test').status_code == 200


def test_guest_account_link_skips_the_redirect():
    page = fetch('/about')
    assert 'href="/account/login" class="account-link"' in page
    assert 'href="/account" class="account-link"' not in page


def test_images_are_requested_in_a_modern_size():
    raw = 'https://res.cloudinary.com/demo/image/upload/v123/offers/a.png'
    assert optimise_image(raw) == (
        'https://res.cloudinary.com/demo/image/upload/c_limit,w_1600,f_auto,q_auto/v123/offers/a.png'
    )
    done = 'https://res.cloudinary.com/demo/image/upload/f_auto,q_auto/v123/a.png'
    assert optimise_image(done) == done
    assert optimise_image('/static/images/a.png') == '/static/images/a.png'


def test_descriptions_stay_within_the_limit():
    text = build_description('Short.', 'More words here. ' * 30)
    assert len(text) <= 155
