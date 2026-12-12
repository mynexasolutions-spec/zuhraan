"""Public blog pages and the admin blog editor."""

import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import unescape
from xml.sax.saxutils import escape

import bleach
import cloudinary
import cloudinary.uploader
from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import case, false
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import selectinload
from werkzeug.datastructures import FileStorage

from about_cms import MAX_IMAGE_MB, delete_asset_from_cloudinary, validate_image
from blog_posts_data import get_static_posts
from blog_settings import (
    DEFAULTS as DEFAULT_PAGE_SETTINGS,
    IMAGE_FIELDS,
    load_blog_settings,
    save_blog_settings,
    settings_from_form,
)
from models import BlogPost, Product, Setting, db, utcnow_naive
from routes.admin import admin_required, slugify

blog_bp = Blueprint('blog', __name__, url_prefix='/blog')
blog_admin_bp = Blueprint('blog_admin', __name__, url_prefix='/admin/blogs')

BLOG_CATEGORIES = (
    'Fragrance Guide',
    'Perfume Care',
    'Notes & Ingredients',
    'Gifting',
    'Zuhraan News',
)
BLOG_IMAGE_FOLDER = 'zuhraan/blog'
POSTS_PER_PAGE = 12
RELATED_POSTS = 6
RELATED_PRODUCTS = 4
CATEGORY_LIMIT = 60
CONTENT_IMAGE_WIDTH = 1200
HERO_IMAGE_WIDTH = 1600
# Words highlighted in a title when the editor leaves the choice empty.
HIGHLIGHT_WORDS = frozenset({
    'perfume', 'perfumes', 'fragrance', 'fragrances', 'notes', 'scent', 'parfum', 'gift', 'oud',
})
WORDS_PER_MINUTE = 200
MAX_CONTENT_LENGTH = 100_000
# Optional text fields and their column limits.
TEXT_LIMITS = {
    'excerpt': 500,
    'author': 100,
    'cover_image_alt': 200,
    'seo_title': 200,
    'seo_description': 300,
    'focus_keyword': 150,
    'tags': 255,
    'highlight_word': 60,
    'takeaway': 600,
}

ALLOWED_TAGS = [
    'p', 'br', 'strong', 'b', 'em', 'i', 'u', 's', 'a', 'blockquote',
    'ul', 'ol', 'li', 'h2', 'h3', 'h4', 'img',
    'table', 'thead', 'tbody', 'tr', 'th', 'td',
]


def _is_store_image(url: str) -> bool:
    """Article images must come from the store's own Cloudinary account."""
    cloud_name = cloudinary.config().cloud_name
    prefix = 'https://res.cloudinary.com/'
    if cloud_name:
        prefix = f'{prefix}{cloud_name}/image/upload/'
    return url.startswith(prefix)


def _allow_image_attribute(tag: str, name: str, value: str) -> bool:
    if name == 'src':
        return _is_store_image(value)
    return name == 'alt'


ALLOWED_ATTRIBUTES = {
    'a': ['href', 'title', 'rel', 'target'],
    'li': ['data-list'],
    'img': _allow_image_attribute,
    'h2': ['id'],
    'h3': ['id'],
}
# An <img> left without a source after cleaning.
EMPTY_IMAGE = re.compile(r'<img(?:\s+(?!src=)[\w-]+(?:="[^"]*")?)*\s*/?>')


def sanitize_content(html: str) -> str:
    """Strip scripts, event handlers, unsafe URLs and unknown tags from post HTML."""
    # bleach keeps the text of stripped tags, so drop script/style bodies first.
    html = re.sub(r'(?is)<(script|style)\b[^>]*>.*?</\1\s*>', '', html or '')
    cleaned = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=['http', 'https', 'mailto', 'tel'],
        strip=True,
        strip_comments=True,
    )
    return EMPTY_IMAGE.sub('', cleaned).strip()


def _plain_text(html: str) -> str:
    return unescape(re.sub(r'<[^>]*>', ' ', html or '')).strip()


@blog_bp.app_template_global()
def blog_slugify(value: str | None) -> str:
    return slugify(value or '')


