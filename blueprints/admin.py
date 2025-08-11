
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, send_file
from datetime import datetime, timedelta
from sqlalchemy import text
from io import BytesIO
from openpyxl import Workbook
from slugify import slugify
from extensions import db
from models import Product, Category, Purchase, Expense, Order
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import FormulaRule

bp=Blueprint("admin",__name__,url_prefix="/admin")

def admin_required(view):
    from functools import wraps
    @wraps(view)
    def wrapper(*args,**kwargs):
        if not session.get("is_admin"):
            flash("Нужна авторизация администратора","error")
            return redirect(url_for("auth.login",next=request.path))
        return view(*args,**kwargs)
    return wrapper

@bp.route("/")
def dashboard():
    prod_count=Product.query.count(); cat_count=Category.query.count()
    orders=db.session.execute(text('SELECT COUNT(*) as cnt, COALESCE(SUM(total),0) as total FROM "order"')).mappings().first()
    return render_template("admin/dashboard.html",prod_count=prod_count,cat_count=cat_count,orders_cnt=orders["cnt"],orders_sum=orders["total"])

@bp.route("/orders")
@admin_required
def orders():
    status = request.args.get("status", "").strip()
    q = Order.query.order_by(Order.id.desc())
    if status:
        q = q.filter(Order.status == status)
    rows = q.all()
    return render_template("admin/orders.html", rows=rows, status=status)

@bp.route("/orders/<int:oid>")
def order_detail(oid):
    o=Order.query.get_or_404(oid); return render_template("admin/order_detail.html",o=o)

@bp.route("/orders/<int:oid>/status",methods=["POST"])
def order_set_status(oid):
    o=Order.query.get_or_404(oid); new=request.form.get("status"); note=request.form.get("admin_note","").strip()
    if new in {"new","accepted","delivered","cancelled"}: o.status=new
    if note: o.admin_note=note
    db.session.commit(); flash(f"Статус заказа №{o.id} → {o.status}","ok"); return redirect(url_for("admin.order_detail",oid=o.id))

@bp.route("/categories",methods=["GET","POST"])
def categories():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        if name: db.session.add(Category(name=name,slug=slugify(name))); db.session.commit(); flash("Категория добавлена","ok")
        return redirect(url_for("admin.categories"))
    rows=Category.query.order_by(Category.name).all(); return render_template("admin/categories.html",rows=rows)

@bp.route("/categories/<int:cid>/update",methods=["POST"])
def category_update(cid):
    row=Category.query.get_or_404(cid); name=request.form.get("name","").strip(); slug=request.form.get("slug","").strip() or slugify(name or row.name)
    if name: row.name=name; row.slug=slug; db.session.commit(); flash("Категория обновлена","ok"); return redirect(url_for("admin.categories"))

@bp.route("/categories/<int:cid>/delete",methods=["POST"])
def category_delete(cid):
    row=Category.query.get_or_404(cid)
    if row.products: flash("Нельзя удалить категорию с товарами","error")
    else: db.session.delete(row); db.session.commit(); flash("Категория удалена","ok")
    return redirect(url_for("admin.categories"))

@bp.route("/products",methods=["GET","POST"])
def products():
    cats=Category.query.order_by(Category.name).all()
    if request.method=="POST":
        name=request.form.get("name","").strip(); price=request.form.get("price",type=float,default=0.0)
        cost=request.form.get("cost_price",type=float,default=0.0); stock=request.form.get("stock",type=int,default=0)
        cat_id=request.form.get("category_id",type=int); desc=request.form.get("description",""); image=request.form.get("image","").strip()
        if name: db.session.add(Product(name=name,slug=slugify(name),price=price,cost_price=cost,stock=stock,category_id=cat_id or None,description=desc,image=image)); db.session.commit(); flash("Товар добавлен","ok")
        return redirect(url_for("admin.products"))
    rows=Product.query.order_by(Product.id.desc()).all(); return render_template("admin/products.html",rows=rows,cats=cats)

@bp.route("/products/<int:pid>/update",methods=["POST"])
def product_update(pid):
    p=Product.query.get_or_404(pid)
    p.name=request.form.get("name",p.name).strip(); p.slug=(request.form.get("slug",p.slug).strip() or p.slug)
    p.price=request.form.get("price",type=float,default=p.price); p.cost_price=request.form.get("cost_price",type=float,default=p.cost_price)
    p.stock=request.form.get("stock",type=int,default=p.stock); p.category_id=request.form.get("category_id",type=int) or None
    p.description=request.form.get("description",p.description); p.image=request.form.get("image",p.image).strip()
    db.session.commit(); flash("Товар обновлён","ok"); return redirect(url_for("admin.products"))

@bp.route("/products/<int:pid>/delete",methods=["POST"])
def product_delete(pid):
    p=Product.query.get_or_404(pid); db.session.delete(p); db.session.commit(); flash("Товар удалён","ok"); return redirect(url_for("admin.products"))

