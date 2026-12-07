import os

os.environ['APP_ENV'] = 'testing'
os.environ['SUPABASE_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret'
os.environ['ITHINK_ENABLED'] = '0'

import pytest
import razorpay
import requests

from app import app
from models import Order, User, db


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


class FakePayments:
    """Stands in for Razorpay so that no test can move money."""

    def __init__(self, **changes):
        self.record = {
            'id': 'pay_1', 'order_id': 'order_1', 'currency': 'INR', 'status': 'captured',
            'amount': 89900, 'amount_refunded': 0, **changes,
        }
        self.refunds = []
        self.error = None
        self.history = []

    def fetch(self, payment_id, **kwargs):
        return dict(self.record)

    def fetch_multiple_refund(self, payment_id, **kwargs):
        return {'items': self.history}

    def refund(self, payment_id, data, **kwargs):
        if self.error:
            raise self.error
        self.refunds.append((payment_id, data['amount']))
        return {'id': 'rfnd_1'}


def razorpay_returns(monkeypatch, payments):
    fake = type('FakeClient', (), {'payment': payments})()
    monkeypatch.setattr('routes.main.get_razorpay_client', lambda: fake)
    return payments


def log_in(client, role='admin'):
    user = User(email=f'{role}@example.test', password='unused', role=role)
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True


def saved_order(**changes):
    values = {
        'total_amount': 899, 'status': 'cancelled', 'payment_status': 'paid',
        'payment_method': 'razorpay', 'razorpay_order_id': 'order_1',
        'razorpay_payment_id': 'pay_1', **changes,
    }
    order = Order(**values)
    db.session.add(order)
    db.session.commit()
    return order.id


def refund(client, order_id):
    return client.post(f'/admin/orders/{order_id}/payment/refund')


def status_of(order_id):
    db.session.expire_all()
    return db.session.get(Order, order_id).payment_status


@pytest.mark.parametrize('role', [None, 'user'])
def test_only_an_admin_can_refund(client, monkeypatch, role):
    payments = razorpay_returns(monkeypatch, FakePayments())
    order_id = saved_order()
    if role:
        log_in(client, role)
    assert refund(client, order_id).status_code == 302
    assert payments.refunds == [] and status_of(order_id) == 'paid'


def test_refund_returns_the_full_amount_once(client, monkeypatch):
    payments = razorpay_returns(monkeypatch, FakePayments())
    order_id = saved_order()
    log_in(client)
    assert 'id="odRefundOpen"' in client.get(f'/admin/orders/{order_id}').get_data(as_text=True)

    refund(client, order_id)
    refund(client, order_id)

    assert payments.refunds == [('pay_1', 89900)]
    assert status_of(order_id) == 'refunded'
    page = client.get(f'/admin/orders/{order_id}').get_data(as_text=True)
    assert 'id="odRefundOpen"' not in page and 'Money refunded to the customer.' in page


def test_refund_already_made_in_razorpay_only_updates_the_order(client, monkeypatch):
    payments = razorpay_returns(monkeypatch, FakePayments(status='refunded', amount_refunded=89900))
    order_id = saved_order()
    log_in(client)
    refund(client, order_id)
    assert payments.refunds == [] and status_of(order_id) == 'refunded'


@pytest.mark.parametrize('changes', [
    {'amount_refunded': 100},
    {'amount': 100},
    {'order_id': 'order_other'},
    {'currency': 'USD'},
    {'status': 'failed'},
])
def test_nothing_is_refunded_when_razorpay_disagrees(client, monkeypatch, changes):
    payments = razorpay_returns(monkeypatch, FakePayments(**changes))
    order_id = saved_order()
    log_in(client)
    refund(client, order_id)
    assert payments.refunds == [] and status_of(order_id) == 'paid'


@pytest.mark.parametrize('values', [
    {'payment_status': 'unpaid'},
    {'razorpay_payment_id': None, 'payment_method': 'cod'},
])
def test_unpaid_and_cod_orders_have_no_refund(client, monkeypatch, values):
    payments = razorpay_returns(monkeypatch, FakePayments())
    order_id = saved_order(**values)
    log_in(client)
    assert 'id="odRefundOpen"' not in client.get(f'/admin/orders/{order_id}').get_data(as_text=True)
    refund(client, order_id)
    assert payments.refunds == []


@pytest.mark.parametrize('error, message', [
    (razorpay.errors.BadRequestError('Not enough balance'), 'Not enough balance'),
    (requests.Timeout(), 'Razorpay did not confirm the refund'),
])
def test_a_failed_refund_leaves_the_order_paid(client, monkeypatch, error, message):
    payments = razorpay_returns(monkeypatch, FakePayments())
    payments.error = error
    order_id = saved_order()
    log_in(client)
    page = client.post(
        f'/admin/orders/{order_id}/payment/refund', follow_redirects=True,
    ).get_data(as_text=True)
    assert message in page and status_of(order_id) == 'paid'


@pytest.mark.parametrize('start, refunded, history, expected, message', [
    ('paid', 89900, ['processed'], 'refunded', 'full refund'),
    ('paid', 100, ['processed'], 'paid', 'status was not changed'),
    ('paid', 0, [], 'paid', 'no refund'),
    ('refunded', 0, ['failed'], 'paid', 'no refund'),
    ('refunded', 0, ['pending'], 'refunded', 'still processing'),
])
def test_sync_follows_razorpay_without_moving_money(
    client, monkeypatch, start, refunded, history, expected, message,
):
    payments = razorpay_returns(monkeypatch, FakePayments(amount_refunded=refunded))
    payments.history = [{'id': 'rfnd_1', 'status': status} for status in history]
    order_id = saved_order(payment_status=start)
    log_in(client)

    page = client.post(
        f'/admin/orders/{order_id}/payment/refund/sync', follow_redirects=True,
    ).get_data(as_text=True)

    assert message in page and status_of(order_id) == expected
    assert payments.refunds == []


def test_only_an_admin_can_sync(client, monkeypatch):
    razorpay_returns(monkeypatch, FakePayments(amount_refunded=89900))
    order_id = saved_order()
    log_in(client, 'user')
    client.post(f'/admin/orders/{order_id}/payment/refund/sync')
    assert status_of(order_id) == 'paid'
