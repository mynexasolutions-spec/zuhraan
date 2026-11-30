import os
from datetime import datetime

os.environ['APP_ENV'] = 'testing'
os.environ['SUPABASE_DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret'
os.environ['ITHINK_ENABLED'] = '0'

import pytest

from app import app
from models import Order, OrderItem, Product, ProductVariant, User, db


@pytest.fixture(autouse=True)
def isolated_database():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.create_all()
        yield
        db.session.remove()
        db.drop_all()


@pytest.fixture
def admin_client():
    client = app.test_client()
    admin = User(email='orders-admin@example.test', password='unused', role='admin')
    db.session.add(admin)
    db.session.commit()
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    return client


def add_order(**values):
    product = Product(name='Oud Royale', slug=f"oud-{values.get('customer_name', 'x')}")
    db.session.add(product)
    db.session.flush()
    variant = ProductVariant(product_id=product.id, size='50ml', price=500, stock_quantity=5)
    db.session.add(variant)
    db.session.flush()
    order = Order(total_amount=1000, **values)
    order.items.append(OrderItem(variant_id=variant.id, quantity=2, price_at_time=500))
    db.session.add(order)
    db.session.commit()
    return order


@pytest.mark.parametrize('path', ['/admin/orders', '/admin/orders/1'])
def test_order_pages_need_an_admin(path):
    add_order(customer_name='Private', status='pending')
    response = app.test_client().get(path)
    assert response.status_code == 302
    assert 'Private' not in response.get_data(as_text=True)


def test_empty_orders_page(admin_client):
    response = admin_client.get('/admin/orders')
    assert response.status_code == 200
    assert 'No orders yet.' in response.get_data(as_text=True)


def test_missing_order_is_not_found(admin_client):
    assert admin_client.get('/admin/orders/999').status_code == 404


def test_list_links_to_the_order_and_detail_has_the_actions(admin_client):
    order = add_order(
        customer_name='<script>alert(1)</script>', customer_phone='9876543210',
        payment_method='cod', payment_status='unpaid', status='pending',
        created_at=datetime(2026, 11, 30, 20, 0),
    )
    listing = admin_client.get('/admin/orders').get_data(as_text=True)
    assert '<script>alert(1)</script>' not in listing
    assert '01 Dec 2026, 01:30 AM' in listing
    assert f'href="/admin/orders/{order.id}"' in listing
    assert f'/admin/orders/{order.id}/status' not in listing

    page = admin_client.get(f'/admin/orders/{order.id}').get_data(as_text=True)
    assert '<script>alert(1)</script>' not in page
    assert 'https://wa.me/919876543210' in page
    assert 'Cash on Delivery: collect' in page
    assert 'Mark as processing' in page
    assert f'/admin/orders/{order.id}/details' in page
    assert f'/admin/orders/{order.id}/status' in page


def test_actions_return_to_the_order_page(admin_client):
    order = add_order(customer_name='C', payment_method='cod', status='pending')
    response = admin_client.post(f'/admin/orders/{order.id}/status', data={'status': 'processing'})
    assert response.headers['Location'].endswith(f'/admin/orders/{order.id}')
    rejected = admin_client.post(f'/admin/orders/{order.id}/details', data={})
    assert rejected.headers['Location'].endswith(f'/admin/orders/{order.id}')


def test_unpaid_prepaid_and_legacy_orders_render(admin_client):
    unpaid = add_order(customer_name='A', payment_method='razorpay', payment_status='unpaid', status='pending')
    legacy = add_order(customer_name='B', status='delivered', shipping_address='Old address')
    legacy.created_at = None
    db.session.commit()

    assert admin_client.get('/admin/orders').status_code == 200
    page = admin_client.get(f'/admin/orders/{unpaid.id}').get_data(as_text=True)
    assert 'Reconcile Razorpay payment' in page
    assert 'Mark as processing' not in page
    old = admin_client.get(f'/admin/orders/{legacy.id}').get_data(as_text=True)
    assert 'Old address' in old and 'Date not recorded' in old
