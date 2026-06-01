"""
REST API blueprint для компьютерного клуба AU.TEAM.
Лабораторная работа №4 — доступ к основным функциям через HTTP API.

Все маршруты имеют префикс /api/v1/.
Аутентификация: Basic Auth (login:password) для большинства методов.
"""

from flask import Blueprint, request, jsonify, g
from functools import wraps
import sqlite3

api = Blueprint("api", __name__, url_prefix="/api/v1")


# ── helpers ──────────────────────────────────────────────────────────────────

def get_db():
    """Return DB connection stored in Flask g (reuses app-level connection)."""
    from flask import current_app
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
    return g.db


def row_to_dict(row):
    """Convert sqlite3.Row to plain dict."""
    return dict(row) if row else None


def rows_to_list(rows):
    return [dict(r) for r in rows]


def require_auth(f):
    """Decorator: Basic-auth required. Sets g.api_user."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth = request.authorization
        if not auth:
            return jsonify({"error": "Требуется авторизация (Basic Auth)"}), 401
        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE login = ?", (auth.username,)
        ).fetchone()
        if not user or user["password"] != auth.password:
            return jsonify({"error": "Неверный логин или пароль"}), 401
        g.api_user = user
        return f(*args, **kwargs)
    return wrapper


def require_admin(f):
    """Decorator: admin rights required (apply after require_auth)."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not g.api_user["is_admin"]:
            return jsonify({"error": "Недостаточно прав (требуется администратор)"}), 403
        return f(*args, **kwargs)
    return wrapper


# ── AUTH ──────────────────────────────────────────────────────────────────────

@api.route("/auth/login", methods=["POST"])
def api_login():
    """
    POST /api/v1/auth/login
    Body JSON: {"login": "...", "password": "..."}
    Returns: user info (without password).
    """
    data = request.get_json(silent=True) or {}
    login = data.get("login", "").strip()
    password = data.get("password", "").strip()
    if not login or not password:
        return jsonify({"error": "Поля login и password обязательны"}), 400
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE login = ?", (login,)).fetchone()
    if not user or user["password"] != password:
        return jsonify({"error": "Неверный логин или пароль"}), 401
    u = dict(user)
    u.pop("password", None)
    return jsonify({"ok": True, "user": u})


@api.route("/auth/register", methods=["POST"])
def api_register():
    """
    POST /api/v1/auth/register
    Body JSON: {"login": "...", "password": "...", "full_name": "...", "phone": "..."}
    """
    data = request.get_json(silent=True) or {}
    login = data.get("login", "").strip()
    password = data.get("password", "").strip()
    full_name = data.get("full_name", "").strip()
    phone = data.get("phone", "").strip()
    if not login or not password:
        return jsonify({"error": "Поля login и password обязательны"}), 400
    db = get_db()
    if db.execute("SELECT id FROM users WHERE login = ?", (login,)).fetchone():
        return jsonify({"error": "Логин уже занят"}), 409
    db.execute(
        "INSERT INTO users (login, password, full_name, phone, is_admin) VALUES (?,?,?,?,0)",
        (login, password, full_name, phone),
    )
    db.commit()
    user_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    return jsonify({"ok": True, "user_id": user_id}), 201


# ── USERS ─────────────────────────────────────────────────────────────────────

@api.route("/users", methods=["GET"])
@require_auth
@require_admin
def api_users_list():
    """GET /api/v1/users — список всех пользователей (только admin)."""
    db = get_db()
    users = rows_to_list(
        db.execute("SELECT id, login, full_name, phone, is_admin, position, access_level FROM users ORDER BY id").fetchall()
    )
    return jsonify({"users": users, "total": len(users)})