@blog_bp.app_template_global()
def blog_read_minutes(html: str) -> int:
    return max(1, math.ceil(len(_plain_text(html).split()) / WORDS_PER_MINUTE))


@blog_bp.app_template_global()
def blog_image(url: str | None, width: int) -> str:
    """Return a 3:2 rendition of a cover image."""
    if not url:
        return url_for('static', filename='images/banner/zuhran_2.webp')
    marker = '/image/upload/'
    if url.startswith('https://res.cloudinary.com/') and marker in url:
        transform = f'c_fill,g_auto,ar_3:2,w_{int(width)},f_auto,q_auto'
        return url.replace(marker, f'{marker}{transform}/', 1)
    return url


@blog_bp.app_template_global()
def blog_title_parts(title: str, chosen: str | None) -> tuple[str, str, str]:
    """Split a title into (before, highlighted, after)."""
    chosen = (chosen or '').strip()
    if chosen == '-':
        return title, '', ''
    if chosen:
        found = re.search(re.escape(chosen), title, re.IGNORECASE)
        if found:
            return title[:found.start()], found.group(), title[found.end():]
    for word in re.finditer(r'\S+', title):
        if word.group().strip(':?!,.').lower() in HIGHLIGHT_WORDS:
            return title[:word.start()], word.group(), title[word.end():]
    return title, '', ''


def _ordered_categories(names: set[str | None]) -> list[str]:
    """Built-in categories keep their order; custom ones follow alphabetically."""
    custom = sorted((name for name in names if name and name not in BLOG_CATEGORIES), key=str.lower)
    return [name for name in BLOG_CATEGORIES if name in names] + custom


def _all_categories() -> list[str]:
    stored = {row[0] for row in db.session.query(BlogPost.category).distinct().all()}
    return _ordered_categories(stored | set(BLOG_CATEGORIES))


def _post_ids(value: str | None) -> list[int]:
    return [int(part) for part in (value or '').split(',') if part.isdigit()]


@dataclass
class SimplePagination:
    """Pagination view compatible with SQLAlchemy's Pagination interface."""

    items: list
    page: int
    per_page: int
    total: int

    @property
    def pages(self) -> int:
        return max(1, math.ceil(self.total / self.per_page)) if self.total else 0

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def prev_num(self) -> int:
        return self.page - 1

    @property
    def next_num(self) -> int:
        return self.page + 1


def _paginate_list(items: list, page: int, per_page: int = POSTS_PER_PAGE) -> SimplePagination:
    total = len(items)
    start = (page - 1) * per_page
    return SimplePagination(items=items[start:start + per_page], page=page, per_page=per_page, total=total)


def _include_static_posts() -> bool:
    if current_app.config.get('TESTING'):
        return bool(current_app.config.get('INCLUDE_STATIC_BLOG_IN_TESTS'))
    return True


def _post_sort_key(item):
    stamp = item.published_at or item.created_at or datetime(2000, 1, 1)
    return (stamp, item.id)


def get_all_published_posts() -> list:
    """Return DB published posts merged with file-backed posts (DB overrides same slug)."""
    db_posts = _published_posts().order_by(BlogPost.published_at.desc(), BlogPost.id.desc()).all()
    if not _include_static_posts():
        return db_posts
    seen_slugs = {post.slug for post in db_posts}
    merged = list(db_posts) + [post for post in get_static_posts() if post.slug not in seen_slugs]
    merged.sort(key=_post_sort_key, reverse=True)
    return merged


# --- Public pages ---

def _published_posts():
    return BlogPost.query.filter(BlogPost.status == 'published')


def _related_posts(entry) -> list:
    """The editor's picks, or the newest posts with the same category first."""
    all_posts = [item for item in get_all_published_posts() if item.slug != entry.slug]
    chosen = _post_ids(getattr(entry, 'related_ids', None))
    if chosen:
        found = {item.id: item for item in all_posts if item.id in chosen}
        picked = [found[post_id] for post_id in chosen if post_id in found]
        if picked:
            return picked
    if entry.category:
        same_cat = [item for item in all_posts if item.category == entry.category]
        other_cat = [item for item in all_posts if item.category != entry.category]
        return (same_cat + other_cat)[:RELATED_POSTS]
    return all_posts[:RELATED_POSTS]


