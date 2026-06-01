"""
api_client.py — HTTP-клиент для REST API компьютерного клуба AU.TEAM.
Используется консольным приложением (ЛР4) вместо прямого доступа к данным.
"""

import urllib.request
import urllib.error
import json
import base64


class APIError(Exception):
    """Исключение при ошибке API."""
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class ClubAPIClient:
    """
    Клиент REST API компьютерного клуба.
    Использует только стандартную библиотеку Python (urllib).
    """

    def __init__(self, base_url: str = "http://127.0.0.1:5000"):
        self.base_url = base_url.rstrip("/")
        self.login: str | None = None
        self.password: str | None = None
        self.current_user: dict | None = None

    # ── internals ─────────────────────────────────────────────────────────────

    def _auth_header(self) -> dict:
        if self.login and self.password:
            creds = base64.b64encode(f"{self.login}:{self.password}".encode()).decode()
            return {"Authorization": f"Basic {creds}"}
        return {}

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        url = f"{self.base_url}/api/v1{path}"
        headers = {"Content-Type": "application/json", **self._auth_header()}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            try:
                error_body = json.loads(e.read().decode())
                msg = error_body.get("error", str(e))
            except Exception:
                msg = str(e)
            raise APIError(msg, e.code)
        except urllib.error.URLError as e:
            raise APIError(f"Сервер недоступен: {e.reason}")

    # ── auth ──────────────────────────────────────────────────────────────────

    def authenticate(self, login: str, password: str) -> dict:
        """Проверить учётные данные и сохранить их для последующих запросов."""
        # Временно установить, чтобы запрос прошёл
        self.login = login
        self.password = password
        try:
            result = self._request("POST", "/auth/login", {"login": login, "password": password})
            self.current_user = result.get("user")
            return self.current_user
        except APIError:
            self.login = None
            self.password = None
            raise

    def register(self, login: str, password: str, full_name: str = "", phone: str = "") -> dict:
        return self._request("POST", "/auth/register", {
            "login": login, "password": password,
            "full_name": full_name, "phone": phone,
        })

    def logout(self):
        self.login = None
        self.password = None
        self.current_user = None

    # ── users ─────────────────────────────────────────────────────────────────

    def get_users(self) -> list[dict]:
        return self._request("GET", "/users")["users"]

    def get_user(self, user_id: int) -> dict:
        return self._request("GET", f"/users/{user_id}")

    def update_user(self, user_id: int, **fields) -> dict:
        return self._request("PUT", f"/users/{user_id}", fields)

    def delete_user(self, user_id: int) -> dict:
        return self._request("DELETE", f"/users/{user_id}")

    def toggle_role(self, user_id: int, is_admin: bool) -> dict:
        return self._request("PATCH", f"/users/{user_id}/role", {"is_admin": is_admin})

    # ── bookings ──────────────────────────────────────────────────────────────

    def get_bookings(self, user_id: int | None = None) -> list[dict]:
        path = "/bookings"
        if user_id is not None:
            path += f"?user_id={user_id}"
        return self._request("GET", path)["bookings"]

    def get_booking(self, booking_id: int) -> dict:
        return self._request("GET", f"/bookings/{booking_id}")

    def create_booking(self, computer_number: str, date: str, time_start: str,
                       duration: int = 1, address: str = "Волгина 2к2",
                       comment: str = "", user_id: int | None = None) -> dict:
        body = {
            "computer_number": computer_number,
            "date": date,
            "time_start": time_start,
            "duration": duration,
            "address": address,
            "comment": comment,
        }
        if user_id is not None:
            body["user_id"] = user_id
        return self._request("POST", "/bookings", body)

    def update_booking(self, booking_id: int, **fields) -> dict:
        return self._request("PUT", f"/bookings/{booking_id}", fields)

    def delete_booking(self, booking_id: int) -> dict:
        return self._request("DELETE", f"/bookings/{booking_id}")

    # ── computers ─────────────────────────────────────────────────────────────

    def get_computers(self, date: str = "") -> list[dict]:
        path = "/computers"
        if date:
            path += f"?date={date}"
        return self._request("GET", path)["computers"]

    # ── admin ─────────────────────────────────────────────────────────────────

    def import_pickle(self) -> dict:
        return self._request("POST", "/admin/import-pickle")
