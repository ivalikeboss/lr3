"""
console_api.py — Консольное приложение ЛР4.
Использует REST API WSGI-приложения (ЛР3) вместо прямой работы с данными.

Запуск:  python console_api.py [--url http://host:port]
По умолчанию подключается к http://127.0.0.1:5000
"""

import sys
import argparse
from api_client import ClubAPIClient, APIError

# ── вспомогательные функции ────────────────────────────────────────────────────

SEP = "=" * 50


def sep(title: str = ""):
    if title:
        print(f"\n{SEP}")
        print(title)
        print(SEP)
    else:
        print(SEP)


def pause():
    input("\nНажмите Enter для продолжения...")


def ask(prompt: str, default: str = "") -> str:
    if default:
        value = input(f"{prompt} [{default}]: ").strip()
        return value if value else default
    return input(f"{prompt}: ").strip()


def print_booking(b: dict, index: int | None = None):
    prefix = f"{index}. " if index is not None else "   "
    print(
        f"{prefix}ID:{b.get('id')} Компьютер №{b.get('computer_number')}, "
        f"Дата: {b.get('date')}, Время: {b.get('time_start')}, "
        f"Длит.: {b.get('duration')} ч.  Адрес: {b.get('address', '')}  "
        f"Комм.: {b.get('comment', '') or '—'}"
    )


def print_user(u: dict, index: int | None = None):
    prefix = f"{index}. " if index is not None else "   "
    role = "Администратор" if u.get("is_admin") else "Пользователь"
    print(f"{prefix}ID:{u.get('id')} {u.get('login')} | {u.get('full_name', '')} | {role}")


# ── экраны ────────────────────────────────────────────────────────────────────

