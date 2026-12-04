"""Smart College Bus Management and Tracking System - starter application.

This is an educational mini-project starter, not a production deployment.
Run with: python app.py
"""

from datetime import date, datetime
from functools import wraps
import os
import sqlite3

from flask import (
    Flask, flash, g, jsonify, redirect, render_template, request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "bus_system.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-key")
app.config["DATABASE"] = DATABASE


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'student', 'driver')),
    assigned_bus_id INTEGER
);

CREATE TABLE IF NOT EXISTS routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS stops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    stop_name TEXT NOT NULL,
    FOREIGN KEY (route_id) REFERENCES routes(id)
);

CREATE TABLE IF NOT EXISTS time_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    journey TEXT NOT NULL CHECK (journey IN ('Morning', 'Evening')),
    slot_name TEXT NOT NULL,
    departure_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS buses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bus_number TEXT NOT NULL UNIQUE,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

CREATE TABLE IF NOT EXISTS route_slot_buses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    slot_id INTEGER NOT NULL,
    bus_id INTEGER NOT NULL,
    UNIQUE(route_id, slot_id),
    FOREIGN KEY (route_id) REFERENCES routes(id),
    FOREIGN KEY (slot_id) REFERENCES time_slots(id),
    FOREIGN KEY (bus_id) REFERENCES buses(id)
);

CREATE TABLE IF NOT EXISTS students (
    user_id INTEGER PRIMARY KEY,
    route_id INTEGER NOT NULL,
    stop_id INTEGER NOT NULL,
    morning_slot_id INTEGER NOT NULL,
    evening_slot_id INTEGER NOT NULL,
    regular_days TEXT NOT NULL DEFAULT 'MON,TUE,WED,THU,FRI',
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (route_id) REFERENCES routes(id),
    FOREIGN KEY (stop_id) REFERENCES stops(id),
    FOREIGN KEY (morning_slot_id) REFERENCES time_slots(id),
    FOREIGN KEY (evening_slot_id) REFERENCES time_slots(id)
);

CREATE TABLE IF NOT EXISTS daily_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    travel_date TEXT NOT NULL,
    journey TEXT NOT NULL CHECK (journey IN ('Morning', 'Evening')),
    original_slot_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('NOT_TRAVELLING', 'SWITCHED')),
    selected_slot_id INTEGER,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, travel_date, journey),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (original_slot_id) REFERENCES time_slots(id),
    FOREIGN KEY (selected_slot_id) REFERENCES time_slots(id)
);

