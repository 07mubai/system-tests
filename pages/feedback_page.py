from __future__ import annotations

import hashlib
import json
import re
from contextlib import contextmanager
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.sync_api import expect

from pages.login_page import LoginPage

DOCS = "/api/v1/bento/docs"
ACCESS = "/api/v1/app-access/feedback"
MANAGE, MINE, HANDLERS, SUBMIT = "反馈管理", "我的反馈", "处置人员", "提交反馈"
STATES = dict(pending="待处理", processing="处理中", resolved="已解决", closed="已关闭", withdrawn="已撤回")


def button(scope, name):
    return scope.get_by_role("button", name=name, exact=isinstance(name, str))


def business(response):
    path = urlsplit(response.url).path
    assert response.ok, f"{path} HTTP {response.status}"
    result = response.json()
    assert result.get("code") == 0, f"{path} 业务码 {result.get('code')}：{result.get('message') or result.get('msg') or '无错误说明'}"
    return result.get("data")


def sent_item(request):
    try:
        body = request.post_data_json
        return body, json.loads(body["content"])["items"][0]
    except (TypeError, ValueError, KeyError, IndexError):
        return {}, {}


@dataclass
class Feedback:
    id: str
    receipt: str
    title: str
    name: str
    space: str
    content: str

    @property
    def endpoint(self):
        return f"{DOCS}/space/{self.space}/bento/dash/{self.name}.json/content"


