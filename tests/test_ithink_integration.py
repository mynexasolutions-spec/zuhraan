import os

from decimal import Decimal

import pytest

from app import app
from ithink_client import (
    IThinkRequestError,
    build_ithink_order_payload,
    calculate_ithink_amounts,
    extract_created_shipment,
    normalize_indian_pincode,
)
from models import Category, Order, OrderItem, Product, ProductVariant, Setting, User, db


os.environ['ITHINK_ENABLED'] = '0'


@pytest.fixture(autouse=True)
def isolated_database():
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        ITHINK_ENABLED=False,
        ITHINK_ACCESS_TOKEN='test-access-token',
        ITHINK_SECRET_KEY='test-secret-key',
        ITHINK_PICKUP_ADDRESS_ID='127196',
        ITHINK_RETURN_ADDRESS_ID='127196',
        ITHINK_DEFAULT_WEIGHT_KG='0.5',
        ITHINK_DEFAULT_LENGTH_CM='10',
        ITHINK_DEFAULT_WIDTH_CM='10',
        ITHINK_DEFAULT_HEIGHT_CM='10',
    )
    with app.app_context():
        db.create_all()
        yield
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client():
    return app.test_client()


def create_fulfillable_order() -> tuple[int, int]:
    admin = User(email='admin@example.test', password='test-password', role='admin')
    category = Category(name='Test Category', slug='test-category')
    db.session.add_all([admin, category])
    db.session.flush()
    product = Product(name='Test Perfume', slug='test-perfume', category_id=category.id)
    db.session.add(product)
    db.session.flush()
    variant = ProductVariant(product_id=product.id, size='50ml', price=499.0, stock_quantity=9)
    db.session.add(variant)
    db.session.flush()
    order = Order(
        customer_name='Test Customer',
        customer_email='customer@example.test',
        customer_phone='9999999999',
        address_line1='123 Test Street',
        city='Mumbai',
        state='Maharashtra',
        pincode='400001',
        country='India',
        total_amount=578.0,
        shipping_charges=79.0,
        payment_method='cod',
        payment_status='unpaid',
        status='pending',
    )
    db.session.add(order)
    db.session.flush()
    db.session.add(OrderItem(
        order_id=order.id,
        variant_id=variant.id,
        quantity=1,
        price_at_time=499.0,
    ))
    db.session.commit()
    return admin.id, order.id


def add_admin_session(client, admin_id: int) -> None:
    with client.session_transaction() as session:
        session['_user_id'] = str(admin_id)
        session['_fresh'] = True


@pytest.mark.parametrize('value', ['400001.0', '400001.00'])
def test_normalize_indian_pincode_accepts_legacy_integer_format(value):
    assert normalize_indian_pincode(value) == '400001'


def test_normalize_indian_pincode_rejects_non_six_digit_value():
    with pytest.raises(ValueError, match='6-digit Indian pincode'):
        normalize_indian_pincode('40000')