CREATE TABLE IF NOT EXISTS bus_locations (
    bus_id INTEGER PRIMARY KEY,
    latitude REAL,
    longitude REAL,
    is_active INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT,
    FOREIGN KEY (bus_id) REFERENCES buses(id)
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()
    seed_demo_data(db)


def seed_demo_data(db):
    """Insert a small set of demo data only when the database is empty."""
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        return

    # Routes and pickup stops
    db.execute("INSERT INTO routes(route_name) VALUES (?)", ("Route A",))
    db.execute("INSERT INTO routes(route_name) VALUES (?)", ("Route B",))
    route_a = db.execute("SELECT id FROM routes WHERE route_name='Route A'").fetchone()[0]
    route_b = db.execute("SELECT id FROM routes WHERE route_name='Route B'").fetchone()[0]

    for route_id, stop_name in [
        (route_a, "Main Gate"), (route_a, "Market Stop"),
        (route_b, "Railway Station"), (route_b, "City Bus Stand")
    ]:
        db.execute("INSERT INTO stops(route_id, stop_name) VALUES (?, ?)", (route_id, stop_name))

    # Three time slots for both morning and evening journeys
    slot_ids = {}
    slot_data = [
        ("Morning", "Slot 1", "07:15"),
        ("Morning", "Slot 2", "07:45"),
        ("Morning", "Slot 3", "08:15"),
        ("Evening", "Slot 1", "16:00"),
        ("Evening", "Slot 2", "16:30"),
        ("Evening", "Slot 3", "17:00"),
    ]
    for journey, label, departure in slot_data:
        cur = db.execute(
            "INSERT INTO time_slots(journey, slot_name, departure_time) VALUES (?, ?, ?)",
            (journey, label, departure)
        )
        slot_ids[(journey, label)] = cur.lastrowid

    # Bus and route/slot assignments. One demo bus is assigned per route and slot.
    bus_ids = {}
    for route_label, route_id in [("A", route_a), ("B", route_b)]:
        for journey_code, journey in [("M", "Morning"), ("E", "Evening")]:
            for number, label in [(1, "Slot 1"), (2, "Slot 2"), (3, "Slot 3")]:
                bus_number = f"DEMO-{route_label}-{journey_code}{number}"
                cur = db.execute(
                    "INSERT INTO buses(bus_number, capacity) VALUES (?, ?)",
                    (bus_number, 40)
                )
                bus_id = cur.lastrowid
                bus_ids[(route_label, journey_code, number)] = bus_id
                db.execute(
                    "INSERT INTO route_slot_buses(route_id, slot_id, bus_id) VALUES (?, ?, ?)",
                    (route_id, slot_ids[(journey, label)], bus_id)
                )

    # Demo accounts. Change these passwords before using outside a local demo.
    accounts = [
        ("admin", "admin123", "admin", None),
        ("student1", "student123", "student", None),
        ("student2", "student123", "student", None),
        ("student3", "student123", "student", None),
        ("student4", "student123", "student", None),
        ("driver1", "driver123", "driver", bus_ids[("A", "M", 1)]),
    ]
    user_ids = {}
    for username, password, role, assigned_bus_id in accounts:
        cur = db.execute(
            "INSERT INTO users(username, password_hash, role, assigned_bus_id) VALUES (?, ?, ?, ?)",
            (username, generate_password_hash(password), role, assigned_bus_id)
        )
        user_ids[username] = cur.lastrowid

    main_gate = db.execute(
        "SELECT id FROM stops WHERE route_id=? AND stop_name='Main Gate'", (route_a,)
    ).fetchone()[0]
    market_stop = db.execute(
        "SELECT id FROM stops WHERE route_id=? AND stop_name='Market Stop'", (route_a,)
    ).fetchone()[0]
    railway_stop = db.execute(
        "SELECT id FROM stops WHERE route_id=? AND stop_name='Railway Station'", (route_b,)
    ).fetchone()[0]

    demo_students = [
        ("student1", route_a, main_gate, slot_ids[("Morning", "Slot 1")], slot_ids[("Evening", "Slot 1")]),
        ("student2", route_a, market_stop, slot_ids[("Morning", "Slot 1")], slot_ids[("Evening", "Slot 1")]),
        ("student3", route_a, main_gate, slot_ids[("Morning", "Slot 1")], slot_ids[("Evening", "Slot 2")]),
        ("student4", route_a, market_stop, slot_ids[("Morning", "Slot 2")], slot_ids[("Evening", "Slot 2")]),
    ]
    for username, route_id, stop_id, morning_slot, evening_slot in demo_students:
        db.execute(
            """INSERT INTO students(user_id, route_id, stop_id, morning_slot_id,
               evening_slot_id, regular_days) VALUES (?, ?, ?, ?, ?, ?)""",
            (user_ids[username], route_id, stop_id, morning_slot, evening_slot,
             "MON,TUE,WED,THU,FRI,SAT")
        )

    db.commit()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if session.get("role") != role:
                flash("You do not have permission to view that page.", "error")
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def weekday_code(day):
    return ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][day.weekday()]


def get_student(user_id):
    return get_db().execute(
        """SELECT s.*, r.route_name, st.stop_name,
                  ms.slot_name AS morning_slot_name, ms.departure_time AS morning_time,
                  es.slot_name AS evening_slot_name, es.departure_time AS evening_time
           FROM students s
           JOIN routes r ON r.id=s.route_id
           JOIN stops st ON st.id=s.stop_id
           JOIN time_slots ms ON ms.id=s.morning_slot_id
           JOIN time_slots es ON es.id=s.evening_slot_id
           WHERE s.user_id=?""",
        (user_id,)
    ).fetchone()


