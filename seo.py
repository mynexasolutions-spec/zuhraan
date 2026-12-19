"""Search engine metadata: titles, descriptions, canonical links, structured data,
sitemap, robots.txt, the www redirect and optimised image addresses."""

import re
from html import unescape
from urllib.parse import urlencode, urlparse
from xml.sax.saxutils import escape

from flask import Blueprint, Response, before_render_template, current_app, redirect, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from blog_posts_data import get_static_posts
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
        'Zuhraan | Premium A+ Grade Perfumes Online in India',
        'Buy perfume online India at Zuhraan. A+ grade perfumes with premium quality oil in INR '
        'with free prepaid shipping & COD. Discover oud, floral & gourmand scents today.',
    ),
    'main.about': (
        'About Zuhraan | Premium A+ Grade Perfume Brand in India',
        'Discover the story behind Zuhraan, an Indian fragrance house crafting A+ grade '
        'perfumes with premium quality oil, oud blends and refined everyday scents.',
    ),
    'main.contact': (
        'Contact Zuhraan | Premium Perfume Advice & Support',
        'Contact Zuhraan for A+ grade perfume recommendations, gifting enquiries or order '
        'support across India. Message our team on WhatsApp or email.',
    ),
    'main.privacy': (
        'Privacy Policy — How Zuhraan Protects Your Data',
        'Read how Zuhraan collects, uses and protects your personal information when you '
        'browse our store, create an account or place a perfume order.',
    ),
    'main.terms': (
        'Terms & Conditions for Shopping at Zuhraan',
        'The terms that apply when you shop with Zuhraan, including orders, cancellations, '
        'payments, shipping and delivery for our A+ grade perfumes.',
    ),
    'main.shipping': (
        'Shipping & Delivery Information | Zuhraan',
        'How Zuhraan processes and ships your perfume order across India: '
        'processing time, estimated delivery time and shipment tracking.',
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
INDEXABLE = {
    *STATIC_PAGES, 'main.shop', 'main.category_page', 'main.product_detail',
    'blog.index', 'blog.category', 'blog.tag', 'blog.post',
}

# General guidance shown under the product grid, matched on words in the category name.
CATEGORY_GUIDES = (
    ('extrait', 'Explore Extrait De Parfum India blends from Zuhraan, crafted as A+ grade '
                'perfumes with premium quality oil for deeper fragrance character in evenings and cooler weather. '
                'Discover oud perfume India favourites such as Oud Legacy (oud, pink pepper, '
                'sandalwood) and spicy-sweet Vortex (cardamom, toffee, caramel, amberwood).'),
    ('eau de parfum', 'Explore Eau De Parfum India creations from Zuhraan — balanced A+ grade '
                      'perfumes crafted with premium quality oil for daytime routines and evening plans. Our range covers '
                      'perfume for women, men and shared unisex perfume India styles across woody '
                      'oud, gourmand, floral and fresh accords.'),
    ('attar', 'Zuhraan Attar offers roll on attar India perfume oils and oud attar roll on '
              'formats crafted as A+ grade concentrated oils for pulse-point wear. Apply a small '
              'dab to wrists or collarbones without rubbing.'),
    ('bakhoor', 'Order a Bakhoor Set online India from Zuhraan — fragrant wood chips infused with '
                'aromatic oils and resins. Gently warm a small piece on a charcoal or electric '
                'mabkhara burner to fill your home with a welcoming aroma.'),
    ('premium', 'The Zuhraan Premium Collection brings together premium perfumes in India for '
                'shoppers looking for a luxury perfume online. Explore our signature 100 ml '
                'creation Husqot, composed with pink pepper, rose, jasmine, oud and vanilla.'),
    ('upcoming', 'Preview upcoming Zuhraan A+ grade releases, including roll on attar India '
                 'perfume oils and oud attar roll on styles made for pulse-point wear. Open any '
                 'listing for details or contact our team for availability updates.'),
)

# Verified per-product SEO copy, notes and FAQs (100% unique per product; no repeated sentences).
PRODUCT_SEO_PROFILES: dict[str, dict] = {
    'oud-legacy': {
        'title': 'Oud Legacy A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Oud Legacy A+ grade perfume online from Zuhraan. '
            'Notes: oud, pink pepper, sandalwood. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Oud Legacy Zuhraan is an A+ grade oud perfume India shoppers choose for '
            'bold woody-spicy evenings. Crafted with premium quality oil around oud, pink pepper and sandalwood, this '
            'Oud Legacy perfume delivers a rich, rounded opening and is available to '
            'buy Oud Legacy perfume online in INR.'
        ),
        'faqs': [
            {
                'q': 'What are the Oud Legacy perfume notes?',
                'a': 'Verified Oud Legacy perfume notes are oud, pink pepper and sandalwood, creating a structured woody-spicy profile.',
            },
            {
                'q': 'Where can I buy Oud Legacy perfume online?',
                'a': 'You can buy Oud Legacy perfume online directly on Zuhraan Official in INR with free prepaid shipping across India and Cash on Delivery.',
            },
            {
                'q': 'Is Oud Legacy a good oud perfume for men?',
                'a': 'Oud Legacy suits men and anyone who enjoys woody oud perfume India styles, pairing oud and pink pepper over a creamy sandalwood dry-down.',
            },
            {
                'q': 'What makes Oud Legacy an A+ grade perfume?',
                'a': 'Oud Legacy by Zuhraan is crafted with premium quality fragrance oils for a rich, rounded woody-spicy opening and lasting wear.',
            },
        ],
    },
    'husqot': {
        'title': 'Husqot A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Husqot A+ grade perfume online from Zuhraan. '
            'Notes: pink pepper, rose, jasmine, oud, vanilla. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Husqot Zuhraan is our 100 ml signature creation in the Premium Collection for '
            'anyone seeking a luxury perfume online in India. Combining pink pepper, rose, '
            'jasmine, oud and vanilla, Husqot perfume brings floral warmth and woody depth '
            'when you buy Husqot perfume online.'
        ),
        'faqs': [
            {
                'q': 'What are the Husqot perfume notes?',
                'a': 'Verified Husqot perfume notes feature pink pepper, rose, jasmine, oud and vanilla for a layered floral-woody composition.',
            },
            {
                'q': 'Where can I buy Husqot perfume online?',
                'a': 'Order directly from Zuhraan Official to buy Husqot perfume online in INR, with free shipping on prepaid orders and COD across India.',
            },
            {
                'q': 'What makes Husqot a signature creation in the Zuhraan Premium Collection?',
                'a': 'Husqot is presented as a 100 ml luxury A+ grade perfume in the Premium Collection, worn by anyone who appreciates rose, jasmine, oud and vanilla.',
            },
            {
                'q': 'How is Husqot crafted for lasting quality?',
                'a': 'Husqot is an A+ grade perfume crafted with premium quality fragrance oils so its pink pepper and floral opening settles smoothly from the first spray.',
            },
        ],
    },
    'sabeen': {
        'title': 'Sabeen A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Sabeen A+ grade perfume online from Zuhraan. '
            'Notes: rose, vanilla, date, caramel, oud. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Sabeen Zuhraan blends rose, vanilla, date, caramel and oud into a cosy gourmand '
            'A+ grade fragrance crafted with premium quality oil. Shoppers who buy Sabeen perfume online enjoy how Sabeen '
            'perfume balances dessert-like warmth with subtle woody oud for cooler evenings.'
        ),
        'faqs': [
            {
                'q': 'What are the Sabeen perfume notes?',
                'a': 'Verified Sabeen perfume notes are rose, vanilla, date, caramel and oud, offering sweet warmth grounded by wood.',
            },
            {
                'q': 'Where can I buy Sabeen perfume online?',
                'a': 'Visit the official Zuhraan store to buy Sabeen perfume online in INR, with free prepaid delivery nationwide and Cash on Delivery.',
            },
            {
                'q': 'Can Sabeen be worn as an oud perfume for women?',
                'a': 'Scent has no gender — Sabeen is worn by women, men and anyone who enjoys rose, vanilla, date, caramel and oud together.',
            },
            {
                'q': 'What makes Sabeen a premium quality perfume?',
                'a': 'Sabeen is an A+ grade perfume by Zuhraan crafted with premium quality fragrance oils, letting its sweet rose and vanilla opening shine right away.',
            },
        ],
    },
    'tabbuk': {
        'title': 'Tabbuk A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Tabbuk A+ grade perfume online from Zuhraan. '
            'Notes: rose, saffron, agarwood. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Tabbuk Zuhraan brings rose, saffron and agarwood into a rich A+ grade oud '
            'perfume India range built for weddings and festive nights. Explore Tabbuk perfume '
            'and buy Tabbuk perfume online directly in INR.'
        ),
        'faqs': [
            {
                'q': 'What are the Tabbuk perfume notes?',
                'a': 'Verified Tabbuk perfume notes combine rose, saffron and agarwood for a deep, classic saffron-oud character.',
            },
            {
                'q': 'Where can I buy Tabbuk perfume online?',
                'a': 'You can buy Tabbuk perfume online at Zuhraan Official with transparent INR pricing, free prepaid shipping and pan-India COD.',
            },
            {
                'q': 'Is Tabbuk a good oud perfume for men?',
                'a': 'Tabbuk works well for men and anyone drawn to traditional oud perfume India profiles, highlighting golden saffron, rose and agarwood.',
            },
            {
                'q': 'What makes Tabbuk an A+ grade perfume?',
                'a': 'Tabbuk is crafted as an A+ grade perfume with premium quality oils so its saffron and rose opening stays warm and smooth.',
            },
        ],
    },
    'vortex': {
        'title': 'Vortex A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Vortex A+ grade perfume online from Zuhraan. '
            'Notes: cardamom, toffee, caramel, amberwood. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Vortex Zuhraan pairs aromatic cardamom with toffee, caramel and amberwood in an '
            'A+ grade perfume from our Extrait De Parfum India range. Those who buy Vortex '
            'perfume online choose Vortex perfume for modern spicy-sweet evenings and cooler weather.'
        ),
        'faqs': [
            {
                'q': 'What are the Vortex perfume notes?',
                'a': 'Verified Vortex perfume notes are cardamom, toffee, caramel and amberwood, balancing crisp spice with warm sweetness.',
            },
            {
                'q': 'Where can I buy Vortex perfume online?',
                'a': 'Head to Zuhraan Official to buy Vortex perfume online in INR, backed by free prepaid pan-India shipping and COD.',
            },
            {
                'q': 'Who usually enjoys wearing Vortex perfume?',
                'a': 'Vortex is worn by anyone who likes spicy-sweet cardamom, toffee, caramel and amberwood accords for evening outings.',
            },
            {
                'q': 'What makes Vortex an A+ grade fragrance?',
                'a': 'Vortex is formulated as an A+ grade perfume with premium quality oils by Zuhraan for a direct cardamom and caramel opening.',
            },
        ],
    },
    'zohris': {
        'title': 'Zohris A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Zohris A+ grade perfume online from Zuhraan. '
            'Notes: choco musk, berry, jasmine, patchouli. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Zohris Zuhraan unites choco musk, berry, jasmine and patchouli in an approachable '
            'A+ grade perfume crafted with premium quality oil. Shoppers looking to buy Zohris perfume online appreciate '
            'how Zohris perfume transitions from playful fruit and cocoa warmth to earthy patchouli.'
        ),
        'faqs': [
            {
                'q': 'What are the Zohris perfume notes?',
                'a': 'Verified Zohris perfume notes consist of choco musk, berry, jasmine and patchouli.',
            },
            {
                'q': 'Where can I buy Zohris perfume online?',
                'a': 'You can buy Zohris perfume online directly from Zuhraan in INR, with free shipping on prepaid orders and COD available.',
            },
            {
                'q': 'When does Zohris A+ grade perfume fit best?',
                'a': 'Worn by anyone who enjoys sweet berry, choco musk, jasmine and patchouli notes, Zohris suits daytime meetups and relaxed evenings.',
            },
            {
                'q': 'What oil grade is used in Zohris?',
                'a': 'Zohris is an A+ grade perfume from Zuhraan crafted with premium quality fragrance oil, keeping its berry and choco musk opening soft and inviting.',
            },
        ],
    },
    'white-oud': {
        'title': 'White Oud A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy White Oud A+ grade perfume online from Zuhraan. '
            'Notes: bergamot, peach, white musk, sandalwood. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'White Oud Zuhraan offers a lighter A+ grade oud perfume India option built '
            'with bergamot, peach, white musk and sandalwood. Customers who buy White Oud '
            'perfume online pick White Oud perfume for daytime meetings and warm weather.'
        ),
        'faqs': [
            {
                'q': 'What are the White Oud perfume notes?',
                'a': 'Verified White Oud perfume notes are bergamot, peach, white musk and sandalwood for a clean, soft woody finish.',
            },
            {
                'q': 'Where can I buy White Oud perfume online?',
                'a': 'Order from Zuhraan Official to buy White Oud perfume online in INR with free prepaid delivery across India and Cash on Delivery.',
            },
            {
                'q': 'Is White Oud a good oud perfume for men?',
                'a': 'White Oud fits men and anyone seeking an everyday oud perfume India style, blending fresh bergamot and peach with white musk and sandalwood.',
            },
            {
                'q': 'What makes White Oud an A+ grade perfume?',
                'a': 'White Oud by Zuhraan is an A+ grade perfume crafted with premium quality oil to open cleanly with citrus and peach.',
            },
        ],
    },
    'ruh-al-noor': {
        'title': 'Ruh Al Noor A+ Grade Perfume | Zuhraan',
        'description': (
            'Buy Ruh Al Noor A+ grade perfume online from Zuhraan. '
            'Notes: bergamot, lemon, fruity, musk, vanilla. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Ruh Al Noor Zuhraan is a crisp A+ grade perfume pairing bergamot, lemon, '
            'fruity notes, musk and vanilla. Shoppers who buy Ruh Al Noor perfume online wear '
            'Ruh Al Noor perfume for bright daytime freshness in warm Indian weather.'
        ),
        'faqs': [
            {
                'q': 'What are the Ruh Al Noor perfume notes?',
                'a': 'Verified Ruh Al Noor perfume notes include bergamot, lemon, fruity accords, musk and vanilla.',
            },
            {
                'q': 'Where can I buy Ruh Al Noor perfume online?',
                'a': 'Shop directly at Zuhraan Official to buy Ruh Al Noor perfume online in INR with free prepaid shipping and COD.',
            },
            {
                'q': 'Is Ruh Al Noor suited for women looking for an alternative to oud perfume for women?',
                'a': 'Scent has no gender — anyone who prefers fresh daytime notes over heavy woods can wear Ruh Al Noor for its bergamot, lemon, fruity, musk and vanilla balance.',
            },
            {
                'q': 'What quality oil is used in Ruh Al Noor?',
                'a': 'Ruh Al Noor is crafted as an A+ grade perfume with premium quality fragrance oil so its citrus-fruity opening feels light and clean.',
            },
        ],
    },
    'bakhoor-set': {
        'title': 'Bakhoor Set Online India | Zuhraan',
        'description': (
            'Buy Bakhoor Set online India from Zuhraan. Traditional aromatic bakhoor wood chips '
            'for home fragrance. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Order the Bakhoor Set online India from Bakhoor Set Zuhraan to scent living rooms '
            'and festive spaces with traditional aromatic wood chips. Warm a small piece on a '
            'charcoal or electric mabkhara burner whenever you buy Bakhoor Set perfume online for home ambience.'
        ),
        'faqs': [
            {
                'q': 'What are the Bakhoor Set perfume notes and aroma style?',
                'a': 'Bakhoor Set features traditional resinous and woody aromatic bakhoor notes made for warming on a charcoal or electric burner.',
            },
            {
                'q': 'Where can I buy Bakhoor Set perfume online in India?',
                'a': 'You can order Bakhoor Set online India directly from Zuhraan Official in INR with free prepaid shipping and Cash on Delivery.',
            },
            {
                'q': 'How do I use the Bakhoor Set safely at home?',
                'a': 'Place a small chip on a heat-safe mabkhara burner in a well-ventilated room and keep it away from flammable fabrics.',
            },
        ],
    },
    'attar': {
        'title': 'Zuhraan Attar – Roll On Attar India | Zuhraan',
        'description': (
            'Buy Zuhraan Attar roll on attar India online. A+ grade oud attar roll on '
            'for pulse-point wear. INR pricing, free prepaid shipping, COD.'
        ),
        'about': (
            'Zuhraan Attar brings a compact roll on attar India format for shoppers seeking an '
            'A+ grade oud attar roll on for wrists and collarbones. Discover Attar Zuhraan '
            'and buy Attar perfume online in INR for easy travel and daily touch-ups.'
        ),
        'faqs': [
            {
                'q': 'What are the Attar perfume notes and format?',
                'a': 'Zuhraan Attar is a concentrated A+ grade roll-on perfume oil crafted for direct pulse-point application without a spray atomiser.',
            },
            {
                'q': 'Where can I buy Attar perfume online in India?',
                'a': 'You can buy Attar perfume online directly on Zuhraan Official in INR with free prepaid shipping and pan-India COD.',
            },
            {
                'q': 'How do I apply an oud attar roll on?',
                'a': 'Dab a small amount of roll on attar India oil onto clean wrists, inner elbows or the sides of your neck and let it settle without rubbing.',
            },
        ],
    },
}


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


