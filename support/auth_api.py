from dataclasses import dataclass, field
from playwright.sync_api import Error as PlaywrightError
from support.execution import is_closed_error

@dataclass(repr=False)
class Result:
    status: int
    payload: dict = field(repr=False)
    @property
    def code(self):
        return self.payload.get("code")
    @property
    def data(self):
        return self.payload.get("data")
    @property
    def ok(self):
        return self.status == 200 and self.code == 0
    def __repr__(self):
        return f"Result(http={self.status}, business_code={self.code})"

def result(response):
    try:
        body = response.json()
    except Exception:
        raise AssertionError(f"Expected JSON response, HTTP {response.status}") from None
    assert isinstance(body, dict), "Expected object business envelope"
    assert isinstance(body.get("code"), int), "Missing numeric business code"
    return Result(response.status, body)

def require_success(res, purpose):
    assert res.ok, f"{purpose}: HTTP={res.status}, business_code={res.code}"
    return res.data

def require_denied(res):
    assert not res.ok, "Protected operation unexpectedly accepted"
    assert res.status in (401, 403) or (isinstance(res.code, int) and 40100 <= res.code < 40400), \
        f"Expected auth/access rejection, HTTP={res.status}, business_code={res.code}"
    assert not isinstance(res.data, dict) or not res.data.get("access_token"), "Denial returned credentials"

class AuthAPI:
    def __init__(self, request, base_url, redactor):
        self.request, self.base_url, self.redactor = request, base_url, redactor
        self.unavailable_reason = None
    def call(self, method, path, token=None, body=None):
        if self.unavailable_reason:
            raise PlaywrightError(self.unavailable_reason)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            res = result(self.request.fetch(self.base_url + "/api/v1" + path,
                                           method=method, headers=headers, data=body, timeout=30000))
        except PlaywrightError as error:
            if is_closed_error(error):
                self.unavailable_reason = "[INFRA] APIRequestContext unavailable: Playwright connection closed"
            raise
        if isinstance(res.data, dict):
            self.redactor.add(res.data.get("access_token"), res.data.get("refresh_token"), res.data.get("dev_code"))
        return res
    def me(self, token=None):
        return self.call("GET", "/auth/me", token)
    def logout(self, token):
        return self.call("POST", "/auth/logout", token)
