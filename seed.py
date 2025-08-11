
from slugify import slugify
from werkzeug.security import generate_password_hash
from extensions import db
from models import Category, Product, User

def seed_data():
    if Category.query.count()==0:
        cats=["Сухие смеси","Кирпич","Инструмент","Крепёж","Изоляция"]
        for c in cats: db.session.add(Category(name=c,slug=slugify(c)))
        db.session.flush()
    if Product.query.count()==0:
        def img(n): return f"/static/img/{n}"
        data=[("Цемент М500 50кг",65000,52000,120,"Сухие смеси",img("cement.svg")),
              ("Штукатурка гипсовая 30кг",75000,60000,80,"Сухие смеси",img("stucco.svg")),
              ("Кирпич керамический",3000,2200,5000,"Кирпич",img("brick.svg")),
              ("Перфоратор 800Вт",950000,780000,10,"Инструмент",img("drill.svg")),
              ("Саморезы 3.5×25 (1000шт)",55000,40000,40,"Крепёж",img("screws.svg")),
              ("Минвата 50мм (плита)",120000,95000,35,"Изоляция",img("wool.svg"))]
        cats={c.name:c for c in Category.query.all()}
        for name,price,cost,stock,cname,image in data:
            c=cats.get(cname)
            db.session.add(Product(name=name,slug=slugify(name),price=price,cost_price=cost,stock=stock,category=c,description=f"{name}. Качественный стройматериал.",image=image))
    if User.query.filter_by(is_admin=True).count()==0:
        db.session.add(User(username="admin",password_hash=generate_password_hash("admin"),is_admin=True))
    db.session.commit()
