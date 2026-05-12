import os
import pickle
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from .database import init_db, get_db, import_from_pickle


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.environ.get("SECRET_KEY", "auteam-cyber-secret-2026")

    # Ensure data dir exists
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)
    app.config["DATABASE"] = os.path.join(data_dir, "club.db")
    app.config["PICKLE_PATH"] = os.path.join(data_dir, "club_data.pkl")

    with app.app_context():
        init_db(app)

    @app.teardown_appcontext
    def close_db(error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    # ── AUTH ──────────────────────────────────────────────────────────────────

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            login = request.form.get("login", "").strip()
            password = request.form.get("password", "").strip()
            confirm = request.form.get("confirm", "").strip()
            surname = request.form.get("surname", "").strip()
            name = request.form.get("name", "").strip()
            patronymic = request.form.get("patronymic", "").strip()
            phone = request.form.get("phone", "").strip()

            errors = []
            if not login:
                errors.append("Логин не может быть пустым")
            if password != confirm:
                errors.append("Пароли не совпадают!")
            if not password:
                errors.append("Пароль не может быть пустым")

            db = get_db(app)
            existing = db.execute("SELECT id FROM users WHERE login = ?", (login,)).fetchone()
            if existing:
                errors.append("Логин занят!")

            if errors:
                return render_template("register.html", errors=errors,
                                       login=login, surname=surname,
                                       name=name, patronymic=patronymic, phone=phone)

            full_name = f"{surname} {name} {patronymic}".strip()
            db.execute(
                "INSERT INTO users (login, password, full_name, phone, is_admin) VALUES (?,?,?,?,0)",
                (login, password, full_name, phone)
            )
            db.commit()
            flash("Регистрация успешна! Войдите в аккаунт.")
            return redirect(url_for("login"))

        return render_template("register.html", errors=[])

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            login_val = request.form.get("login", "").strip()
            password = request.form.get("password", "").strip()
            errors = []

            db = get_db(app)
            user = db.execute(
                "SELECT * FROM users WHERE login = ?", (login_val,)
            ).fetchone()

            if not user:
                errors.append("Неверный логин!")
            elif user["password"] != password:
                errors.append("Неверный пароль!")

            if errors:
                return render_template("login.html", errors=errors, login=login_val)

            session["user_id"] = user["id"]
            session["is_admin"] = bool(user["is_admin"])
            return redirect(url_for("profile"))

        return render_template("login.html", errors=[])

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

    # ── PROFILE / PERSONAL ACCOUNT ────────────────────────────────────────────

    @app.route("/profile")
    def profile():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        user = db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        bookings = db.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY date, time_start",
            (session["user_id"],)
        ).fetchall()
        return render_template("profile.html", user=user, bookings=bookings)

    @app.route("/profile/edit", methods=["GET", "POST"])
    def edit_profile():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        user = db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

        if request.method == "POST":
            surname = request.form.get("surname", "").strip()
            name = request.form.get("name", "").strip()
            patronymic = request.form.get("patronymic", "").strip()
            phone = request.form.get("phone", "").strip()
            old_pass = request.form.get("old_password", "").strip()
            new_pass = request.form.get("new_password", "").strip()
            confirm = request.form.get("confirm_password", "").strip()

            errors = []
            full_name = f"{surname} {name} {patronymic}".strip()

            if new_pass:
                if user["password"] != old_pass:
                    errors.append("Старый пароль введён неверно!")
                elif new_pass != confirm:
                    errors.append("Новые пароли не совпадают!")
                else:
                    db.execute("UPDATE users SET password = ? WHERE id = ?",
                               (new_pass, session["user_id"]))

            if errors:
                return render_template("edit_profile.html", user=user, errors=errors)

            db.execute("UPDATE users SET full_name = ?, phone = ? WHERE id = ?",
                       (full_name, phone, session["user_id"]))
            db.commit()
            flash("Данные обновлены!")
            return redirect(url_for("profile"))

        # Split full_name back into parts for form
        parts = (user["full_name"] or "").split(" ", 2)
        surname = parts[0] if len(parts) > 0 else ""
        fname = parts[1] if len(parts) > 1 else ""
        patron = parts[2] if len(parts) > 2 else ""
        return render_template("edit_profile.html", user=user, errors=[],
                               surname=surname, fname=fname, patron=patron)

    # ── BOOKINGS ──────────────────────────────────────────────────────────────

    @app.route("/bookings")
    def bookings():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        user_bookings = db.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY date, time_start",
            (session["user_id"],)
        ).fetchall()
        return render_template("bookings.html", bookings=user_bookings)

    @app.route("/bookings/new", methods=["GET", "POST"])
    def new_booking():
        if "user_id" not in session:
            return redirect(url_for("login"))

        db = get_db(app)
        if request.method == "POST":
            computer = request.form.get("computer_number", "").strip()
            address = request.form.get("address", "").strip()
            date = request.form.get("date", "").strip()
            time_start = request.form.get("time_start", "").strip()
            duration = request.form.get("duration", "1").strip()
            comment = request.form.get("comment", "").strip()

            # Check if computer already booked at that time
            conflict = db.execute(
                "SELECT id FROM bookings WHERE computer_number=? AND date=? AND time_start=?",
                (computer, date, time_start)
            ).fetchone()
            if conflict:
                flash("Этот компьютер уже забронирован на данное время!")
                return render_template("new_booking.html",
                                       computer=computer, address=address,
                                       date=date, time_start=time_start,
                                       duration=duration, comment=comment)

            db.execute(
                "INSERT INTO bookings (user_id, computer_number, address, date, time_start, duration, comment) "
                "VALUES (?,?,?,?,?,?,?)",
                (session["user_id"], computer, address, date, time_start, duration, comment)
            )
            db.commit()
            flash("Бронирование успешно создано!")
            return redirect(url_for("bookings"))

        return render_template("new_booking.html")

    @app.route("/bookings/<int:booking_id>/edit", methods=["GET", "POST"])
    def edit_booking(booking_id):
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()

        if not booking:
            flash("Бронирование не найдено!")
            return redirect(url_for("bookings"))
        if booking["user_id"] != session["user_id"] and not session.get("is_admin"):
            flash("Нет доступа!")
            return redirect(url_for("bookings"))

        if request.method == "POST":
            computer = request.form.get("computer_number", "").strip()
            address = request.form.get("address", "").strip()
            date = request.form.get("date", "").strip()
            time_start = request.form.get("time_start", "").strip()
            duration = request.form.get("duration", "1").strip()
            comment = request.form.get("comment", "").strip()

            db.execute(
                "UPDATE bookings SET computer_number=?, address=?, date=?, time_start=?, duration=?, comment=? "
                "WHERE id=?",
                (computer, address, date, time_start, duration, comment, booking_id)
            )
            db.commit()
            flash("Бронирование обновлено!")
            return redirect(url_for("bookings"))

        return render_template("edit_booking.html", booking=booking)

    @app.route("/bookings/<int:booking_id>/delete", methods=["POST"])
    def delete_booking(booking_id):
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        booking = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if booking and (booking["user_id"] == session["user_id"] or session.get("is_admin")):
            db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
            db.commit()
            flash("Бронирование удалено!")
        return redirect(url_for("bookings"))

    # ── COMPUTER SELECTION ────────────────────────────────────────────────────

    @app.route("/select-computer")
    def select_computer():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db(app)
        # Get booked computers for today to show status
        booked = db.execute(
            "SELECT computer_number FROM bookings WHERE date = date('now')"
        ).fetchall()
        booked_numbers = {row["computer_number"] for row in booked}
        return render_template("select_computer.html", booked_numbers=booked_numbers)

    # ── ADMIN ─────────────────────────────────────────────────────────────────

    @app.route("/admin")
    def admin():
        if not session.get("is_admin"):
            flash("Недостаточно прав!")
            return redirect(url_for("profile"))
        db = get_db(app)
        users = db.execute("SELECT * FROM users ORDER BY is_admin DESC, full_name").fetchall()
        all_bookings = db.execute(
            "SELECT b.*, u.full_name, u.login FROM bookings b JOIN users u ON b.user_id=u.id "
            "ORDER BY b.date DESC, b.time_start"
        ).fetchall()
        return render_template("admin.html", users=users, all_bookings=all_bookings)

    @app.route("/admin/toggle-role/<int:user_id>", methods=["POST"])
    def toggle_role(user_id):
        if not session.get("is_admin"):
            return redirect(url_for("profile"))
        if user_id == session["user_id"]:
            flash("Нельзя изменить собственную роль!")
            return redirect(url_for("admin"))
        db = get_db(app)
        user = db.execute("SELECT is_admin FROM users WHERE id=?", (user_id,)).fetchone()
        if user:
            new_role = 0 if user["is_admin"] else 1
            db.execute("UPDATE users SET is_admin=? WHERE id=?", (new_role, user_id))
            db.commit()
        return redirect(url_for("admin"))

    @app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
    def admin_delete_user(user_id):
        if not session.get("is_admin"):
            return redirect(url_for("profile"))
        if user_id == session["user_id"]:
            flash("Нельзя удалить самого себя!")
            return redirect(url_for("admin"))
        db = get_db(app)
        db.execute("DELETE FROM bookings WHERE user_id=?", (user_id,))
        db.execute("DELETE FROM users WHERE id=?", (user_id,))
        db.commit()
        flash("Пользователь удалён!")
        return redirect(url_for("admin"))

    # ── IMPORT FROM PICKLE ────────────────────────────────────────────────────

    @app.route("/admin/import-pickle", methods=["POST"])
    def import_pickle():
        if not session.get("is_admin"):
            return redirect(url_for("profile"))
        pickle_path = app.config["PICKLE_PATH"]
        count = import_from_pickle(app, pickle_path)
        if count is not None:
            flash(f"Импортировано {count} пользователей из pickle!")
        else:
            flash("Ошибка импорта или файл не найден!")
        return redirect(url_for("admin"))

    return app