def _products_key(post_id: int) -> str:
    """Setting row holding the products picked for one post."""
    return f'blog_products_{post_id}'


def _chosen_product_ids(post_id: int | None) -> list[int]:
    if post_id is None:
        return []
    row = Setting.query.filter_by(key=_products_key(post_id)).first()
    return _post_ids(row.value) if row else []


def _store_product_ids(post_id: int, ids: list[int]) -> None:
    """Stage the editor's product picks; the caller commits."""
    row = Setting.query.filter_by(key=_products_key(post_id)).first()
    if not ids:
        if row:
            db.session.delete(row)
        return
    if row is None:
        row = Setting(key=_products_key(post_id))
        db.session.add(row)
    row.value = ','.join(str(product_id) for product_id in ids)


def _related_products(entry: BlogPost) -> list[Product]:
    """The editor's picks, or the products the article talks about."""
    catalogue = Product.query.options(
        selectinload(Product.variants), selectinload(Product.category),
    )
    chosen = _chosen_product_ids(entry.id)
    if chosen:
        found = {item.id: item for item in catalogue.filter(Product.id.in_(chosen)).all()}
        picked = [found[product_id] for product_id in chosen if product_id in found]
        if picked:
            return picked

    heading = f'{entry.title} {entry.category or ""}'.lower()
    text = f'{heading} {_plain_text(entry.content).lower()}'

    def mentioned(phrase: str, where: str) -> bool:
        return bool(phrase) and re.search(rf'\b{re.escape(phrase.lower())}\b', where) is not None

    def score(product: Product) -> int:
        category = product.category.name if product.category else ''
        return (
            4 * mentioned(product.name, text)
            + 2 * mentioned(category, text)
            + mentioned(category, heading)
            + (product.tag in {'best_seller', 'featured'})
        )

    # Only products that can be bought: priced, and not still on the way.
    available = [
        product for product in catalogue.order_by(Product.created_at.desc(), Product.id.desc()).all()
        if product.slug and any(variant.price for variant in product.variants)
        and not (product.category and 'upcoming' in product.category.name.lower())
    ]
    return sorted(available, key=score, reverse=True)[:RELATED_PRODUCTS]


def _page_settings() -> dict:
    try:
        return load_blog_settings()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog page settings could not be loaded.')
        return dict(DEFAULT_PAGE_SETTINGS)


@blog_bp.get('')
def index():
    category = request.args.get('category', '')
    page = max(request.args.get('page', 1, type=int), 1)
    try:
        all_posts = get_all_published_posts()
        used = {item.category for item in all_posts if item.category}
        if category not in used and category not in BLOG_CATEGORIES:
            category = ''
        filtered = [item for item in all_posts if not category or item.category == category]
        featured_post = None
        grid_posts = filtered
        if not category and page == 1 and len(filtered) > 1:
            featured_post = next((item for item in filtered if getattr(item, 'featured', False)), None)
            if featured_post is not None:
                grid_posts = [item for item in filtered if item.slug != featured_post.slug]
        pagination = _paginate_list(grid_posts, page=page, per_page=POSTS_PER_PAGE)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog listing could not be loaded.')
        return render_template(
            'main/blog.html', pagination=None, categories=[], active_category='',
            featured_post=None, blog_page=dict(DEFAULT_PAGE_SETTINGS),
        ), 503
    return render_template(
        'main/blog.html',
        pagination=pagination,
        featured_post=featured_post,
        categories=_ordered_categories(used),
        active_category=category,
        blog_page=_page_settings(),
    )