def optimise_video(url: str) -> str:
    """Serve Cloudinary videos in a web-friendly mp4 format with automatic quality."""
    plain = re.match(r'^(https://res\.cloudinary\.com/[^/]+/video/upload/)(v\d+/.+?)(?:\.\w+)?$', url or '')
    if not plain:
        return url
    return f'{plain.group(1)}f_mp4,q_auto/{plain.group(2)}.mp4'


def video_poster(url: str) -> str:
    """Return a lightweight first-frame poster image for a Cloudinary video."""
    plain = re.match(r'^(https://res\.cloudinary\.com/[^/]+/video/upload/)(v\d+/.+?)(?:\.\w+)?$', url or '')
    if not plain:
        return ''
    return f'{plain.group(1)}so_0,f_jpg,q_auto,w_1200/{plain.group(2)}.jpg'


def _organisation(social: dict | None = None) -> dict:
    social = social or {}
    data = {
        '@context': 'https://schema.org', '@type': 'Organization', 'name': BRAND,
        'alternateName': ['Zuhraan Official', 'Zuhraan Perfume'],
        'description': (
            'Zuhraan Official — buy Zuhraan perfume online in India, featuring '
            'A+ grade Zuhraan oud perfumes crafted with premium quality oil and Zuhraan attar fragrances.'
        ),
        'url': site_url('/'), 'logo': site_url(url_for('static', filename=LOGO_PATH)),
        'email': CONTACT_EMAIL,
    }
    same_as = []
    for key in ('instagram', 'facebook', 'youtube'):
        val = (social.get(key) or '').strip()
        if val:
            same_as.append(val.split('?')[0] if key == 'instagram' else val)
    if same_as:
        data['sameAs'] = same_as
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
    page['og_type'] = 'product'
    category = product.category.name if product.category else ''
    variants = [variant for variant in product.variants if variant.price]
    slug_key = (product.slug or '').strip().lower()
    slug_or_name = f'{slug_key} {product.name or ""}'.lower()
    is_bakhoor = 'bakhoor' in slug_or_name
    is_attar = 'attar' in slug_or_name
    profile = PRODUCT_SEO_PROFILES.get(slug_key)
    notes = ', '.join(
        part.strip() for part in (product.top_notes or '').split(',')[:3] if part.strip()
    )

    if profile:
        page['title'] = shorten(profile['title'], TITLE_LIMIT)
        page['description'] = shorten(profile['description'], DESCRIPTION_LIMIT)
        page['product_seo'] = {
            'about': profile['about'],
            'faqs': profile['faqs'],
        }
    else:
        if is_bakhoor:
            candidate = f'{product.name} Online India | {BRAND}'
        elif is_attar:
            candidate = f'{product.name} – Roll On Attar India | {BRAND}'
        else:
            candidate = f'{product.name} A+ Grade Perfume | {BRAND}'
        page['title'] = shorten(candidate, TITLE_LIMIT)

        short_clean = clean_text(product.short_description)
        if is_bakhoor:
            lead = f'Buy {product.name} online India from {BRAND}. {short_clean}' if short_clean else f'Buy {product.name} online India from {BRAND}.'
        else:
            lead = (
                f'Buy {product.name} A+ grade perfume online from {BRAND}. {short_clean}'
                if short_clean
                else f'Buy {product.name} A+ grade perfume online from {BRAND}.'
            )
        extras = (
            f'Notes: {notes}.' if notes else '',
            'INR pricing, free prepaid shipping, COD.',
        )
        page['description'] = build_description(lead, *extras)
        page['product_seo'] = None
    images = _product_images(product)
    if images:
        page['image'] = images[0]

    data = {
        '@context': 'https://schema.org', '@type': 'Product', 'name': product.name,
        'description': clean_text(product.short_description or product.full_description) or page['description'],
        'sku': product.slug, 'brand': {'@type': 'Brand', 'name': BRAND},
    }
    if category:
        data['category'] = category
    if images:
        data['image'] = images

    additional_properties = []
    if not is_bakhoor:
        additional_properties.append({
            '@type': 'PropertyValue',
            'name': 'Grade',
            'value': 'A+ Grade (Premium Quality Oil)',
        })
    if category:
        additional_properties.append({
            '@type': 'PropertyValue',
            'name': 'Collection',
            'value': category,
        })
    if product.show_top_notes and product.top_notes:
        additional_properties.append({
            '@type': 'PropertyValue',
            'name': 'Top Notes',
            'value': clean_text(product.top_notes),
        })
    if product.show_middle_notes and product.middle_notes:
        additional_properties.append({
            '@type': 'PropertyValue',
            'name': 'Heart Notes',
            'value': clean_text(product.middle_notes),
        })
    if product.show_base_notes and product.base_notes:
        additional_properties.append({
            '@type': 'PropertyValue',
            'name': 'Base Notes',
            'value': clean_text(product.base_notes),
        })
    if additional_properties:
        data['additionalProperty'] = additional_properties

    offers = [
        {
            '@type': 'Offer', 'priceCurrency': 'INR', 'price': f'{variant.price:.2f}', 'url': page['canonical'],
            'itemCondition': 'https://schema.org/NewCondition',
            'availability': 'https://schema.org/' + ('InStock' if (variant.stock_quantity or 0) > 0 else 'OutOfStock'),
            'seller': {'@type': 'Organization', 'name': BRAND},
        }
        for variant in variants
    ]
    if offers:
        data['offers'] = offers if len(offers) > 1 else offers[0]
    # Ratings and reviews come strictly from real approved reviews.
    approved_reviews = [review for review in product.reviews if review.is_approved]
    if approved_reviews:
        ratings = [review.rating for review in approved_reviews]
        data['aggregateRating'] = {
            '@type': 'AggregateRating', 'ratingValue': round(sum(ratings) / len(ratings), 1),
            'reviewCount': len(ratings),
        }
        data['review'] = [
            {
                '@type': 'Review',
                'author': {'@type': 'Person', 'name': clean_text(review.customer_name) or 'Verified Buyer'},
                'reviewRating': {
                    '@type': 'Rating',
                    'ratingValue': review.rating,
                    'bestRating': 5,
                    'worstRating': 1,
                },
                'reviewBody': clean_text(review.comment),
                **({'datePublished': review.created_at.date().isoformat()} if review.created_at else {}),
            }
            for review in approved_reviews[:10]
        ]
    crumbs = [('Shop', '/shop')]
    if category and product.category:
        cat_path = f'/category/{product.category.slug}' if product.category.slug else f'/shop?cat={product.category_id}'
        crumbs.append((category, cat_path))
    page['schema'] += [data, _breadcrumbs(*crumbs, (product.name, f'/product/{product.slug}'))]


