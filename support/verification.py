"""Verification-code login helpers: send through the UI and resolve the delivered code.

Real SMS/SMTP channels never expose the code to the browser, so code-login cases
can only run where the code is observable: a mock channel whose send-code response
returns dev_code, or an IMAP mailbox configured for the email contact in local
settings. When neither yields a code the case reports blocked instead of passing.
"""
import email
import imaplib
import re
import time
from email.header import decode_header
from email.utils import getaddresses, parsedate_to_datetime
from datetime import datetime, timezone

from support.auth_api import require_success

CODE_PATTERN = re.compile(r"验证码[为：:\s]*(\d{4,8})")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class CodeUnavailable(Exception):
    """The delivered code cannot be observed by the automation."""


def _decode(value):
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts)


def _body_text(message):
    texts = []
    parts = message.walk() if message.is_multipart() else [message]
    for part in parts:
        if part.get_content_maintype() != "text":
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        charset = part.get_content_charset() or "utf-8"
        texts.append(payload.decode(charset, errors="replace"))
    return "\n".join(texts)


def _message_timestamp(message):
    value = message.get("Date")
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _poll_imap_code(source, contact, since_ts):
    client = imaplib.IMAP4_SSL(source["host"], source["port"], timeout=30)
    try:
        client.login(source["username"], source["password"])
        status, _ = client.select(source["mailbox"], readonly=True)
        if status != "OK":
            raise imaplib.IMAP4.error("mailbox select failed")
        day = datetime.fromtimestamp(since_ts - 60)
        imap_date = f"{day.day:02d}-{MONTHS[day.month - 1]}-{day.year}"
        status, data = client.search(None, "SINCE", imap_date)
        if status != "OK" or not data or not data[0]:
            return None
        identifiers = data[0].split()[-20:]
        target = contact.lower()
        for identifier in reversed(identifiers):
            status, parts = client.fetch(identifier, "(RFC822)")
            if status != "OK":
                continue
            raw = next((part[1] for part in parts if isinstance(part, tuple) and len(part) > 1), None)
            if not raw:
                continue
            message = email.message_from_bytes(raw)
            recipients = [address.lower() for _, address in getaddresses([_decode(message.get("To", ""))])]
            if target not in recipients:
                continue
            if source.get("sender") and source["sender"] not in _decode(message.get("From", "")).lower():
                continue
            sent = _message_timestamp(message)
            if sent is not None and sent < since_ts - 30:
                continue
            text = _decode(message.get("Subject", "")) + "\n" + _body_text(message)
            match = CODE_PATTERN.search(text)
            if match:
                return match.group(1)
        return None
    finally:
        try:
            client.logout()
        except Exception:
            pass


def read_imap_code(source, contact, since_ts):
    """Poll the configured mailbox for a code sent to contact after since_ts."""
    deadline = time.monotonic() + float(source["timeout_seconds"])
    while True:
        try:
            code = _poll_imap_code(source, contact, since_ts)
            if code:
                return code
        except (imaplib.IMAP4.error, OSError):
            pass
        if time.monotonic() >= deadline:
            raise CodeUnavailable(
                f"邮箱在 {int(source['timeout_seconds'])} 秒内未收到可读取的验证码邮件；"
                "请检查 verification_code_sources 的 IMAP 配置、邮箱、授权码和收件情况"
            )
        time.sleep(3)


def acquire_code(login, runtime, kind, contact):
    """Send a code through the UI and return the delivered code."""
    sent_at = time.time()
    res = login.send_code(contact)
    assert login.last_send_request == {"contact": contact, "scene": "login"}, "UI sent an unexpected send-code payload"
    login.last_send_result = res
    data = require_success(res, f"{kind} send-code")
    dev_code = str((data or {}).get("dev_code") or "")
    if dev_code:
        code, source = dev_code, "dev_code"
    else:
        configured = runtime.settings.code_sources.get(kind) or {}
        if configured.get("mode") == "imap":
            code, source = read_imap_code(configured, contact, sent_at), "imap"
        else:
            raise CodeUnavailable(
                f"当前环境 {kind} 通道不返回 dev_code，且未配置 {kind} 的验证码读取来源；"
                "手机号真实短信没有可读来源，邮箱可在本地 verification_code_sources 配置 IMAP 读取"
            )
    runtime.settings.redactor.add(code)
    login.last_acquired_code_source = source
    runtime.event("code_acquired", channel=kind, source=source)
    return code


def assert_code_login_request(login, contact, code):
    payload = login.last_code_login_request or {}
    assert payload.get("contact") == contact, "UI sent an unexpected code-login contact"
    assert payload.get("scene") == "login", "UI sent an unexpected code-login scene"
    assert str(payload.get("code")) == str(code), "UI sent a different verification code than the one provided"