def _build_toc(html: str) -> tuple[str, list[dict[str, str]]]:
    """Add anchor ids to H2 headings and return (html, toc_items)."""
    toc: list[dict[str, str]] = []
    seen: set[str] = set()

    def replace_h2(match: re.Match) -> str:
        attrs = match.group(1) or ''
        inner = match.group(2)
        text = _plain_text(inner)
        if not text:
            return match.group(0)
        id_match = re.search(r'\bid="([^"]+)"', attrs)
        anchor = id_match.group(1) if id_match else slugify(text)[:80].strip('-') or 'section'
        base = anchor
        suffix = 2
        while anchor in seen:
            anchor = f'{base}-{suffix}'
            suffix += 1
        seen.add(anchor)
        toc.append({'id': anchor, 'text': text})
        if id_match:
            return match.group(0)
        return f'<h2 id="{anchor}"{attrs}>{inner}</h2>'

    updated = re.sub(r'(?is)<h2([^>]*)>(.*?)</h2>', replace_h2, html or '')
    return updated, toc


@blog_bp.get('/category/<string:slug>')
def category(slug):
    page = max(request.args.get('page', 1, type=int), 1)
    try:
        all_posts = get_all_published_posts()
        all_cats = _ordered_categories({item.category for item in all_posts if item.category})
        matched = next((name for name in all_cats if slugify(name) == slug), '')
        if not matched:
            abort(404)
        filtered = [item for item in all_posts if item.category == matched]
        pagination = _paginate_list(filtered, page=page, per_page=POSTS_PER_PAGE)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog category listing could not be loaded.')
        abort(503)
    return render_template(
        'main/blog.html',
        pagination=pagination,
        featured_post=None,
        categories=all_cats,
        active_category=matched,
        blog_page=_page_settings(),
    )


@blog_bp.get('/tag/<string:slug>')
def tag(slug):
    page = max(request.args.get('page', 1, type=int), 1)
    try:
        all_posts = get_all_published_posts()
        all_cats = _ordered_categories({item.category for item in all_posts if item.category})
        matched_posts = []
        active_tag = ''
        for item in all_posts:
            for part in (item.tags or '').split(','):
                clean = part.strip()
                if clean and slugify(clean) == slug:
                    matched_posts.append(item)
                    active_tag = active_tag or clean
                    break
        if not matched_posts:
            abort(404)
        pagination = _paginate_list(matched_posts, page=page, per_page=POSTS_PER_PAGE)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog tag listing could not be loaded.')
        abort(503)
    return render_template(
        'main/blog.html',
        pagination=pagination,
        featured_post=None,
        categories=all_cats,
        active_category='',
        active_tag=active_tag,
        blog_page=_page_settings(),
    )


@blog_bp.get('/rss.xml')
def rss_feed():
    """Serve an RSS 2.0 feed of published Fragrance Journal posts."""
    base = current_app.config.get('SITE_URL', 'https://zuhraanofficial.com').rstrip('/')
    try:
        posts = get_all_published_posts()[:20]
    except SQLAlchemyError:
        db.session.rollback()
        posts = list(get_static_posts())[:20]

    items_xml = []
    for item in posts:
        link = f'{base}/blog/{item.slug}'
        pub = item.published_at or item.created_at or datetime(2026, 12, 10, tzinfo=timezone.utc)
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        desc = item.seo_description or item.excerpt or _plain_text(item.content)[:200]
        items_xml.append(
            '    <item>\n'
            f'      <title>{escape(item.title)}</title>\n'
            f'      <link>{escape(link)}</link>\n'
            f'      <guid isPermaLink="true">{escape(link)}</guid>\n'
            f'      <description>{escape(desc)}</description>\n'
            f'      <pubDate>{format_datetime(pub)}</pubDate>\n'
            + (f'      <category>{escape(item.category)}</category>\n' if item.category else '')
            + '    </item>'
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        '  <channel>\n'
        '    <title>Zuhraan Fragrance Journal</title>\n'
        f'    <link>{escape(base + "/blog")}</link>\n'
        '    <description>Guides on alcohol-free perfumes, oud, fragrance notes and gifting in India by Zuhraan.</description>\n'
        '    <language>en-IN</language>\n'
        f'    <atom:link href="{escape(base + "/blog/rss.xml")}" rel="self" type="application/rss+xml" />\n'
        + '\n'.join(items_xml)
        + '\n  </channel>\n</rss>\n'
    )
    return Response(xml, mimetype='application/rss+xml; charset=utf-8')