def get_expected_count(route_id, slot_id, travel_day, exclude_user_id=None):
    """Compute daily expected passengers from the unchanged regular schedule."""
    db = get_db()
    slot = db.execute("SELECT journey FROM time_slots WHERE id=?", (slot_id,)).fetchone()
    if slot is None:
        return 0
    journey = slot["journey"]
    regular_column = "morning_slot_id" if journey == "Morning" else "evening_slot_id"
    day_code = weekday_code(travel_day)

    base_sql = f"""SELECT COUNT(*) FROM students
                    WHERE route_id=? AND {regular_column}=?
                    AND instr(',' || regular_days || ',', ',' || ? || ',') > 0"""
    base_count = db.execute(base_sql, (route_id, slot_id, day_code)).fetchone()[0]

    update_sql = """SELECT user_id, original_slot_id, status, selected_slot_id
                    FROM daily_updates
                    WHERE travel_date=? AND journey=?"""
    params = [travel_day.isoformat(), journey]
    if exclude_user_id is not None:
        update_sql += " AND user_id != ?"
        params.append(exclude_user_id)
    updates = db.execute(update_sql, params).fetchall()

    moved_out = sum(1 for row in updates if row["original_slot_id"] == slot_id)
    moved_in = sum(
        1 for row in updates
        if row["status"] == "SWITCHED" and row["selected_slot_id"] == slot_id
    )
    return max(0, base_count - moved_out + moved_in)


def get_bus_for_route_slot(route_id, slot_id):
    return get_db().execute(
        """SELECT b.id, b.bus_number, b.capacity
           FROM route_slot_buses rsb JOIN buses b ON b.id=rsb.bus_id
           WHERE rsb.route_id=? AND rsb.slot_id=?""",
        (route_id, slot_id)
    ).fetchone()


def get_daily_update(user_id, journey, travel_day=None):
    travel_day = travel_day or date.today()
    return get_db().execute(
        """SELECT * FROM daily_updates
           WHERE user_id=? AND journey=? AND travel_date=?""",
        (user_id, journey, travel_day.isoformat())
    ).fetchone()