def test_ithink_payload_maps_cod_amounts_and_shipping():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        shipment = build_ithink_order_payload(
            order,
            {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
        )['shipments'][0]

    assert shipment['payment_mode'] == 'COD'
    assert shipment['total_amount'] == '578.00'
    assert shipment['shipping_charges'] == '79.00'
    assert shipment['total_discount'] == '0.00'
    assert shipment['advance_amount'] == '0.00'
    assert shipment['cod_amount'] == '578.00'
    assert shipment['products'][0]['product_price'] == '499.00'
    assert shipment['products'][0]['product_quantity'] == '1'


def test_ithink_payload_maps_paid_prepaid_amounts_as_zero_collectable():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.payment_method = 'razorpay'
        order.payment_status = 'paid'
        db.session.commit()
        shipment = build_ithink_order_payload(
            order,
            {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
        )['shipments'][0]

    assert shipment['payment_mode'] == 'Prepaid'
    assert shipment['total_amount'] == '578.00'
    assert shipment['advance_amount'] == '578.00'
    assert shipment['cod_amount'] == '0.00'


def test_ithink_payload_maps_discount_and_inferred_tax_without_dropping_amounts():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        db.session.add(Setting(key='ithink_product_tax_rate', value=''))
        order = db.session.get(Order, order_id)
        order.total_amount = 523.95
        order.shipping_charges = 0
        db.session.commit()
        amounts = calculate_ithink_amounts(order)
        shipment = build_ithink_order_payload(
            order,
            {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
        )['shipments'][0]

    assert amounts['total_tax'] == Decimal('24.95')
    assert amounts['total_discount'] == Decimal('0.00')
    assert shipment['total_amount'] == '523.95'
    assert shipment['products'][0]['product_tax_rate'] == '5.00'


DIMENSIONS = {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0}
# The admin settings page always submits the shipping fields with the rest.
VALID_SHIPPING_FORM = {
    'shipping_charge_prepaid': '79',
    'free_shipping_threshold_prepaid': '999',
    'shipping_charge_cod': '99',
    'free_shipping_threshold_cod': '999',
}


def test_ithink_payload_defaults_to_18_percent_gst_and_perfume_hsn_without_changing_amounts():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        shipment = build_ithink_order_payload(order, DIMENSIONS)['shipments'][0]

    assert shipment['products'][0]['product_tax_rate'] == '18.00'
    assert shipment['products'][0]['product_hsn_code'] == '3303'
    assert shipment['total_amount'] == '578.00'
    assert shipment['cod_amount'] == '578.00'


def test_ithink_payload_uses_admin_saved_gst_rate_and_hsn():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        db.session.add_all([
            Setting(key='ithink_product_tax_rate', value='12.00'),
            Setting(key='ithink_product_hsn_code', value='3307'),
        ])
        db.session.commit()
        order = db.session.get(Order, order_id)
        shipment = build_ithink_order_payload(order, DIMENSIONS)['shipments'][0]

    assert shipment['products'][0]['product_tax_rate'] == '12.00'
    assert shipment['products'][0]['product_hsn_code'] == '3307'


def test_admin_can_save_gst_rate_and_hsn_code(client):
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
    add_admin_session(client, admin_id)

    response = client.post(
        '/admin/settings',
        data={**VALID_SHIPPING_FORM, 'ithink_product_tax_rate': '5', 'ithink_product_hsn_code': '3303'},
    )

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert 'name="ithink_product_tax_rate" value="5.00"' in page
    with app.app_context():
        assert Setting.query.filter_by(key='ithink_product_tax_rate').one().value == '5.00'
        shipment = build_ithink_order_payload(
            db.session.get(Order, order_id), DIMENSIONS
        )['shipments'][0]
    assert shipment['products'][0]['product_tax_rate'] == '5.00'


@pytest.mark.parametrize(
    ('field', 'value'),
    [
        ('ithink_product_tax_rate', 'abc'),
        ('ithink_product_tax_rate', '-1'),
        ('ithink_product_tax_rate', '101'),
        ('ithink_product_tax_rate', 'nan'),
        ('ithink_product_tax_rate', ''),
        ('ithink_product_hsn_code', '12'),
        ('ithink_product_hsn_code', '33O3'),
    ],
)
def test_admin_rejects_invalid_gst_rate_or_hsn_code(client, field, value):
    with app.app_context():
        admin_id, _ = create_fulfillable_order()
    add_admin_session(client, admin_id)

    data = {
        **VALID_SHIPPING_FORM,
        'ithink_product_tax_rate': '18',
        'ithink_product_hsn_code': '3303',
        field: value,
    }
    response = client.post('/admin/settings', data=data)

    assert response.status_code == 302  # rejected with a flash message

    with app.app_context():
        assert Setting.query.filter(Setting.key.like('ithink_product_%')).count() == 0


def test_gst_settings_require_admin(client):
    response = client.post(
        '/admin/settings',
        data={**VALID_SHIPPING_FORM, 'ithink_product_tax_rate': '0'},
    )

    assert response.status_code in {301, 302, 401, 403}
    with app.app_context():
        assert Setting.query.filter_by(key='ithink_product_tax_rate').count() == 0


def test_ithink_payload_maps_order_discount():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.total_amount = 478.0
        db.session.commit()
        shipment = build_ithink_order_payload(
            order,
            {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
        )['shipments'][0]

    assert shipment['total_amount'] == '478.00'
    assert shipment['total_discount'] == '100.00'


def test_ithink_rejects_unpaid_prepaid_orders_and_invalid_totals():
    with app.app_context():
        _, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.payment_method = 'razorpay'
        order.payment_status = 'unpaid'
        with pytest.raises(ValueError, match='must be paid'):
            build_ithink_order_payload(
                order,
                {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
            )

        order.payment_method = 'cod'
        order.total_amount = 0
        with pytest.raises(ValueError, match='greater than zero'):
            build_ithink_order_payload(
                order,
                {'weight': 0.5, 'length': 10.0, 'width': 10.0, 'height': 10.0},
            )


def test_admin_can_create_ithink_shipment(client, monkeypatch):
    class FakeIThinkClient:
        def create_order(self, payload):
            assert payload['pickup_address_id'] == '127196'
            shipment = payload['shipments'][0]
            assert shipment['payment_mode'] == 'COD'
            assert shipment['total_amount'] == '578.00'
            assert shipment['advance_amount'] == '0.00'
            assert shipment['cod_amount'] == '578.00'
            assert payload['shipments'][0]['waybill'] == ''
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    'shipments': [{
                        'status': 'Success',
                        'waybill': 'AWB123',
                        'refnum': 'ZUHRAAN-1',
                        'logistic_name': 'Xpressbees',
                        'tracking_url': 'https://tracking.example.test/AWB123',
                    }],
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_order_reference == 'ZUHRAAN-1'
        assert order.awb_number == 'AWB123'
        assert order.shipping_provider == 'Xpressbees'
        assert order.shipping_tracking_url == 'https://tracking.example.test/AWB123'
        assert order.shipping_status == 'Success'
        assert order.status == 'processing'


def test_admin_can_create_paid_prepaid_ithink_shipment(client, monkeypatch):
    class FakeIThinkClient:
        def create_order(self, payload):
            shipment = payload['shipments'][0]
            assert shipment['payment_mode'] == 'Prepaid'
            assert shipment['total_amount'] == '578.00'
            assert shipment['advance_amount'] == '578.00'
            assert shipment['cod_amount'] == '0.00'
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    'shipments': [{
                        'status': 'Success',
                        'waybill': 'AWB-PREPAID',
                        'refnum': 'ZUHRAAN-1',
                        'logistic_name': 'Delhivery',
                    }],
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.payment_method = 'razorpay'
        order.payment_status = 'paid'
        db.session.commit()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_order_reference == 'ZUHRAAN-1'
        assert order.awb_number == 'AWB-PREPAID'
        assert order.status == 'processing'


def test_extract_created_shipment_prefers_record_with_awb():
    shipment = extract_created_shipment(
        {
            'status': 'success',
            'status_code': 200,
            'data': {
                'request': {
                    'order': 'ZUHRAAN-7',
                    'waybill': '',
                    'status': 'Success',
                },
                '1': {
                    'status': 'Success',
                    'remark': 'Order Booked Successfully',
                    'awb_no': 'AWB777',
                    'order_id': 'ZUHRAAN-7',
                    'courier_name': 'Delhivery',
                },
            },
        },
        'ZUHRAAN-7',
    )

    assert shipment['order_reference'] == 'ZUHRAAN-7'
    assert shipment['awb_number'] == 'AWB777'
    assert shipment['courier_name'] == 'Delhivery'
    assert shipment['status'] == 'Success'
    assert shipment['remark'] == 'Order Booked Successfully'


def test_admin_recovers_awb_from_partial_create_response(client, monkeypatch):
    class FakeIThinkClient:
        def create_order(self, payload):
            order_reference = payload['shipments'][0]['order']
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    '1': {
                        'status': 'Success',
                        'remark': 'AWB pending',
                        'waybill': '',
                        'refnum': order_reference,
                    },
                },
            }

        def get_order_details(self, *, order_reference, start_date, end_date):
            assert order_reference.startswith('ZUHRAAN-')
            assert start_date <= end_date
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    '99': {
                        'awb_no': 'AWB999',
                        'order': order_reference,
                        'logistic': 'Delhivery',
                        'latest_courier_status': 'Manifested',
                    },
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_order_reference == f'ZUHRAAN-{order_id}'
        assert order.awb_number == 'AWB999'
        assert order.shipping_provider == 'Delhivery'
        assert order.shipping_status == 'Manifested'
        assert order.status == 'processing'


def test_admin_recovers_existing_ithink_order_after_duplicate_error(client, monkeypatch):
    class FakeIThinkClient:
        def create_order(self, payload):
            raise IThinkRequestError('Order already exists for this reference.')

        def get_order_details(self, *, order_reference, start_date, end_date):
            assert order_reference.startswith('ZUHRAAN-')
            assert start_date <= end_date
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    '100': {
                        'awb_no': 'AWB1000',
                        'order': order_reference,
                        'logistic': 'Xpressbees',
                        'latest_courier_status': 'Picked Up',
                    },
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_order_reference == f'ZUHRAAN-{order_id}'
        assert order.awb_number == 'AWB1000'
        assert order.shipping_provider == 'Xpressbees'
        assert order.shipping_status == 'Picked Up'
        assert order.status == 'processing'


def test_admin_preserves_reference_and_reason_when_awb_is_missing(client, monkeypatch):
    class FakeIThinkClient:
        def create_order(self, payload):
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    '1': {
                        'status': 'Failed',
                        'remark': 'Pickup pincode is not serviceable',
                        'waybill': '',
                        'refnum': payload['shipments'][0]['order'],
                    },
                },
            }

        def get_order_details(self, *, order_reference, start_date, end_date):
            raise IThinkRequestError('No order details found.')

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    with client.session_transaction() as session:
        flashes = session.get('_flashes', [])
    assert any(
        'Pickup pincode is not serviceable' in message
        for _, message in flashes
    )
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_order_reference == f'ZUHRAAN-{order_id}'
        assert order.awb_number is None
        assert order.shipping_status == 'Failed'
        assert order.status == 'pending'


def test_admin_retries_creation_after_failed_partial_shipment(client, monkeypatch):
    create_calls = []

    class FakeIThinkClient:
        def create_order(self, payload):
            create_calls.append(payload['shipments'][0]['order'])
            return {
                'status': 'success',
                'status_code': 200,
                'data': {
                    '1': {
                        'status': 'Success',
                        'waybill': 'AWB-RETRY',
                        'refnum': payload['shipments'][0]['order'],
                        'logistic_name': 'Delhivery',
                    },
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.shipping_order_reference = f'ZUHRAAN-{order_id}'
        order.shipping_status = 'Failed'
        db.session.commit()
    add_admin_session(client, admin_id)

    response = client.post(
        f'/admin/orders/{order_id}/ithink/create',
        data={'weight': '0.5', 'length': '10', 'width': '10', 'height': '10'},
    )

    assert response.status_code == 302
    assert create_calls == [f'ZUHRAAN-{order_id}']
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.awb_number == 'AWB-RETRY'
        assert order.shipping_status == 'Success'
        assert order.status == 'processing'


def test_admin_can_refresh_ithink_tracking(client, monkeypatch):
    class FakeIThinkClient:
        def track_awbs(self, awb_numbers):
            assert awb_numbers == ['AWB123']
            return {
                'status_code': 200,
                'data': {
                    'AWB123': {
                        'awb_no': 'AWB123',
                        'logistic': 'Xpressbees',
                        'current_status': 'In Transit',
                        'current_status_code': 'UD',
                    },
                },
            }

    monkeypatch.setitem(app.config, 'ITHINK_ENABLED', True)
    monkeypatch.setattr('routes.admin.IThinkClient', FakeIThinkClient)
    with app.app_context():
        admin_id, order_id = create_fulfillable_order()
        order = db.session.get(Order, order_id)
        order.shipping_order_reference = 'ZUHRAAN-1'
        order.awb_number = 'AWB123'
        db.session.commit()
    add_admin_session(client, admin_id)

    response = client.post(f'/admin/orders/{order_id}/ithink/refresh')

    assert response.status_code == 302
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.shipping_status == 'In Transit'
        assert order.shipping_status_code == 'UD'
        assert order.shipping_provider == 'Xpressbees'
        assert order.status == 'shipped'
