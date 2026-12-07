"""Search engine metadata: titles, descriptions, canonical links, structured data,
sitemap, robots.txt, the www redirect and optimised image addresses."""

import re
from html import unescape
from urllib.parse import urlencode, urlparse
from xml.sax.saxutils import escape

from flask import Blueprint, Response, before_render_template, current_app, redirect, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from models import BlogPost, Category, Product, db

seo_bp = Blueprint('seo', __name__)

BRAND = 'Zuhraan'
CONTACT_EMAIL = 'info@zuhraanofficial.com'
LOGO_PATH = 'images/logo/final_logo.png'
DESCRIPTION_LIMIT = 155
DESCRIPTION_TARGET = 120
TITLE_LIMIT = 60

# Pages without their own entry (cart, account, checkout and so on) are kept out of search.
STATIC_PAGES = {
    'main.index': (
        'Zuhraan — Premium Perfumes & Fragrances Online',
        'Shop Zuhraan perfumes online: Eau de Parfum, Extrait de Parfum and more. '
        'Discover fragrance notes, compare sizes and find your signature scent.',
    ),
    'main.about': (
        'About Zuhraan — Our Story, Founder & Perfume Craft',
        'Meet Zuhraan: the story behind the brand, the founder’s vision and the values that '
        'guide how every fragrance in our collection is created and presented.',
    ),
    'main.contact': (
        'Contact Zuhraan — Scent Advice & Order Support',
        'Contact the Zuhraan team for scent advice, gift ideas, order status or general '
        'questions. Send us a message and our support team will reply soon.',
    ),
    'main.privacy': (
        'Privacy Policy — How Zuhraan Protects Your Data',
        'Read how Zuhraan collects, uses and protects your personal information when you '
        'browse our store, create an account or place a perfume order.',
    ),
    'main.terms': (
        'Terms & Conditions for Shopping at Zuhraan',
        'The terms that apply when you shop with Zuhraan, including orders, cancellations, '
        'payments, shipping and delivery for our perfumes and fragrances.',
    ),
    'main.shipping': (
        'Shipping & Delivery Information | Zuhraan',
        'How Zuhraan processes and ships your order: processing time, estimated delivery '
        'time and how to track your perfume parcel after it leaves us.',
    ),
    'main.cancellation': (
        'Cancellation, Returns & Refunds | Zuhraan',
        'Understand how to cancel a Zuhraan order, when a perfume can be returned and how '
        'refunds are handled. Please read this policy before you order.',
    ),
}
# Titles for pages that stay out of search but still need a clear browser tab name.
PRIVATE_TITLES = {
    'main.cart': 'Your Shopping Bag | Zuhraan',
    'main.account': 'Your Account | Zuhraan',
    'main.login': 'Sign In to Your Account | Zuhraan',
    'main.register': 'Create Your Account | Zuhraan',
}
DEFAULT_DESCRIPTION = STATIC_PAGES['main.index'][1]
INDEXABLE = {*STATIC_PAGES, 'main.shop', 'main.product_detail', 'blog.index', 'blog.post'}

# General guidance shown under the product grid, matched on words in the category name.
CATEGORY_GUIDES = (
    ('extrait', 'Extrait de Parfum is the most concentrated of the common perfume formats. It tends '
                'to feel deep and rich and to sit close to the skin, so one or two sprays are usually '
                'enough. Many people keep it for evenings, celebrations and cooler weather.'),
    ('eau de parfum', 'Eau de Parfum balances presence with ease. It carries noticeably without feeling '
                      'heavy, which makes it a dependable choice for work, daytime plans and evenings out. '
                      'It is also a comfortable place to start if you are new to perfume.'),
    ('premium', 'The premium collection brings together blends for people who enjoy a distinctive, '
                'layered scent. Read the notes on each product page and think about when you plan to '
                'wear it before you choose.'),
    ('upcoming', 'This section previews products that are on the way. Open a product to see its details, '
                 'and contact our team if you would like to know when something becomes available.'),
)


def clean_text(value: str | None) -> str:
    """Plain, single-spaced text from stored HTML or multi-line fields."""
    text = unescape(re.sub(r'<[^>]*>', ' ', value or '')).replace('|', ', ')
    return ' '.join(text.split())


def shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rsplit(' ', 1)[0].rstrip(' ,;:.-–—')
    return f'{cut}…'


def build_description(first: str, *extras: str) -> str:
    """Add sentences until the description is a useful length, without exceeding the limit."""
    text = clean_text(first)
    if text and text[-1] not in '.!?…':
        text = f'{text}.'
    for extra in extras:
        if len(text) >= DESCRIPTION_TARGET:
            break
        if extra:
            text = f'{text} {extra}'.strip()
    return shorten(text, DESCRIPTION_LIMIT)


def site_url(path: str = '') -> str:
    return f"{current_app.config['SITE_URL']}{path}"


def absolute_url(url: str) -> str:
    return url if url.startswith('http') else site_url(url if url.startswith('/') else f'/static/{url}')


def optimise_image(url: str, width: int = 1600) -> str:
    """Ask Cloudinary for a modern format no wider than needed. Other addresses are unchanged."""
    plain = re.match(r'^(https://res\.cloudinary\.com/[^/]+/image/upload/)(v\d+/.+)$', url or '')
    if not plain:
        return url
    return f'{plain.group(1)}c_limit,w_{int(width)},f_auto,q_auto/{plain.group(2)}'


def _organisation(instagram: str) -> dict:
    data = {
        '@context': 'https://schema.org', '@type': 'Organization', 'name': BRAND,
        'url': site_url('/'), 'logo': site_url(url_for('static', filename=LOGO_PATH)),
        'email': CONTACT_EMAIL,
    }
    if instagram:
        # Without the sharing parameters, which are not part of the profile address.
        data['sameAs'] = [instagram.split('?')[0]]
    return data


def _breadcrumbs(*items: tuple[str, str]) -> dict:
    return {
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': position, 'name': name, 'item': site_url(path)}
            for position, (name, path) in enumerate((('Home', '/'), *items), start=1)
        ],
    }


def _product_images(product: Product) -> list[str]:
    return [
        absolute_url(optimise_image(part.strip()))
        for part in (product.images or '').split(',') if part.strip()
    ]


def _product(product: Product, page: dict) -> None:
    category = product.category.name if product.category else ''
    title = f'{product.name} – {category} | {BRAND}' if category else \
        f'{product.name} by {BRAND} – Buy Online in India'
    if len(title) < 30:
        title = f'{product.name} Perfume – {category or "Fragrance"} | {BRAND}'
    page['title'] = shorten(title, TITLE_LIMIT + 5)

    variants = [variant for variant in product.variants if variant.price]
    price = f'Priced from ₹{min(variant.price for variant in variants):,.0f}.' if variants else ''
    page['description'] = build_description(
        f'{product.name} by {BRAND}: {clean_text(product.short_description)}',
        f'Part of our {category}.' if category else '',
        price,
        f'Order {product.name} online from the {BRAND} store.',
        'See sizes, details and reviews.',
    )
    images = _product_images(product)
    if images:
        page['image'] = images[0]

    data = {
        '@context': 'https://schema.org', '@type': 'Product', 'name': product.name,
        'description': clean_text(product.short_description or product.full_description) or page['description'],
        'sku': product.slug, 'brand': {'@type': 'Brand', 'name': BRAND},
    }
    if images:
        data['image'] = images
    offers = [
        {
            '@type': 'Offer', 'priceCurrency': 'INR', 'price': f'{variant.price:.2f}', 'url': page['canonical'],
            'availability': 'https://schema.org/' + ('InStock' if (variant.stock_quantity or 0) > 0 else 'OutOfStock'),
        }
        for variant in variants
    ]
    if offers:
        data['offers'] = offers if len(offers) > 1 else offers[0]
    # Ratings come only from real approved reviews.
    ratings = [review.rating for review in product.reviews if review.is_approved]
    if ratings:
        data['aggregateRating'] = {
            '@type': 'AggregateRating', 'ratingValue': round(sum(ratings) / len(ratings), 1),
            'reviewCount': len(ratings),
        }
    crumbs = [('Shop', '/shop')]
    if category:
        crumbs.append((category, f'/shop?cat={product.category_id}'))
    page['schema'] += [data, _breadcrumbs(*crumbs, (product.name, f'/product/{product.slug}'))]