def _shop(context: dict, page: dict) -> None:
    search = clean_text(context.get('search_query'))
    category = next(
        (item for item in context.get('categories') or [] if item.id == context.get('active_cat')), None,
    )
    number = context.get('page') or 1
    query = {}
    use_slug_url = bool(category and category.slug)
    if category and not use_slug_url:
        query['cat'] = category.id
    if number > 1:
        query['page'] = number
    # Sorting and price filters show the same products, so they share one canonical address.
    base_path = f'/category/{category.slug}' if use_slug_url else '/shop'
    page['canonical'] = site_url(base_path + (f'?{urlencode(query)}' if query else ''))
    suffix = f' – Page {number}' if number > 1 else ''
    prefix = f'Page {number}. ' if number > 1 else ''
    names = ', '.join(product.name for product in (context.get('products') or [])[:5])

    if search:
        page['title'] = shorten(f'Search: {search} | {BRAND} Perfumes', TITLE_LIMIT)
        page['description'] = build_description(f'Search results for {search} in the {BRAND} A+ grade perfume store.')
        page['robots'] = 'noindex, follow'
        return

    # Keep faceted filter combinations out of the index while preserving clean canonicals.
    has_facet_filter = (
        context.get('active_min_price') is not None
        or context.get('active_max_price') is not None
        or context.get('active_sale') == 1
        or (context.get('active_sort') not in {None, '', 'newest'})
    )
    if has_facet_filter:
        page['robots'] = 'noindex, follow'

    if category:
        cat_lower = category.name.lower()
        page['h1'] = category.name
        if 'extrait' in cat_lower:
            page['title'] = shorten(f'Extrait De Parfum India{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Shop Extrait De Parfum India from {BRAND} — A+ grade oud perfume India picks like Oud Legacy and Vortex',
                'INR pricing, free prepaid shipping, COD.',
            )
        elif 'eau de parfum' in cat_lower:
            page['title'] = shorten(f'Eau De Parfum India{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Shop Eau De Parfum India from {BRAND} — A+ grade perfume for women, men and unisex perfume India styles',
                'INR pricing, free prepaid shipping, COD.',
            )
        elif 'premium' in cat_lower:
            page['title'] = shorten(f'Premium Perfumes in India{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Shop premium perfumes in India from {BRAND}. Order luxury perfume online including our signature 100ml Husqot',
                'INR pricing, free prepaid shipping, COD.',
            )
        elif 'upcoming' in cat_lower:
            page['title'] = shorten(f'Roll On Attar India & Upcoming{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Preview upcoming {BRAND} A+ grade scents, roll on attar India oils and oud attar roll on blends',
                'INR pricing, free prepaid shipping, COD.',
            )
        else:
            page['title'] = shorten(f'{category.name}{suffix} India | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Shop {category.name} A+ grade perfumes from {BRAND}' + (f': {names}' if names else ''),
                'Compare prices in INR, read verified notes and order online across India.',
            )
        guide = next(
            (text for key, text in CATEGORY_GUIDES if key in cat_lower),
            f'Explore {category.name} A+ grade perfumes by {BRAND}. Open a product to read its verified notes and sizes.',
        )
        heading = f'About our {category.name}'
        cat_url = f'/category/{category.slug}' if category.slug else f'/shop?cat={category.id}'
        page['schema'].append(_breadcrumbs(('Shop', '/shop'), (category.name, cat_url)))
    else:
        page['title'] = shorten(f'Shop A+ Grade Perfumes{suffix} | {BRAND}', TITLE_LIMIT)
        page['description'] = build_description(
            f'{prefix}Buy perfume online India from {BRAND}. Browse A+ grade perfumes' + (f', including {names}' if names else ''),
            'Compare verified notes and INR pricing with free prepaid shipping & COD.',
        )
        guide = (
            f'The {BRAND} collection brings our A+ grade perfumes crafted with premium quality oil together so you can compare them side by side. '
            'Explore Eau De Parfum India options for daily wear, Extrait De Parfum India blends for rich oud and spicy notes, '
            'and our Premium Collection for luxury perfume online gifting.'
        )
        heading = f'How to choose a {BRAND} A+ grade perfume'

    paragraphs = [guide]
    if names:
        paragraphs.append(f'On this page you will find {names}.')
    paragraphs.append(
        'Every A+ grade fragrance crafted with premium quality oil unfolds in layers. Top notes create the first impression, heart notes form its '
        'character and base notes stay the longest. Read the verified notes on each product page, consider the season '
        'and occasion, and apply on pulse points such as wrists and neck.'
    )
    paragraphs.append(
        'To order, open a product, choose your preferred size, add it to your bag and complete checkout in INR. '
        'Prepaid orders enjoy free shipping across India, and Cash on Delivery is also available.'
    )
    page['intro'] = {'heading': heading, 'paragraphs': paragraphs}


