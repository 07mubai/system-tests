import time
from collections import deque
from datetime import datetime, timezone
from support.auth_api import AuthAPI, require_success

def wait_until_time(deadline):
    while time.monotonic() < deadline:
        time.sleep(min(0.5, deadline - time.monotonic()))

class Throttle:
    """Conservative sliding window for all test-generated password-login requests."""
    def __init__(self):
        self.attempts = deque()
    def reserve(self):
        now = time.monotonic()
        while self.attempts and now - self.attempts[0] >= 62:
            self.attempts.popleft()
        if len(self.attempts) >= 4:
            wait_until_time(self.attempts[0] + 62)
            return self.reserve()
        self.attempts.append(time.monotonic())
    def wait_window_clear(self):
        """Wait until the server's 60-second IP login window is over before a deliberate burst."""
        if self.attempts:
            wait_until_time(self.attempts[-1] + 62)
        self.attempts.clear()

class Runtime:
    def __init__(self, settings, request):
        self.settings = settings
        self.api = AuthAPI(request, settings.base_url, settings.redactor)
        self.throttle = Throttle()
        # The server allows one code send per contact per 60 seconds; remember our own sends.
        self._send_slots = {}
        self.sessions = []
        self.events = []
        self.cleanup = []
        self.case = "bootstrap"
    def mark_code_sent(self, contact):
        self._send_slots[contact.lower()] = time.monotonic()
    def wait_send_slot(self, contact):
        last = self._send_slots.get(contact.lower())
        if last is not None and time.monotonic() - last < 62:
            wait_until_time(last + 62)
    def event(self, kind, **details):
        self.events.append({"time": datetime.now(timezone.utc).isoformat(), "case": self.case, "kind": kind, **details})
    def remember(self, data):
        if not isinstance(data, dict) or not data.get("access_token"):
            return
        self.settings.redactor.add(data.get("access_token"), data.get("refresh_token"))
        if not any(x["access_token"] == data["access_token"] for x in self.sessions):
            self.sessions.append({"case": self.case, **data})
    def prepare_account(self, account):
        if account.user_id:
            return account
        self.throttle.reserve()
        data = require_success(self.api.call("POST", "/auth/login/contact", body={"contact": account.contact, "password": account.password}), "dedicated account identity preflight")
        self.remember(data)
        user = data.get("user") or {}
        self.settings.redactor.add(user.get("username"), user.get("nickname"), user.get("user_id"), user.get("home_space_id"))
        assert user.get("user_id") and user.get("username"), "Preflight identity is incomplete"
        account.user_id = str(user["user_id"])
        account.home_space_id = str(user.get("home_space_id", ""))
        account.username = user["username"]
        self.event("account_identity_preflight", account=account.alias, transport="api", source="configured contact/password")
        return account
    def capture_response(self, response):
        if response.request.method != "POST" or not any(response.url.endswith(x) for x in
            ("/auth/login/contact", "/auth/refresh")):
            return
        try:
            body = response.json()
            if body.get("code") == 0:
                self.remember(body.get("data"))
        except Exception:
            pass
    def cleanup_since(self, offset):
        problems = []
        for session in self.sessions[offset:]:
            if self.api.unavailable_reason:
                self.cleanup.append({"case": session["case"], "resource": "test_session", "status": "cleanup_pending"})
                problems.append("cleanup_pending")
                continue
            try:
                me = self.api.me(session["access_token"])
                if me.ok:
                    revoke = self.api.logout(session["access_token"])
                    after = self.api.me(session["access_token"])
                    ok = revoke.ok and not after.ok
                    status = "revoked_and_verified" if ok else "cleanup_failed"
                else:
                    from support.auth_api import require_denied
                    require_denied(me)
                    ok, status = True, "already_revoked_or_rotated"
                self.cleanup.append({"case": session["case"], "resource": "test_session", "status": status})
                if not ok:problems.append(status)
            except Exception:
                self.cleanup.append({"case": session["case"], "resource": "test_session", "status": "cleanup_error"})
                problems.append("cleanup_error")
        return problems
