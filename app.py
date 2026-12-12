
import os
from flask import Flask, render_template, request, redirect, url_for, flash
import psycopg
from psycopg.rows import dict_row
from datetime import date, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "local-development-only-change-this"
)

DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is missing.")

GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


def connect():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=10
    )


def init_db():
    with connect() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS donors(
                id SERIAL PRIMARY KEY,
                name TEXT,
                blood_group TEXT,
                city TEXT,
                available INTEGER DEFAULT 1
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS inventory(
                id SERIAL PRIMARY KEY,
                blood_group TEXT,
                units INTEGER,
                expiry_date TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS requests(
                id SERIAL PRIMARY KEY,
                patient_label TEXT,
                blood_group TEXT,
                units INTEGER,
                city TEXT,
                priority TEXT,
                status TEXT,
                created_at TEXT
            )
        """)

        donor_count = c.execute(
            "SELECT COUNT(*) AS count FROM donors"
        ).fetchone()["count"]

        if donor_count == 0:
            c.cursor().executemany(
                """
                INSERT INTO donors(name, blood_group, city, available)
                VALUES(%s, %s, %s, %s)
                """,
                [
                    ("Demo Donor A", "O+", "Hyderabad", 1),
                    ("Demo Donor B", "A+", "Hyderabad", 1),
                    ("Demo Donor C", "B+", "Secunderabad", 1),
                    ("Demo Donor D", "AB+", "Hyderabad", 0),
                    ("Demo Donor E", "O-", "Secunderabad", 1)
                ]
            )

        inventory_count = c.execute(
            "SELECT COUNT(*) AS count FROM inventory"
        ).fetchone()["count"]

        if inventory_count == 0:
            d = date.today()

            c.cursor().executemany(
                """
                INSERT INTO inventory(blood_group, units, expiry_date)
                VALUES(%s, %s, %s)
                """,
                [
                    ("O+", 12, (d + timedelta(days=20)).isoformat()),
                    ("A+", 7, (d + timedelta(days=14)).isoformat()),
                    ("B+", 3, (d + timedelta(days=4)).isoformat()),
                    ("AB+", 2, (d + timedelta(days=30)).isoformat()),
                    ("O-", 1, (d + timedelta(days=2)).isoformat())
                ]
            )


@app.route("/")
def home():
    with connect() as c:
        vals = [
            c.execute("SELECT COUNT(*) AS count FROM donors").fetchone()["count"],
            c.execute("SELECT COUNT(*) AS count FROM donors WHERE available=1").fetchone()["count"],
            c.execute("SELECT COALESCE(SUM(units),0) AS total FROM inventory").fetchone()["total"],
            c.execute("SELECT COUNT(*) AS count FROM requests WHERE status='Pending'").fetchone()["count"]
        ]

    return render_template("index.html", vals=vals)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        n = request.form.get("name", "").strip()
        g = request.form.get("blood_group")
        city = request.form.get("city", "").strip()

        if not n or g not in GROUPS or not city:
            flash("Complete all fields with a valid blood group.", "error")
        else:
            with connect() as c:
                c.execute(
                    "INSERT INTO donors(name,blood_group,city) VALUES(%s,%s,%s)",
                    (n, g, city)
                )

            flash("Demo donor profile added.", "success")
            return redirect(url_for("donors"))

    return render_template("register.html", groups=GROUPS)


@app.route("/donors")
def donors():
    g = request.args.get("blood_group", "")
    city = request.args.get("city", "").strip()

    q = "SELECT * FROM donors WHERE available=1"
    p = []

    if g:
        q += " AND blood_group=%s"
        p.append(g)

    if city:
        q += " AND LOWER(city)=LOWER(%s)"
        p.append(city)

    with connect() as c:
        rows = c.execute(q + " ORDER BY name", p).fetchall()

    return render_template(
        "donors.html",
        rows=rows,
        groups=GROUPS,
        g=g,
        city=city
    )


@app.route("/inventory")
def inventory():
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM inventory ORDER BY blood_group"
        ).fetchall()

    today = date.today()
    items = []

    for r in rows:
        days = (date.fromisoformat(r["expiry_date"]) - today).days

        alert = (
            "Expired — verify/remove" if days < 0
            else "Near expiry" if days <= 5
            else "Low stock" if r["units"] <= 3
            else "Normal"
        )

        items.append((r, alert))

    return render_template("inventory.html", items=items)


@app.route("/request-blood", methods=["GET", "POST"])
def request_blood():
    if request.method == "POST":
        label = request.form.get("patient_label", "").strip()
        g = request.form.get("blood_group")
        city = request.form.get("city", "").strip()
        priority = request.form.get("priority", "Normal")

        try:
            units = int(request.form.get("units", "0"))
        except ValueError:
            units = 0

        if (
            not label
            or g not in GROUPS
            or not city
            or not 1 <= units <= 20
            or priority not in ["Normal", "Emergency"]
        ):
            flash("Check fields. Units must be between 1 and 20.", "error")
        else:
            with connect() as c:
                c.execute(
                    """
                    INSERT INTO requests(
                        patient_label, blood_group, units, city,
                        priority, status, created_at
                    )
                    VALUES(%s,%s,%s,%s,%s,'Pending',%s)
                    """,
                    (
                        label,
                        g,
                        units,
                        city,
                        priority,
                        date.today().isoformat()
                    )
                )

            flash(
                "Demo request saved. No blood bank or donor has been contacted.",
                "success"
            )
            return redirect(url_for("admin"))

    return render_template("request.html", groups=GROUPS)


@app.route("/admin")
def admin():
    with connect() as c:
        req = c.execute(
            "SELECT * FROM requests ORDER BY id DESC"
        ).fetchall()

        donors = c.execute(
            "SELECT * FROM donors ORDER BY id DESC LIMIT 8"
        ).fetchall()

    return render_template(
        "admin.html",
        requests=req,
        donors=donors
    )


@app.post("/request/<int:rid>/status")
def status(rid):
    s = request.form.get("status")

    if s not in ["Pending", "In review", "Fulfilled", "Closed"]:
        flash("Invalid status.", "error")
    else:
        with connect() as c:
            c.execute(
                "UPDATE requests SET status=%s WHERE id=%s",
                (s, rid)
            )

        flash("Request status updated.", "success")

    return redirect(url_for("admin"))


@app.route("/health")
def health():
    return {"status": "ok"}


init_db()

if __name__ == "__main__":
    app.run(debug=True)