@blog_bp.get('/<slug>')
def post(slug):
    try:
        entry = _published_posts().filter(BlogPost.slug == slug).first()
        if entry is None and _include_static_posts():
            entry = next((item for item in get_static_posts() if item.slug == slug), None)
        related = _related_posts(entry) if entry else []
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog post could not be loaded.')
        abort(503)
    if entry is None:
        abort(404)
    try:
        products = _related_products(entry)
    except SQLAlchemyError:
        # The article is still worth showing without its products.
        db.session.rollback()
        current_app.logger.exception('Related products could not be loaded.')
        products = []
    sanitized, toc = _build_toc(sanitize_content(entry.content))
    return render_template(
        'main/blog_post.html',
        post=entry,
        content=sanitized,
        toc=toc,
        related=related,
        products=products,
        blog_page=_page_settings(),
    )


# --- Admin ---

def _unique_slug(value: str, post_id: int | None) -> str:
    base = slugify(value)[:180].strip('-')
    if not base:
        raise ValueError('Enter a URL slug using letters or numbers.')
    candidate = base
    suffix = 2
    while True:
        existing = BlogPost.query.filter(BlogPost.slug == candidate).first()
        if existing is None or existing.id == post_id:
            return candidate
        candidate = f'{base}-{suffix}'
        suffix += 1


def _category_from_form() -> str:
    """A newly typed category wins over the selected one."""
    typed = ' '.join(request.form.get('new_category', '').split())
    if len(typed) > CATEGORY_LIMIT:
        raise ValueError(f'Category must be {CATEGORY_LIMIT} characters or fewer.')
    existing = _all_categories()
    if typed:
        # Reuse an existing spelling so the same category is not listed twice.
        return next((name for name in existing if name.lower() == typed.lower()), typed)
    selected = request.form.get('category', '')
    if selected and selected not in existing:
        raise ValueError('Select a valid category.')
    return selected


def _publish_day_from_form() -> date | None:
    value = request.form.get('publish_date', '').strip()
    if not value:
        return None
    try:
        day = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError('Enter a valid publish date.') from error
    if not 2000 <= day.year <= 2100:
        raise ValueError('Enter a publish date between 2000 and 2100.')
    return day


def _related_from_form(post_id: int | None) -> str | None:
    selected = list(dict.fromkeys(request.form.getlist('related')))
    if not selected:
        return None
    if len(selected) > RELATED_POSTS:
        raise ValueError(f'Choose at most {RELATED_POSTS} related articles.')
    if not all(value.isdigit() and len(value) <= 9 for value in selected):
        raise ValueError('Choose related articles from the list.')
    ids = [int(value) for value in selected if int(value) != post_id]
    found = {
        row[0] for row in
        db.session.query(BlogPost.id).filter(BlogPost.id.in_(ids)).all()
    }
    return ','.join(str(value) for value in ids if value in found) or None


def _products_from_form() -> list[int]:
    selected = list(dict.fromkeys(request.form.getlist('related_products')))
    if len(selected) > RELATED_PRODUCTS:
        raise ValueError(f'Choose at most {RELATED_PRODUCTS} related products.')
    if not all(value.isdigit() and len(value) <= 9 for value in selected):
        raise ValueError('Choose related products from the list.')
    ids = [int(value) for value in selected]
    found = {row[0] for row in db.session.query(Product.id).filter(Product.id.in_(ids)).all()}
    return [value for value in ids if value in found]


