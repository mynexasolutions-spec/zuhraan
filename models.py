from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timezone

db = SQLAlchemy()


def utcnow_naive():
    """Return naive UTC for compatibility with the existing database columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=True) # Added for personalized narrative
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user') # 'admin' or 'user'
    
    # Saved Address Fields
    phone = db.Column(db.String(20))
    address_line1 = db.Column(db.String(255))
    address_line2 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    pincode = db.Column(db.String(20))
    country = db.Column(db.String(100), default='India')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=True)
    image = db.Column(db.String(255), nullable=True) # Category cover image/Cloudinary URL
    image_pub_id = db.Column(db.String(255), nullable=True)
    products = db.relationship('Product', backref='category', lazy=True)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    slug = db.Column(db.String(150), unique=True, nullable=True) # SEO Friendly URL
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)
    
    short_description = db.Column(db.Text)
    full_description = db.Column(db.Text)
    
    # Fragrance specific notes
    top_notes = db.Column(db.String(255))
    middle_notes = db.Column(db.String(255))
    base_notes = db.Column(db.String(255))
    
    # Stats
    longevity = db.Column(db.String(50)) # e.g. "Long Lasting", "Moderate"
    projection = db.Column(db.String(50)) # e.g. "Strong", "Intimate"

    # Per-product controls for optional product information.
    show_top_notes = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    show_middle_notes = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    show_base_notes = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    show_longevity = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    show_projection = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    variants_enabled = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    
    # Images - Store multiple image paths as a JSON or comma-separated string
    images = db.Column(db.Text) 
    image_pub_ids = db.Column(db.Text) # Comma-separated public ids for bulk delete
    
    # Special tag for homepage features: 'best_seller', 'new_arrival', 'featured'
    tag = db.Column(db.String(50), nullable=True)
    # Rank 1-4 controls order in Crown Jewels; only meaningful when tag='best_seller'
    best_seller_rank = db.Column(db.Integer, nullable=True)
    
    variants = db.relationship('ProductVariant', backref='product', lazy=True, cascade="all, delete-orphan")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ProductVariant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    size = db.Column(db.String(20)) # "50ml" or "100ml"
    price = db.Column(db.Float, nullable=False) # This is the current/sale price
    original_price = db.Column(db.Float) # The MSRP/Original price for sale comparison
    stock_quantity = db.Column(db.Integer, default=0)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) # Null for guest orders
    customer_name = db.Column(db.String(100))
    customer_email = db.Column(db.String(120))
    customer_phone = db.Column(db.String(20))
    
    # --- Granular Address Fields ---
    shipping_address = db.Column(db.Text)           # kept for legacy data
    address_line1 = db.Column(db.String(255))       # House/Flat no., Street
    address_line2 = db.Column(db.String(255))       # Landmark, Area (optional)
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    pincode = db.Column(db.String(20))
    country = db.Column(db.String(100), default='India')

    status = db.Column(db.String(50), default='pending') # pending, processing, shipped, delivered, cancelled
    total_amount = db.Column(db.Float, nullable=False)
    shipping_charges = db.Column(db.Float, default=0.0)
    
    payment_status = db.Column(db.String(50), default='unpaid') # unpaid, paid
    payment_method = db.Column(db.String(50))
    checkout_token = db.Column(db.String(128), unique=True, nullable=True)
    razorpay_order_id = db.Column(db.String(100), unique=True)
    razorpay_payment_id = db.Column(db.String(100), unique=True)
    gokwik_transaction_id = db.Column(db.String(150), unique=True)
    shipping_provider = db.Column(db.String(100))
    awb_number = db.Column(db.String(150))
    shipping_order_reference = db.Column(db.String(150), unique=True)
    shipping_status = db.Column(db.String(100))
    shipping_status_code = db.Column(db.String(30))
    shipping_tracking_url = db.Column(db.String(500))
    shipping_tracking_updated_at = db.Column(db.DateTime)
    coupon_id = db.Column(db.Integer, db.ForeignKey('coupon.id'), nullable=True) # To safely increment usage
    
    items = db.relationship('OrderItem', backref='order', lazy=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class GoKwikCheckoutSession(db.Model):
    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    cart_data = db.Column(db.Text, nullable=False)
    customer_data = db.Column(db.Text, nullable=False, default='{}')
    coupon_code = db.Column(db.String(50), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    failure_reason = db.Column(db.String(500), nullable=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=True, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow_naive)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow_naive, onupdate=utcnow_naive)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variant.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price_at_time = db.Column(db.Float, nullable=False) # Snapshot price

    variant = db.relationship('ProductVariant')

class Setting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(50), unique=True, nullable=False)
    value = db.Column(db.Text)

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) # Guest reviews allow
    customer_name = db.Column(db.String(100), nullable=False)
    rating = db.Column(db.Integer, nullable=False) # 1-5
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_approved = db.Column(db.Boolean, default=True) # Auto-approve for now, can be changed

    product = db.relationship('Product', backref=db.backref('reviews', lazy=True, cascade="all, delete-orphan"))

class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=True)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Coupon(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)           # e.g. "SAVE20"
    discount_type = db.Column(db.String(10), nullable=False, default='percent')  # 'percent' or 'fixed'
    discount_value = db.Column(db.Float, nullable=False)                   # 20 (= 20% or ₹20)
    min_order_amount = db.Column(db.Float, default=0.0)                    # minimum cart value
    max_uses = db.Column(db.Integer, nullable=True)                        # null = unlimited
    used_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class OfferBanner(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    image = db.Column(db.String(255), nullable=False)
    image_pub_id = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class BlogPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    excerpt = db.Column(db.String(500))
    content = db.Column(db.Text, nullable=False, default='') # Sanitized HTML
    category = db.Column(db.String(60))
    author = db.Column(db.String(100))
    cover_image = db.Column(db.String(500))
    cover_image_pub_id = db.Column(db.String(255))
    cover_image_alt = db.Column(db.String(200))
    seo_title = db.Column(db.String(200))
    seo_description = db.Column(db.String(300))
    focus_keyword = db.Column(db.String(150))
    tags = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default='draft') # 'draft' or 'published'
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow_naive)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow_naive, onupdate=utcnow_naive)
    highlight_word = db.Column(db.String(60)) # Highlighted in the title; '-' disables it
    takeaway = db.Column(db.String(600)) # Plain text shown in the "Key Takeaway" card
    related_ids = db.Column(db.String(100)) # Comma separated post ids; empty means automatic

class AboutPage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    page_title = db.Column(db.String(200), default='About Zuhraan')
    intro_text = db.Column(db.Text)
    story_heading = db.Column(db.String(200), default='Our Story')
    story_content = db.Column(db.Text)
    collection_heading = db.Column(db.String(200), default='Our Collection')
    collection_subheading = db.Column(db.String(200), default='Diverse Fragrance Portfolio')
    collection_description = db.Column(db.Text)
    collection_items = db.Column(db.Text)  # JSON array of items
    commitment_heading = db.Column(db.String(200), default='Our Commitment')
    commitment_content = db.Column(db.Text)
    values_heading = db.Column(db.String(200), default='Our Values')
    values_items = db.Column(db.Text)  # JSON array of items
    legacy_heading = db.Column(db.String(200), default='Legacy')
    legacy_content = db.Column(db.Text)
    # Images
    home_about_image = db.Column(db.String(255), nullable=True)
    home_about_image_pub_id = db.Column(db.String(255), nullable=True)
    hero_image = db.Column(db.String(255), nullable=True)
    hero_image_pub_id = db.Column(db.String(255), nullable=True)
    story_image = db.Column(db.String(255), nullable=True)
    story_image_pub_id = db.Column(db.String(255), nullable=True)
    collection_image = db.Column(db.String(255), nullable=True)
    collection_image_pub_id = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

import cloudinary.uploader
from sqlalchemy import event

def auto_delete_category_image(mapper, connection, target):
    if target.image_pub_id:
        try: cloudinary.uploader.destroy(target.image_pub_id)
        except: pass

def auto_delete_product_images(mapper, connection, target):
    if target.image_pub_ids:
        pub_ids = target.image_pub_ids.split(',')
        for pid in pub_ids:
            if pid:
                try: cloudinary.uploader.destroy(pid)
                except: pass

def auto_delete_offer_image(mapper, connection, target):
    if target.image_pub_id:
        try: cloudinary.uploader.destroy(target.image_pub_id)
        except: pass

def auto_delete_about_image(mapper, connection, target):
    for field in ['home_about_image_pub_id', 'hero_image_pub_id', 'story_image_pub_id', 'collection_image_pub_id']:
        pub_id = getattr(target, field)
        if pub_id:
            try: cloudinary.uploader.destroy(pub_id)
            except: pass

event.listen(Category, 'after_delete', auto_delete_category_image)
event.listen(Product, 'after_delete', auto_delete_product_images)
event.listen(OfferBanner, 'after_delete', auto_delete_offer_image)
event.listen(AboutPage, 'after_delete', auto_delete_about_image)
