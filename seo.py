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
DESCRIPTION_TARGET = 140
TITLE_LIMIT = 60

# Products whose notes include oud or agarwood (plus White Oud as explicitly designated).
ORIGINAL_OUD_SLUGS = frozenset({'oud-legacy', 'tabbuk', 'sabeen', 'white-oud', 'husqot'})
# Products where the site already states "for men".
FOR_MEN_SLUGS = frozenset({'oud-legacy', 'tabbuk', 'white-oud'})

# Pages without their own entry (cart, account, checkout and so on) are kept out of search.
STATIC_PAGES = {
    'main.index': (
        'Best Oud Perfume in India | Original Oud for Men | Zuhraan',
        'Shop the best oud perfume in India. Original oud perfumes & attars for men. '
        'Free shipping on prepaid orders, COD available. Buy online at Zuhraan.',
    ),
    'main.about': (
        'About Zuhraan | Oud Perfumes & Attars in India',
        'Discover the story behind Zuhraan, an Indian fragrance house offering oud perfumes, '
        'attars, gourmand and fresh blends with pan-India delivery and COD.',
    ),
    'main.contact': (
        'Contact Zuhraan | Perfume Advice & Order Support',
        'Contact Zuhraan for oud perfume recommendations, gifting enquiries or order '
        'support across India. Message our team on WhatsApp or email us today.',
    ),
    'main.privacy': (
        'Privacy Policy — How Zuhraan Protects Your Data',
        'Read how Zuhraan collects, uses and protects your personal information when you '
        'browse our store, create an account or place a perfume order.',
    ),
    'main.terms': (
        'Terms & Conditions for Shopping at Zuhraan',
        'Read the terms that apply when you shop at Zuhraan, including orders, cancellations, '
        'payments, shipping and delivery for perfumes across India.',
    ),
    'main.shipping': (
        'Shipping & Delivery Information | Zuhraan',
        'How Zuhraan processes and ships perfume orders across India: 1–3 business days '
        'processing, 3–7 business days delivery, tracking and COD details.',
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

# Restored original homepage FAQ — synced with visible FAQ in templates/index.html.
HOME_FAQS = [
    {
        'q': 'What is the quality of perfume alcohol used in Zuhraan perfumes?',
        'a': (
            'At Zuhraan, quality comes first. We use A+ Grade perfume alcohol premix instead of '
            'low-grade alternatives, combined with carefully selected premium-quality fragrance '
            'oils. Every fragrance is crafted with attention to quality, balance and a refined '
            'fragrance experience.'
        ),
    },
    {
        'q': 'How long are Zuhraan perfumes macerated?',
        'a': (
            'At Zuhraan, quality takes time. Every perfume is carefully macerated for more than '
            '40 days before reaching our customers. This resting process allows the fragrance '
            'ingredients to blend and develop a smoother, more balanced fragrance profile. We '
            'believe a premium fragrance deserves patience and attention to detail.'
        ),
    },
    {
        'q': 'What is the fragrance oil concentration in Zuhraan perfumes?',
        'a': (
            'At Zuhraan, we believe in quality without compromise. Our Eau de Parfum features '
            'more than 25% fragrance oil concentration, while our Extrait de Parfum features more '
            'than 35%. We use carefully selected, premium-quality fragrance oils to create rich, '
            'well-balanced fragrances with a refined scent experience. Every detail is thoughtfully '
            'considered to deliver quality you can experience.'
        ),
    },
    {
        'q': 'What is the best perfume for men?',
        'a': (
            'There is no single best perfume for men because fragrance is personal and depends on '
            'the notes and occasions you prefer. If you enjoy woody-spicy depth, explore Oud Legacy '
            '(oud, pink pepper, sandalwood); for saffron and agarwood, try Tabbuk (rose, saffron, '
            'agarwood); or for a lighter everyday blend, try White Oud (bergamot, peach, white '
            'musk, sandalwood).'
        ),
    },
    {
        'q': 'What is the best oud perfume for men, and which is the best oud perfume in India?',
        'a': (
            'The best oud perfume for men — or the best oud perfume in India overall — comes down '
            'to your taste in woody blends. Oud Legacy pairs oud, pink pepper and sandalwood; '
            'Tabbuk blends rose, saffron and agarwood; and White Oud softens the woody base with '
            'bergamot, peach, white musk and sandalwood.'
        ),
    },
    {
        'q': 'What is the best oud perfume for women?',
        'a': (
            'Scent has no gender, and oud suits anyone who enjoys warm, resinous depth. If you like '
            'sweet gourmand notes with oud, explore Sabeen (rose, vanilla, date, caramel, oud); if '
            'you prefer a brighter, non-woody option, try Ruh Al Noor (bergamot, lemon, fruity, '
            'musk, vanilla).'
        ),
    },
    {
        'q': 'How do I find the best smelling perfume for me?',
        'a': (
            'Finding the best smelling perfume starts with the scent family you naturally reach '
            'for: woody oud (Oud Legacy, Tabbuk, White Oud), sweet gourmand (Sabeen, Vortex, '
            'Zohris), fresh citrus-fruity (Ruh Al Noor), or floral-woody (Husqot). Always read '
            'the verified top, heart and base notes on each product page before choosing.'
        ),
    },
    {
        'q': 'Do you deliver across India?',
        'a': (
            'Yes, we deliver across India in INR. Orders are typically processed within 1–3 '
            'business days (excluding Sundays and public holidays) and delivered in 3–7 business '
            'days with tracking. Prepaid orders enjoy free shipping across India, and Cash on '
            'Delivery (COD) is available with a ₹100 COD charge. Read our Shipping & Delivery '
            'Policy or contact Zuhraan for scent advice.'
        ),
    },
]

# Section 9 FAQ — exact wording and order; used on Oud category page.
OUD_FAQS = [
    {
        'q': 'What is the original oud perfume price in India?',
        'a': (
            'At Zuhraan, original oud perfume prices in India start at ₹999 for 50ml bottles '
            'such as Oud Legacy (₹999), Sabeen (₹999), and White Oud (₹999). Tabbuk (50ml) is '
            'priced at ₹1,499. Our 100ml signature bottle, Husqot, is priced at ₹1,899. '
            'Prepaid orders include free shipping across India.'
        ),
    },
    {
        'q': 'Which is the best oud perfume for men?',
        'a': (
            'For woody-spicy depth, Oud Legacy (50ml, ₹999) pairs oud, pink pepper, jasmine, '
            'bergamot, and sandalwood. For a classic saffron profile, Tabbuk (50ml, ₹1,499) '
            'blends rose, saffron, amber, cedarwood, musk, patchouli, and agarwood. For daytime '
            'wear, White Oud (50ml, ₹999) offers bergamot, peach, rose, jasmine, white musk, '
            'amber, and sandalwood.'
        ),
    },
    {
        'q': 'Which is the best oud perfume in India?',
        'a': (
            'The best oud perfume in India depends on the notes you enjoy. Choose Husqot '
            '(100ml, ₹1,899) for pink pepper, bergamot, rose, jasmine, oud, and vanilla. '
            'Choose Tabbuk (50ml, ₹1,499) for rose, saffron, and agarwood. Choose Sabeen '
            '(50ml, ₹999) for warm rose, vanilla, date, caramel, oud, amber, and musk.'
        ),
    },
    {
        'q': 'How to identify original oud perfume?',
        'a': (
            'Check the fragrance pyramid for oud or agarwood listed clearly among the notes. '
            'Compare how the scent unfolds from top notes to a warm woody base on skin. '
            'Buy directly from an official brand store that lists real bottle sizes, verified '
            'notes, and transparent INR pricing.'
        ),
    },
    {
        'q': 'How long does Husqot/Tabbuk/Sabeen last?',
        'a': (
            'Wear time varies by skin type, weather, fabric, and how many sprays you use. '
            'Zuhraan does not publish fixed hour-by-hour duration claims in our product catalogue. '
            'For better wear, apply on moisturised pulse points like wrists and neck, avoid '
            'rubbing wrists together, and store bottles away from direct sunlight.'
        ),
    },
    {
        'q': 'Is COD available?',
        'a': (
            'Yes, Cash on Delivery (COD) is available across India with a ₹100 COD charge. '
            'Prepaid orders enjoy free shipping across India. You can select your preferred '
            'payment option at checkout.'
        ),
    },
    {
        'q': 'What is the delivery time?',
        'a': (
            'Orders are generally processed within 1–3 business days, excluding Sundays and '
            'public holidays. Standard delivery across India takes 3–7 business days depending '
            'on your location. Tracking details are shared once your order is dispatched.'
        ),
    },
]

# General guidance shown under the product grid, matched on words in the category name.
CATEGORY_GUIDES = (
    ('extrait', 'Explore Extrait De Parfum blends at Zuhraan, including oud perfume choices '
                'such as Oud Legacy (oud, pink pepper, jasmine, bergamot, sandalwood) and '
                'spicy-sweet Vortex (cardamom, toffee, caramel, amberwood).'),
    ('eau de parfum', 'Explore Eau De Parfum creations from Zuhraan — balanced sprays for '
                      'daytime routines and evening plans across woody oud, gourmand, floral '
                      'and fresh accords, including Tabbuk, Sabeen, White Oud, Zohris and Ruh Al Noor.'),
    ('attar', 'Zuhraan Attar offers roll-on perfume oils crafted for pulse-point wear. '
              'Apply a small dab to wrists or collarbones without rubbing.'),
    ('bakhoor', 'Order a Bakhoor Set online in India from Zuhraan — fragrant wood chips '
                'infused with aromatic oils and resins. Gently warm a small piece on a charcoal '
                'or electric mabkhara burner to scent your home.'),
    ('premium', 'The Zuhraan Premium Collection features our 100ml signature creation Husqot, '
                'composed with pink pepper, bergamot, rose, jasmine, oud and vanilla.'),
    ('upcoming', 'Preview upcoming Zuhraan releases, including compact roll-on attar styles '
                 'made for pulse-point wear. Open any listing for details or contact our team '
                 'for availability updates.'),
)

# Verified per-product SEO copy (250+ unique words each, real notes/sizes/prices only).
# Priority product-wise keywords mapped strictly to each matching product; no banned alcohol terms.
PRODUCT_SEO_PROFILES: dict[str, dict] = {
    'husqot': {
        'title': 'Husqot – Best Oud Perfumes 2026 for Men & Women | Zuhraan',
        'description': (
            'Shop Husqot (100ml, ₹1,899) — Zuhraan Oud Series Perfumes for Men & Women. '
            'Pink pepper, rose, jasmine, oud & vanilla. Free prepaid shipping & COD.'
        ),
        'heading': 'Husqot – Best Oud Perfumes 2026: for Men and Women',
        'keywords': (
            'Husqot Perfume, Best Oud Perfumes 2026: for Men and Women, '
            'Oud Series Perfumes for Men & Women, best luxury oud perfume for men, '
            'original oud perfume 100ml, Zuhraan Husqot'
        ),
        'about_paragraphs': [
            (
                'Husqot Perfume is the flagship 100ml creation in the Zuhraan Premium Collection and '
                'a centrepiece of our Oud Series Perfumes for Men & Women. Built for shoppers '
                'comparing the Best Oud Perfumes 2026: for Men and Women, Husqot opens with crisp '
                'bergamot and lively pink pepper for a bright, polished greeting. As those top notes '
                'settle, a balanced floral heart of rose and jasmine unfolds smoothly over a rich '
                'base of original oud and creamy vanilla.'
            ),
            (
                'Whether you are searching for the best luxury oud perfume for men or a shared '
                'signature bottle for couples and gifting, Husqot transitions effortlessly across '
                'formal occasions. Wear it to wedding receptions, festive celebrations such as Eid '
                'and Diwali, evening dinners, and milestone gatherings. Cooler autumn and winter '
                'nights highlight the smoky oud and vanilla dry-down, while measured sprays suit '
                'air-conditioned indoor events all year round.'
            ),
            (
                'Presented in a generous 100ml bottle priced at ₹1,899, Husqot offers clear value '
                'inside the Zuhraan luxury oud lineup. Apply two to three sprays onto clean, '
                'moisturised pulse points—such as wrists, neck, and behind the ears—and let the '
                'mist air-dry without rubbing so the pink pepper, bergamot, rose, and jasmine '
                'layers stay distinct.'
            ),
            (
                'Order Husqot Perfume online in INR directly from Zuhraan Official. Prepaid orders '
                'include free shipping across India, and Cash on Delivery (COD) is available with '
                'a ₹100 charge. Orders are processed within 1–3 business days and delivered in 3–7 '
                'business days with tracking. Store your 100ml bottle upright in a cool, shaded '
                'cupboard so its rose, jasmine, oud, and vanilla notes stay vibrant.'
            ),
        ],
        'faqs': [
            {
                'q': 'Why is Husqot featured among the Best Oud Perfumes 2026: for Men and Women?',
                'a': 'Husqot pairs pink pepper and bergamot with rose, jasmine, oud, and vanilla in a 100ml Premium Collection bottle (₹1,899) suited to both men and women.',
            },
            {
                'q': 'What are the verified Husqot Perfume notes?',
                'a': 'Top notes are pink pepper and bergamot, heart notes are rose and jasmine, and base notes are oud and vanilla.',
            },
            {
                'q': 'Is Husqot part of Zuhraan Oud Series Perfumes for Men & Women?',
                'a': 'Yes, Husqot is our 100ml flagship oud creation worn by men and women for weddings, dinners, festive evenings, and luxury gifting.',
            },
            {
                'q': 'Where can I buy Husqot Perfume online in India?',
                'a': 'Order directly at Zuhraan Official in INR with free shipping on prepaid orders across India and Cash on Delivery (₹100 charge).',
            },
        ],
    },
    'tabbuk': {
        'title': 'Tabbuk Oud Perfume for Men | Premium Eau de Parfum',
        'description': (
            'Shop Tabbuk Oud Perfume for Men (50ml Premium Eau de Parfum, ₹1,499) by Zuhraan. '
            'Rose, saffron, cedarwood & agarwood. Free prepaid shipping & COD.'
        ),
        'heading': 'Tabbuk – Oud Perfume for Men | Premium Eau de Parfum',
        'keywords': (
            'Tabbuk Perfume, Oud Perfume for Men | Premium Eau de Parfum, '
            'oud best perfume for men, best luxury oud perfume for men, '
            'Oud Series Perfumes for Men & Women, saffron agarwood perfume India'
        ),
        'about_paragraphs': [
            (
                'Tabbuk is a bold Oud Perfume for Men | Premium Eau de Parfum crafted by Zuhraan for '
                'admirers of regal saffron and deep wood. Inspired by desert evenings, it opens with '
                'velvety rose and golden saffron, creating a warm, spicy-floral first impression. '
                'At the heart, resinous amber, dry cedarwood, and smooth musk build structure before '
                'settling onto a commanding base of earthy patchouli and agarwood (original oud).'
            ),
            (
                'Frequently chosen by customers searching for an oud best perfume for men in India, '
                'Tabbuk also belongs to our wider Oud Series Perfumes for Men & Women for anyone who '
                'loves traditional Arabic depth. It excels at weddings, receptions, festive nights, '
                'traditional attire events, and formal dinners—especially during winter, late autumn, '
                'and cool monsoon evenings when saffron and agarwood bloom richest.'
            ),
            (
                'Bottled as a 50ml Premium Eau de Parfum priced at ₹1,499 in INR, Tabbuk rewards '
                'measured application. Mist two to three sprays onto moisturised pulse points on the '
                'neck and wrists, or lightly over dark outer garments, allowing the fragrance to '
                'settle naturally without rubbing your wrists together.'
            ),
            (
                'Buy Tabbuk Perfume online directly from Zuhraan Official with verified notes and '
                'transparent INR pricing. Prepaid orders ship free across India, while Cash on '
                'Delivery is available for a ₹100 charge. Standard processing takes 1–3 business '
                'days with delivery across India in 3–7 business days. Keep the 50ml bottle capped '
                'away from heat and direct sunlight to protect its saffron, rose, cedarwood, and '
                'agarwood depth between celebrations.'
            ),
        ],
        'faqs': [
            {
                'q': 'What makes Tabbuk a standout Oud Perfume for Men | Premium Eau de Parfum?',
                'a': 'Tabbuk combines rose and saffron top notes with amber, cedarwood, and musk over a patchouli and agarwood base in a 50ml Eau de Parfum (₹1,499).',
            },
            {
                'q': 'Why do shoppers pick Tabbuk as an oud best perfume for men?',
                'a': 'Its traditional saffron, cedarwood, and agarwood profile delivers a bold woody-spicy presence ideal for weddings, receptions, and formal evenings.',
            },
            {
                'q': 'Can women also wear Tabbuk from the Oud Series Perfumes for Men & Women?',
                'a': 'Yes, while popular with men, anyone who enjoys rich rose, saffron, amber, and agarwood compositions can wear Tabbuk.',
            },
            {
                'q': 'How do I order Tabbuk Perfume online in India?',
                'a': 'Order at Zuhraan Official in INR with free pan-India prepaid shipping or Cash on Delivery (₹100 COD charge).',
            },
        ],
    },
    'sabeen': {
        'title': 'Sabeen – Oud Series Perfumes for Men & Women | Zuhraan',
        'description': (
            'Order Sabeen (50ml, ₹999) from Zuhraan Oud Series Perfumes for Men & Women. '
            'Rose, vanilla, date, caramel, oud & amber. Free prepaid shipping & COD.'
        ),
        'heading': 'Sabeen – Oud Series Perfumes for Men & Women',
        'keywords': (
            'Sabeen Perfume, Oud Series Perfumes for Men & Women, '
            'Best Oud Perfumes 2026: for Men and Women, gourmand oud perfume India, '
            'caramel vanilla oud Eau de Parfum, Zuhraan Sabeen'
        ),
        'about_paragraphs': [
            (
                'Sabeen Perfume brings gourmand sweetness and original oud together inside Zuhraan’s '
                'Oud Series Perfumes for Men & Women. Priced at ₹999 for a 50ml Eau de Parfum bottle, '
                'Sabeen opens with soft rose and creamy vanilla before revealing an indulgent heart '
                'of ripe date and golden caramel. Beneath that dessert-inspired warmth sits a '
                'grounded base of oud, amber, and musk that keeps the finish smooth and woody.'
            ),
            (
                'Highlighted among our picks for Best Oud Perfumes 2026: for Men and Women, Sabeen '
                'is made for wearers who want cosy sweetness balanced by classic Arabian depth '
                'rather than dry smoke. Reach for it on date nights, winter outings, festive family '
                'gatherings, Eid evenings, and Diwali celebrations. Autumn and winter weather lets '
                'the date, caramel, and amber notes radiate comfortably, while lighter evening '
                'sprays work nicely in warmer months.'
            ),
            (
                'To enjoy Sabeen’s full note pyramid, apply two to three sprays onto clean, '
                'moisturised pulse points such as wrists, collarbones, and behind the ears. Let the '
                'mist dry naturally without rubbing your skin so the rose-vanilla opening flows '
                'cleanly into caramel, date, and oud.'
            ),
            (
                'Shop Sabeen Perfume online in INR at Zuhraan Official. Prepaid orders enjoy free '
                'shipping across India, and Cash on Delivery is available with a ₹100 COD charge. '
                'Orders are processed in 1–3 business days and delivered across India in 3–7 '
                'business days with tracking details. Store Sabeen in a dry, shaded dresser drawer '
                'and compare it with Vortex or Zohris if you enjoy building a varied gourmand '
                'wardrobe.'
            ),
        ],
        'faqs': [
            {
                'q': 'Where does Sabeen fit in Zuhraan Oud Series Perfumes for Men & Women?',
                'a': 'Sabeen is our warm gourmand-oud 50ml Eau de Parfum (₹999), blending sweet date, caramel, and vanilla with rose, oud, amber, and musk for men and women.',
            },
            {
                'q': 'What are the verified Sabeen Perfume notes?',
                'a': 'Sabeen opens with rose and vanilla, develops into date and caramel in the heart, and settles on oud, amber, and musk.',
            },
            {
                'q': 'Which occasions and seasons suit Sabeen best?',
                'a': 'Sabeen shines on cool evenings, date nights, winter outings, and festive celebrations such as Eid and Diwali.',
            },
            {
                'q': 'Is Cash on Delivery available for Sabeen Perfume?',
                'a': 'Yes, order Sabeen at Zuhraan Official with free shipping on prepaid orders or Cash on Delivery (₹100 charge) across India.',
            },
        ],
    },
    'oud-legacy': {
        'title': 'Oud Legacy – Best Luxury Oud Perfume for Men | Zuhraan',
        'description': (
            'Buy Oud Legacy (50ml, ₹999) — best luxury oud perfume for men in Zuhraan Oud '
            'Series. Oud, pink pepper & sandalwood. Free prepaid shipping & COD India.'
        ),
        'heading': 'Oud Legacy – Best Luxury Oud Perfume for Men',
        'keywords': (
            'Oud Legacy Perfume, best luxury oud perfume for men, oud best perfume for men, '
            'Oud Series Perfumes for Men & Women, Best Oud Perfumes 2026: for Men and Women, '
            'Extrait de Parfum oud India'
        ),
        'about_paragraphs': [
            (
                'Oud Legacy is crafted for shoppers seeking the best luxury oud perfume for men in '
                'the Zuhraan Extrait de Parfum range. Opening immediately with dark original oud and '
                'crisp pink pepper, it delivers a confident woody-spicy statement from the first '
                'spray. A bright heart of jasmine and bergamot keeps the middle structured and lifted '
                'before settling into a creamy, composed sandalwood base.'
            ),
            (
                'Recognised across our catalogue as an oud best perfume for men—and appreciated '
                'within our Oud Series Perfumes for Men & Women by anyone who enjoys bold woods—Oud '
                'Legacy earns its spot among the Best Oud Perfumes 2026: for Men and Women. Wear it '
                'to evening receptions, weddings, formal dinners, and festive celebrations. Autumn, '
                'winter, and cool nights bring out its rich oud and sandalwood depth, while '
                'air-conditioned venues suit year-round evening wear.'
            ),
            (
                'Offered in a 50ml Extrait de Parfum bottle priced at ₹999, Oud Legacy carries high '
                'fragrance concentration so two to three sprays on moisturised pulse points (neck, '
                'wrists, inner elbows) go a long way. Allow the spray to air-dry naturally and store '
                'the bottle upright away from heat and sunlight.'
            ),
            (
                'Purchase Oud Legacy Perfume online at Zuhraan Official in INR. Enjoy free shipping '
                'on all prepaid orders across India, or choose Cash on Delivery with a ₹100 COD '
                'charge. Orders process in 1–3 business days and arrive in 3–7 business days. Many '
                'collectors pair Oud Legacy for evening receptions with White Oud for daytime work '
                'so their rotation covers every hour and season.'
            ),
        ],
        'faqs': [
            {
                'q': 'Why is Oud Legacy a top pick for best luxury oud perfume for men?',
                'a': 'As a 50ml Extrait de Parfum (₹999), Oud Legacy pairs commanding oud and pink pepper with jasmine, bergamot, and creamy sandalwood for formal and evening wear.',
            },
            {
                'q': 'What are the Oud Legacy Perfume notes?',
                'a': 'Top notes are oud and pink pepper, heart notes are jasmine and bergamot, and the base note is smooth sandalwood.',
            },
            {
                'q': 'Who can wear Oud Legacy in Zuhraan Oud Series Perfumes for Men & Women?',
                'a': 'Oud Legacy is tailored for men looking for an oud best perfume for men, and is equally enjoyed by anyone who prefers woody-spicy Extrait blends.',
            },
            {
                'q': 'How fast does Zuhraan deliver Oud Legacy across India?',
                'a': 'Orders are processed in 1–3 business days and delivered in 3–7 business days across India, with free prepaid shipping and ₹100 COD.',
            },
        ],
    },
    'white-oud': {
        'title': 'Buy White Oud Long Lasting Premium Perfume | Zuhraan',
        'description': (
            'Shop White Oud perfumes online for elegant fragrance (50ml, ₹999). Soft, woody & '
            'timeless scent for everyday by Zuhraan. Free prepaid shipping & COD.'
        ),
        'heading': 'White Oud – A Soft, Woody & Timeless Scent for Everyday',
        'keywords': (
            'White Oud – A Soft, Woody & Timeless Scent for Everyday, '
            'Buy White Oud Long Lasting Premium Perfume, '
            'zuhraan White Oudh Luxury Attar Perfume, '
            'Shop White Oud Perfumes Online for Elegant Fragrance, '
            'Oud Series Perfumes for Men & Women, White Oud 50ml'
        ),
        'about_paragraphs': [
            (
                'White Oud – A Soft, Woody & Timeless Scent for Everyday is Zuhraan’s clean, '
                'approachable interpretation of original oud for men and women. Opening with crisp '
                'bergamot and juicy peach, it transitions into a polished floral heart of rose and '
                'jasmine before resting on a soothing base of white musk, gentle amber, and '
                'sandalwood. Shoppers who also search for Zuhraan White Oudh find in this 50ml Eau '
                'de Parfum an airy woody-musk signature without heavy smoke.'
            ),
            (
                'When you Shop White Oud Perfumes Online for Elegant Fragrance, versatility is the '
                'defining reward. White Oud fits office hours, daily commutes, business meetings, '
                'college routines, daytime brunches, and smart-casual evenings across every Indian '
                'season—from warm summer and humid coastal afternoons to mild winter workdays. '
                'Customers looking for a Zuhraan White Oudh Luxury Attar Perfume style for travel '
                'often wear this 50ml spray daily and pair pulse points with our 12ml roll-on '
                'Zuhraan Attar.'
            ),
            (
                'Priced at ₹999 for a 50ml Eau de Parfum bottle, it is easy to Buy White Oud Long '
                'Lasting Premium Perfume quality crafted with over 25% fragrance oil concentration '
                'and 40+ days of maceration. Mist two to three sprays onto clean, moisturised pulse '
                'points on the neck, wrists, or collarbone and let it settle naturally without '
                'rubbing.'
            ),
            (
                'Order White Oud online directly from Zuhraan Official in INR. Every prepaid order '
                'includes free shipping across India, and Cash on Delivery (COD) is available with '
                'a ₹100 charge. Processing takes 1–3 business days with pan-India delivery in 3–7 '
                'business days. Keep the cap sealed away from bathroom humidity to preserve its '
                'bergamot, peach, floral, and white musk clarity.'
            ),
        ],
        'faqs': [
            {
                'q': 'What makes White Oud – A Soft, Woody & Timeless Scent for Everyday?',
                'a': 'White Oud balances bright bergamot and peach with rose, jasmine, white musk, amber, and sandalwood for a clean woody aura suited to daily office and casual wear.',
            },
            {
                'q': 'Where can I Buy White Oud Long Lasting Premium Perfume online in India?',
                'a': 'You can Shop White Oud Perfumes Online for Elegant Fragrance directly at Zuhraan Official in a 50ml Eau de Parfum bottle (₹999) with free prepaid shipping and COD.',
            },
            {
                'q': 'Is Zuhraan White Oud (White Oudh) an Eau de Parfum spray or an attar?',
                'a': 'White Oud is a 50ml Eau de Parfum spray (₹999); shoppers searching for Zuhraan White Oudh Luxury Attar Perfume formats can also explore our 12ml roll-on Zuhraan Attar for pulse-point oil wear.',
            },
            {
                'q': 'Is White Oud part of Zuhraan Oud Series Perfumes for Men & Women?',
                'a': 'Yes, White Oud is worn by men and women seeking a soft, elegant everyday oud fragrance for warm Indian weather and indoor workspaces.',
            },
        ],
    },
    'vortex': {
        'title': 'Vortex – Perfume 50ml for Men & Women | Zuhraan',
        'description': (
            'Shop Vortex Perfume for Men & Women (Vortex – Perfume 50ml, ₹1,499) at Zuhraan. '
            'Cardamom, toffee, caramel & amberwood. Free prepaid shipping & COD.'
        ),
        'heading': 'Vortex – Perfume 50ml for Men & Women',
        'keywords': (
            'Vortex Perfume for Men & Women, Vortex – Perfume 50ml, '
            'Zuhraan Vortex Extrait de Parfum, cardamom caramel amberwood perfume India'
        ),
        'about_paragraphs': [
            (
                'Vortex – Perfume 50ml is a bold spicy-sweet Extrait de Parfum created as a '
                'versatile Vortex Perfume for Men & Women. From the very first mist, aromatic '
                'cardamom delivers crisp, energetic spice before melting into a rich gourmand heart '
                'of buttery toffee and golden caramel. Underneath, dry amberwood anchors the base '
                'with modern woody structure so the sweetness stays sleek and balanced.'
            ),
            (
                'Built for confident evening wear, Vortex Perfume for Men & Women stands out at '
                'date nights, dinner parties, festive get-togethers, and late-night outings. While '
                'shoppers browsing dark woody or black oud styles often look for deep evening '
                'presence, Vortex achieves its evening magnetism through spicy cardamom, roasted '
                'caramel, and warm amberwood rather than oud—shining brightest in autumn, winter, '
                'and air-conditioned night venues.'
            ),
            (
                'Presented as Vortex – Perfume 50ml in our Extrait de Parfum collection at ₹1,499 '
                '(crafted with over 35% fragrance oil concentration), two to three sprays on clean, '
                'moisturised pulse points such as wrists, neck, and inner elbows provide rich scent '
                'character. Let the spray air-dry naturally without rubbing and store the bottle '
                'away from direct sunlight.'
            ),
            (
                'Buy Vortex – Perfume 50ml online in INR at Zuhraan Official. Prepaid orders qualify '
                'for free shipping across India, and Cash on Delivery is available with a ₹100 COD '
                'charge. Orders are processed within 1–3 business days and delivered in 3–7 business '
                'days with dispatch tracking. Pair Vortex in your evening rotation alongside fresh '
                'daytime choices like Ruh Al Noor or White Oud for year-round versatility.'
            ),
        ],
        'faqs': [
            {
                'q': 'What are the notes in Vortex – Perfume 50ml?',
                'a': 'Vortex opens with aromatic cardamom, moves into a gourmand heart of toffee and caramel, and finishes on a warm amberwood base.',
            },
            {
                'q': 'Is Vortex Perfume for Men & Women suitable for shared unisex wear?',
                'a': 'Yes, Vortex Perfume for Men & Women is crafted as a balanced spicy-gourmand Extrait de Parfum enjoyed by both men and women for evening outings.',
            },
            {
                'q': 'What is the price and concentration of Vortex – Perfume 50ml?',
                'a': 'Vortex comes in a 50ml Extrait de Parfum bottle priced at ₹1,499 in INR at Zuhraan Official.',
            },
            {
                'q': 'Does Vortex contain Black Oud or agarwood notes?',
                'a': 'No, Vortex is built around cardamom, toffee, caramel, and amberwood; if you want dark oud or agarwood notes, explore Oud Legacy or Tabbuk.',
            },
        ],
    },
    'zohris': {
        'title': 'Zohris Eau de Parfum 50ml – Sweet Floral Scent | Zuhraan',
        'description': (
            'Shop Zohris Eau de Parfum 50ml (₹999) online at Zuhraan. Sweet choco musk, berry, '
            'jasmine & patchouli perfume for everyday wear. Free shipping & COD.'
        ),
        'heading': 'Zohris – Sweet Choco Musk & Floral Eau de Parfum 50ml',
        'keywords': (
            'Zohris Perfume, Zohris Eau de Parfum 50ml, sweet floral fruity perfume India, '
            'choco musk berry jasmine perfume, Zuhraan Zohris'
        ),
        'about_paragraphs': [
            (
                'Zohris Perfume is a joyful sweet, floral, and fruity 50ml Eau de Parfum by Zuhraan, '
                'composed for wearers who enjoy creamy warmth lifted by bright fruit and blossoms. '
                'It opens with velvety choco musk and ripe berry accords, moves into a radiant heart '
                'of jasmine and Italian meridian, and settles onto a grounded earthy patchouli base '
                'that keeps the dry-down refined.'
            ),
            (
                'Easygoing and expressive, Zohris fits daily routines, college hours, weekend '
                'brunches, shopping plans, coffee dates, and relaxed evening get-togethers. Spring, '
                'monsoon, and mild autumn weather highlight its berry-jasmine brightness, while '
                'indoor air-conditioned settings make Zohris effortless to wear throughout the year.'
            ),
            (
                'Bottled in a 50ml Eau de Parfum size priced at ₹999, Zohris makes an inviting '
                'personal signature or gift for fans of sweet gourmand-floral scents. Mist two to '
                'three sprays onto clean, moisturised pulse points on the wrists, neck, or behind '
                'the ears and allow the spray to settle naturally without rubbing.'
            ),
            (
                'Order Zohris Eau de Parfum 50ml directly from Zuhraan Official in INR. Prepaid '
                'orders ship free anywhere in India, and Cash on Delivery is available with a ₹100 '
                'COD charge. Processing takes 1–3 business days with delivery in 3–7 business days, '
                'and you can compare Zohris alongside Sabeen or Vortex in our store. Keep your '
                '50ml bottle stored away from direct window sunlight and damp shelves so the choco '
                'musk, berry, jasmine, and patchouli accords stay lively from the first spray to '
                'the last.'
            ),
        ],
        'faqs': [
            {
                'q': 'What are the verified Zohris Eau de Parfum 50ml notes?',
                'a': 'Zohris features top notes of choco musk and berry, heart notes of jasmine and Italian meridian, and a patchouli base.',
            },
            {
                'q': 'What is the size and price of Zohris Perfume?',
                'a': 'Zohris comes in a 50ml Eau de Parfum bottle priced at ₹999 in INR.',
            },
            {
                'q': 'Which occasions suit Zohris Perfume best?',
                'a': 'Zohris suits everyday daytime wear, college, brunches, casual outings, and gifting across all seasons.',
            },
            {
                'q': 'Where can I buy Zohris Perfume online in India?',
                'a': 'Shop Zohris directly on Zuhraan Official with free shipping on prepaid orders and Cash on Delivery (₹100 charge).',
            },
        ],
    },
    'ruh-al-noor': {
        'title': 'Ruh Al Noor Premium Eau de Parfum 50ml | Zuhraan',
        'description': (
            'Buy Ruh Al Noor Premium Eau de Parfum 50ml (₹1,499) by Zuhraan. Fresh bergamot, '
            'lemon, fruit, musk & vanilla for men & women. Free shipping & COD.'
        ),
        'heading': 'Ruh Al Noor – Fresh Citrus & Vanilla Premium Eau de Parfum',
        'keywords': (
            'Ruh Al Noor Perfume, Ruh Al Noor Premium Eau de Parfum 50ml, '
            'fresh citrus musk perfume India, summer perfume for men and women, Zuhraan Ruh Al Noor'
        ),
        'about_paragraphs': [
            (
                'Ruh Al Noor is a crisp, sunlit 50ml Premium Eau de Parfum from Zuhraan crafted for '
                'men and women who prefer clean citrus freshness over heavy woods. Opening with '
                'sparkling bergamot and zesty lemon, it transitions smoothly into an airy fruity '
                'heart before resting on a soft, comforting base of clean musk and gentle vanilla.'
            ),
            (
                'Tailored for warm Indian weather and active daytime schedules, Ruh Al Noor feels '
                'right at home during office hours, morning commutes, travel days, summer lunches, '
                'and casual weekend errands. Its light, non-intrusive trail stays tidy in shared '
                'workspaces and humid afternoons alike.'
            ),
            (
                'Offered in a 50ml Eau de Parfum bottle at ₹1,499, Ruh Al Noor pairs well with '
                'moisturised skin and breathable cotton fabrics. Spray lightly onto wrists, '
                'collarbones, and sides of the neck, letting the citrus top notes air-dry naturally '
                'instead of rubbing your wrists together.'
            ),
            (
                'Buy Ruh Al Noor Premium Eau de Parfum online at Zuhraan Official in INR. Enjoy free '
                'pan-India shipping on prepaid orders or choose Cash on Delivery (₹100 charge), with '
                '1–3 business days processing and 3–7 business days delivery across India. Crafted '
                'with over 25% fragrance oil concentration and 40+ days of patient maceration, Ruh '
                'Al Noor also pairs effortlessly as a daytime companion when you switch to Tabbuk, '
                'Oud Legacy, or Husqot for formal night gatherings. Store upright in a cool room '
                'away from direct heat to keep its bergamot and lemon sparkle crisp.'
            ),
        ],
        'faqs': [
            {
                'q': 'What are the Ruh Al Noor Premium Eau de Parfum notes?',
                'a': 'Ruh Al Noor opens with bergamot and lemon, carries a light fruity heart, and finishes on clean musk and vanilla.',
            },
            {
                'q': 'What is the bottle size and INR price of Ruh Al Noor?',
                'a': 'Ruh Al Noor is available in a 50ml Eau de Parfum bottle priced at ₹1,499.',
            },
            {
                'q': 'Is Ruh Al Noor good for Indian summers and office wear?',
                'a': 'Yes, its bright citrus-fruity opening and soft musk-vanilla base make it ideal for summer heat, daily commutes, and office wear for men and women.',
            },
            {
                'q': 'Does Ruh Al Noor contain oud?',
                'a': 'No, Ruh Al Noor is a fresh citrus, fruity, musk, and vanilla Eau de Parfum without oud notes.',
            },
        ],
    },
    'attar': {
        'title': 'Zuhraan Luxury Attar Perfume Roll-On 12ml | Zuhraan',
        'description': (
            'Shop Zuhraan Luxury Attar Perfume Oil (12ml roll-on, ₹999) for men & women. '
            'Concentrated pulse-point fragrance with free prepaid shipping & COD India.'
        ),
        'heading': 'Zuhraan Luxury Attar Perfume – Roll-On Oil 12ml',
        'keywords': (
            'Zuhraan Attar, Luxury Attar Perfume, roll on attar India, '
            'concentrated perfume oil 12ml, attar for men and women, Zuhraan Attar oil'
        ),
        'about_paragraphs': [
            (
                'Zuhraan Attar is a concentrated Luxury Attar Perfume oil presented in a travel-ready '
                'roll-on vial for men and women who appreciate traditional direct-to-skin fragrance. '
                'Unlike atomiser sprays, a roll-on oil glides onto pulse points with pinpoint '
                'control and zero overspray, warming gently with your natural skin heat.'
            ),
            (
                'Compact and pocket-friendly in its 12ml glass bottle, Zuhraan Attar fits effortlessly '
                'into daily commutes, prayer routines, festive gatherings, weddings, desk drawers, '
                'and travel pouches. Many customers also layer a light dab of roll-on attar on the '
                'wrists underneath sprays from our Oud Series Perfumes for Men & Women—such as '
                'White Oud, Oud Legacy, or Tabbuk—for added personal depth across seasons.'
            ),
            (
                'Priced at ₹999 for the 12ml roll-on bottle, a tiny swipe on clean wrists, inner '
                'elbows, or behind the ears is plenty for each wear. Let the oil settle naturally '
                'without rubbing, and keep the cap closed tightly away from direct sunlight and heat.'
            ),
            (
                'Order Zuhraan Luxury Attar Perfume online in INR from Zuhraan Official. Prepaid '
                'orders ship free across India, and Cash on Delivery is available with a ₹100 COD '
                'charge. Orders are processed within 1–3 business days and delivered in 3–7 business '
                'days with dispatch tracking. Because concentrated perfume oil sits close to skin '
                'without an atomiser cloud, the 12ml roll-on format is also thoughtful for flight '
                'carry-ons, office drawers, and festival gift boxes across India. Message our team '
                'on WhatsApp if you want pairing suggestions with our Eau de Parfum or Extrait sprays.'
            ),
        ],
        'faqs': [
            {
                'q': 'What format and size is Zuhraan Luxury Attar Perfume?',
                'a': 'Zuhraan Attar is a concentrated roll-on perfume oil in a compact 12ml bottle priced at ₹999.',
            },
            {
                'q': 'How do I apply Zuhraan roll-on attar oil?',
                'a': 'Glide a small dab onto clean pulse points such as wrists, inner elbows, or behind the ears and allow it to warm naturally on skin without rubbing.',
            },
            {
                'q': 'Can Zuhraan Attar be layered with White Oud or other Eau de Parfum sprays?',
                'a': 'Yes, a light touch of roll-on attar on pulse points pairs smoothly with sprays like White Oud, Tabbuk, or Oud Legacy.',
            },
            {
                'q': 'Is Cash on Delivery available on Zuhraan Attar?',
                'a': 'Yes, Cash on Delivery is available across India (₹100 charge), and prepaid orders include free shipping.',
            },
        ],
    },
    'bakhoor-set': {
        'title': 'Zuhraan Bakhoor Set – Luxury Home Fragrance | Zuhraan',
        'description': (
            'Buy Zuhraan Bakhoor Set online in India. Traditional aromatic wood chips for home '
            '& festive fragrance. Free shipping on prepaid orders & COD available.'
        ),
        'heading': 'Zuhraan Bakhoor Set – Traditional Aromatic Home Fragrance',
        'keywords': (
            'Zuhraan Bakhoor Set, bakhoor online India, traditional home fragrance wood chips, '
            'mabkhara incense India, Arabic home scent'
        ),
        'about_paragraphs': [
            (
                'The Zuhraan Bakhoor Set brings traditional aromatic wood chips into modern Indian '
                'homes, prayer spaces, and festive gatherings. Infused with warm fragrant oils and '
                'resins, bakhoor is gently warmed on a burner rather than sprayed on skin, filling '
                'living rooms, entryways, and fabrics with a welcoming woody-resinous ambience.'
            ),
            (
                'Ideal for hosting guests, Eid and Diwali celebrations, family dinners, wedding '
                'hospitality, or calm evening routines, the Zuhraan Bakhoor Set turns everyday '
                'spaces inviting within minutes. It feels particularly comforting on monsoon '
                'afternoons, winter evenings, and festive nights across any season.'
            ),
            (
                'To use safely, place a single small chip onto an electric mabkhara or prepared '
                'charcoal burner resting on a heat-safe tray in a well-ventilated room. Keep the '
                'burner clear of curtains, loose papers, children, and pets, and reseal unused '
                'chips tightly in a cool, dry cupboard between sessions.'
            ),
            (
                'Order the Zuhraan Bakhoor Set online in INR from Zuhraan Official. Prepaid orders '
                'include free pan-India shipping, and Cash on Delivery is available with a ₹100 COD '
                'charge. Processing takes 1–3 business days with delivery across India in 3–7 '
                'business days. Contact our team on WhatsApp or email for festive gifting support. '
                'Many households warm bakhoor fifteen minutes before guests arrive so the woody '
                'aroma settles gently into cushions and drapes without overpowering conversation, '
                'making it a welcoming companion alongside your personal Zuhraan perfumes and attars. '
                'Each session uses only one small chip, so a single set lasts across many gatherings.'
            ),
        ],
        'faqs': [
            {
                'q': 'What is included in the Zuhraan Bakhoor Set experience?',
                'a': 'It provides traditional aromatic wood chips infused with fragrant oils and resins designed for warming on a charcoal or electric mabkhara burner.',
            },
            {
                'q': 'How do I burn bakhoor safely indoors?',
                'a': 'Warm one small chip on a heat-safe electric or charcoal mabkhara burner in a ventilated room away from flammable fabrics, children, and pets.',
            },
            {
                'q': 'When is the Zuhraan Bakhoor Set best used?',
                'a': 'Use it before welcoming guests, during Eid, Diwali, weddings, family dinners, or quiet evening home rituals.',
            },
            {
                'q': 'Does the Bakhoor Set qualify for free prepaid shipping and COD?',
                'a': 'Yes, prepaid orders ship free across India and Cash on Delivery is available with a ₹100 charge.',
            },
        ],
    },
    'black-oud': {
        'title': 'Black Oud Perfume for Men & Women | Zuhraan',
        'description': (
            'Shop Black Oud Perfume for Men & Women online at Zuhraan. Deep woody oud '
            'fragrance in INR with free shipping on prepaid orders & COD across India.'
        ),
        'heading': 'Black Oud – Deep Woody Oud Perfume for Men & Women',
        'keywords': (
            'Black Oud, Black Oud Perfume for Men & Women, Oud Series Perfumes for Men & Women, '
            'best luxury oud perfume for men, Zuhraan Black Oud'
        ),
        'about_paragraphs': [
            (
                'Black Oud by Zuhraan is crafted for admirers of deep, dark woody perfumery within '
                'our Oud Series Perfumes for Men & Women. Centred on rich resinous woods and warm '
                'aromatic depth, Black Oud delivers an unmistakable evening signature for wearers '
                'who appreciate classic Middle Eastern-inspired character.'
            ),
            (
                'Designed for formal occasions, weddings, festive nights, and cool-weather dinners, '
                'Black Oud shines during autumn, winter, and evening receptions. Men searching for '
                'a bold luxury oud profile and women drawn to smoky, woody depth can wear it '
                'confidently with traditional or formal attire.'
            ),
            (
                'For balanced projection, apply two to three sprays onto clean, moisturised pulse '
                'points such as wrists and neck, allowing the fragrance to settle naturally on skin '
                'without rubbing. Store upright in a cool, dark place to protect its woody richness.'
            ),
            (
                'Order Black Oud online in INR at Zuhraan Official with verified product specs on '
                'the listing page. Prepaid orders include free shipping across India, Cash on '
                'Delivery is available (₹100 charge), and standard delivery takes 3–7 business days '
                'after 1–3 business days of processing. Compare Black Oud alongside Oud Legacy, '
                'Tabbuk, and 100ml Husqot in our Best Oud Perfumes 2026: for Men and Women range '
                'whenever you want to explore dark woody, spicy saffron, or smooth vanilla-oud '
                'interpretations side by side. Keep your bottle capped away from heat and sunlight, '
                'and mist lightly over dark winter outerwear for a steady woody trail through the night.'
            ),
        ],
        'faqs': [
            {
                'q': 'Who is Zuhraan Black Oud made for?',
                'a': 'Black Oud belongs to Zuhraan Oud Series Perfumes for Men & Women and suits anyone who enjoys deep, dark woody evening fragrances.',
            },
            {
                'q': 'When is the best time to wear Black Oud?',
                'a': 'Black Oud fits formal dinners, weddings, festive celebrations, and cooler autumn or winter nights.',
            },
            {
                'q': 'Where can I buy Black Oud online in India?',
                'a': 'Shop directly at Zuhraan Official in INR with free prepaid pan-India shipping and Cash on Delivery (₹100 charge).',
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
    """Ask Cloudinary for a modern format (WebP/AVIF with fallback) no wider than needed."""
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


def product_alt_text(product: Product, view: int | None = None) -> str:
    """Descriptive product-wise image alt text using real product size and priority keywords."""
    slug_key = (product.slug or '').strip().lower()
    name = (product.name or '').strip()
    is_bakhoor = 'bakhoor' in f'{slug_key} {name}'.lower()
    is_attar = 'attar' in f'{slug_key} {name}'.lower()
    size = ''
    if getattr(product, 'variants', None):
        first_size = (product.variants[0].size or '').strip()
        if first_size and 'bakhoor' not in first_size.lower():
            size = first_size
    size_part = f' {size}' if size else ''

    custom_alts = {
        'white-oud': f'White Oud Perfume{size_part} – soft, woody & timeless everyday scent by {BRAND}',
        'vortex': f'Vortex – Perfume{size_part or " 50ml"} for Men & Women by {BRAND}',
        'tabbuk': f'Tabbuk Oud Perfume for Men{size_part} – Premium Eau de Parfum by {BRAND}',
        'oud-legacy': f'Oud Legacy{size_part} – best luxury oud perfume for men by {BRAND}',
        'husqot': f'Husqot{size_part} – Oud Series Perfumes for Men & Women by {BRAND}',
        'sabeen': f'Sabeen{size_part} – Oud Series Perfumes for Men & Women by {BRAND}',
        'attar': f'{BRAND} Luxury Attar Perfume roll-on{size_part}',
        'zohris': f'Zohris Eau de Parfum{size_part} – sweet choco musk & floral perfume by {BRAND}',
        'ruh-al-noor': f'Ruh Al Noor Premium Eau de Parfum{size_part} by {BRAND}',
        'black-oud': f'Black Oud Perfume{size_part} for Men & Women by {BRAND}',
    }

    if slug_key in custom_alts:
        alt = custom_alts[slug_key]
    elif is_bakhoor:
        alt = f'{name} home fragrance by {BRAND}'
    elif is_attar:
        alt = f'{name} Luxury Attar Perfume{size_part} by {BRAND}'
    else:
        alt = f'{name} Perfume{size_part} for Men & Women by {BRAND}'

    if view is not None:
        alt = f'{alt} view {view}'
    return alt


def _faq_schema(items: list[dict]) -> dict:
    return {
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
            for item in items
            if item.get('q') and item.get('a')
        ],
    }


def _organisation(social: dict | None = None) -> dict:
    social = social or {}
    data = {
        '@context': 'https://schema.org', '@type': 'Organization', 'name': BRAND,
        'alternateName': ['Zuhraan Official', 'Zuhraan Perfume'],
        'description': (
            'Zuhraan Official — original oud perfumes & attars in India with transparent INR '
            'pricing, free shipping on prepaid orders and Cash on Delivery.'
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
    notes_list = [
        part.strip()
        for raw in (product.top_notes, product.middle_notes, product.base_notes)
        for part in (raw or '').split(',')
        if part.strip()
    ]
    notes_text = ', '.join(notes_list[:4])
    first_variant = variants[0] if variants else None
    real_size = (first_variant.size or '').strip() if first_variant else ''
    real_price = f'₹{first_variant.price:,.0f}' if first_variant else ''

    if profile:
        page['title'] = shorten(profile['title'], TITLE_LIMIT)
        page['description'] = shorten(profile['description'], DESCRIPTION_LIMIT)
        page['keywords'] = profile.get('keywords')
        page['product_seo'] = {
            'heading': profile.get('heading'),
            'about': ' '.join(profile['about_paragraphs']),
            'about_paragraphs': profile['about_paragraphs'],
            'faqs': profile['faqs'],
        }
    else:
        if is_bakhoor:
            candidate = f'{product.name} | {BRAND}'
        elif is_attar:
            candidate = f'{product.name} Luxury Attar Perfume | {BRAND}'
        elif 'perfume' in (product.name or '').lower():
            candidate = f'{product.name} | {BRAND}'
        else:
            size_title = f' {real_size}' if real_size else ''
            candidate = f'{product.name} – Perfume{size_title} for Men & Women | {BRAND}'
        page['title'] = shorten(candidate, TITLE_LIMIT)

        size_price = ', '.join(part for part in (real_size, real_price) if part)
        size_price_clause = f' ({size_price})' if size_price else ''
        has_oud_note = 'oud' in slug_or_name or 'oud' in notes_text.lower() or 'agarwood' in notes_text.lower()
        if is_bakhoor:
            lead = f'Order {product.name}{size_price_clause} online from {BRAND}.'
        elif has_oud_note:
            notes_clause = f' Notes: {notes_text}.' if notes_text else ''
            lead = f'Shop {product.name}{size_price_clause} — {BRAND} Oud Series Perfumes for Men & Women.{notes_clause}'
        else:
            notes_clause = f' Notes: {notes_text}.' if notes_text else ''
            lead = f'Shop {product.name} Perfume for Men & Women{size_price_clause} at {BRAND}.{notes_clause}'
        page['description'] = build_description(
            lead,
            'Free prepaid shipping, COD available in India.',
            f'Buy online at {BRAND}.',
        )
        kw_parts = [f'{product.name} Perfume']
        if real_size and not is_bakhoor:
            kw_parts.append(f'{product.name} – Perfume {real_size}')
        if has_oud_note:
            kw_parts.append('Oud Series Perfumes for Men & Women')
        elif not is_bakhoor:
            kw_parts.append(f'{product.name} Perfume for Men & Women')
        if category:
            kw_parts.append(category)
        if notes_text:
            kw_parts.append(notes_text)
        page['keywords'] = ', '.join(kw_parts)
        page['product_seo'] = None

    images = _product_images(product)
    if images:
        page['image'] = images[0]

    data = {
        '@context': 'https://schema.org', '@type': 'Product', 'name': product.name,
        'description': clean_text(product.short_description or product.full_description) or page['description'],
        'sku': product.slug, 'brand': {'@type': 'Brand', 'name': BRAND},
    }
    if page.get('keywords'):
        data['keywords'] = page['keywords']
    if category:
        data['category'] = category
    if images:
        data['image'] = images

    additional_properties = []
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
    if profile and profile.get('faqs'):
        page['schema'].append(_faq_schema(profile['faqs']))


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
        page['description'] = build_description(f'Search results for {search} in the {BRAND} perfume store.')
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
        is_oud_collection = 'extrait' in cat_lower or 'oud' in cat_lower
        if is_oud_collection:
            # Closest existing collection page to Oud Perfumes & Attars (no separate route exists).
            page['h1'] = 'Oud Perfumes & Attars'
            page['title'] = shorten(
                'Oud Perfumes & Attars - Original Oud Perfume Price | Zuhraan'
                if number == 1 else f'Oud Perfumes & Attars{suffix} | {BRAND}',
                TITLE_LIMIT,
            )
            page['description'] = (
                'Explore Oud Perfumes & Attars. Check original oud perfume price and the best '
                'oud perfume for men. Free shipping on prepaid orders, COD available.'
                if number == 1 else build_description(
                    f'{prefix}Explore Oud Perfumes & Attars at {BRAND}. Compare original oud '
                    'perfume price and verified notes.',
                    'Free prepaid shipping, COD available.',
                )
            )
            page['category_faqs'] = OUD_FAQS
            page['schema'].append(_faq_schema(OUD_FAQS))
            page['is_oud_category'] = True
            page['keywords'] = (
                'Oud Series Perfumes for Men & Women, best luxury oud perfume for men, '
                'oud best perfume for men, Best Oud Perfumes 2026: for Men and Women, '
                'Vortex Perfume for Men & Women, Vortex – Perfume 50ml, Oud Legacy'
            )
        elif 'eau de parfum' in cat_lower:
            page['title'] = shorten(f'Oud Perfume for Men | Premium Eau de Parfum{suffix}', TITLE_LIMIT)
            page['description'] = (
                f'{prefix}Shop Oud Perfume for Men & Women in Zuhraan Premium Eau de Parfum: '
                'Tabbuk, White Oud, Sabeen, Zohris & Ruh Al Noor. Free prepaid shipping & COD.'
                if number == 1 else build_description(
                    f'{prefix}Shop Eau De Parfum from {BRAND}: Tabbuk, Sabeen, White Oud, Zohris and Ruh Al Noor.',
                    'Free prepaid shipping, COD available in India.',
                )
            )
            page['keywords'] = (
                'Oud Perfume for Men | Premium Eau de Parfum, '
                'White Oud – A Soft, Woody & Timeless Scent for Everyday, '
                'Buy White Oud Long Lasting Premium Perfume, '
                'Shop White Oud Perfumes Online for Elegant Fragrance, '
                'Oud Series Perfumes for Men & Women'
            )
        elif 'premium' in cat_lower:
            page['title'] = shorten(f'Best Oud Perfumes 2026 for Men & Women{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = (
                f'{prefix}Shop Zuhraan Premium Collection featuring 100ml Husqot (₹1,899) — '
                'best luxury oud perfume for men & women. Free prepaid shipping & COD India.'
                if number == 1 else build_description(
                    f'{prefix}Shop the {BRAND} Premium Collection including 100ml Husqot Perfume (₹1,899).',
                    'Free shipping on prepaid orders and COD across India.',
                )
            )
            page['keywords'] = (
                'Best Oud Perfumes 2026: for Men and Women, best luxury oud perfume for men, '
                'Oud Series Perfumes for Men & Women, Husqot 100ml, Zuhraan Premium Collection'
            )
        elif 'upcoming' in cat_lower:
            page['title'] = shorten(f'Luxury Attar Perfume Roll-On & Upcoming{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = (
                f'{prefix}Preview upcoming {BRAND} releases and Luxury Attar Perfume roll-on oils '
                'priced in INR. Free prepaid shipping and COD available across India.'
                if number == 1 else build_description(
                    f'{prefix}Preview upcoming {BRAND} releases and compact roll-on attar perfume oils.',
                    'INR pricing, free prepaid shipping and COD across India.',
                )
            )
            page['keywords'] = (
                'zuhraan White Oudh Luxury Attar Perfume, Zuhraan Luxury Attar Perfume, '
                'roll on attar India, Oud Series Perfumes for Men & Women'
            )
        else:
            page['title'] = shorten(f'{category.name}{suffix} | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'{prefix}Shop {category.name} perfumes from {BRAND}' + (f': {names}' if names else ''),
                'Compare prices in INR, read verified notes and order online across India.',
            )
        guide = next(
            (text for key, text in CATEGORY_GUIDES if key in cat_lower),
            f'Explore {category.name} by {BRAND}. Open a product to read its verified notes and sizes.',
        )
        heading = 'About Oud Perfumes & Attars' if is_oud_collection else f'About our {category.name}'
        cat_url = f'/category/{category.slug}' if category.slug else f'/shop?cat={category.id}'
        page['schema'].append(_breadcrumbs(('Shop', '/shop'), (category.name, cat_url)))
    else:
        page['title'] = shorten(f'Oud Series Perfumes for Men & Women{suffix} | {BRAND}', TITLE_LIMIT)
        page['description'] = (
            'Shop Zuhraan Oud Series Perfumes for Men & Women online in India: White Oud, '
            'Vortex 50ml, Tabbuk, Oud Legacy & Husqot. Free prepaid shipping & COD.'
            if number == 1 else build_description(
                f'{prefix}Shop Zuhraan perfumes and attars online in India' + (f', including {names}' if names else ''),
                'Compare verified notes and INR pricing with free prepaid shipping & COD.',
            )
        )
        page['keywords'] = (
            'Oud Series Perfumes for Men & Women, best luxury oud perfume for men, '
            'oud best perfume for men, Best Oud Perfumes 2026: for Men and Women, '
            'Oud Perfume for Men | Premium Eau de Parfum, Vortex Perfume for Men & Women, '
            'Vortex – Perfume 50ml, Buy White Oud Long Lasting Premium Perfume, '
            'Shop White Oud Perfumes Online for Elegant Fragrance'
        )
        guide = (
            f'The {BRAND} collection brings together our oud perfumes, gourmand blends, fresh '
            'everyday sprays and roll-on attar oils so you can compare them side by side. '
            'Open any bottle to view its verified top, heart and base notes, bottle size and INR price.'
        )
        heading = f'How to choose a {BRAND} perfume'

    paragraphs = [guide]
    if names:
        paragraphs.append(f'On this page you will find {names}.')
    paragraphs.append(
        'Every fragrance unfolds in layers. Top notes create the first impression, heart notes '
        'form its character and base notes settle softly on skin. Check the verified notes on '
        'each product page, consider the season and occasion, and apply on pulse points such as '
        'wrists and neck.'
    )
    paragraphs.append(
        'To order, open a product, choose your size, add it to your bag and complete checkout in '
        'INR. Prepaid orders include free shipping across India, and Cash on Delivery (COD) is '
        'available with a ₹100 charge.'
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
        page['schema'].append(_faq_schema(post_faqs))


def build_page_metadata(context: dict) -> dict:
    endpoint = request.endpoint or ''
    title, description = STATIC_PAGES.get(endpoint, (PRIVATE_TITLES.get(endpoint, BRAND), DEFAULT_DESCRIPTION))
    indexable = endpoint in INDEXABLE
    page = {
        'title': title,
        'description': description,
        'keywords': None,
        'canonical': site_url(request.path) if indexable else None,
        'robots': None if indexable else 'noindex, follow',
        'image': site_url(url_for('static', filename=LOGO_PATH)),
        'og_type': 'website',
        'schema': [],
        'intro': None,
        'home_faqs': None,
        'category_faqs': None,
        'is_oud_category': False,
    }
    if not indexable:
        return page
    page['schema'].append(_organisation(context.get('social')))
    if endpoint == 'main.index':
        page['keywords'] = (
            'Oud Series Perfumes for Men & Women, best luxury oud perfume for men, '
            'oud best perfume for men, Best Oud Perfumes 2026: for Men and Women, '
            'Oud Perfume for Men | Premium Eau de Parfum, Vortex Perfume for Men & Women, '
            'Vortex – Perfume 50ml, White Oud – A Soft, Woody & Timeless Scent for Everyday, '
            'Buy White Oud Long Lasting Premium Perfume, zuhraan White Oudh Luxury Attar Perfume, '
            'Shop White Oud Perfumes Online for Elegant Fragrance'
        )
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
        page['home_faqs'] = HOME_FAQS
        page['schema'].append(_faq_schema(HOME_FAQS))
    elif endpoint == 'main.contact':
        page['schema'].append(_faq_schema([
            {
                'q': 'Can I get perfume or attar recommendations?',
                'a': 'Yes! Select the Scent Advice topic on our contact page, tell us what kind of fragrances you enjoy (woody, floral, fresh, or gourmand), and our team will suggest matches from the Zuhraan collection.',
            },
            {
                'q': 'How fast do you ship orders across India?',
                'a': 'Orders are generally processed within 1–3 business days (excluding Sundays and public holidays), and standard delivery across India takes 3–7 business days. You will receive tracking details once dispatched.',
            },
            {
                'q': 'Do you offer bulk or corporate gifting?',
                'a': 'Yes, we can prepare gift sets for corporate events, weddings, Eid, and Diwali. Select Gifts & Custom on our contact page with your requirements.',
            },
        ]))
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
            page['title'] = shorten(f'Fragrance Journal – Oud & Perfume Guides | {BRAND}', TITLE_LIMIT)
            page['description'] = build_description(
                f'Explore {BRAND} Fragrance Journal guides on oud perfumes in India, fragrance notes, '
                'gifting and Arabic scents.'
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
                f'Read {cat_name} guides on oud perfumes, notes and fragrance care from the {BRAND} Fragrance Journal.'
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
        'Allow: /',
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
        'Disallow: /*?*on_sale=',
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
        "Zuhraan is an Indian fragrance brand offering original oud perfumes and attars in India (currency: INR).\n"
        f"Website: {site_url('/')}\n"
        f"Support: {CONTACT_EMAIL} | WhatsApp: +91 7303598326 (Mon–Sat, 10 AM–8 PM IST)\n\n"
        "## Collections & Pricing\n"
        "- Eau De Parfum & Extrait De Parfum (50ml): ₹999–₹1,499 (Oud Legacy, Sabeen, White Oud, Zohris at ₹999; Tabbuk, Vortex, Ruh Al Noor at ₹1,499)\n"
        "- Premium Collection (100ml): ₹1,899 (Husqot)\n"
        "- Attar Roll-On (12ml): ₹999\n"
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
    app.add_template_global(product_alt_text, 'product_alt_text')
