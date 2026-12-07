import os

os.environ['APP_ENV'] = 'testing'
os.environ['SUPABASE_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret'
os.environ['ITHINK_ENABLED'] = '0'

import pytest

from app import app
from models import Setting, User, db
from social_links import load_social_links

SAVE_URL = '/admin/settings/social-links'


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


def log_in(client, role):
    user = User(email=f'{role}@example.test', password='unused', role=role)
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
    return client


def form(**overrides):
    values = {
        'instagram': 'https://www.instagram.com/newpage',
        'facebook': 'https://www.facebook.com/newpage',
        'youtube': 'https://youtube.com/@newchannel',
        'whatsapp': '+91 98765 43210',
    }
    values.update(overrides)
    return values


@pytest.mark.parametrize('role', [None, 'user'])
def test_only_an_admin_can_save(client, role):
    if role:
        log_in(client, role)
    assert client.post(SAVE_URL, data=form()).status_code == 302
    assert Setting.query.count() == 0


def test_saved_values_appear_on_the_site(client):
    log_in(client, 'admin')
    assert client.post(SAVE_URL, data=form()).status_code == 302

    page = client.get('/contact').get_data(as_text=True)
    for expected in (
        'https://www.instagram.com/newpage', 'https://www.facebook.com/newpage',
        'https://youtube.com/@newchannel', 'https://wa.me/919876543210',
        '+91 9876543210', '@newpage',
    ):
        assert expected in page
    assert '7303598326' not in page
    assert 'value="https://www.facebook.com/newpage"' in client.get('/admin/settings').get_data(as_text=True)


def test_empty_values_hide_icons_and_buttons(client):
    log_in(client, 'admin')
    client.post(SAVE_URL, data=form(instagram='', facebook='', youtube='', whatsapp=''))

    page = client.get('/contact').get_data(as_text=True)
    assert 'FOLLOW US' not in page
    assert 'WHATSAPP SUPPORT' not in page
    assert 'class="floating-contact"' not in page
    assert 'class="instagram-link"' not in page


@pytest.mark.parametrize('field, value', [
    ('facebook', 'javascript:alert(1)'),
    ('facebook', 'http://www.facebook.com/page'),
    ('facebook', 'https://evil.example/facebook.com'),
    ('facebook', 'https://facebook.com.evil.example/'),
    ('facebook', 'https://facebook.com@evil.example/'),
    ('instagram', 'https://notinstagram.com/page'),
    ('youtube', 'https://youtube.com\\@evil.example/'),
    ('whatsapp', 'call me'),
    ('whatsapp', '12345'),
])
def test_bad_values_are_rejected(client, field, value):
    log_in(client, 'admin')
    client.post(SAVE_URL, data=form(**{field: value}))
    assert Setting.query.count() == 0


def test_broken_stored_value_falls_back_to_defaults(client):
    db.session.add(Setting(key='social_links', value='not json'))
    db.session.commit()
    assert load_social_links()['whatsapp'] == '917303598326'
    assert client.get('/contact').status_code == 200
