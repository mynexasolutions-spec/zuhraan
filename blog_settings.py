"""Editable wording, links, images and switches shared by the public blog pages."""

import json
import re
from collections.abc import Mapping

from models import Setting, db

SETTINGS_KEY = 'blog_page_settings'

SWITCHES = ('topics_show', 'share_show', 'products_show', 'more_show', 'follow_show', 'cta_show')
TOPIC_NUMBERS = ('1', '2', '3')
# Text fields and their maximum length.
TEXT_FIELDS = {
    'list_seo_title': 200,
    'list_seo_description': 300,
    'hero_kicker': 40,
    'hero_heading_before': 60,
    'hero_highlight': 60,
    'hero_heading_after': 60,
    'hero_text': 300,
    'hero_button_label': 40,
    'hero_image_alt': 200,
    **{f'topic_{number}_title': 40 for number in TOPIC_NUMBERS},
    **{f'topic_{number}_text': 80 for number in TOPIC_NUMBERS},
    # Empty means the topic box shows all articles.
    **{f'topic_{number}_category': 60 for number in TOPIC_NUMBERS},
    'soon_heading': 80,
    'soon_text': 200,
    'soon_label': 40,
    'takeaway_heading': 60,
    'products_heading': 80,
    'more_heading': 80,
    'follow_heading': 120,
    'follow_text': 300,
    'follow_button_1_label': 40,
    'follow_button_2_label': 40,
    'cta_heading': 80,
    'cta_highlight': 80,
    'cta_text': 250,
    'cta_button_1_label': 40,
    'cta_button_2_label': 40,
}
LINK_FIELDS = (
    'follow_button_1_link',
    'follow_button_2_link',
    'cta_button_1_link',
    'cta_button_2_link',
)
IMAGE_FIELDS = ('hero_image', 'follow_image', 'cta_image')
MAX_LINK_LENGTH = 300
# Web addresses, pages on this site, email and phone links. Nothing that can run script.
LINK_PATTERN = re.compile(r'(?i)(https?://[^\s\\]+|/(?!/)[^\s\\]*|mailto:[^\s\\]+|tel:\+?[0-9-]+)')

DEFAULTS: dict[str, bool | str] = {
    # Blog list page
    'list_seo_title': 'Fragrance Journal: Perfume Guides | Zuhraan',
    'list_seo_description': (
        'Read the Zuhraan Fragrance Journal: perfume guides, notes explained, care tips and '
        'gift ideas to help you choose and enjoy your scent.'
    ),
    'hero_kicker': 'Our Blog',
    'hero_heading_before': 'The',
    'hero_highlight': 'Fragrance',
    'hero_heading_after': 'Journal',
    'hero_text': 'Perfume guides, notes and care tips to help you find and enjoy your signature scent.',
    'hero_button_label': 'Explore Articles',
    'hero_image': '',
    'hero_image_pub_id': '',
    'hero_image_alt': 'Zuhraan perfume bottle on dark stones with oud wood and a white flower',
    'topics_show': True,
    'topic_1_title': 'Fragrance Guides',
    'topic_1_text': 'Learn notes, families & more',
    'topic_1_category': 'Fragrance Guide',
    'topic_2_title': 'Perfume Care',
    'topic_2_text': 'Make your scent last longer',
    'topic_2_category': 'Perfume Care',
    'topic_3_title': 'Expert Notes',
    'topic_3_text': 'Reviews, comparisons & tips',
    'topic_3_category': 'Notes & Ingredients',
    'soon_heading': 'New Articles Are Coming Soon',
    'soon_text': 'We’re curating fragrance guides, care tips, and expert notes just for you.',
    'soon_label': 'Stay Tuned',
    # Article pages and the shared bottom banner
    'share_show': True,
    'takeaway_heading': 'Key Takeaway',
    'more_show': True,
    'products_show': True,
    'products_heading': 'Related Products',
    'more_heading': 'Related Articles',
    'follow_show': True,
    'follow_heading': 'Follow the Zuhraan Fragrance Journal',
    'follow_text': 'Get fragrance tips, new launches and updates from us.',
    'follow_button_1_label': 'Follow on Instagram',
    'follow_button_1_link': 'https://www.instagram.com/zuhraanofficial',
    'follow_button_2_label': 'Chat on WhatsApp',
    'follow_button_2_link': 'https://wa.me/917303598326',
    'follow_image': '',
    'follow_image_pub_id': '',
    'cta_show': True,
    'cta_heading': 'Find your',
    'cta_highlight': 'signature scent',
    'cta_text': 'Explore the Zuhraan collection or ask us for a personalized recommendation.',
    'cta_button_1_label': 'Shop Perfumes',
    'cta_button_1_link': '/shop',
    'cta_button_2_label': 'Contact Us',
    'cta_button_2_link': '/contact',
    'cta_image': '',
    'cta_image_pub_id': '',
}


def load_blog_settings() -> dict[str, bool | str]:
    """Return the saved settings on top of the defaults."""
    row = Setting.query.filter_by(key=SETTINGS_KEY).first()
    try:
        stored = json.loads(row.value) if row and row.value else {}
    except json.JSONDecodeError:
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    return {
        name: stored[name] if isinstance(stored.get(name), type(default)) else default
        for name, default in DEFAULTS.items()
    }


def settings_from_form(form: Mapping[str, str], current: dict) -> dict:
    """Validate the submitted settings. Images are handled separately."""
    values = dict(current)
    for name in SWITCHES:
        values[name] = form.get(name) == '1'
    for name, limit in TEXT_FIELDS.items():
        value = form.get(name, '').strip()
        if len(value) > limit:
            label = name.replace('_', ' ').capitalize()
            raise ValueError(f'{label} must be {limit} characters or fewer.')
        values[name] = value
    for name in LINK_FIELDS:
        value = form.get(name, '').strip()
        if value and (len(value) > MAX_LINK_LENGTH or not LINK_PATTERN.fullmatch(value)):
            raise ValueError(
                f'"{value[:60]}" is not a valid link. Start it with https://, /, mailto: or tel:'
            )
        values[name] = value
    return values


def save_blog_settings(values: dict) -> None:
    """Stage the settings; the caller commits."""
    row = Setting.query.filter_by(key=SETTINGS_KEY).first()
    if row is None:
        row = Setting(key=SETTINGS_KEY)
        db.session.add(row)
    row.value = json.dumps({name: values[name] for name in DEFAULTS}, ensure_ascii=False)
