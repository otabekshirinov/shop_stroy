
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from models import User

bp=Blueprint("auth",__name__,url_prefix="/auth")

@bp.route("/login",methods=["GET","POST"])
def login():
    next_url=request.args.get("next") or url_for("admin.dashboard")
    if request.method=="POST":
        username=request.form.get("username","").strip(); password=request.form.get("password","").strip()
        u=User.query.filter_by(username=username).first()
        if u and check_password_hash(u.password_hash,password) and u.is_admin:
            session["is_admin"]=True; session["username"]=u.username; flash("Добро пожаловать, админ!","ok"); return redirect(next_url)
        flash("Неверные учетные данные","error")
    return render_template("auth/login.html",next_url=next_url)

@bp.route("/logout")
def logout():
    session.clear(); flash("Вы вышли из админ-панели","ok"); return redirect(url_for("main.home"))