@api.route("/users/<int:user_id>", methods=["GET"])
@require_auth
def api_user_get(user_id):
    """GET /api/v1/users/<id> — данные пользователя. Пользователь может получить только свои данные."""
    if g.api_user["id"] != user_id and not g.api_user["is_admin"]:
        return jsonify({"error": "Нет доступа"}), 403
    db = get_db()
    user = db.execute(
        "SELECT id, login, full_name, phone, is_admin, position, access_level FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not user:
        return jsonify({"error": "Пользователь не найден"}), 404
    return jsonify(row_to_dict(user))


@api.route("/users/<int:user_id>", methods=["PUT"])
@require_auth
def api_user_update(user_id):
    """
    PUT /api/v1/users/<id> — обновление профиля.
    Пользователь может менять только свои данные; admin — любые.
    """
    if g.api_user["id"] != user_id and not g.api_user["is_admin"]:
        return jsonify({"error": "Нет доступа"}), 403
    data = request.get_json(silent=True) or {}
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        return jsonify({"error": "Пользователь не найден"}), 404

    full_name = data.get("full_name", user["full_name"])
    phone = data.get("phone", user["phone"])
    db.execute(
        "UPDATE users SET full_name = ?, phone = ? WHERE id = ?",
        (full_name, phone, user_id),
    )

    # Смена пароля
    if "new_password" in data:
        old_pass = data.get("old_password", "")
        if not g.api_user["is_admin"] and user["password"] != old_pass:
            return jsonify({"error": "Старый пароль введён неверно"}), 400
        db.execute("UPDATE users SET password = ? WHERE id = ?", (data["new_password"], user_id))

    db.commit()
    return jsonify({"ok": True})


@api.route("/users/<int:user_id>", methods=["DELETE"])
@require_auth
@require_admin
def api_user_delete(user_id):
    """DELETE /api/v1/users/<id> — удалить пользователя (admin only)."""
    if user_id == g.api_user["id"]:
        return jsonify({"error": "Нельзя удалить самого себя"}), 400
    db = get_db()
    if not db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone():
        return jsonify({"error": "Пользователь не найден"}), 404
    db.execute("DELETE FROM bookings WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    return jsonify({"ok": True})


@api.route("/users/<int:user_id>/role", methods=["PATCH"])
@require_auth
@require_admin
def api_user_toggle_role(user_id):
    """
    PATCH /api/v1/users/<id>/role
    Body JSON: {"is_admin": true/false}
    """
    if user_id == g.api_user["id"]:
        return jsonify({"error": "Нельзя изменить собственную роль"}), 400
    data = request.get_json(silent=True) or {}
    if "is_admin" not in data:
        return jsonify({"error": "Поле is_admin обязательно"}), 400
    db = get_db()
    if not db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone():
        return jsonify({"error": "Пользователь не найден"}), 404
    db.execute("UPDATE users SET is_admin = ? WHERE id = ?", (int(bool(data["is_admin"])), user_id))
    db.commit()
    return jsonify({"ok": True})


# ── BOOKINGS ──────────────────────────────────────────────────────────────────

@api.route("/bookings", methods=["GET"])
@require_auth
def api_bookings_list():
    """
    GET /api/v1/bookings
    Обычный пользователь получает только свои брони.
    Admin может передать ?user_id=<id> или получить все.
    """
    db = get_db()
    if g.api_user["is_admin"]:
        uid = request.args.get("user_id")
        if uid:
            rows = db.execute(
                "SELECT b.*, u.login, u.full_name FROM bookings b JOIN users u ON b.user_id=u.id WHERE b.user_id=? ORDER BY b.date, b.time_start",
                (uid,),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT b.*, u.login, u.full_name FROM bookings b JOIN users u ON b.user_id=u.id ORDER BY b.date DESC, b.time_start"
            ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY date, time_start",
            (g.api_user["id"],),
        ).fetchall()
    return jsonify({"bookings": rows_to_list(rows), "total": len(rows)})


@api.route("/bookings/<int:booking_id>", methods=["GET"])
@require_auth
def api_booking_get(booking_id):
    """GET /api/v1/bookings/<id>"""
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if not booking:
        return jsonify({"error": "Бронирование не найдено"}), 404
    if booking["user_id"] != g.api_user["id"] and not g.api_user["is_admin"]:
        return jsonify({"error": "Нет доступа"}), 403
    return jsonify(row_to_dict(booking))


@api.route("/bookings", methods=["POST"])
@require_auth
def api_booking_create():
    """
    POST /api/v1/bookings
    Body JSON: {"computer_number": "1", "address": "...", "date": "YYYY-MM-DD",
                "time_start": "HH:MM", "duration": 2, "comment": "..."}
    Admin может передать user_id для создания брони от имени другого пользователя.
    """
    data = request.get_json(silent=True) or {}
    required = ["computer_number", "date", "time_start"]
    for field in required:
        if not data.get(field):
            return jsonify({"error": f"Поле {field} обязательно"}), 400

    computer = str(data["computer_number"]).strip()
    address = data.get("address", "Волгина 2к2").strip()
    date = data["date"].strip()
    time_start = data["time_start"].strip()
    duration = int(data.get("duration", 1))
    comment = data.get("comment", "").strip()

    # Admin may specify a different user_id
    if g.api_user["is_admin"] and "user_id" in data:
        owner_id = int(data["user_id"])
    else:
        owner_id = g.api_user["id"]

    db = get_db()
    conflict = db.execute(
        "SELECT id FROM bookings WHERE computer_number=? AND date=? AND time_start=?",
        (computer, date, time_start),
    ).fetchone()
    if conflict:
        return jsonify({"error": "Этот компьютер уже забронирован на данное время"}), 409

    db.execute(
        "INSERT INTO bookings (user_id, computer_number, address, date, time_start, duration, comment) VALUES (?,?,?,?,?,?,?)",
        (owner_id, computer, address, date, time_start, duration, comment),
    )
    db.commit()
    booking_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    return jsonify({"ok": True, "booking_id": booking_id}), 201


@api.route("/bookings/<int:booking_id>", methods=["PUT"])
@require_auth
def api_booking_update(booking_id):
    """PUT /api/v1/bookings/<id> — изменить бронирование."""
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if not booking:
        return jsonify({"error": "Бронирование не найдено"}), 404
    if booking["user_id"] != g.api_user["id"] and not g.api_user["is_admin"]:
        return jsonify({"error": "Нет доступа"}), 403

    data = request.get_json(silent=True) or {}
    computer = data.get("computer_number", booking["computer_number"])
    address = data.get("address", booking["address"])
    date = data.get("date", booking["date"])
    time_start = data.get("time_start", booking["time_start"])
    duration = int(data.get("duration", booking["duration"]))
    comment = data.get("comment", booking["comment"])

    db.execute(
        "UPDATE bookings SET computer_number=?, address=?, date=?, time_start=?, duration=?, comment=? WHERE id=?",
        (computer, address, date, time_start, duration, comment, booking_id),
    )
    db.commit()
    return jsonify({"ok": True})


@api.route("/bookings/<int:booking_id>", methods=["DELETE"])
@require_auth
def api_booking_delete(booking_id):
    """DELETE /api/v1/bookings/<id>"""
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if not booking:
        return jsonify({"error": "Бронирование не найдено"}), 404
    if booking["user_id"] != g.api_user["id"] and not g.api_user["is_admin"]:
        return jsonify({"error": "Нет доступа"}), 403
    db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    db.commit()
    return jsonify({"ok": True})


# ── COMPUTERS ─────────────────────────────────────────────────────────────────

@api.route("/computers", methods=["GET"])
@require_auth
def api_computers():
    """
    GET /api/v1/computers?date=YYYY-MM-DD
    Возвращает список компьютеров (1-12) с пометкой занятости на указанную дату.
    Если date не передан — используется сегодняшняя дата.
    """
    date = request.args.get("date", "")
    db = get_db()
    if date:
        booked = db.execute(
            "SELECT computer_number FROM bookings WHERE date = ?", (date,)
        ).fetchall()
    else:
        booked = db.execute(
            "SELECT computer_number FROM bookings WHERE date = date('now')"
        ).fetchall()
    booked_set = {row["computer_number"] for row in booked}
    computers = [
        {"number": str(i), "is_booked": str(i) in booked_set}
        for i in range(1, 13)
    ]
    return jsonify({"computers": computers, "date": date or "today"})


# ── IMPORT ────────────────────────────────────────────────────────────────────

@api.route("/admin/import-pickle", methods=["POST"])
@require_auth
@require_admin
def api_import_pickle():
    """POST /api/v1/admin/import-pickle — импорт данных из pickle ЛР1."""
    from flask import current_app
    from .database import import_from_pickle
    pickle_path = current_app.config["PICKLE_PATH"]
    count = import_from_pickle(current_app, pickle_path)
    if count is not None:
        return jsonify({"ok": True, "imported": count})
    return jsonify({"error": "Ошибка импорта или файл не найден"}), 400
