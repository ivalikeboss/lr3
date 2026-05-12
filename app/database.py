import sqlite3
import pickle
import os
from flask import g


def get_db(app):
    if "db" not in g:
        g.db = sqlite3.connect(
            app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db(app):
    with app.app_context():
        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                login    TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                full_name TEXT DEFAULT '',
                phone    TEXT DEFAULT '',
                is_admin INTEGER NOT NULL DEFAULT 0,
                position TEXT DEFAULT '',
                access_level INTEGER DEFAULT 1
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL,
                computer_number TEXT NOT NULL,
                address         TEXT DEFAULT 'Волгина 2к2',
                date            TEXT NOT NULL,
                time_start      TEXT NOT NULL,
                duration        INTEGER DEFAULT 1,
                comment         TEXT DEFAULT '',
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        db.commit()
        db.close()


def import_from_pickle(app, pickle_path):
    """Import users and bookings from ЛР1 pickle file."""
    if not os.path.exists(pickle_path):
        return None
    try:
        with open(pickle_path, "rb") as f:
            users = pickle.load(f)

        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        count = 0

        for user in users:
            # Use DB-API parameter substitution (required by task)
            login = getattr(user, "name", f"user_{count}").replace(" ", "_").lower()
            phone = getattr(user, "phone", "")
            full_name = getattr(user, "name", "")
            is_admin = 1 if getattr(user, "is_admin", False) else 0
            position = getattr(user, "position", "")
            access_level = getattr(user, "access_level", 1)

            # Check for duplicate login
            existing = db.execute(
                "SELECT id FROM users WHERE login = ?", (login,)
            ).fetchone()

            if existing:
                user_id = existing["id"]
            else:
                db.execute(
                    "INSERT INTO users (login, password, full_name, phone, is_admin, position, access_level) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (login, "imported123", full_name, phone, is_admin, position, access_level)
                )
                user_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
                count += 1

            # Import bookings
            for booking in getattr(user, "bookings", []):
                computer = str(getattr(booking, "computer_number", "1"))
                date = getattr(booking, "date", "")
                time_start = getattr(booking, "time_start", "")
                duration = getattr(booking, "duration", 1)
                db.execute(
                    "INSERT INTO bookings (user_id, computer_number, address, date, time_start, duration) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, computer, "Волгина 2к2", date, time_start, duration)
                )

        db.commit()
        db.close()
        return count
    except Exception as e:
        print(f"Pickle import error: {e}")
        return None
