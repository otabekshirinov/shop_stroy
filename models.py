
from datetime import datetime
from extensions import db

class User(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    username=db.Column(db.String(80),unique=True,nullable=False)
    password_hash=db.Column(db.String(255),nullable=False)
    is_admin=db.Column(db.Boolean,default=False)

class Category(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(120),nullable=False,unique=True)
    slug=db.Column(db.String(160),nullable=False,unique=True)
    products=db.relationship("Product",backref="category",lazy=True)

class Product(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    name=db.Column(db.String(200),nullable=False)
    slug=db.Column(db.String(220),nullable=False,unique=True)
    price=db.Column(db.Float,nullable=False,default=0.0)
    cost_price=db.Column(db.Float,nullable=False,default=0.0)
    stock=db.Column(db.Integer,nullable=False,default=0)
    description=db.Column(db.Text,default="")
    image=db.Column(db.String(255),default="")
    category_id=db.Column(db.Integer,db.ForeignKey("category.id"))

class Purchase(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    product_id=db.Column(db.Integer,db.ForeignKey("product.id"),nullable=False)
    quantity=db.Column(db.Integer,nullable=False,default=0)
    cost_per_unit=db.Column(db.Float,nullable=False,default=0.0)
    date=db.Column(db.DateTime,default=datetime.utcnow)
    product=db.relationship("Product")

class Expense(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    title=db.Column(db.String(200),nullable=False)
    amount=db.Column(db.Float,nullable=False,default=0.0)
    date=db.Column(db.DateTime,default=datetime.utcnow)
    note=db.Column(db.Text,default="")

class Order(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    customer_name=db.Column(db.String(150),default="")
    customer_phone=db.Column(db.String(50),default="")
    date=db.Column(db.DateTime,default=datetime.utcnow)
    total=db.Column(db.Float,nullable=False,default=0.0)
    status=db.Column(db.String(20),default="new")
    delivery_method=db.Column(db.String(20),default="pickup")
    payment_method=db.Column(db.String(20),default="cash")
    address=db.Column(db.String(255),default="")
    comment=db.Column(db.Text,default="")
    admin_note=db.Column(db.Text,default="")
    items=db.relationship("OrderItem",backref="order",lazy=True,cascade="all, delete-orphan")

class OrderItem(db.Model):
    __tablename__="order_item"
    id=db.Column(db.Integer,primary_key=True)
    order_id=db.Column(db.Integer,db.ForeignKey("order.id"),nullable=False)
    product_id=db.Column(db.Integer,db.ForeignKey("product.id"),nullable=False)
    quantity=db.Column(db.Integer,nullable=False,default=1)
    price=db.Column(db.Float,nullable=False,default=0.0)
    product=db.relationship("Product")