def _shop(context: dict, page: dict) -> None:
    search = clean_text(context.get('search_query'))
    category = next(
        (item for item in context.get('categories') or [] if item.id == context.get('active_cat')), None,
    )
    number = context.get('page') or 1
    query = {}
    if category:
        query['cat'] = category.id
    if number > 1:
        query['page'] = number
    # Sorting and price filters show the same products, so they share one address.
    page['canonical'] = site_url('/shop' + (f'?{urlencode(query)}' if query else ''))
    suffix = f' – Page {number}' if number > 1 else ''
    prefix = f'Page {number}. ' if number > 1 else ''
    names = ', '.join(product.name for product in (context.get('products') or [])[:5])

    if search:
        page['title'] = shorten(f'Search: {search} | {BRAND} Perfumes', TITLE_LIMIT)
        page['description'] = build_description(f'Search results for {search} in the {BRAND} perfume store.')
        page['robots'] = 'noindex, follow'
        return

    if category:
        page['title'] = f'{category.name}{suffix} – Shop Online | {BRAND}'
        page['description'] = build_description(
            f'{prefix}Shop the {category.name} from {BRAND}' + (f': {names}' if names else ''),
            'Compare prices and sizes and order online.', 'Find your next signature scent.',
        )
        guide = next(
            (text for key, text in CATEGORY_GUIDES if key in category.name.lower()),
            f'Explore {category.name} by {BRAND}. Open a product to read its notes and sizes.',
        )
        heading = f'About our {category.name}'
        page['schema'].append(_breadcrumbs(('Shop', '/shop'), (category.name, f'/shop?cat={category.id}')))
    else:
        page['title'] = f'Our Fragrances{suffix} — Shop Premium Perfumes | {BRAND}'
        page['description'] = build_description(
            f'{prefix}Browse every {BRAND} fragrance in one place' + (f', including {names}' if names else ''),
            'Filter by category or price and order online.', 'Find your signature scent.',
        )
        guide = (
            f'The {BRAND} collection brings our perfumes together so you can compare them side by side. '
            'Eau de Parfum is an easy everyday choice, while Extrait de Parfum is more concentrated '
            'and feels richer.'
        )
        heading = f'Choosing a {BRAND} perfume'

    paragraphs = [guide]
    if names:
        paragraphs.append(f'On this page you will find {names}.')
    paragraphs.append(
        'A perfume changes as you wear it. Top notes make the first impression, heart notes form its '
        'character and base notes stay the longest. Read the notes on each product page, think about '
        'the season and occasion, and give a new scent a few hours on your skin before judging it. '
        'Moisturised skin and pulse points such as the wrists and neck help you enjoy it for longer.'
    )
    paragraphs.append(
        'To order, open a product, choose the size you want, add it to your bag and complete checkout. '
        'If you are not sure which fragrance suits you or the person you are buying for, send us a message.'
    )
    page['intro'] = {'heading': heading, 'paragraphs': paragraphs}


def _article(post: BlogPost, page: dict) -> None:
    published = post.published_at or post.created_at
    data = {
        '@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': post.title,
        'description': clean_text(post.seo_description or post.excerpt),
        'mainEntityOfPage': page['canonical'],
        'author': {'@type': 'Organization', 'name': post.author or f'{BRAND} Team'},
        'publisher': {'@type': 'Organization', 'name': BRAND, 'logo': {
            '@type': 'ImageObject', 'url': site_url(url_for('static', filename=LOGO_PATH))}},
    }
    if published:
        data['datePublished'] = published.date().isoformat()
        data['dateModified'] = (post.updated_at or published).date().isoformat()
    if post.cover_image:
        page['image'] = data['image'] = absolute_url(optimise_image(post.cover_image))
    page['schema'] += [data, _breadcrumbs(('Blog', '/blog'), (post.title, f'/blog/{post.slug}'))]


