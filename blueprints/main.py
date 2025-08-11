from flask import Blueprint, render_template, request, abort, session, redirect, url_for, flash
from extensions import db
from models import Category, Product, Order, OrderItem
import re
from sqlalchemy import or_, and_  # ← добавь к импортам

bp = Blueprint("main", __name__)

# --- утилиты ---------------------------------------------------------------
def normalize_phone(s: str) -> str:
    """Оставляет только цифры, чтобы +998(90)123-45-67 и 909876543 совпадали по «хвосту»."""
    return re.sub(r"\D+", "", s or "")

def _cart():
    return session.setdefault("cart", {})

def _totals(c):
    items = []
    total = 0.0
    for pid, qty in c.items():
        p = Product.query.get(int(pid))
        if not p:
            continue
        line = p.price * qty
        items.append({"product": p, "qty": qty, "line_total": line})
        total += line
    return items, total

# --- витрина ---------------------------------------------------------------
@bp.route("/")
def home():
    q = request.args.get("q", "").strip()
    cat = request.args.get("cat", "").strip()
    cats = Category.query.order_by(Category.name).all()

    products = Product.query

    if cat:
        products = products.join(Category).filter(Category.slug == cat)

    if q:
        tokens = [t for t in q.split() if t]
        conds = []
        for t in tokens:
            like = f"%{t}%"
            conds.append(
                or_(
                    Product.name.ilike(like),
                    Product.description.ilike(like),
                    Category.name.ilike(like)
                )
            )
        products = products.join(Category, isouter=True).filter(and_(*conds))

    products = products.order_by(Product.name).all()
    return render_template("index.html", categories=cats, products=products, q=q, cat=cat)

@bp.route("/product/<slug>")
def product_detail(slug):
    p = Product.query.filter_by(slug=slug).first()
    if not p:
        abort(404)
    return render_template("product_detail.html", p=p)

# --- корзина ---------------------------------------------------------------
@bp.route("/cart")
def cart_view():
    items, total = _totals(_cart())
    return render_template("cart.html", items=items, total=total)

@bp.route("/cart/add", methods=["POST"])
def cart_add():
    pid = request.form.get("product_id", type=int)
    qty = max(1, request.form.get("qty", type=int, default=1))
    p = Product.query.get(pid)
    if not p:
        flash("Товар не найден", "error")
        return redirect(url_for("main.home"))
    if p.stock < qty:
        flash("Недостаточно на складе", "error")
        return redirect(url_for("main.product_detail", slug=p.slug))
    c = _cart()
    c[str(pid)] = c.get(str(pid), 0) + qty
    session.modified = True
    flash("Товар добавлен в корзину", "ok")
    return redirect(url_for("main.cart_view"))

@bp.route("/cart/update", methods=["POST"])
def cart_update():
    c = _cart()
    for k, v in request.form.items():
        if k.startswith("qty_"):
            pid = k.split("_", 1)[1]
            qty = max(0, int(v or 0))
            if qty == 0 and pid in c:
                del c[pid]
            else:
                c[pid] = qty
    session.modified = True
    return redirect(url_for("main.cart_view"))

# --- оформление заказа -----------------------------------------------------
@bp.route("/checkout", methods=["GET", "POST"])
def checkout():
    c = _cart()
    items, total = _totals(c)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = normalize_phone(request.form.get("phone", ""))
        delivery = request.form.get("delivery_method", "pickup")
        payment = request.form.get("payment_method", "cash")
        address = request.form.get("address", "").strip() if delivery == "delivery" else ""
        comment = request.form.get("comment", "").strip()

        if not items:
            flash("Корзина пуста", "error")
            return redirect(url_for("main.cart_view"))
        if not name or not phone:
            flash("Укажите имя и телефон", "error")
            return render_template(
                "checkout.html",
                items=items,
                total=total,
                delivery_method=delivery,
                payment_method=payment,
                address=address,
                comment=comment,
            )

        o = Order(
            customer_name=name,
            customer_phone=phone,
            total=total,
            delivery_method=delivery,
            payment_method=payment,
            address=address,
            comment=comment,
            status="new",
        )
        db.session.add(o)
        db.session.flush()
        for it in items:
            db.session.add(
                OrderItem(
                    order_id=o.id,
                    product_id=it["product"].id,
                    quantity=it["qty"],
                    price=it["product"].price,
                )
            )
            it["product"].stock = max(0, it["product"].stock - it["qty"])
        db.session.commit()
        session["cart"] = {}
        session["last_order_id"] = o.id
        flash(f"Заказ №{o.id} оформлен", "ok")
        return redirect(url_for("main.order_status", oid=o.id))

    return render_template(
        "checkout.html",
        items=items,
        total=total,
        delivery_method="pickup",
        payment_method="cash",
        address="",
        comment="",
    )

# --- статус и история ------------------------------------------------------
@bp.route("/order/<int:oid>")
def order_status(oid):
    o = Order.query.get_or_404(oid)
    is_mine = session.get("last_order_id") == o.id
    return render_template("order_status.html", order=o, is_mine=is_mine)

@bp.route("/orders", methods=["GET", "POST"])
def orders_history():
    """
    Всегда показываем все заказы (последние сверху).
    Если введён телефон — фильтруем по «хвосту» номера, чтобы работали форматы +998..., 90..., с пробелами и т.д.
    """
    phone = request.values.get("phone", "").strip()
    q = Order.query.order_by(Order.id.desc())
    if phone:
        rows = q.filter(Order.customer_phone.like(f"%{normalize_phone(phone)}")).all()
        if request.method == "POST" and not rows:
            flash("Заказы по этому телефону не найдены", "error")
    else:
        rows = q.all()
    return render_template("orders_history.html", rows=rows, phone=phone)
