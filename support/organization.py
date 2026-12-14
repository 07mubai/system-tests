"""Enterprise Administration contracts verified against os-beta on 2026-12-11.

Every field name here was read back from the live service, not guessed:
- department create/rename uses ``dept_name``; ids are strings
- department members are changed with POST ``add_user_ids`` / ``remove_user_ids``
- creating a user with ``department_id`` establishes membership in one call
- purge is refused with 40900 while the department has enabled members
- group access is read back from ``app-access/{app}/members`` (the subject
  endpoint answers 410 for groups)
- audit logs return ``{list, page, page_size, total}``
"""
import json
import os
from datetime import datetime

from support.auth_api import result

BASE = "/api/v1"
FIXTURE_PASSWORD = os.environ.get("ORG_FIXTURE_PASSWORD", "StAuto@2026")


class Fixtures:
    """Run-unique names. Department/group names and phone numbers collide across runs."""

    def __init__(self):
        self.stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        self.seq = 0

    def next(self):
        self.seq += 1
        return self.seq

    def name(self, label):
        return f"QA-ORG-{self.stamp}-{label}-{self.next():02d}"

    def phone(self):
        return f"139{self.stamp[8:14]}{self.next():02d}"

    def user(self, label):
        seq = self.next()
        return {"username": f"qaorg{self.stamp}{seq:02d}", "nickname": f"QA组织用户-{label}-{seq:02d}",
                "phone": f"139{self.stamp[8:14]}{seq % 100:02d}", "password": FIXTURE_PASSWORD}


def ok(res, purpose):
    assert res.ok, f"{purpose}: HTTP={res.status}, business_code={res.code}"
    return res.data


def code_is(res, expected, purpose):
    assert res.code == expected, f"{purpose}: expected {expected}, got {res.code} (HTTP {res.status})"


class OrganizationAPI:
    """Bearer client bound to one logged-in desktop session."""

    def __init__(self, request, base_url, token):
        self.request, self.base_url, self.token = request, base_url, token

    def call(self, method, path, body=None, params=None):
        response = self.request.fetch(
            self.base_url + path, method=method, params=params,
            data=json.dumps(body, ensure_ascii=False) if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
            timeout=30000)
        try:
            return result(response)
        finally:
            response.dispose()

    def get(self, path, params=None):
        return self.call("GET", path, params=params)

    # --- departments -------------------------------------------------------
    def create_dept(self, name, parent_id=None):
        body = {"dept_name": name}
        if parent_id is not None:
            body["parent_id"] = str(parent_id)
        return self.call("POST", BASE + "/departments", body)

    def dept(self, dept_id):
        return self.get(f"{BASE}/departments/{dept_id}")

    def rename_dept(self, dept_id, name):
        return self.call("PUT", f"{BASE}/departments/{dept_id}", {"dept_name": name})

    def disable_dept(self, dept_id):
        return self.call("DELETE", f"{BASE}/departments/{dept_id}")

    def purge_dept(self, dept_id):
        return self.call("DELETE", f"{BASE}/departments/{dept_id}/purge")

    def dept_members(self, dept_id):
        return self.get(f"{BASE}/departments/{dept_id}/members")

    def add_dept_members(self, dept_id, user_ids):
        return self.call("POST", f"{BASE}/departments/{dept_id}/members",
                         {"add_user_ids": [int(x) for x in user_ids]})

    def remove_dept_members(self, dept_id, user_ids, target_dept_id=None):
        body = {"remove_user_ids": [int(x) for x in user_ids]}
        if target_dept_id is not None:
            body["target_dept_id"] = int(target_dept_id)
        return self.call("POST", f"{BASE}/departments/{dept_id}/members", body)

    # --- users -------------------------------------------------------------
    def create_user(self, user, department_id=None):
        body = dict(user)
        if department_id is not None:
            body["department_id"] = int(department_id)
        return self.call("POST", BASE + "/users", body)

    def user(self, user_id):
        return self.get(f"{BASE}/users/{user_id}")

    def update_user(self, user_id, body):
        return self.call("PUT", f"{BASE}/users/{user_id}", body)

    def disable_user(self, user_id):
        return self.call("POST", f"{BASE}/users/{user_id}/disable")

    def enable_user(self, user_id):
        return self.call("POST", f"{BASE}/users/{user_id}/enable")

    def set_user_department(self, user_id, department_id):
        return self.call("PUT", f"{BASE}/users/{user_id}/department", {"department_id": department_id})

    # --- groups and access -------------------------------------------------
    def create_group(self, name):
        return self.call("POST", BASE + "/groups", {"name": name})

    def update_group(self, group_id, name):
        return self.call("PUT", f"{BASE}/groups/{group_id}", {"name": name})

    def delete_group(self, group_id):
        return self.call("DELETE", f"{BASE}/groups/{group_id}")

    def group_members(self, group_id):
        return self.get(f"{BASE}/groups/{group_id}/members")

    def add_group_members(self, group_id, user_ids):
        return self.call("POST", f"{BASE}/groups/{group_id}/members",
                         {"user_ids": [str(x) for x in user_ids]})

    def remove_group_member(self, group_id, user_id):
        return self.call("DELETE", f"{BASE}/groups/{group_id}/members/{user_id}")

    def grant_access(self, app_key, subject_type, subject_id, perm_mask):
        return self.call("PUT", f"{BASE}/app-access/{app_key}/whitelist",
                         {"subject_type": subject_type, "subject_id": str(subject_id),
                          "perm_mask": perm_mask})

    def revoke_access(self, app_key, subject_type, subject_id):
        return self.call("DELETE", f"{BASE}/app-access/{app_key}/whitelist/{subject_type}/{subject_id}")

    def app_members(self, app_key):
        return self.get(f"{BASE}/app-access/{app_key}/members")

    # --- audit -------------------------------------------------------------
    def audit_logs(self, **query):
        params = {k: str(v) for k, v in query.items() if v is not None and v != ""}
        return self.get(BASE + "/audit-logs", params or None)

    def audit_detail(self, log_id):
        return self.get(f"{BASE}/audit-logs/{log_id}")


def whitelist_entries(res):
    data = ok(res, "read application whitelist") or {}
    return data.get("whitelist") or []


def has_subject(entries, subject_type, subject_id):
    return any(x.get("subject_type") == subject_type and str(x.get("subject_id")) == str(subject_id)
               for x in entries)


def dump(data):
    return json.dumps(data, ensure_ascii=False)