def build_page_metadata(context: dict) -> dict:
    endpoint = request.endpoint or ''
    title, description = STATIC_PAGES.get(endpoint, (PRIVATE_TITLES.get(endpoint, BRAND), DEFAULT_DESCRIPTION))
    indexable = endpoint in INDEXABLE
    page = {
        'title': title,
        'description': description,
        'canonical': site_url(request.path) if indexable else None,
        'robots': None if indexable else 'noindex, follow',
        'image': site_url(url_for('static', filename=LOGO_PATH)),
        'schema': [],
        'intro': None,
    }
    if not indexable:
        return page
    page['schema'].append(_organisation(context.get('social', {}).get('instagram', '')))
    if endpoint == 'main.index':
        page['schema'].append({
            '@context': 'https://schema.org', '@type': 'WebSite', 'name': BRAND, 'url': site_url('/'),
        })
    elif endpoint == 'main.product_detail' and context.get('product'):
        _product(context['product'], page)
    elif endpoint == 'main.shop':
        _shop(context, page)
    elif endpoint == 'blog.index':
        pagination = context.get('pagination')
        query = {}
        if context.get('active_category'):
            query['category'] = context['active_category']
        if pagination is not None and pagination.page > 1:
            query['page'] = pagination.page
        page['canonical'] = site_url('/blog' + (f'?{urlencode(query)}' if query else ''))
    elif endpoint == 'blog.post' and context.get('post'):
        _article(context['post'], page)
    return page


def _add_metadata(sender, template, context, **extra) -> None:
    """Give every rendered page its metadata under the name `seo`."""
    if request:
        context.setdefault('seo', build_page_metadata(context))


# --- Files for search engines ---

@seo_bp.get('/robots.txt')
def robots():
    lines = [
        'User-agent: *',
        'Disallow: /admin',
        'Disallow: /api/',
        'Disallow: /payment',
        'Disallow: /razorpay',
        '',
        f"Sitemap: {site_url('/sitemap.xml')}",
        '',
    ]
    return Response('\n'.join(lines), mimetype='text/plain')


@seo_bp.get('/sitemap.xml')
def sitemap():
    entries = [(url_for(endpoint), None) for endpoint in STATIC_PAGES]
    entries += [('/shop', None), ('/blog', None)]
    try:
        used = db.session.query(Product.category_id).filter(Product.category_id.isnot(None)).distinct()
        entries += [
            (f'/shop?cat={category.id}', None)
            for category in Category.query.filter(Category.id.in_(used)).order_by(Category.id)
        ]
        entries += [
            (url_for('main.product_detail', slug=slug), created)
            for slug, created in db.session.query(Product.slug, Product.created_at).order_by(Product.id)
            if slug
        ]
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Sitemap could not read the catalogue.')
        return Response('Sitemap is temporarily unavailable.', status=503, mimetype='text/plain')
    try:
        entries += [
            (url_for('blog.post', slug=slug), updated)
            for slug, updated in db.session.query(BlogPost.slug, BlogPost.updated_at)
            .filter(BlogPost.status == 'published').order_by(BlogPost.id)
        ]
    except SQLAlchemyError:
        # The shop pages are still worth listing if the blog table is unavailable.
        db.session.rollback()
        current_app.logger.exception('Sitemap could not read the blog.')

    rows = []
    for path, changed in entries:
        stamp = f'<lastmod>{changed.date().isoformat()}</lastmod>' if changed else ''
        rows.append(f'<url><loc>{escape(site_url(path))}</loc>{stamp}</url>')
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(rows) + '\n</urlset>\n'
    )
    return Response(xml, mimetype='application/xml')


def _redirect_www():
    """Send www visitors to the single canonical address."""
    host = urlparse(current_app.config['SITE_URL']).hostname
    if request.method in {'GET', 'HEAD'} and request.host.split(':')[0].lower() == f'www.{host}':
        return redirect(site_url(request.full_path.rstrip('?')), code=301)
    return None


def init_seo(app) -> None:
    app.register_blueprint(seo_bp)
    app.before_request(_redirect_www)
    before_render_template.connect(_add_metadata, app)
    app.add_template_global(optimise_image, 'optimise_image')
