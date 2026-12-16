from playwright.sync_api import expect

def rejected_login(login, res):
    assert not res.ok, "Invalid credentials unexpectedly established a session"
    assert res.code not in (429, 42900), "Unexpected rate limit; rejection reason was not credential validation"
    assert res.code in (40004, 40003, 42200), f"Unexpected credential rejection contract: {res}"
    assert "服务暂不可用" not in str(res.payload.get("message", res.payload.get("msg", ""))), "Service outage cannot count as credential validation"
    assert not isinstance(res.data, dict) or not res.data.get("access_token"), "Failure returned credentials"
    # The redesigned login screen reports failures inline in the form, not through a global toast.
    expect(login.alert.last).to_be_visible()
    expect(login.contact).to_be_visible()
    cookies = login.page.context.cookies()
    assert not any(c["name"] in ("zleap_access", "zleap_refresh") and c["value"] for c in cookies), "Failed login stored credentials"