def _article(post: BlogPost, page: dict) -> None:
    page['og_type'] = 'article'
    raw_title = (post.seo_title or '').strip()
    if raw_title:
        page['title'] = shorten(raw_title, TITLE_LIMIT)
    else:
        page['title'] = shorten(f'{post.title} | {BRAND}', TITLE_LIMIT)
    page['description'] = build_description(
        post.seo_description or post.excerpt or f'Read {post.title} on the {BRAND} Fragrance Journal.'
    )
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
    post_faqs = getattr(post, 'faqs', None) or []
    if post_faqs:
        page['schema'].append({
            '@context': 'https://schema.org',
            '@type': 'FAQPage',
            'mainEntity': [
                {
                    '@type': 'Question',
                    'name': clean_text(item.get('q')),
                    'acceptedAnswer': {
                        '@type': 'Answer',
                        'text': clean_text(item.get('a')),
                    },
                }
                for item in post_faqs
                if item.get('q') and item.get('a')
            ],
        })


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
        'og_type': 'website',
        'schema': [],
        'intro': None,
    }
    if not indexable:
        return page
    page['schema'].append(_organisation(context.get('social')))
    if endpoint == 'main.index':
        page['schema'].append({
            '@context': 'https://schema.org',
            '@type': 'WebSite',
            'name': BRAND,
            'url': site_url('/'),
            'potentialAction': {
                '@type': 'SearchAction',
                'target': site_url('/shop') + '?search={search_term_string}',
                'query-input': 'required name=search_term_string',
            },
        })
    elif endpoint == 'main.contact':
        page['schema'].append({
            '@context': 'https://schema.org',
            '@type': 'FAQPage',
            'mainEntity': [
                {
                    '@type': 'Question',
                    'name': 'Can I get perfume or attar recommendations?',
                    'acceptedAnswer': {
                        '@type': 'Answer',
                        'text': 'Yes! Select the Scent Advice topic on our contact page, tell us what kind of fragrances you enjoy (woody, floral, fresh, or gourmand), and our team will suggest matches from the Zuhraan collection.',
                    },
                },
                {
                    '@type': 'Question',
                    'name': 'How fast do you ship orders across India?',
                    'acceptedAnswer': {
                        '@type': 'Answer',
                        'text': 'Orders are generally processed within 1–3 business days (excluding Sundays and public holidays), and standard delivery across India takes 3–7 business days. You will receive tracking details once dispatched.',
                    },
                },
                {
                    '@type': 'Question',
                    'name': 'Do you offer bulk or corporate gifting?',
                    'acceptedAnswer': {
                        '@type': 'Answer',
                        'text': 'Yes, we can prepare gift sets for corporate events, weddings, Eid, and Diwali. Select Gifts & Custom on our contact page with your requirements.',
                    },
                },
            ],
        })
    elif endpoint == 'main.product_detail' and context.get('product'):
        _product(context['product'], page)
    elif endpoint in {'main.shop', 'main.category_page'}:
        _shop(context, page)
    elif endpoint in {'blog.index', 'blog.category', 'blog.tag'}:
        pagination = context.get('pagination')
        query = {}
        if endpoint == 'blog.index' and context.get('active_category'):
            query['category'] = context['active_category']
        if pagination is not None and pagination.page > 1:
            query['page'] = pagination.page
            page['robots'] = 'noindex, follow'
        base_blog_path = request.path if endpoint in {'blog.category', 'blog.tag'} else '/blog'
        page['canonical'] = site_url(base_blog_path + (f'?{urlencode(query)}' if query else ''))
        if endpoint == 'blog.index':
            page['title'] = shorten(f'Fragrance Journal – Premium Perfume Guides | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'Explore {BRAND} Fragrance Journal guides on A+ grade perfumes in India, oud, '
                'fragrance notes, gifting and Arabic scents.'
            )
            page['schema'].append({
                '@context': 'https://schema.org',
                '@type': ['Blog', 'CollectionPage'],
                'name': f'{BRAND} Fragrance Journal',
                'description': page['description'],
                'url': page['canonical'],
                'publisher': {
                    '@type': 'Organization',
                    'name': BRAND,
                    'logo': {'@type': 'ImageObject', 'url': site_url(url_for('static', filename=LOGO_PATH))},
                },
            })
            page['schema'].append(_breadcrumbs(('Blog', '/blog')))
        elif endpoint == 'blog.category' and context.get('active_category'):
            cat_name = context['active_category']
            page['title'] = shorten(f'{cat_name} – Fragrance Journal | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'Read {cat_name} guides on A+ grade perfumes, oud and fragrance care from the {BRAND} Fragrance Journal.'
            )
            if pagination is not None and pagination.total < 2:
                page['robots'] = 'noindex, follow'
            page['schema'].append({
                '@context': 'https://schema.org',
                '@type': 'CollectionPage',
                'name': f'{cat_name} – {BRAND} Fragrance Journal',
                'description': page['description'],
                'url': page['canonical'],
            })
            page['schema'].append(_breadcrumbs(('Blog', '/blog'), (cat_name, request.path)))
        elif endpoint == 'blog.tag' and context.get('active_tag'):
            tag_name = context['active_tag']
            page['title'] = shorten(f'{tag_name} Articles – Fragrance Journal | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(f'Articles tagged {tag_name} on the {BRAND} Fragrance Journal.')
            if pagination is not None and pagination.total < 2:
                page['robots'] = 'noindex, follow'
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
        'Allow: /static/',
        'Disallow: /admin',
        'Disallow: /api/',
        'Disallow: /cart',
        'Disallow: /checkout',
        'Disallow: /account',
        'Disallow: /orders',
        'Disallow: /payment',
        'Disallow: /razorpay',
        'Disallow: /*?*search=',
        'Disallow: /*?*sort=',
        'Disallow: /*?*min_price=',
        'Disallow: /*?*max_price=',
        '',
        f"Sitemap: {site_url('/sitemap.xml')}",
        '',
    ]
    return Response('\n'.join(lines), mimetype='text/plain')