@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))
    role = session.get("role")
    if role == "admin":
        return redirect(url_for("admin_dashboard"))
    if role == "driver":
        return redirect(url_for("driver_dashboard"))
    return redirect(url_for("student_dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash("Login successful.", "success")
            return redirect(url_for("home"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/student")
@role_required("student")
def student_dashboard():
    db = get_db()
    student = get_student(session["user_id"])
    if student is None:
        flash("Student travel profile has not been created. Contact the administrator.", "error")
        return redirect(url_for("logout"))

    today = date.today()
    day_is_scheduled = weekday_code(today) in student["regular_days"].split(",")
    journeys = []
    for journey, slot_key, time_key in [
        ("Morning", "morning_slot_id", "morning_time"),
        ("Evening", "evening_slot_id", "evening_time")
    ]:
        regular_slot_id = student[slot_key]
        regular_slot = db.execute("SELECT * FROM time_slots WHERE id=?", (regular_slot_id,)).fetchone()
        regular_bus = get_bus_for_route_slot(student["route_id"], regular_slot_id)
        update = get_daily_update(session["user_id"], journey, today)
        options = db.execute(
            """SELECT ts.id, ts.slot_name, ts.departure_time, b.bus_number, b.capacity
               FROM time_slots ts
               JOIN route_slot_buses rsb ON rsb.slot_id=ts.id AND rsb.route_id=?
               JOIN buses b ON b.id=rsb.bus_id
               WHERE ts.journey=? ORDER BY ts.departure_time""",
            (student["route_id"], journey)
        ).fetchall()
        counts = []
        for option in options:
            count = get_expected_count(student["route_id"], option["id"], today)
            counts.append({
                "id": option["id"], "slot_name": option["slot_name"],
                "departure_time": option["departure_time"], "bus_number": option["bus_number"],
                "capacity": option["capacity"], "expected": count,
                "available": max(0, option["capacity"] - count)
            })
        if update is None:
            status_label = "Scheduled" if day_is_scheduled else "Not scheduled today"
        elif update["status"] == "NOT_TRAVELLING":
            status_label = "Not travelling today"
        else:
            status_label = "Changed to another slot"

        journeys.append({
            "journey": journey,
            "regular_slot": regular_slot,
            "regular_bus": regular_bus,
            "update": update,
            "status_label": status_label,
            "options": counts,
            "expected": get_expected_count(student["route_id"], regular_slot_id, today),
        })

    # Only bus locations for this student's route and slots are shown.
    location_rows = db.execute(
        """SELECT b.bus_number, ts.slot_name, ts.journey, bl.latitude, bl.longitude,
                  bl.is_active, bl.updated_at
           FROM route_slot_buses rsb
           JOIN buses b ON b.id=rsb.bus_id
           JOIN time_slots ts ON ts.id=rsb.slot_id
           LEFT JOIN bus_locations bl ON bl.bus_id=b.id
           WHERE rsb.route_id=? ORDER BY ts.journey, ts.departure_time""",
        (student["route_id"],)
    ).fetchall()
    active_locations = [dict(row) for row in location_rows if row["is_active"] and row["latitude"] is not None]

    return render_template(
        "student.html", student=student, journeys=journeys, today=today,
        day_is_scheduled=day_is_scheduled, active_locations=active_locations
    )


@app.route("/student/update", methods=["POST"])
@role_required("student")
def student_update():
    db = get_db()
    student = get_student(session["user_id"])
    if student is None:
        flash("Student profile not found.", "error")
        return redirect(url_for("student_dashboard"))

    journey = request.form.get("journey", "")
    action = request.form.get("action", "")
    if journey not in ("Morning", "Evening"):
        flash("Invalid journey selected.", "error")
        return redirect(url_for("student_dashboard"))

    today = date.today()
    if weekday_code(today) not in student["regular_days"].split(","):
        flash("Your regular schedule does not include today.", "error")
        return redirect(url_for("student_dashboard"))

    original_slot_id = student["morning_slot_id"] if journey == "Morning" else student["evening_slot_id"]
    current_update = get_daily_update(session["user_id"], journey, today)

    if action == "restore":
        db.execute(
            "DELETE FROM daily_updates WHERE user_id=? AND travel_date=? AND journey=?",
            (session["user_id"], today.isoformat(), journey)
        )
        db.commit()
        flash("Your regular time slot has been restored for today.", "success")
        return redirect(url_for("student_dashboard"))

    if action == "absent":
        db.execute(
            """INSERT INTO daily_updates
               (user_id, travel_date, journey, original_slot_id, status, selected_slot_id, updated_at)
               VALUES (?, ?, ?, ?, 'NOT_TRAVELLING', NULL, ?)
               ON CONFLICT(user_id, travel_date, journey) DO UPDATE SET
               original_slot_id=excluded.original_slot_id, status='NOT_TRAVELLING',
               selected_slot_id=NULL, updated_at=excluded.updated_at""",
            (session["user_id"], today.isoformat(), journey, original_slot_id,
             datetime.now().isoformat(timespec="seconds"))
        )
        db.commit()
        flash(f"{journey} journey marked as not travelling. Passenger count updated.", "success")
        return redirect(url_for("student_dashboard"))

    if action == "switch":
        try:
            selected_slot_id = int(request.form.get("selected_slot_id", ""))
        except ValueError:
            flash("Please select a valid alternative slot.", "error")
            return redirect(url_for("student_dashboard"))

        selected_slot = db.execute(
            """SELECT ts.* FROM time_slots ts
               JOIN route_slot_buses rsb ON rsb.slot_id=ts.id AND rsb.route_id=?
               WHERE ts.id=? AND ts.journey=?""",
            (student["route_id"], selected_slot_id, journey)
        ).fetchone()
        if selected_slot is None:
            flash("That slot is not available for your route and journey.", "error")
            return redirect(url_for("student_dashboard"))
        if selected_slot_id == original_slot_id:
            flash("Choose a different slot, or restore your regular schedule.", "error")
            return redirect(url_for("student_dashboard"))

        target_bus = get_bus_for_route_slot(student["route_id"], selected_slot_id)
        # Exclude the student's earlier update while validating a revised request.
        target_count = get_expected_count(
            student["route_id"], selected_slot_id, today, exclude_user_id=session["user_id"]
        )
        if target_bus is None or target_count >= target_bus["capacity"]:
            flash("The selected slot is full or has no bus assigned. Choose another slot.", "error")
            return redirect(url_for("student_dashboard"))

        db.execute(
            """INSERT INTO daily_updates
               (user_id, travel_date, journey, original_slot_id, status, selected_slot_id, updated_at)
               VALUES (?, ?, ?, ?, 'SWITCHED', ?, ?)
               ON CONFLICT(user_id, travel_date, journey) DO UPDATE SET
               original_slot_id=excluded.original_slot_id, status='SWITCHED',
               selected_slot_id=excluded.selected_slot_id, updated_at=excluded.updated_at""",
            (session["user_id"], today.isoformat(), journey, original_slot_id,
             selected_slot_id, datetime.now().isoformat(timespec="seconds"))
        )
        db.commit()
        flash(f"Your {journey.lower()} slot was changed for today. Counts have been updated.", "success")
        return redirect(url_for("student_dashboard"))

    flash("Unknown travel update.", "error")
    return redirect(url_for("student_dashboard"))


@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    db = get_db()
    today = date.today()
    routes = db.execute("SELECT * FROM routes ORDER BY route_name").fetchall()
    route_summary = []
    for route in routes:
        rows = db.execute(
            """SELECT ts.id AS slot_id, ts.journey, ts.slot_name, ts.departure_time,
                      b.bus_number, b.capacity
               FROM route_slot_buses rsb
               JOIN time_slots ts ON ts.id=rsb.slot_id
               JOIN buses b ON b.id=rsb.bus_id
               WHERE rsb.route_id=? ORDER BY ts.journey, ts.departure_time""",
            (route["id"],)
        ).fetchall()
        slots = []
        for row in rows:
            expected = get_expected_count(route["id"], row["slot_id"], today)
            slots.append({**dict(row), "expected": expected,
                          "available": max(0, row["capacity"] - expected)})
        route_summary.append({"route_name": route["route_name"], "slots": slots})

    updates = db.execute(
        """SELECT du.journey, du.status, du.travel_date, du.updated_at,
                  r.route_name, ts.slot_name AS original_slot,
                  target.slot_name AS selected_slot
           FROM daily_updates du
           JOIN students s ON s.user_id=du.user_id
           JOIN routes r ON r.id=s.route_id
           JOIN time_slots ts ON ts.id=du.original_slot_id
           LEFT JOIN time_slots target ON target.id=du.selected_slot_id
           WHERE du.travel_date=? ORDER BY du.updated_at DESC""",
        (today.isoformat(),)
    ).fetchall()
    return render_template("admin.html", route_summary=route_summary, updates=updates, today=today)


@app.route("/driver")
@role_required("driver")
def driver_dashboard():
    user = get_db().execute(
        """SELECT u.assigned_bus_id, b.bus_number, b.capacity,
                  r.route_name, ts.journey, ts.slot_name, ts.departure_time,
                  bl.is_active, bl.updated_at
           FROM users u
           LEFT JOIN buses b ON b.id=u.assigned_bus_id
           LEFT JOIN route_slot_buses rsb ON rsb.bus_id=b.id
           LEFT JOIN routes r ON r.id=rsb.route_id
           LEFT JOIN time_slots ts ON ts.id=rsb.slot_id
           LEFT JOIN bus_locations bl ON bl.bus_id=b.id
           WHERE u.id=?""",
        (session["user_id"],)
    ).fetchone()
    if user is None or user["assigned_bus_id"] is None:
        flash("No bus is assigned to this driver account.", "error")
        return redirect(url_for("logout"))
    return render_template("driver.html", driver=user)


@app.route("/api/driver/location", methods=["POST"])
@role_required("driver")
def update_driver_location():
    payload = request.get_json(silent=True) or {}
    db = get_db()
    user = db.execute("SELECT assigned_bus_id FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if user is None or user["assigned_bus_id"] is None:
        return jsonify({"ok": False, "message": "No bus is assigned to this driver."}), 403

    active = 1 if payload.get("active") else 0
    now = datetime.now().isoformat(timespec="seconds")

    # Stopping a trip does not require a fresh GPS reading.
    if not active:
        db.execute(
            """INSERT INTO bus_locations(bus_id, latitude, longitude, is_active, updated_at)
               VALUES (?, NULL, NULL, 0, ?)
               ON CONFLICT(bus_id) DO UPDATE SET is_active=0, updated_at=excluded.updated_at""",
            (user["assigned_bus_id"], now)
        )
        db.commit()
        return jsonify({"ok": True, "active": False, "message": "Trip stopped."})

    try:
        latitude = float(payload["latitude"])
        longitude = float(payload["longitude"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"ok": False, "message": "Valid latitude and longitude are required."}), 400

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return jsonify({"ok": False, "message": "Coordinates are outside valid ranges."}), 400

    db.execute(
        """INSERT INTO bus_locations(bus_id, latitude, longitude, is_active, updated_at)
           VALUES (?, ?, ?, 1, ?)
           ON CONFLICT(bus_id) DO UPDATE SET latitude=excluded.latitude,
           longitude=excluded.longitude, is_active=1, updated_at=excluded.updated_at""",
        (user["assigned_bus_id"], latitude, longitude, now)
    )
    db.commit()
    return jsonify({"ok": True, "active": True, "message": "Location updated."})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "application": "Smart College Bus Management and Tracking System"})


with app.app_context():
    init_db()


if __name__ == "__main__":
    # Local development only. Do not use Flask's development server in production.
    app.run(host="127.0.0.1", port=5000, debug=True)