def _apply_form(entry: BlogPost) -> None:
    title = request.form.get('title', '').strip()
    if not title:
        raise ValueError('Title is required.')
    if len(title) > 200:
        raise ValueError('Title must be 200 characters or fewer.')

    values = {}
    for name, limit in TEXT_LIMITS.items():
        value = request.form.get(name, '').strip()
        if len(value) > limit:
            label = name.replace('_', ' ').capitalize()
            raise ValueError(f'{label} must be {limit} characters or fewer.')
        values[name] = value or None

    category = _category_from_form()
    publish_day = _publish_day_from_form()
    related_ids = _related_from_form(entry.id)

    status = request.form.get('status', 'draft')
    if status not in {'draft', 'published'}:
        raise ValueError('Select a valid status.')

    raw_content = request.form.get('content', '')
    if len(raw_content) > MAX_CONTENT_LENGTH:
        raise ValueError('Post content is too long.')
    content = sanitize_content(raw_content)
    if status == 'published' and not _plain_text(content):
        raise ValueError('Add some content before publishing.')

    slug = _unique_slug(request.form.get('slug', '').strip() or title, entry.id)

    entry.title = title
    entry.slug = slug
    entry.category = category or None
    entry.status = status
    entry.content = content
    for name, value in values.items():
        setattr(entry, name, value)
    entry.related_ids = related_ids
    if publish_day and (entry.published_at is None or entry.published_at.date() != publish_day):
        # Midday keeps the chosen calendar date stable across time zones.
        entry.published_at = datetime(publish_day.year, publish_day.month, publish_day.day, 12)
    elif status == 'published' and entry.published_at is None:
        entry.published_at = utcnow_naive()


def _upload_image(image_file: FileStorage) -> tuple[str, str]:
    validate_image(image_file)
    result = cloudinary.uploader.upload(
        image_file,
        folder=BLOG_IMAGE_FOLDER,
        resource_type='image',
        allowed_formats=['jpg', 'jpeg', 'png', 'webp'],
    )
    url = result.get('secure_url')
    public_id = result.get('public_id')
    if not url or not public_id:
        raise RuntimeError('Cloudinary did not return the uploaded image.')
    return url, public_id


def _limit_width(url: str, width: int) -> str:
    """Deliver an optimised copy no wider than needed, keeping its shape."""
    return url.replace('/image/upload/', f'/image/upload/c_limit,w_{int(width)},f_auto,q_auto/', 1)


def _discard_image(public_id: str | None) -> None:
    """Best-effort cleanup; a leftover asset must not fail the request."""
    try:
        delete_asset_from_cloudinary(public_id or '')
    except Exception:
        current_app.logger.warning('Blog image could not be deleted from Cloudinary.', exc_info=True)


def _save_post(entry: BlogPost) -> bool:
    uploaded_id = None
    replaced_id = None
    try:
        product_ids = _products_from_form()
        _apply_form(entry)
        image_file = request.files.get('cover')
        if image_file and image_file.filename:
            url, uploaded_id = _upload_image(image_file)
            replaced_id = entry.cover_image_pub_id
            entry.cover_image, entry.cover_image_pub_id = url, uploaded_id
        elif request.form.get('remove_cover') == '1':
            replaced_id = entry.cover_image_pub_id
            entry.cover_image = entry.cover_image_pub_id = None
        db.session.add(entry)
        db.session.flush()  # A new post needs its id before the picks are stored.
        _store_product_ids(entry.id, product_ids)
        db.session.commit()
    except (ValueError, RuntimeError) as error:
        db.session.rollback()
        _discard_image(uploaded_id)
        flash(str(error), 'error')
        return False
    except IntegrityError:
        db.session.rollback()
        _discard_image(uploaded_id)
        flash('That URL slug is already in use. Choose another one.', 'error')
        return False
    except Exception:
        db.session.rollback()
        _discard_image(uploaded_id)
        current_app.logger.exception('Blog post could not be saved.')
        flash('The post could not be saved. Please try again.', 'error')
        return False
    _discard_image(replaced_id)
    flash('Post published.' if entry.status == 'published' else 'Draft saved.', 'success')
    return True