class ConsoleApp:
    def __init__(self, base_url: str):
        self.client = ClubAPIClient(base_url)
        self.running = True

    # ── главное меню ──────────────────────────────────────────────────────────

    def run(self):
        print(f"\n{'*' * 50}")
        print("   AU.TEAM Cyber Sport Arena — Консоль (ЛР4)")
        print(f"   Сервер: {self.client.base_url}")
        print(f"{'*' * 50}")
        while self.running:
            self._main_menu()

    def _main_menu(self):
        sep("ГЛАВНОЕ МЕНЮ")
        print("1. Войти")
        print("2. Зарегистрироваться")
        print("3. Выход")
        sep()
        choice = ask("Выберите действие")
        actions = {
            "1": self._login,
            "2": self._register,
            "3": self._exit,
        }
        action = actions.get(choice)
        if action:
            action()
        else:
            print("Неверный выбор!")

    # ── вход / регистрация ────────────────────────────────────────────────────

    def _login(self):
        sep("ВХОД В АККАУНТ")
        login = ask("Логин")
        password = ask("Пароль")
        try:
            user = self.client.authenticate(login, password)
            role = "Администратор" if user.get("is_admin") else "Пользователь"
            print(f"\n✓ Добро пожаловать, {user.get('full_name') or login}! ({role})")
            if user.get("is_admin"):
                self._admin_menu()
            else:
                self._user_menu()
        except APIError as e:
            print(f"Ошибка входа: {e}")

    def _register(self):
        sep("РЕГИСТРАЦИЯ")
        login = ask("Логин")
        password = ask("Пароль")
        full_name = ask("ФИО (необязательно)")
        phone = ask("Телефон (необязательно)")
        try:
            result = self.client.register(login, password, full_name, phone)
            print(f"✓ Аккаунт создан (ID: {result.get('user_id')}). Войдите в систему.")
        except APIError as e:
            print(f"Ошибка регистрации: {e}")

    def _exit(self):
        print("\nДо свидания!")
        self.running = False

    # ── меню пользователя ─────────────────────────────────────────────────────

    def _user_menu(self):
        while self.client.current_user:
            user = self.client.current_user
            sep(f"МЕНЮ ПОЛЬЗОВАТЕЛЯ: {user.get('full_name') or user.get('login')}")
            print("1. Мои бронирования")
            print("2. Новое бронирование")
            print("3. Изменить бронирование")
            print("4. Удалить бронирование")
            print("5. Доступность компьютеров")
            print("6. Выход (смена аккаунта)")
            sep()
            choice = ask("Выберите действие")
            actions = {
                "1": self._show_my_bookings,
                "2": self._new_booking,
                "3": self._edit_booking,
                "4": self._delete_booking,
                "5": self._show_computers,
                "6": self._logout,
            }
            action = actions.get(choice)
            if action:
                action()
            else:
                print("Неверный выбор!")

    # ── меню администратора ───────────────────────────────────────────────────

    def _admin_menu(self):
        while self.client.current_user:
            user = self.client.current_user
            sep(f"МЕНЮ АДМИНИСТРАТОРА: {user.get('full_name') or user.get('login')}")
            print("── Бронирования ──")
            print("1. Мои бронирования")
            print("2. Новое бронирование")
            print("3. Изменить бронирование")
            print("4. Удалить бронирование")
            print("\n── Все пользователи ──")
            print("5. Список всех пользователей")
            print("6. Все бронирования клуба")
            print("7. Удалить бронирование любого пользователя")
            print("8. Изменить роль пользователя")
            print("9. Удалить пользователя")
            print("\n── Система ──")
            print("10. Импортировать данные из pickle (ЛР1)")
            print("11. Доступность компьютеров")
            print("12. Выход (смена аккаунта)")
            sep()
            choice = ask("Выберите действие")
            actions = {
                "1": self._show_my_bookings,
                "2": self._new_booking,
                "3": self._edit_booking,
                "4": self._delete_booking,
                "5": self._admin_list_users,
                "6": self._admin_all_bookings,
                "7": self._admin_delete_any_booking,
                "8": self._admin_change_role,
                "9": self._admin_delete_user,
                "10": self._admin_import_pickle,
                "11": self._show_computers,
                "12": self._logout,
            }
            action = actions.get(choice)
            if action:
                action()
            else:
                print("Неверный выбор!")

    # ── общие операции ────────────────────────────────────────────────────────

    def _logout(self):
        name = self.client.current_user.get("full_name") or self.client.current_user.get("login")
        self.client.logout()
        print(f"Выход из профиля: {name}")

    def _show_my_bookings(self):
        sep("МОИ БРОНИРОВАНИЯ")
        try:
            bookings = self.client.get_bookings()
            if not bookings:
                print("У вас нет бронирований.")
            else:
                for i, b in enumerate(bookings, 1):
                    print_booking(b, i)
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _new_booking(self):
        sep("НОВОЕ БРОНИРОВАНИЕ")
        computer = ask("Номер компьютера (1-12)")
        date = ask("Дата (ГГГГ-ММ-ДД)")
        time_start = ask("Время начала (ЧЧ:ММ)")
        duration = ask("Длительность (часов)", "1")
        address = ask("Адрес", "Волгина 2к2")
        comment = ask("Комментарий (необязательно)")
        try:
            result = self.client.create_booking(
                computer_number=computer, date=date, time_start=time_start,
                duration=int(duration), address=address, comment=comment,
            )
            print(f"✓ Бронирование создано (ID: {result.get('booking_id')})")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _edit_booking(self):
        sep("ИЗМЕНИТЬ БРОНИРОВАНИЕ")
        try:
            bookings = self.client.get_bookings()
            if not bookings:
                print("У вас нет бронирований.")
                pause()
                return
            for i, b in enumerate(bookings, 1):
                print_booking(b, i)
            idx = ask("Введите номер бронирования")
            try:
                booking = bookings[int(idx) - 1]
            except (ValueError, IndexError):
                print("Неверный номер!")
                pause()
                return
            print(f"\nРедактирование бронирования ID:{booking['id']}")
            computer = ask("Номер компьютера", str(booking["computer_number"]))
            date = ask("Дата (ГГГГ-ММ-ДД)", booking["date"])
            time_start = ask("Время начала (ЧЧ:ММ)", booking["time_start"])
            duration = ask("Длительность (часов)", str(booking["duration"]))
            address = ask("Адрес", booking.get("address", "Волгина 2к2"))
            comment = ask("Комментарий", booking.get("comment", ""))
            self.client.update_booking(
                booking["id"],
                computer_number=computer, date=date, time_start=time_start,
                duration=int(duration), address=address, comment=comment,
            )
            print("✓ Бронирование обновлено!")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _delete_booking(self):
        sep("УДАЛИТЬ БРОНИРОВАНИЕ")
        try:
            bookings = self.client.get_bookings()
            if not bookings:
                print("У вас нет бронирований.")
                pause()
                return
            for i, b in enumerate(bookings, 1):
                print_booking(b, i)
            idx = ask("Введите номер бронирования")
            try:
                booking = bookings[int(idx) - 1]
            except (ValueError, IndexError):
                print("Неверный номер!")
                pause()
                return
            confirm = ask(f"Удалить бронирование ID:{booking['id']}? (да/нет)")
            if confirm.lower() in ("да", "yes", "y", "д"):
                self.client.delete_booking(booking["id"])
                print("✓ Бронирование удалено!")
            else:
                print("Отменено.")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _show_computers(self):
        sep("ДОСТУПНОСТЬ КОМПЬЮТЕРОВ")
        date = ask("Дата (ГГГГ-ММ-ДД, Enter = сегодня)")
        try:
            computers = self.client.get_computers(date)
            print()
            for c in computers:
                status = "🔴 Занят" if c["is_booked"] else "🟢 Свободен"
                print(f"  Компьютер {int(c['number']):2d}: {status}")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    # ── администраторские операции ────────────────────────────────────────────

    def _admin_list_users(self):
        sep("ВСЕ ПОЛЬЗОВАТЕЛИ")
        try:
            users = self.client.get_users()
            if not users:
                print("Список пользователей пуст.")
            else:
                for i, u in enumerate(users, 1):
                    print_user(u, i)
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _admin_all_bookings(self):
        sep("ВСЕ БРОНИРОВАНИЯ КЛУБА")
        try:
            bookings = self.client.get_bookings()
            if not bookings:
                print("Бронирований нет.")
            else:
                for i, b in enumerate(bookings, 1):
                    user_info = f"  (пользователь: {b.get('login', '?')})"
                    print_booking(b, i)
                    print(user_info)
            print(f"\nВсего: {len(bookings)}")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _admin_delete_any_booking(self):
        sep("УДАЛИТЬ ЧУЖОЕ БРОНИРОВАНИЕ")
        try:
            bookings = self.client.get_bookings()
            if not bookings:
                print("Бронирований нет.")
                pause()
                return
            for i, b in enumerate(bookings, 1):
                print_booking(b, i)
                print(f"     (пользователь: {b.get('login', '?')})")
            idx = ask("Введите номер бронирования")
            try:
                booking = bookings[int(idx) - 1]
            except (ValueError, IndexError):
                print("Неверный номер!")
                pause()
                return
            self.client.delete_booking(booking["id"])
            print("✓ Бронирование удалено!")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _admin_change_role(self):
        sep("ИЗМЕНИТЬ РОЛЬ ПОЛЬЗОВАТЕЛЯ")
        try:
            users = self.client.get_users()
            if not users:
                print("Список пользователей пуст.")
                pause()
                return
            for i, u in enumerate(users, 1):
                print_user(u, i)
            idx = ask("Введите номер пользователя")
            try:
                user = users[int(idx) - 1]
            except (ValueError, IndexError):
                print("Неверный номер!")
                pause()
                return
            current_role = "Администратор" if user.get("is_admin") else "Пользователь"
            print(f"\nТекущая роль {user.get('login')}: {current_role}")
            new_role_input = ask("Сделать администратором? (да/нет)")
            is_admin = new_role_input.lower() in ("да", "yes", "y", "1", "д")
            self.client.toggle_role(user["id"], is_admin)
            print(f"✓ Роль изменена на: {'Администратор' if is_admin else 'Пользователь'}")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _admin_delete_user(self):
        sep("УДАЛИТЬ ПОЛЬЗОВАТЕЛЯ")
        try:
            users = self.client.get_users()
            if not users:
                print("Список пользователей пуст.")
                pause()
                return
            for i, u in enumerate(users, 1):
                print_user(u, i)
            idx = ask("Введите номер пользователя")
            try:
                user = users[int(idx) - 1]
            except (ValueError, IndexError):
                print("Неверный номер!")
                pause()
                return
            confirm = ask(f"Удалить пользователя {user.get('login')}? (да/нет)")
            if confirm.lower() in ("да", "yes", "y", "д"):
                self.client.delete_user(user["id"])
                print("✓ Пользователь удалён!")
            else:
                print("Отменено.")
        except APIError as e:
            print(f"Ошибка: {e}")
        pause()

    def _admin_import_pickle(self):
        sep("ИМПОРТ ИЗ PICKLE")
        print("Будут импортированы данные из файла club_data.pkl (ЛР1/ЛР2).")
        confirm = ask("Продолжить? (да/нет)")
        if confirm.lower() in ("да", "yes", "y", "д"):
            try:
                result = self.client.import_pickle()
                print(f"✓ Импортировано пользователей: {result.get('imported')}")
            except APIError as e:
                print(f"Ошибка: {e}")
        else:
            print("Отменено.")
        pause()


# ── точка входа ────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="AU.TEAM Console Client (ЛР4)")
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:5000",
        help="Базовый URL WSGI-сервера (по умолчанию: http://127.0.0.1:5000)",
    )
    args = parser.parse_args()
    app = ConsoleApp(args.url)
    try:
        app.run()
    except KeyboardInterrupt:
        print("\n\nПрерывание. До свидания!")
        sys.exit(0)


if __name__ == "__main__":
    main()
