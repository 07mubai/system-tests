"""Local configuration and secrets. No credentials are copied into the project."""
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from support.feedback_scope import ROLE_LABELS

ROOT = Path(__file__).resolve().parents[1]

def load_environments():
    return json.loads((ROOT / "config/environments.json").read_text(encoding="utf-8"))


@dataclass(repr=False)
class Account:
    alias: str
    role: str = field(default="", repr=False, kw_only=True)
    contact: str = field(repr=False)
    password: str = field(repr=False)
    phone: str = field(default="", repr=False)
    username: str = field(default="", repr=False)
    user_id: str = field(default="", repr=False)
    home_space_id: str = field(default="", repr=False)
    def __repr__(self):
        return f"Account({self.alias})"

class Redactor:
    def __init__(self):
        self.values = set()
    def add(self, *values):
        self.values.update(str(v) for v in values if v and len(str(v)) >= 4)
    def clean_data(self, value):
        """Redact leaves before JSON encoding so numeric identifiers remain valid JSON."""
        if isinstance(value, dict):
            return {str(k): self.clean_data(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.clean_data(v) for v in value]
        if isinstance(value, str):
            return self.clean(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            cleaned = self.clean(str(value))
            return cleaned if cleaned != str(value) else value
        return value

    def clean(self, value):
        text = str(value)
        for secret in sorted(self.values, key=len, reverse=True):
            text = text.replace(secret, "[REDACTED]")
        text = re.sub(r"(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", text)
        text = re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[TOKEN]", text)
        text = re.sub(r"\b1[3-9]\d{9}\b", "[PHONE]", text)
        text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
        text = re.sub(r"(?i)(X-Amz-(?:Signature|Credential|Security-Token)=)[^&\s\"<>]+", r"\1[REDACTED]", text)
        return text

def normalize_target_url(value):
    """Match environment origins, including an optional trailing slash."""
    parsed = urlsplit(value.strip())
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path not in ("", "/")):
        raise ValueError("target-url must be an HTTP(S) site root without credentials, path, query or fragment")
    port = parsed.port
    host = parsed.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    if port and (parsed.scheme, port) not in (("https", 443), ("http", 80)):
        host += f":{port}"
    return f"{parsed.scheme}://{host}"


class Settings:
    def __init__(self, config):
        defaults = json.loads((ROOT / "config/settings.example.json").read_text(encoding="utf-8"))
        local = ROOT / "config/settings.local.json"
        if local.exists():
            defaults.update(json.loads(local.read_text(encoding="utf-8-sig")))
        self.base_url = normalize_target_url(config.getoption("target_url"))
        self.stage = config.getoption("stage")
        environments = load_environments()
        legacy_test_url = normalize_target_url(environments["legacy_pre_release"])
        known_stages = {normalize_target_url(environments[key]): "pre_release"
                        for key in ("pre_release", "legacy_pre_release")}
        known_stages.update({normalize_target_url(url): "post_release"
                             for url in environments["production_choices"]})
        profiles = {}
        for url, profile in defaults.get("environment_profiles", {}).items():
            origin = normalize_target_url(url)
            if origin in profiles:
                raise ValueError("Duplicate environment profile after URL normalization")
            if not isinstance(profile, dict) or profile.get("stage") not in ("pre_release", "post_release"):
                raise ValueError("Each environment profile must specify stage: pre_release or post_release")
            if origin in known_stages and profile["stage"] != known_stages[origin]:
                raise ValueError("Environment profile stage conflicts with config/environments.json")
            known_stages[origin] = profile["stage"]
            profiles[origin] = profile
        if known_stages.get(self.base_url) != self.stage:
            raise ValueError("Target URL and stage do not match; configure its environment_profiles entry")
        if self.stage == "post_release" and not config.getoption("production_selected"):
            raise ValueError("Production requires an explicit environment selection for THIS run")
        self.profile_selected = self.base_url in profiles
        self.options = dict(defaults)
        self.options.pop("environment_profiles", None)
        # Legacy global identities belong only to the original test environment.
        # A selected profile owns all identity settings, including privileged cleanup.
        identity_keys = ("accounts", "folder_account_aliases", "permission_cleanup_account", "credentials_file",
                         "feedback_account_aliases", "organization_account_aliases",
                         "verification_contacts", "verification_code_sources")
        if self.profile_selected or self.base_url != legacy_test_url:
            for key in identity_keys:
                self.options.pop(key, None)
        if self.profile_selected:
            self.options.update(profiles[self.base_url])
        self.credentials_file = self.options.get("credentials_file")
        if not self.profile_selected and self.base_url == legacy_test_url:
            self.credentials_file = os.environ.get("ZLEAP_CREDENTIALS_FILE", self.credentials_file)
        self.enterprise_scope = profiles.get(self.base_url, {}).get("enterprise_scope", "multiple")
        if self.enterprise_scope not in ("single", "multiple"):
            raise ValueError("enterprise_scope must be single or multiple")
        self.redactor = Redactor()
        self.accounts = self._accounts()
        aliases = [a.alias for a in self.accounts]
        if len(aliases) != len(set(aliases)) or len({a.contact for a in self.accounts}) != len(self.accounts):
            raise ValueError("Account aliases and login contacts must be distinct within an environment")
        for alias in self.options.get("folder_account_aliases", []):
            if alias not in aliases:
                raise ValueError("folder_account_aliases refers to an unconfigured account")
        feedback_aliases = self.options.get("feedback_account_aliases", {})
        if not isinstance(feedback_aliases, dict) or any(
            role not in ROLE_LABELS or not isinstance(alias, str) or alias not in aliases
            for role, alias in feedback_aliases.items()
        ):
            raise ValueError("feedback_account_aliases must map supported roles to configured account aliases")
        if len(feedback_aliases) != len(set(feedback_aliases.values())):
            raise ValueError("feedback_account_aliases must refer to distinct accounts")
        for a in self.accounts:
            self.redactor.add(a.contact, a.password, a.phone)
        self.verification_contacts = self._verification_contacts()
        self.code_sources = self._code_sources()

    def _code_sources(self):
        """Optional sources for reading a delivered verification code (never logged or committed)."""
        raw = self.options.get("verification_code_sources") or {}
        if not isinstance(raw, dict) or set(raw) - {"phone", "email"}:
            raise ValueError("verification_code_sources must map phone/email to source objects")
        sources = {}
        for kind, entry in raw.items():
            if not isinstance(entry, dict) or entry.get("mode") not in ("dev_code", "imap"):
                raise ValueError("Each verification_code_sources entry needs mode: dev_code or imap")
            if entry["mode"] == "dev_code":
                sources[kind] = {"mode": "dev_code"}
                continue
            allowed = {"mode", "host", "port", "username", "password", "mailbox", "sender", "timeout_seconds"}
            if set(entry) - allowed:
                raise ValueError("verification_code_sources imap entries allow host, port, username, password, mailbox, sender, timeout_seconds")
            source = {"mode": "imap", "port": 993, "mailbox": "INBOX", "sender": "", "timeout_seconds": 120}
            source.update(entry)
            for key in ("host", "username", "password"):
                if not isinstance(source.get(key), str) or not source[key].strip():
                    raise ValueError(f"verification_code_sources imap entry needs nonempty {key}")
            if not isinstance(source["port"], int) or not 1 <= source["port"] <= 65535:
                raise ValueError("verification_code_sources imap port must be an integer port")
            source["timeout_seconds"] = float(source["timeout_seconds"])
            if source["timeout_seconds"] <= 0:
                raise ValueError("verification_code_sources imap timeout_seconds must be positive")
            self.redactor.add(source["password"])
            sources[kind] = source
        return sources

    def _verification_contacts(self):
        """Contacts used by the verification-code sending and login cases."""
        raw = self.options.get("verification_contacts") or {}
        if not isinstance(raw, dict) or set(raw) - {"phone", "email"}:
            raise ValueError("verification_contacts must map phone/email to contacts")
        contacts = {}
        for kind, value in raw.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError("verification_contacts entries must be nonempty strings")
            contacts[kind] = value.strip()
        for value in contacts.values():
            self.redactor.add(value)
        return contacts

    @staticmethod
    def _account(row):
        if not isinstance(row, dict):
            raise ValueError("Each accounts entry must be an object")
        # Empty template rows are unconfigured, never attempted as logins.
        if not row.get("contact") and not row.get("password"):
            return None
        if not all(isinstance(row.get(key), str) and row[key].strip()
                   for key in ("alias", "contact", "password")):
            raise ValueError("Each configured account needs nonempty alias, contact and password")
        allowed = set(Account.__dataclass_fields__)
        if set(row) - allowed or any(not isinstance(value, str) for value in row.values()):
            raise ValueError("Account fields must be supported string fields; see docs/environment-accounts.md")
        return Account(**row)

    def _credentials_path(self):
        if not self.credentials_file:
            return None
        path = Path(self.credentials_file)
        return path if path.is_absolute() else ROOT / path

    def _accounts(self):
        raw = self.options.get("accounts", [])
        if raw:
            return [account for row in raw if (account := self._account(row)) is not None]
        # Text files are read only from the selected profile (or legacy test config).
        p = self._credentials_path()
        if p is None or not p.exists():
            return []
        text = p.read_text(encoding="utf-8-sig").split("正式环境")[0]
        match = re.search(r"密码统一为\s*[`：: ]*([^`\s]+)", text)
        if not match:
            return []
        password = match.group(1)
        rows, guests = [], []
        for line in text.splitlines():
            cols = [v.strip().strip("`") for v in line.strip().strip("|").split("|")]
            if len(cols) == 3 and re.fullmatch(r"1[3-9]\d{9}", cols[2]):
                rows.append(Account(f"test-user-{len(rows)+1:02d}", cols[2], password, cols[2], role=cols[1]))
            elif len(cols) == 2 and "游客" in cols[0] and re.fullmatch(r"1[3-9]\d{9}", cols[1]):
                guests.append((cols[0], cols[1]))
        # Append guest rows so existing ordinary-account aliases stay stable.
        for role, contact in guests:
            if not any(a.contact == contact for a in rows):
                rows.append(Account(f"test-user-{len(rows)+1:02d}", contact, password, contact, role=role))
        return rows

    @property
    def ordinary_accounts(self):
        explicit = self.options.get("folder_account_aliases", [])
        eligible = ([next(a for a in self.accounts if a.alias == alias) for alias in explicit]
                    if explicit else [a for a in self.accounts if "部门成员" in a.role])
        # Role descriptions select fixtures; real role permissions are checked after login.
        return [a for a in eligible if "部门成员" in a.role
                and not (self.enterprise_scope == "single" and "另一企业" in a.role)]

    def folder_account(self, position=0):
        eligible = self.ordinary_accounts
        if len(eligible) <= position:
            raise ValueError("Missing ordinary member account; configure this URL's accounts/folder_account_aliases")
        return eligible[position]

    def permission_cleanup_account(self):
        """Load the separately supplied permission account only for required cleanup."""
        configured = self.options.get("permission_cleanup_account")
        if configured:
            account = self._account(configured)
            if account is None:
                raise ValueError("Permission cleanup account must be filled in for this environment")
        else:
            path = self._credentials_path()
            if path is None or not path.exists() or not self.accounts:
                raise ValueError("Permission cleanup account must be explicitly configured for this environment")
            text = path.read_text(encoding="utf-8-sig").split("正式环境")[0]
            row = next(([v.strip().strip("`") for v in line.strip().strip("|").split("|")]
                        for line in text.splitlines() if "|" in line and "超级管理员" in line), None)
            if not row or len(row) != 3:raise ValueError("No supplied permission cleanup account")
            account = Account("permissions-admin", row[2], self.accounts[0].password, role="超级管理员")
        self.redactor.add(account.contact, account.password)
        return account
