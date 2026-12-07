"""Social media links and the WhatsApp number shown across the public site."""

import json
import re
from collections.abc import Mapping
from urllib.parse import urlsplit

from models import Setting, db

SETTINGS_KEY = 'social_links'
MAX_LINK_LENGTH = 300
# Each link must point at its own platform, so a wrong paste cannot send visitors elsewhere.
LINK_FIELDS = {
    'instagram': ('Instagram', ('instagram.com',)),
    'facebook': ('Facebook', ('facebook.com', 'fb.com', 'fb.me')),
    'youtube': ('YouTube', ('youtube.com', 'youtu.be')),
}
# An empty value hides that icon or button on the site.
DEFAULTS = {
    'instagram': 'https://www.instagram.com/zuhraanofficial?stkn=emVhN3gzanZkZ2pi',
    'facebook': 'https://www.facebook.com/share/1JHC9DhkD3/?mibextid=wwXIfr',
    'youtube': 'https://youtube.com/@zuhraan?si=OYnxhuGyWbAi8uSd',
    'whatsapp': '917303598326',
}


def load_social_links() -> dict[str, str]:
    """Return the saved values on top of the defaults."""
    row = Setting.query.filter_by(key=SETTINGS_KEY).first()
    try:
        stored = json.loads(row.value) if row and row.value else {}
    except json.JSONDecodeError:
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    return {
        name: stored[name] if isinstance(stored.get(name), str) else default
        for name, default in DEFAULTS.items()
    }


def template_values(links: Mapping[str, str]) -> dict[str, str]:
    """Add the WhatsApp address and the readable names the templates print."""
    number = links['whatsapp']
    indian = number[2:] if len(number) == 12 and number.startswith('91') else ''
    handle = urlsplit(links['instagram']).path.strip('/')
    return {
        **links,
        'instagram_handle': f'@{handle}' if handle and '/' not in handle else 'Instagram',
        'whatsapp_link': f'https://wa.me/{number}' if number else '',
        'whatsapp_local': indian or f'+{number}',
        'whatsapp_display': f'+91 {indian}' if indian else f'+{number}',
    }


def _is_platform_link(value: str, domains: tuple[str, ...]) -> bool:
    if len(value) > MAX_LINK_LENGTH or '\\' in value or any(char.isspace() for char in value):
        return False
    try:
        parts = urlsplit(value)
        host = parts.hostname or ''
    except ValueError:
        return False
    return (
        parts.scheme == 'https'
        and '@' not in parts.netloc
        and any(host == domain or host.endswith(f'.{domain}') for domain in domains)
    )


def _whatsapp_number(value: str) -> str:
    """Digits with the country code. A 10 digit number is taken to be Indian."""
    if not value:
        return ''
    digits = re.sub(r'[\s()+-]', '', value)
    if not re.fullmatch(r'[1-9][0-9]{9,14}', digits):
        raise ValueError('Enter a WhatsApp number with 10 to 15 digits, for example +91 9876543210.')
    return f'91{digits}' if len(digits) == 10 else digits


def social_links_from_form(form: Mapping[str, str], current: Mapping[str, str]) -> dict[str, str]:
    """Validate the submitted values. A field missing from the form keeps its value."""
    values = {name: form.get(name, current[name]).strip() for name in DEFAULTS}
    for name, (label, domains) in LINK_FIELDS.items():
        if values[name] and not _is_platform_link(values[name], domains):
            raise ValueError(f'{label} link must start with https:// and be a {domains[0]} address.')
    values['whatsapp'] = _whatsapp_number(values['whatsapp'])
    return values


def save_social_links(values: Mapping[str, str]) -> None:
    """Stage the values; the caller commits."""
    row = Setting.query.filter_by(key=SETTINGS_KEY).first()
    if row is None:
        row = Setting(key=SETTINGS_KEY)
        db.session.add(row)
    row.value = json.dumps({name: values[name] for name in DEFAULTS})