@seo_bp.get('/llms.txt')
def llms_txt():
    """Provide a concise, factual summary of Zuhraan for AI search engines."""
    content = (
        "# Zuhraan Perfumes\n"
        "> Where perfume leaves a legacy.\n\n"
        "Zuhraan is an Indian A+ grade perfume brand crafting perfumes with premium quality oil in India (currency: INR).\n"
        f"Website: {site_url('/')}\n"
        f"Support: {CONTACT_EMAIL} | WhatsApp: +91 7303598326 (Mon–Sat, 10 AM–8 PM IST)\n\n"
        "## A+ Grade Collections & Pricing\n"
        "- Eau De Parfum & Extrait De Parfum (50ml, A+ grade): ₹999–₹1,499 (Sabeen, Zohris, White Oud, Oud Legacy, Ruh Al Noor, Vortex, Tabbuk)\n"
        "- Premium Collection (100ml, A+ grade): ₹1,899 (Husqot)\n"
        "- Attar Roll-On (12ml, A+ grade oil): ₹999\n"
        "- Bakhoor Set: Traditional home fragrance\n\n"
        "## Shipping & Payment (India)\n"
        "- Prepaid orders: Free shipping across India\n"
        "- Cash on Delivery (COD): Available (₹100 COD charge)\n"
        "- Processing: 1–3 business days | Delivery across India: 3–7 business days\n"
    )
    return Response(content, mimetype='text/plain')