def _render_editor(entry: BlogPost | None):
    # After a failed save, show what the admin typed instead of the stored values.
    if request.method == 'POST':
        form = request.form.to_dict()
        form['content'] = sanitize_content(form.get('content', ''))
        related = request.form.getlist('related')
        picked_products = request.form.getlist('related_products')
    elif entry is not None:
        form = {
            name: getattr(entry, name) or ''
            for name in ('title', 'slug', 'category', 'status', 'content', *TEXT_LIMITS)
        }
        form['publish_date'] = entry.published_at.date().isoformat() if entry.published_at else ''
        related = [str(post_id) for post_id in _post_ids(entry.related_ids)]
        picked_products = [str(product_id) for product_id in _chosen_product_ids(entry.id)]
    else:
        form = {'author': 'Zuhraan Team', 'status': 'draft'}
        related = []
        picked_products = []
    others = BlogPost.query.order_by(BlogPost.created_at.desc(), BlogPost.id.desc())
    if entry is not None:
        others = others.filter(BlogPost.id != entry.id)
    # What the article page shows today when nothing is picked.
    auto_products = [
        str(item.id) for item in _related_products(entry)
    ] if entry is not None and not picked_products else []
    auto_posts = [
        str(item.id) for item in _related_posts(entry)
    ] if entry is not None and not related else []
    return render_template(
        'admin/blog_form.html',
        post=entry,
        form=form,
        categories=_all_categories(),
        other_posts=others.all(),
        selected_related=related,
        related_limit=RELATED_POSTS,
        all_products=Product.query.options(selectinload(Product.category))
        .order_by(Product.name, Product.id).all(),
        selected_products=picked_products,
        product_limit=RELATED_PRODUCTS,
        auto_products=auto_products,
        auto_posts=auto_posts,
        max_image_mb=MAX_IMAGE_MB,
    )


@blog_admin_bp.get('')
@admin_required
def manage():
    posts = BlogPost.query.order_by(BlogPost.created_at.desc(), BlogPost.id.desc()).all()
    return render_template('admin/blogs.html', posts=posts)


@blog_admin_bp.route('/new', methods=['GET', 'POST'])
@admin_required
def create():
    if request.method == 'POST' and _save_post(BlogPost()):
        return redirect(url_for('blog_admin.manage'))
    return _render_editor(None)


