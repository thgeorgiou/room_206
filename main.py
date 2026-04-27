import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "bookings.db"
MAX_SEATS = 4


def load_users(path: Path) -> dict:
    """Load users from a JSON file mapping passphrase -> name.

    Returns a dict keyed by passphrase with values {id, name}, where IDs are
    assigned by stable sort order of the names so they remain consistent as
    long as the set of names doesn't change.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"User file not found: {path}\n"
            f"Copy users.example.json to users.json and fill in your details."
        )
    raw: dict[str, str] = json.loads(path.read_text())
    # Assign IDs by alphabetical order of names for stability
    sorted_names = sorted(set(raw.values()))
    name_to_id = {name: idx for idx, name in enumerate(sorted_names)}
    return {passphrase: {"id": name_to_id[name], "name": name} for passphrase, name in raw.items()}


USERS = load_users(BASE_DIR / "users.json")
USERS_BY_ID = {u["id"]: u["name"] for u in USERS.values()}


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                user_id  INTEGER NOT NULL,
                date     TEXT    NOT NULL,
                PRIMARY KEY (user_id, date)
            )
            """
        )


# ---------------------------------------------------------------------------
# Week helpers
# ---------------------------------------------------------------------------

def this_monday() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


def week_days(monday: date) -> list[date]:
    return [monday + timedelta(days=i) for i in range(5)]


def valid_dates() -> set[str]:
    mon = this_monday()
    return {str(d) for d in week_days(mon) + week_days(mon + timedelta(weeks=1))}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/whoami")
def whoami():
    data = request.get_json(silent=True) or {}
    passphrase = (data.get("passphrase") or "").strip()
    user = USERS.get(passphrase)
    if not user:
        return jsonify({"error": "Invalid passphrase"}), 401
    return jsonify({"id": user["id"], "name": user["name"]})


@app.get("/api/state")
def state():
    db = get_db()
    mon = this_monday()
    weeks_data = []
    for label, monday in [("This Week", mon), ("Next Week", mon + timedelta(weeks=1))]:
        days = []
        for d in week_days(monday):
            rows = db.execute(
                "SELECT user_id FROM bookings WHERE date = ?", (str(d),)
            ).fetchall()
            bookings = [r["user_id"] for r in rows]
            days.append({
                "date": str(d),
                "label": d.strftime("%a %-d %b"),
                "bookings": bookings,
                "overbooked": len(bookings) > MAX_SEATS,
            })
        weeks_data.append({"label": label, "days": days})

    users_list = [{"id": uid, "name": name} for uid, name in sorted(USERS_BY_ID.items())]
    return jsonify({"users": users_list, "weeks": weeks_data, "max_seats": MAX_SEATS})


@app.post("/api/toggle")
def toggle():
    data = request.get_json(silent=True) or {}
    passphrase = (data.get("passphrase") or "").strip()
    booking_date = (data.get("date") or "").strip()

    user = USERS.get(passphrase)
    if not user:
        return jsonify({"error": "Invalid passphrase"}), 401

    if booking_date not in valid_dates():
        return jsonify({"error": "Date out of range"}), 400

    db = get_db()
    existing = db.execute(
        "SELECT 1 FROM bookings WHERE user_id = ? AND date = ?",
        (user["id"], booking_date),
    ).fetchone()

    if existing:
        db.execute(
            "DELETE FROM bookings WHERE user_id = ? AND date = ?",
            (user["id"], booking_date),
        )
        db.commit()
        return jsonify({"action": "removed"})
    else:
        db.execute(
            "INSERT INTO bookings (user_id, date) VALUES (?, ?)",
            (user["id"], booking_date),
        )
        db.commit()
        seat_count = db.execute(
            "SELECT COUNT(*) FROM bookings WHERE date = ?", (booking_date,)
        ).fetchone()[0]
        return jsonify({"action": "added", "overbooked": seat_count > MAX_SEATS})


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