@seo_bp.get('/sitemap.xml')
def sitemap():
    entries = [(url_for(endpoint), None) for endpoint in STATIC_PAGES]
    entries += [('/shop', None), ('/blog', None)]
    try:
        used = db.session.query(Product.category_id).filter(Product.category_id.isnot(None)).distinct()
        entries += [
            (f'/category/{category.slug}' if category.slug else f'/shop?cat={category.id}', None)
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
    blog_slugs_seen: set[str] = set()
    category_counts: dict[str, int] = {}
    try:
        for slug, updated, cat in (
            db.session.query(BlogPost.slug, BlogPost.updated_at, BlogPost.category)
            .filter(BlogPost.status == 'published').order_by(BlogPost.id)
        ):
            blog_slugs_seen.add(slug)
            entries.append((url_for('blog.post', slug=slug), updated))
            if cat:
                category_counts[cat] = category_counts.get(cat, 0) + 1
    except SQLAlchemyError:
        # The shop pages are still worth listing if the blog table is unavailable.
        db.session.rollback()
        current_app.logger.exception('Sitemap could not read the blog.')
    if not current_app.config.get('TESTING') or current_app.config.get('INCLUDE_STATIC_BLOG_IN_TESTS'):
        for item in get_static_posts():
            if item.slug not in blog_slugs_seen:
                entries.append((url_for('blog.post', slug=item.slug), item.updated_at or item.published_at))
                if item.category:
                    category_counts[item.category] = category_counts.get(item.category, 0) + 1
    from routes.admin import slugify as _slugify
    for cat_name, count in sorted(category_counts.items()):
        if count >= 2:
            entries.append((f'/blog/category/{_slugify(cat_name)}', None))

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
    app.add_template_global(optimise_video, 'optimise_video')
    app.add_template_global(video_poster, 'video_poster')
