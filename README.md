# AU.TEAM — Cyber Sport Arena
## Лабораторная работа №3 — WSGI / Flask + SQLite

### Структура проекта
```
auteam/
├── app.py               # Точка входа (WSGI: application = create_app())
├── requirements.txt
├── data/                # SQLite DB + pickle (создаётся автоматически)
└── app/
    ├── __init__.py      # Flask factory + все маршруты
    ├── database.py      # init_db, get_db, import_from_pickle
    ├── templates/
    │   ├── base.html
    │   ├── index.html
    │   ├── login.html
    │   ├── register.html
    │   ├── profile.html
    │   ├── edit_profile.html
    │   ├── bookings.html
    │   ├── new_booking.html
    │   ├── edit_booking.html
    │   ├── select_computer.html
    │   └── admin.html
    └── static/          # Для статики при необходимости
```

### Запуск

```bash
pip install -r requirements.txt
python app.py
```

Или как WSGI (gunicorn):
```bash
gunicorn app:application
```

### Импорт из ЛР1 (pickle)
Скопируйте `club_data.pkl` в папку `data/`, затем в панели администратора
нажмите «Импортировать из pickle». Импортированные пользователи получают
пароль `imported123` — рекомендуется сменить.

### Требования задания (отметки)
- ✅ WSGI-приложение на Flask
- ✅ База данных SQLite в подкаталоге `data/`
- ✅ Шаблоны в `app/templates/`
- ✅ Механизм подстановки параметров DB-API (`?` placeholders)
- ✅ Импорт из pickle ЛР1
- ✅ Дизайн соответствует макетам ЛР1 (чёрный фон, жёлтые акценты)
- ✅ Система ролей (is_admin)
- ✅ Без JavaScript (кроме минимального для confirm-диалога выбора компьютера)