@bp.route("/purchases",methods=["GET","POST"])
def purchases():
    from models import Purchase, Product
    prods=Product.query.order_by(Product.name).all()
    if request.method=="POST":
        product_id=request.form.get("product_id",type=int); quantity=request.form.get("quantity",type=int,default=0)
        cost=request.form.get("cost_per_unit",type=float,default=0.0); date=request.form.get("date") or None
        dt=datetime.fromisoformat(date) if date else datetime.utcnow()
        if product_id and quantity>0:
            pr=Purchase(product_id=product_id,quantity=quantity,cost_per_unit=cost,date=dt); db.session.add(pr); prod=Product.query.get(product_id)
            if prod: prod.stock+=quantity; 
            if prod and cost>0: prod.cost_price=cost
            db.session.commit(); flash("Закупка добавлена, склад обновлён","ok")
        return redirect(url_for("admin.purchases"))
    rows=Purchase.query.order_by(Purchase.id.desc()).all(); return render_template("admin/purchases.html",rows=rows,prods=prods)

@bp.route("/expenses",methods=["GET","POST"])
def expenses():
    from models import Expense
    if request.method=="POST":
        title=request.form.get("title","").strip(); amount=request.form.get("amount",type=float,default=0.0); date=request.form.get("date") or None; note=request.form.get("note","")
        dt=datetime.fromisoformat(date) if date else datetime.utcnow()
        if title and amount: db.session.add(Expense(title=title,amount=amount,date=dt,note=note)); db.session.commit(); flash("Расход добавлен","ok")
        return redirect(url_for("admin.expenses"))
    rows=Expense.query.order_by(Expense.id.desc()).all(); return render_template("admin/expenses.html",rows=rows)

@bp.route("/reports")
def reports():
    month=request.args.get("month") or f"{datetime.utcnow().year}-{datetime.utcnow().month:02d}"
    sales=db.session.execute(text("""SELECT COALESCE(SUM(oi.quantity*oi.price),0) income, COALESCE(SUM(oi.quantity),0) units
                                     FROM order_item oi JOIN "order" o ON o.id=oi.order_id
                                     WHERE strftime('%Y-%m',o.date)=:month"""),{"month":month}).mappings().first()
    cogs=db.session.execute(text("""SELECT COALESCE(SUM(oi.quantity*p.cost_price),0) cogs FROM order_item oi 
                                     JOIN product p ON p.id=oi.product_id JOIN "order" o ON o.id=oi.order_id
                                     WHERE strftime('%Y-%m',o.date)=:month"""),{"month":month}).mappings().first()["cogs"]
    expenses=db.session.execute(text("""SELECT COALESCE(SUM(amount),0) total FROM expense WHERE strftime('%Y-%m',date)=:month"""),{"month":month}).mappings().first()["total"]
    income=sales["income"]; units=sales["units"]; profit=income-(cogs+expenses)
    top=db.session.execute(text("""SELECT p.name, SUM(oi.quantity) qty, SUM(oi.quantity*oi.price) revenue FROM order_item oi 
                                  JOIN product p ON p.id=oi.product_id JOIN "order" o ON o.id=oi.order_id
                                  WHERE strftime('%Y-%m',o.date)=:month GROUP BY p.name ORDER BY revenue DESC LIMIT 10"""),{"month":month}).mappings().all()
    return render_template("admin/reports.html",month=month,income=income,cogs=cogs,expenses=expenses,profit=profit,units=units,top=top)

@bp.route("/analytics")
def analytics():
    today=datetime.utcnow().date(); start=today-timedelta(days=29)
    sales=db.session.execute(text("""SELECT DATE(date) d, COALESCE(SUM(total),0) revenue, COUNT(*) orders FROM "order"
                                     WHERE DATE(date) BETWEEN :s AND :e GROUP BY DATE(date) ORDER BY DATE(date)"""),{"s":str(start),"e":str(today)}).mappings().all()
    idx={r["d"]:r for r in sales}; days=[]; revenue=[]; orders=[]
    for i in range(30):
        d=(start+timedelta(days=i)).isoformat(); days.append(d)
        revenue.append(float(idx.get(d,{"revenue":0}).get("revenue",0) if d in idx else 0))
        orders.append(int(idx.get(d,{"orders":0}).get("orders",0) if d in idx else 0))
    top=db.session.execute(text("""SELECT p.name, SUM(oi.quantity) qty, SUM(oi.quantity*oi.price) revenue FROM order_item oi 
                                  JOIN product p ON p.id=oi.product_id JOIN "order" o ON o.id=oi.order_id
                                  WHERE DATE(o.date) BETWEEN :s AND :e GROUP BY p.name ORDER BY revenue DESC LIMIT 10"""),{"s":str(start),"e":str(today)}).mappings().all()
    return render_template("admin/analytics.html",days=days,revenue=revenue,orders=orders,top=top,start=str(start),end=str(today))