@blog_admin_bp.route('/<int:post_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit(post_id):
    entry = db.get_or_404(BlogPost, post_id)
    if request.method == 'POST' and _save_post(entry):
        return redirect(url_for('blog_admin.manage'))
    # A rollback expires the object, so this reloads the stored values.
    return _render_editor(entry)


@blog_admin_bp.post('/images')
@admin_required
def upload_image():
    """Upload a picture inserted into the article editor."""
    image_file = request.files.get('image')
    if not image_file or not image_file.filename:
        return {'error': 'Choose an image to upload.'}, 400
    try:
        url, _ = _upload_image(image_file)
    except ValueError as error:
        return {'error': str(error)}, 400
    except Exception:
        current_app.logger.exception('Blog article image could not be uploaded.')
        return {'error': 'The image could not be uploaded. Please try again.'}, 502
    return {'url': _limit_width(url, CONTENT_IMAGE_WIDTH)}


@blog_admin_bp.route('/page-settings', methods=['GET', 'POST'])
@admin_required
def page_options():
    current = load_blog_settings()
    categories = _all_categories()
    if request.method == 'GET':
        return render_template(
            'admin/blog_settings.html', options=current, categories=categories,
            max_image_mb=MAX_IMAGE_MB,
        )

    uploaded: list[str] = []
    replaced: list[str] = []
    saved = False
    try:
        values = settings_from_form(request.form, current)
        for field in IMAGE_FIELDS:
            public_id_field = f'{field}_pub_id'
            image_file = request.files.get(field)
            if image_file and image_file.filename:
                url, public_id = _upload_image(image_file)
                uploaded.append(public_id)
                replaced.append(current[public_id_field])
                width = HERO_IMAGE_WIDTH if field == 'hero_image' else CONTENT_IMAGE_WIDTH
                values[field] = _limit_width(url, width)
                values[public_id_field] = public_id
            elif request.form.get(f'remove_{field}') == '1':
                replaced.append(current[public_id_field])
                values[field] = values[public_id_field] = ''
        save_blog_settings(values)
        db.session.commit()
        saved = True
    except (ValueError, RuntimeError) as error:
        flash(str(error), 'error')
    except Exception:
        current_app.logger.exception('Blog page settings could not be saved.')
        flash('The settings could not be saved. Please try again.', 'error')

    if saved:
        for public_id in replaced:
            _discard_image(public_id)
        flash('Blog page settings saved.', 'success')
        return redirect(url_for('blog_admin.page_options'))

    db.session.rollback()
    for public_id in uploaded:
        _discard_image(public_id)
    # Show what the admin typed so it can be corrected.
    typed = {**current, **{key: value for key, value in request.form.items() if key in current}}
    typed.update({key: request.form.get(key) == '1' for key, value in current.items()
                  if isinstance(value, bool)})
    typed.update({key: current[key] for field in IMAGE_FIELDS
                  for key in (field, f'{field}_pub_id')})
    return render_template(
        'admin/blog_settings.html', options=typed, categories=categories,
        max_image_mb=MAX_IMAGE_MB,
    )


# --- Settings preview ---

def _inert(html: str) -> str:
    """Make a rendered page safe to look at: no scripts, tracking or clickable controls."""
    html = re.sub(r'(?is)<(script|noscript)\b.*?</\1\s*>', '', html)
    return html.replace(
        '</head>', '<style>a, button, input, form { pointer-events: none !important; }</style></head>', 1,
    )


def _preview_list(options: dict, empty: bool) -> str:
    used = {
        row[0] for row in
        _published_posts().with_entities(BlogPost.category).distinct().all()
    }
    query = _published_posts()
    if empty:
        query = query.filter(false())
    pagination = query.order_by(
        BlogPost.published_at.desc(), BlogPost.id.desc(),
    ).paginate(page=1, per_page=POSTS_PER_PAGE, error_out=False)
    return render_template(
        'main/blog.html', pagination=pagination, active_category='',
        categories=[] if empty else _ordered_categories(used), blog_page=options,
    )


def _preview_article(options: dict) -> str:
    """Show the newest article, or a sample one while none has been written."""
    entry = (
        _published_posts().order_by(BlogPost.published_at.desc(), BlogPost.id.desc()).first()
        or BlogPost.query.order_by(BlogPost.created_at.desc(), BlogPost.id.desc()).first()
    )
    if entry:
        values = {column.name: getattr(entry, column.name) for column in BlogPost.__table__.columns}
    else:
        values = {
            'title': 'A Sample Perfume Article', 'slug': 'sample-article', 'status': 'published',
            'category': BLOG_CATEGORIES[0], 'excerpt': 'The short summary of an article appears here.',
            'content': '<h2>A section heading</h2><p>The text of your article appears here.</p>',
            'created_at': utcnow_naive(),
        }
    values['takeaway'] = values.get('takeaway') or "Your article's key takeaway appears here."
    # A detached copy, so sample text can never be saved to the stored post.
    sample = BlogPost(**values)
    return render_template(
        'main/blog_post.html', post=sample, content=sanitize_content(sample.content),
        related=_related_posts(entry) if entry else [],
        products=_related_products(entry or sample), blog_page=options,
    )


@blog_admin_bp.post('/page-settings/preview')
@admin_required
def preview_page():
    """Render the public page with the settings on screen, without saving them."""
    try:
        options = settings_from_form(request.form, load_blog_settings())
    except ValueError as error:
        return {'error': str(error)}, 400
    for field in IMAGE_FIELDS:
        if request.form.get(f'preview_new_{field}') == '1':
            # The browser swaps this marker for the chosen, not yet uploaded, file.
            options[field] = url_for(
                'static', filename='images/blog/cta_flower.webp', _anchor=f'preview-{field}',
            )
        elif request.form.get(f'remove_{field}') == '1':
            options[field] = ''
    panel = request.form.get('panel', '')
    if panel in {'article', 'follow'}:
        html = _preview_article(options)
    else:
        html = _preview_list(options, empty=panel == 'soon')
    return {'html': _inert(html)}


@blog_admin_bp.post('/<int:post_id>/delete')
@admin_required
def delete(post_id):
    entry = db.get_or_404(BlogPost, post_id)
    public_id = entry.cover_image_pub_id
    try:
        _store_product_ids(entry.id, [])
        db.session.delete(entry)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Blog post could not be deleted.')
        flash('The post could not be deleted. Please try again.', 'error')
    else:
        _discard_image(public_id)
        flash('Post deleted.', 'success')
    return redirect(url_for('blog_admin.manage'))