class FeedbackSession:
    def __init__(self, page, runtime, role, account):
        self.role = role
        self.page = page
        self.runtime = runtime
        self.base_url = runtime.settings.base_url
        page.set_default_timeout(15000)
        page.on("response", runtime.capture_response)
        prepared = runtime.prepare_account(account)
        login = LoginPage(page, runtime).open()
        with page.expect_response(lambda r: self.response_for(r, "/api/v1/auth/me/visibility")) as visibility:
            data = login.assert_login(login.password_login(prepared), prepared, open_app=False)
        self.user_id = prepared.user_id
        self.label = data["user"].get("nickname") or prepared.role
        self._set_authorization(visibility.value)
        self.launch()
        scripts = page.locator("script[src]").evaluate_all("els => els.map(el => new URL(el.src).pathname)")
        runtime.event("deployment_observed", account=account.alias,
                      asset_fingerprint=hashlib.sha256(json.dumps(scripts).encode()).hexdigest()[:16])

    def response_for(self, response, path, method="GET"):
        url = urlsplit(response.url)
        return (f"{url.scheme}://{url.netloc}" == self.base_url and url.path == path
                and response.request.method == method)

    def _set_authorization(self, response):
        assert response.ok, f"读取反馈入口权限失败：HTTP {response.status}"
        self._authorization = response.request.header_value("authorization")
        assert self._authorization, f"{self.role} 会话没有业务读回所需凭据"

    @property
    def root(self):
        return self.page.get_by_test_id("feedback-root")

    def tab(self, name):
        return self.root.get_by_role("tab", name=name, exact=True)

    def launch(self):
        # Other test identities use separate tabs. Activate this page before using the Dock.
        self.page.bring_to_front()
        launcher = self.page.get_by_role("dialog", name="启动台")
        if not launcher.is_visible():
            button(self.page, "打开启动台").click()
        launcher.get_by_role("searchbox", name="搜索应用").fill("用户反馈")
        button(launcher, "用户反馈").click()
        expect(self.tab(SUBMIT)).to_be_visible()

    def refresh(self):
        with self.page.expect_response(lambda r: self.response_for(r, "/api/v1/auth/me/visibility")) as visibility:
            self.page.reload(wait_until="domcontentloaded")
        self._set_authorization(visibility.value)
        self.launch()

    def panel(self, name, refresh=True):
        if refresh:
            self.refresh()
        self.tab(name).click()
        panel = self.root.get_by_role("tabpanel", name=name, exact=True)
        expect(panel).to_be_visible()
        if name in (MANAGE, MINE):
            expect(panel.locator("section[aria-busy=true]")).to_have_count(0)
        return panel

    def get(self, path, params=None):
        with_response = self.page.request.get(self.base_url + path, params=params, headers={"authorization": self._authorization})
        try:
            return business(with_response)
        finally:
            with_response.dispose()

    def item(self, feedback):
        data = self.get(feedback.endpoint, {"space_id": feedback.space})
        item = next((item for item in json.loads(data["content"])["items"] if item["feedback_id"] == feedback.id), None)
        assert item is not None, f"{self.role} 找不到反馈 {feedback.receipt}"
        return item

    def matching(self, space, titles, mine):
        matches = []
        page = 1
        while True:
            payload = self.get(DOCS, {"space_id": space, "format": "dash", "page": page,
                                      "page_size": 100, "mine": str(mine).lower()})
            for doc in payload["list"]:
                for item in json.loads(doc["content"])["items"]:
                    if item["title"] in titles:
                        matches.append((item["feedback_id"], item["title"]))
            if page * 100 >= payload["total"]:
                return matches
            assert payload["list"], "反馈列表在达到总条数前返回了空页"
            page += 1

    def row(self, panel, feedback):
        return panel.locator("li").filter(has=self.page.get_by_text(feedback.title, exact=True))

    def detail(self, feedback, mine=False):
        panel = self.panel(MINE if mine else MANAGE)
        row = self.row(panel, feedback)
        expect(row.get_by_text(feedback.receipt, exact=True)).to_be_visible()
        row.get_by_role("button").click()
        drawer = self.page.get_by_role("dialog", name=f"详情 {feedback.receipt}", exact=True)
        expect(drawer.get_by_role("heading", name="讨论", exact=True)).to_be_visible()
        return drawer

    def submit(self, title, content, image=None, double=False):
        panel = self.panel(SUBMIT)
        panel.get_by_placeholder("请简要描述问题或建议").fill(title)
        panel.locator("textarea").fill(content)
        button(panel, "问题报告").click()
        if image is not None:
            panel.locator('input[type=file]').set_input_files(image)
            # A chip is enabled only once the upload returns a usable object key.
            expect(button(panel, image.name)).to_be_enabled(timeout=15000)
        submit = button(panel, SUBMIT)
        with self.page.expect_response(
            lambda r: self.response_for(r, DOCS, "POST") and sent_item(r.request)[1].get("title") == title
        ) as saved:
            if double:
                submit.dblclick()
            else:
                submit.click()
        business(saved.value)
        body, item = sent_item(saved.value.request)
        receipt = panel.locator(".feedback-receipt-id .feedback-id")
        expect(receipt).to_have_count(1)
        expect(receipt).to_have_text(re.compile(r"\S"))
        return Feedback(item["feedback_id"], receipt.inner_text().strip(), title, body["name"], str(body["space_id"]), content)

    def save_item(self, feedback, action):
        with self.page.expect_response(
            lambda r: self.response_for(r, DOCS, "POST") and sent_item(r.request)[0].get("name") == feedback.name
        ) as updated:
            action()
        business(updated.value)
        return self.item(feedback)

    def select(self, scope, label, option):
        scope.get_by_role("combobox", name=label, exact=True).click()
        self.page.locator(".ant-select-dropdown:visible").get_by_text(option, exact=True).click()

    def update(self, feedback, field, value):
        drawer = self.detail(feedback)
        admin = drawer.get_by_role("region", name="管理员操作", exact=True)
        if field == "admin_note":
            button(admin, "处理备注").click()
            editor = admin.locator("textarea")
            editor.fill(value)
            action = lambda: editor.press("Tab")
        else:
            label = {"status": "状态", "priority": "优先级"}[field]
            option = (STATES if field == "status" else {"high": "高", "low": "低", "normal": "普通"})[value]
            action = lambda: self.select(admin, label, option)
        item = self.save_item(feedback, action)
        assert item[field] == value, f"反馈 {feedback.receipt} 的 {field} 没有保存"
        return item

    def comment(self, feedback, text, mine):
        detail = self.detail(feedback, mine)
        box = detail.get_by_role("textbox", name="评论", exact=True)
        send = button(detail, "发送评论")
        box.fill(text)
        item = self.save_item(feedback, send.click)
        expect(detail.get_by_text(text.strip(), exact=True)).to_be_visible()
        return item

    def masks(self, target):
        rows = self.get(ACCESS + "/members")["whitelist"]
        return [row["perm_mask"] for row in rows if row["subject_type"] == "user" and str(row["subject_id"]) == target.user_id]

    @staticmethod
    def grant_button(panel, verb, target, suffix):
        return button(panel, re.compile(rf"^{verb} {re.escape(target.label)}(?: · .+)? {suffix}$"))

    def add_dialog(self, panel):
        button(panel, "添加处置人员").click()
        return self.grant_dialog()

    def grant_dialog(self):
        dialog = self.page.get_by_role("dialog").filter(has=self.page.locator(".feedback-handlers-form"))
        expect(dialog).to_be_visible()
        return dialog

    def grant(self, target, mask):
        edit = bool(self.masks(target))
        panel = self.panel(HANDLERS)
        if edit:
            self.grant_button(panel, "编辑", target, "的权限").click()
            dialog = self.grant_dialog()
        else:
            dialog = self.add_dialog(panel)
            dialog.get_by_role("textbox", name="搜索名称或 ID").fill(target.user_id)
            dialog.locator(".feedback-handlers-result").get_by_role("checkbox").check()
        for bit, label in [("r", "查看反馈"), ("w", "处置反馈"), ("x", "管理白名单")]:
            locator = dialog.locator(".feedback-handlers-bit-option").filter(has=self.page.get_by_text(label, exact=True))
            locator.get_by_role("checkbox").set_checked(bit in mask)
        with self.page.expect_response(lambda r: self.response_for(r, ACCESS + "/whitelist", "PUT")) as saved:
            button(dialog, re.compile(r"^保\s*存$" if edit else r"^确认添加")).click()
        business(saved.value)
        assert self.masks(target) == [mask], f"{target.role} 的授权读回与 {mask} 不一致"
        expect(dialog).to_be_hidden(timeout=15000)

    def remove(self, target):
        if not self.masks(target):
            return
        panel = self.panel(HANDLERS)
        self.grant_button(panel, "移除", target, "的授权").click()
        confirm = self.page.locator(".ant-popconfirm:visible")
        with self.page.expect_response(lambda r: self.response_for(r, ACCESS + "/whitelist/user/" + target.user_id, "DELETE")) as saved:
            button(confirm, re.compile(r"^移\s*除$")).click()
        business(saved.value)
        assert self.masks(target) == [], f"{target.role} 的临时授权未移除"


@contextmanager
def restore_grant(reader, target):
    assert reader.masks(target) == [], f"{target.role} 已有直接授权，保留原授权"
    try:
        yield
    finally:
        audit = {"case": reader.runtime.case, "resource": "feedback_whitelist", "target_role": target.role}
        try:
            reader.remove(target)
        except Exception:
            reader.runtime.cleanup.append({**audit, "status": "cleanup_failed"})
            raise
        else:
            reader.runtime.cleanup.append({**audit, "status": "original_state_verified"})
