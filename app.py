from flask import Flask, render_template, request, session, redirect
import qrcode
import os
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secretkey123"

os.makedirs("static", exist_ok=True)

# ================= DATABASE =================

conn = sqlite3.connect("attendees.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS attendees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    ticket TEXT UNIQUE,
    status TEXT,
    time TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT
)
""")

cursor.execute("""
INSERT OR IGNORE INTO users (username, password, role)
VALUES ('admin', 'admin123', 'SUPER_ADMIN')
""")

conn.commit()

# ================= LOGIN =================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )

        user = cursor.fetchone()

        if user:

            session["user"] = user[1]
            session["role"] = user[3]

            return redirect("/dashboard")

        return "Invalid credentials"

    return render_template("login.html")

# ================= LOGOUT =================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")

# ================= HOME =================

@app.route("/")
def home():

    if "user" not in session:
        return redirect("/login")

    return render_template("index.html")

# ================= GENERATE QR =================

@app.route("/generate", methods=["POST"])
def generate():

    if "user" not in session:
        return redirect("/login")

    name = request.form.get("name")
    ticket = request.form.get("ticket")

    if not name or not ticket:
        return render_template(
            "index.html",
            error="Fill all fields"
        )

    img = qrcode.make(ticket)

    filename = f"{ticket}.png"

    path = os.path.join("static", filename)

    img.save(path)

    try:

        cursor.execute(
            """
            INSERT INTO attendees
            (name, ticket, status, time)
            VALUES (?, ?, ?, ?)
            """,
            (
                name,
                ticket,
                "NOT SCANNED",
                datetime.now()
            )
        )

        conn.commit()

    except:
        pass

    return render_template(
        "index.html",
        qr_image=filename,
        name=name,
        ticket=ticket
    )

# ================= SCAN =================

@app.route("/scan", methods=["POST"])
def scan():

    if "user" not in session:
        return {"status": "UNAUTHORIZED"}

    ticket = request.form.get("ticket")

    cursor.execute(
        "SELECT * FROM attendees WHERE ticket=?",
        (ticket,)
    )

    row = cursor.fetchone()

    if not row:
        return {"status": "INVALID"}

    if row[3] == "SCANNED":
        return {"status": "ALREADY USED"}

    cursor.execute(
        "UPDATE attendees SET status='SCANNED' WHERE ticket=?",
        (ticket,)
    )

    conn.commit()

    return {
        "status": "SUCCESS",
        "name": row[1]
    }

# ================= SCANNER =================

@app.route("/scanner")
def scanner():

    if "user" not in session:
        return redirect("/login")

    return render_template("scanner.html")

# ================= DASHBOARD =================

@app.route("/dashboard")
def dashboard():

    if "user" not in session:
        return redirect("/login")

    if session.get("role") not in ["SUPER_ADMIN", "MODERATOR"]:
        return "No permission"

    cursor.execute("SELECT COUNT(*) FROM attendees")
    total = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM attendees WHERE status='SCANNED'"
    )
    scanned = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM attendees WHERE status='NOT SCANNED'"
    )
    not_scanned = cursor.fetchone()[0]

    used = scanned
    active = not_scanned
    remaining = total - scanned

    cursor.execute(
        "SELECT * FROM attendees ORDER BY id DESC"
    )

    attendees = cursor.fetchall()

    return render_template(
        "dashboard.html",
        total=total,
        scanned=scanned,
        not_scanned=not_scanned,
        used=used,
        active=active,
        remaining=remaining,
        attendees=attendees
    )

# ================= ADD USER =================

@app.route("/add_user", methods=["POST"])
def add_user():

    if session.get("role") != "SUPER_ADMIN":
        return "Forbidden"

    username = request.form.get("username")
    password = request.form.get("password")
    role = request.form.get("role")

    try:

        cursor.execute(
            """
            INSERT INTO users
            (username, password, role)
            VALUES (?, ?, ?)
            """,
            (
                username,
                password,
                role
            )
        )

        conn.commit()

        return "User added successfully"

    except:
        return "User already exists"

# ================= RUN =================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)