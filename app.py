import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "reloved-local-development-key")
app.config["DATABASE"] = os.path.join(app.instance_path, "reloved.sqlite3")
os.makedirs(app.instance_path, exist_ok=True)

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        seller_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        size TEXT NOT NULL,
        condition TEXT NOT NULL,
        price REAL NOT NULL,
        image TEXT NOT NULL,
        status TEXT DEFAULT 'available',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(seller_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS saved (
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        PRIMARY KEY(user_id, product_id),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        buyer_id INTEGER NOT NULL,
        total REAL NOT NULL,
        status TEXT DEFAULT 'Confirmed',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(buyer_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY(order_id) REFERENCES orders(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    );
    """)
    count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        demo = db.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                          ("ReLoved Studio", "studio@reloved.local", generate_password_hash("demo123"))).lastrowid
        samples = [
            ("Vintage denim jacket", "A timeless relaxed-fit denim jacket, ready for another chapter.", "Clothing", "M", "Very good", 1850, "https://images.unsplash.com/photo-1543076447-215ad9ba6923?auto=format&fit=crop&w=900&q=85"),
            ("Everyday canvas tote", "Minimal canvas tote with plenty of room for daily essentials.", "Accessories", "One size", "Like new", 650, "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=900&q=85"),
            ("Soft knit cardigan", "Cozy neutral knit cardigan with a soft texture.", "Clothing", "L", "Good", 1250, "https://images.unsplash.com/photo-1576566588028-4147f3842f27?auto=format&fit=crop&w=900&q=85"),
            ("Classic shoulder bag", "A compact everyday bag in a versatile earthy shade.", "Accessories", "One size", "Very good", 1450, "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=85"),
            ("Retro running sneakers", "Comfortable retro-inspired sneakers with plenty of life left.", "Shoes", "39", "Good", 2200, "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=85"),
            ("Minimal linen shirt", "Breathable linen-blend shirt for effortless everyday styling.", "Clothing", "S", "Like new", 1100, "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?auto=format&fit=crop&w=900&q=85"),
            ("Statement sunglasses", "Pre-loved statement frames in excellent condition.", "Accessories", "One size", "Very good", 900, "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=900&q=85"),
            ("Weekend crossbody", "Lightweight crossbody bag for hands-free days.", "Accessories", "One size", "Good", 1350, "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=900&q=85")
        ]
        db.executemany("""INSERT INTO products(seller_id,title,description,category,size,condition,price,image)
                          VALUES(?,?,?,?,?,?,?,?)""", [(demo, *p) for p in samples])
    db.commit()

@app.before_request
def ensure_database():
    init_db()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "info")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def global_data():
    count = 0
    if session.get("user_id"):
        count = len(session.get("bag", []))
    return {"bag_count": count, "current_user": session.get("user_name")}

@app.route("/")
def home():
    db = get_db()
    products = db.execute("SELECT products.*, users.name AS seller FROM products JOIN users ON users.id=products.seller_id WHERE status='available' ORDER BY products.created_at DESC LIMIT 8").fetchall()
    return render_template("home.html", products=products)

@app.route("/shop")
def shop():
    db = get_db()
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    condition = request.args.get("condition", "")
    sql = "SELECT products.*, users.name AS seller FROM products JOIN users ON users.id=products.seller_id WHERE status='available'"
    args = []
    if q:
        sql += " AND (title LIKE ? OR description LIKE ?)"
        args.extend([f"%{q}%", f"%{q}%"])
    if category:
        sql += " AND category=?"
        args.append(category)
    if condition:
        sql += " AND condition=?"
        args.append(condition)
    sql += " ORDER BY created_at DESC"
    products = db.execute(sql, args).fetchall()
    return render_template("shop.html", products=products, q=q, category=category, condition=condition)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = get_db().execute("SELECT products.*, users.name AS seller FROM products JOIN users ON users.id=products.seller_id WHERE products.id=?", (product_id,)).fetchone()
    if not product:
        flash("That item could not be found.", "error")
        return redirect(url_for("shop"))
    saved = False
    if session.get("user_id"):
        saved = bool(get_db().execute("SELECT 1 FROM saved WHERE user_id=? AND product_id=?", (session["user_id"], product_id)).fetchone())
    return render_template("product.html", product=product, saved=saved)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email, and a password with at least 6 characters.", "error")
        else:
            try:
                db = get_db()
                user_id = db.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                                     (name, email, generate_password_hash(password))).lastrowid
                db.commit()
                session["user_id"] = user_id
                session["user_name"] = name
                session["bag"] = []
                flash("Welcome to your new ReLoved account!", "success")
                return redirect(url_for("shop"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session.setdefault("bag", [])
            flash("You are signed in. Happy thrifting!", "success")
            return redirect(request.args.get("next") or url_for("shop"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))

@app.route("/save/<int:product_id>", methods=["POST"])
@login_required
def save_item(product_id):
    db = get_db()
    exists = db.execute("SELECT 1 FROM saved WHERE user_id=? AND product_id=?", (session["user_id"], product_id)).fetchone()
    if exists:
        db.execute("DELETE FROM saved WHERE user_id=? AND product_id=?", (session["user_id"], product_id))
        flash("Removed from your saved pieces.", "info")
    else:
        db.execute("INSERT OR IGNORE INTO saved(user_id,product_id) VALUES(?,?)", (session["user_id"], product_id))
        flash("Saved for later.", "success")
    db.commit()
    return redirect(request.referrer or url_for("shop"))

@app.route("/saved")
@login_required
def saved_items():
    products = get_db().execute("SELECT products.* FROM products JOIN saved ON saved.product_id=products.id WHERE saved.user_id=? ORDER BY saved.rowid DESC", (session["user_id"],)).fetchall()
    return render_template("saved.html", products=products)

@app.route("/bag")
@login_required
def bag():
    ids = session.get("bag", [])
    products = []
    if ids:
        placeholders = ",".join("?" for _ in ids)
        products = get_db().execute(f"SELECT * FROM products WHERE id IN ({placeholders}) AND status='available'", ids).fetchall()
    total = sum(item["price"] for item in products)
    return render_template("bag.html", products=products, total=total)

@app.route("/bag/add/<int:product_id>", methods=["POST"])
@login_required
def add_to_bag(product_id):
    product = get_db().execute("SELECT id FROM products WHERE id=? AND status='available'", (product_id,)).fetchone()
    if product:
        bag_items = session.get("bag", [])
        if product_id not in bag_items:
            bag_items.append(product_id)
            session["bag"] = bag_items
            flash("Added to your bag.", "success")
        else:
            flash("This piece is already in your bag.", "info")
    return redirect(request.referrer or url_for("bag"))

@app.route("/bag/remove/<int:product_id>", methods=["POST"])
@login_required
def remove_from_bag(product_id):
    session["bag"] = [item for item in session.get("bag", []) if item != product_id]
    flash("Item removed from your bag.", "info")
    return redirect(url_for("bag"))

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    ids = session.get("bag", [])
    if not ids:
        flash("Your bag is empty.", "info")
        return redirect(url_for("shop"))
    db = get_db()
    placeholders = ",".join("?" for _ in ids)
    products = db.execute(f"SELECT * FROM products WHERE id IN ({placeholders}) AND status='available'", ids).fetchall()
    if not products:
        session["bag"] = []
        flash("Those items are no longer available.", "error")
        return redirect(url_for("bag"))
    total = sum(p["price"] for p in products)
    order_id = db.execute("INSERT INTO orders(buyer_id,total) VALUES(?,?)", (session["user_id"], total)).lastrowid
    for p in products:
        db.execute("INSERT INTO order_items(order_id,product_id,title,price) VALUES(?,?,?,?)", (order_id, p["id"], p["title"], p["price"]))
        db.execute("UPDATE products SET status='sold' WHERE id=?", (p["id"],))
    db.commit()
    session["bag"] = []
    flash(f"Order #{order_id} placed successfully. This demo uses cash-on-delivery simulation.", "success")
    return redirect(url_for("orders"))

@app.route("/orders")
@login_required
def orders():
    rows = get_db().execute("SELECT * FROM orders WHERE buyer_id=? ORDER BY created_at DESC", (session["user_id"],)).fetchall()
    details = {}
    for order in rows:
        details[order["id"]] = get_db().execute("SELECT * FROM order_items WHERE order_id=?", (order["id"],)).fetchall()
    return render_template("orders.html", orders=rows, details=details)

@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    if request.method == "POST":
        fields = [request.form.get(x, "").strip() for x in ["title", "description", "category", "size", "condition", "image"]]
        price = request.form.get("price", "0")
        try:
            price = float(price)
        except ValueError:
            price = 0
        if not all(fields) or price <= 0:
            flash("Please complete every field and enter a price above zero.", "error")
        else:
            db = get_db()
            db.execute("""INSERT INTO products(seller_id,title,description,category,size,condition,price,image)
                          VALUES(?,?,?,?,?,?,?,?)""", (session["user_id"], fields[0], fields[1], fields[2], fields[3], fields[4], price, fields[5]))
            db.commit()
            flash("Your piece is now listed in the shop.", "success")
            return redirect(url_for("dashboard"))
    return render_template("sell.html")

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    listings = db.execute("SELECT * FROM products WHERE seller_id=? ORDER BY created_at DESC", (session["user_id"],)).fetchall()
    sold = sum(1 for p in listings if p["status"] == "sold")
    active = sum(1 for p in listings if p["status"] == "available")
    return render_template("dashboard.html", listings=listings, sold=sold, active=active)

@app.route("/listing/delete/<int:product_id>", methods=["POST"])
@login_required
def delete_listing(product_id):
    db = get_db()
    db.execute("DELETE FROM saved WHERE product_id=?", (product_id,))
    db.execute("DELETE FROM products WHERE id=? AND seller_id=? AND status='available'", (product_id, session["user_id"]))
    db.commit()
    flash("Your listing was removed.", "info")
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    app.run(debug=True)
