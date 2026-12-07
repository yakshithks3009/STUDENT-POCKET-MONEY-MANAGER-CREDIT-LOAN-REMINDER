import os
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "pocket_money.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password TEXT NOT NULL,
            email TEXT DEFAULT ''
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income','expense')),
            category TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            description TEXT DEFAULT '',
            date TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            month TEXT NOT NULL,
            UNIQUE(user_id, month),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            direction TEXT NOT NULL CHECK(direction IN ('lent','borrowed')),
            person TEXT NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            due_date TEXT NOT NULL,
            note TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','settled')),
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def home():
    return redirect(url_for("dashboard" if session.get("user_id") else "login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(username) < 3:
            flash("Username must contain at least 3 characters.", "error")
        elif len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            try:
                with get_db() as conn:
                    conn.execute("INSERT INTO users(username,password,email) VALUES(?,?,?)",
                                 (username, generate_password_hash(password), email))
                flash("Account created successfully. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That username is already registered.", "error")
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    month = date.today().strftime("%Y-%m")
    with get_db() as conn:
        totals = conn.execute("""SELECT
            COALESCE(SUM(CASE WHEN type='income' THEN amount END),0) income,
            COALESCE(SUM(CASE WHEN type='expense' THEN amount END),0) expenses
            FROM transactions WHERE user_id=?""", (uid,)).fetchone()
        recent = conn.execute("SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC,id DESC LIMIT 6", (uid,)).fetchall()
        budget_row = conn.execute("SELECT amount FROM budgets WHERE user_id=? AND month=?", (uid, month)).fetchone()
        month_categories = conn.execute("""SELECT category, SUM(amount) AS total FROM transactions
            WHERE user_id=? AND type='expense' AND substr(date,1,7)=? GROUP BY category ORDER BY total DESC""", (uid, month)).fetchall()
        week_start = date.today() - timedelta(days=6)
        week_rows = conn.execute("""SELECT date, SUM(amount) AS total FROM transactions
            WHERE user_id=? AND type='expense' AND date>=? AND date<=? GROUP BY date""",
            (uid, week_start.isoformat(), date.today().isoformat())).fetchall()
        loan_reminders = conn.execute("""SELECT * FROM loans WHERE user_id=? AND status='open'
            ORDER BY due_date ASC LIMIT 5""", (uid,)).fetchall()
    income, expenses = float(totals["income"]), float(totals["expenses"])
    balance = income - expenses
    budget = float(budget_row["amount"]) if budget_row else 0
    month_expenses = sum(float(row["total"]) for row in month_categories)
    progress = min(month_expenses / budget * 100, 100) if budget else 0
    weekly_map = {row["date"]: float(row["total"]) for row in week_rows}
    weekly_labels = [(week_start + timedelta(days=i)).strftime("%a") for i in range(7)]
    weekly_values = [weekly_map.get((week_start + timedelta(days=i)).isoformat(), 0) for i in range(7)]
    weekly_max = max(weekly_values, default=0) or 1
    category_colors = ['#f5b900', '#ff8b24', '#ef4056', '#287cf0', '#9b59d0', '#36b887']
    category_data = [{"name": row["category"], "total": float(row["total"]), "color": category_colors[i % len(category_colors)]}
                     for i, row in enumerate(month_categories)]
    running = 0.0
    gradient_parts = []
    if month_expenses:
        for item in category_data:
            start = running
            running += item["total"] / month_expenses * 100
            gradient_parts.append(f"{item['color']} {start:.2f}% {running:.2f}%")
    category_gradient = ", ".join(gradient_parts) or "#343434 0% 100%"
    return render_template("dashboard.html", income=income, expenses=expenses,
                           balance=balance, savings=max(balance, 0), recent_transactions=recent,
                           budget=budget, progress=progress, month_expenses=month_expenses,
                           category_data=category_data, category_gradient=category_gradient, weekly_labels=weekly_labels,
                           weekly_values=weekly_values, weekly_max=weekly_max,
                           loan_reminders=loan_reminders,
                           current_date=date.today().strftime("%d %b %Y"))


def transaction_page(kind):
    endpoint = "add_income" if kind == "income" else "add_expense"
    title = "Income" if kind == "income" else "Expense"
    if request.method == "POST":
        amount = request.form.get("amount", type=float)
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        if amount is None or amount <= 0 or not category:
            flash("Enter a valid amount and choose a category.", "error")
        else:
            with get_db() as conn:
                conn.execute("""INSERT INTO transactions(user_id,type,category,amount,description,date)
                    VALUES(?,?,?,?,?,?)""", (session["user_id"], kind, category, amount, description, date.today().isoformat()))
            flash(f"{title} saved successfully.", "success")
            return redirect(url_for("transactions"))
    return render_template("transactions.html", page_type=title, transactions=[])


@app.route("/add_income", methods=["GET", "POST"])
@login_required
def add_income():
    return transaction_page("income")


@app.route("/add_expense", methods=["GET", "POST"])
@login_required
def add_expense():
    return transaction_page("expense")


@app.route("/transactions")
@login_required
def transactions():
    with get_db() as conn:
        records = conn.execute("SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC,id DESC", (session["user_id"],)).fetchall()
    return render_template("transactions.html", page_type="History", transactions=records)


@app.route("/delete_transaction/<int:transaction_id>", methods=["POST"])
@login_required
def delete_transaction(transaction_id):
    with get_db() as conn:
        conn.execute("DELETE FROM transactions WHERE id=? AND user_id=?", (transaction_id, session["user_id"]))
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions"))


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    uid, month = session["user_id"], date.today().strftime("%Y-%m")
    if request.method == "POST":
        amount = request.form.get("amount", type=float)
        if amount is None or amount <= 0:
            flash("Enter a budget greater than zero.", "error")
        else:
            with get_db() as conn:
                conn.execute("""INSERT INTO budgets(user_id,amount,month) VALUES(?,?,?)
                    ON CONFLICT(user_id,month) DO UPDATE SET amount=excluded.amount""", (uid, amount, month))
            flash("Monthly budget saved.", "success")
            return redirect(url_for("budget"))
    with get_db() as conn:
        row = conn.execute("SELECT amount FROM budgets WHERE user_id=? AND month=?", (uid, month)).fetchone()
        spent_row = conn.execute("SELECT COALESCE(SUM(amount),0) total FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=?", (uid, month)).fetchone()
    current_budget = float(row["amount"]) if row else 0
    spent = float(spent_row["total"])
    return render_template("budget.html", current_budget=current_budget, spent=spent,
                           remaining=current_budget-spent, percentage=min(spent/current_budget*100,100) if current_budget else 0,
                           month=month)



@app.route("/loans", methods=["GET", "POST"])
@login_required
def loans():
    uid = session["user_id"]
    if request.method == "POST":
        direction = request.form.get("direction", "lent")
        person = request.form.get("person", "").strip()
        amount = request.form.get("amount", type=float)
        due_date = request.form.get("due_date", "").strip()
        note = request.form.get("note", "").strip()
        if direction not in ("lent", "borrowed") or not person or amount is None or amount <= 0 or not due_date:
            flash("Enter a person, valid amount and due date.", "error")
        else:
            try:
                datetime.strptime(due_date, "%Y-%m-%d")
                with get_db() as conn:
                    conn.execute("""INSERT INTO loans(user_id,direction,person,amount,due_date,note,created_at)
                        VALUES(?,?,?,?,?,?,?)""", (uid, direction, person, amount, due_date, note, date.today().isoformat()))
                flash("Credit / loan reminder saved.", "success")
                return redirect(url_for("loans"))
            except ValueError:
                flash("Choose a valid due date.", "error")
    with get_db() as conn:
        records = conn.execute("SELECT * FROM loans WHERE user_id=? ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, due_date ASC, id DESC", (uid,)).fetchall()
    today = date.today().isoformat()
    return render_template("loans.html", loans=records, today=today)


@app.route("/loans/<int:loan_id>/settle", methods=["POST"])
@login_required
def settle_loan(loan_id):
    with get_db() as conn:
        conn.execute("UPDATE loans SET status='settled' WHERE id=? AND user_id=?", (loan_id, session["user_id"]))
    flash("Loan reminder marked as settled.", "success")
    return redirect(url_for("loans"))


@app.route("/loans/<int:loan_id>/delete", methods=["POST"])
@login_required
def delete_loan(loan_id):
    with get_db() as conn:
        conn.execute("DELETE FROM loans WHERE id=? AND user_id=?", (loan_id, session["user_id"]))
    flash("Loan reminder deleted.", "success")
    return redirect(url_for("loans"))


@app.route("/reports")
@login_required
def reports():
    with get_db() as conn:
        records = conn.execute("""SELECT category,type,SUM(amount) total FROM transactions
            WHERE user_id=? GROUP BY category,type ORDER BY type,category""", (session["user_id"],)).fetchall()
    return render_template("reports.html", records=records)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    uid = session["user_id"]
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip()
            current = request.form.get("current_password", "")
            new = request.form.get("new_password", "")
            confirm = request.form.get("confirm_password", "")
            if len(username) < 3:
                flash("Username must contain at least 3 characters.", "error")
            elif not check_password_hash(user["password"], current) if new else False:
                flash("Current password is incorrect.", "error")
            elif new and (len(new) < 6 or new != confirm):
                flash("New passwords must match and contain at least 6 characters.", "error")
            else:
                try:
                    if new:
                        conn.execute("UPDATE users SET username=?,email=?,password=? WHERE id=?",
                                     (username,email,generate_password_hash(new),uid))
                    else:
                        conn.execute("UPDATE users SET username=?,email=? WHERE id=?", (username,email,uid))
                    session["username"] = username
                    flash("Settings updated.", "success")
                    return redirect(url_for("settings"))
                except sqlite3.IntegrityError:
                    flash("That username is already in use.", "error")
        user = conn.execute("SELECT username,email FROM users WHERE id=?", (uid,)).fetchone()
    return render_template("settings.html", user=user)


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