@bp.route("/export/orders.xlsx")
@admin_required
def export_orders_xlsx():
    # Дату форматируем сразу в SQL, чтобы она была строкой
    q = """
        SELECT
            o.id,
            strftime('%Y-%m-%d %H:%M', o.date) AS date_fmt,
            o.customer_name,
            o.customer_phone,
            o.status,
            o.delivery_method,
            o.payment_method,
            o.total,
            oi.product_id,
            oi.quantity,
            oi.price
        FROM "order" o
        LEFT JOIN order_item oi ON o.id = oi.order_id
        ORDER BY o.id
    """
    rows = db.session.execute(text(q)).all()

    wb = Workbook()

    # ---------- Лист 1: Свод по заказам ----------
    ws = wb.active
    ws.title = "Заказы (свод)"
    headers = ["ID заказа","Дата","Клиент","Телефон","Статус","Получение","Оплата","Итого"]
    ws.append(headers)

    # Сводим уникальные заказы (без дублирования строк из-за позиций)
    seen = {}
    for r in rows:
        oid = r[0]
        if oid not in seen:
            seen[oid] = (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7])

    for v in seen.values():
        ws.append(list(v))

    # Стили: шапка
    header_fill = PatternFill("solid", fgColor="2563EB")  # синий
    header_font = Font(bold=True, color="FFFFFF")
    thin = Side(style="thin", color="D1D5DB")
    border = Border(top=thin, left=thin, right=thin, bottom=thin)

    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    # Стили: данные
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
        for idx, cell in enumerate(row, start=1):
            cell.border = border
            if idx == 2:  # дата
                cell.alignment = Alignment(horizontal="left")
            elif idx in (1, 8):  # ID, Итого
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(horizontal="left")

    # Форматы чисел
    for cell in ws["H"][1:]:  # колонка Итого (без заголовка)
        cell.number_format = '# ##0'  # формат суммы

    # Ширины колонок
    widths = [10, 18, 28, 16, 14, 14, 14, 14]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Фиксируем шапку и включаем автофильтр
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    # Условное форматирование для статусов (E колонка)
    last_row = ws.max_row
    # accepted → зелёный
    ws.conditional_formatting.add(
        f"E2:E{last_row}",
        FormulaRule(
            formula=[f'EXACT($E2,"accepted")'],
            stopIfTrue=True,
            fill=PatternFill("solid", fgColor="DCFCE7")
        ),
    )
    # delivered → жёлтый
    ws.conditional_formatting.add(
        f"E2:E{last_row}",
        FormulaRule(
            formula=[f'EXACT($E2,"delivered")'],
            stopIfTrue=True,
            fill=PatternFill("solid", fgColor="FEF9C3")
        ),
    )
    # cancelled → красный
    ws.conditional_formatting.add(
        f"E2:E{last_row}",
        FormulaRule(
            formula=[f'EXACT($E2,"cancelled")'],
            stopIfTrue=True,
            fill=PatternFill("solid", fgColor="FEE2E2")
        ),
    )

    # Итоговая строка по выручке
    total_row = ws.max_row + 1
    ws.cell(row=total_row, column=7, value="ИТОГО:").font = Font(bold=True)
    ws.cell(row=total_row, column=8, value=f"=SUM(H2:H{last_row})").number_format = '# ##0'
    for c in (7, 8):
        ws.cell(row=total_row, column=c).border = border

    # ---------- Лист 2: Позиции заказов ----------
    ws2 = wb.create_sheet("Позиции")
    headers2 = ["ID заказа","ID товара","Кол-во","Цена","Сумма"]
    ws2.append(headers2)
    for r in rows:
        if r[8] is not None:
            ws2.append([r[0], r[8], r[9], r[10], (r[9] or 0) * (r[10] or 0)])

    # Стили для листа позиций
    for c in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, min_col=1, max_col=len(headers2)):
        for idx, cell in enumerate(row, start=1):
            cell.border = border
            if idx in (3, 4, 5):  # числа
                cell.alignment = Alignment(horizontal="right")
                cell.number_format = '# ##0'
            else:
                cell.alignment = Alignment(horizontal="left")

    # ширины, фильтр, заморозка
    widths2 = [10, 12, 10, 12, 14]
    for i, w in enumerate(widths2, start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "A2"
    ws2.auto_filter.ref = ws2.dimensions

    # итого по сумме
    last_row2 = ws2.max_row
    if last_row2 >= 2:
        ws2.cell(row=last_row2 + 1, column=4, value="ИТОГО:").font = Font(bold=True)
        ws2.cell(row=last_row2 + 1, column=5, value=f"=SUM(E2:E{last_row2})").number_format = '# ##0'

    # ---------- отправляем файл ----------
    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return send_file(
        bio,
        as_attachment=True,
        download_name="orders.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
