
from flask import Flask, render_template
from sqlalchemy import text
from config import Config
from extensions import db
from models import Category, Product, User
from seed import seed_data
from blueprints.main import bp as main_bp
from blueprints.admin import bp as admin_bp
from blueprints.auth import bp as auth_bp

def ensure_columns(app):
    with app.app_context():
        db.create_all()
        cols=db.session.execute(text("PRAGMA table_info('order')")).mappings().all()
        names={c['name'] for c in cols}
        def add_col(n,ddl):
            if n not in names:
                db.session.execute(text(f"ALTER TABLE 'order' ADD COLUMN {n} {ddl};")); db.session.commit(); names.add(n)
        add_col("status","VARCHAR(20) DEFAULT 'new'")
        add_col("delivery_method","VARCHAR(20) DEFAULT 'pickup'")
        add_col("payment_method","VARCHAR(20) DEFAULT 'cash'")
        add_col("address","VARCHAR(255) DEFAULT ''")
        add_col("comment","TEXT DEFAULT ''")
        add_col("admin_note","TEXT DEFAULT ''")
        pcols=db.session.execute(text("PRAGMA table_info('product')")).mappings().all()
        pnames={c['name'] for c in pcols}
        if "image" not in pnames:
            db.session.execute(text("ALTER TABLE 'product' ADD COLUMN image VARCHAR(255) DEFAULT '';")); db.session.commit()

def create_app():
    app=Flask(__name__,static_folder="static",template_folder="templates")
    app.config.from_object(Config); db.init_app(app); ensure_columns(app)

    @app.before_request
    def bootstrap():
        if Category.query.count()==0 or Product.query.count()==0 or User.query.filter_by(is_admin=True).count()==0:
            seed_data()

    app.register_blueprint(main_bp); app.register_blueprint(admin_bp); app.register_blueprint(auth_bp)

    @app.errorhandler(404)
    def not_found(e): return render_template("errors/404.html"),404
    return app

app=create_app()

if __name__=="__main__":
    app.run(host="0.0.0.0",port=80,debug=False)
