import re
from contextlib import ExitStack
from dataclasses import replace

import pytest
from playwright.sync_api import expect

from pages.feedback_page import DOCS, HANDLERS, MANAGE, MINE, STATES, SUBMIT, button, restore_grant, sent_item

pytestmark = [pytest.mark.feedback, pytest.mark.pre_release, pytest.mark.serial]


def check_tabs(actor, manage=False, handlers=False):
    wanted = [SUBMIT, MINE] + ([MANAGE] if manage else []) + ([HANDLERS] if handlers else [])
    expect(actor.root.get_by_role("tab")).to_have_text(wanted)
    return wanted


def check_list(actor, present, absent=()):
    panel = actor.panel(MANAGE)
    for feedback in present:
        expect(actor.row(panel, feedback)).to_be_visible()
    for feedback in absent:
        expect(actor.row(panel, feedback)).to_have_count(0)


@pytest.mark.case("FBK-001")
def test_01_submit_receipt(record):
    member = record.actor("member")
    member.refresh()
    check_tabs(member)
    feedback = record.feedback("submit")
    drawer = member.detail(feedback, mine=True)
    expect(drawer.get_by_text(feedback.title, exact=True)).to_be_visible()
    expect(drawer.get_by_text(feedback.content, exact=True)).to_be_visible()
    expect(drawer.get_by_text("待处理", exact=True)).to_be_visible()
    item = member.item(feedback)
    assert (item["title"], item["content"], item["type"], item["status"]) == (
        feedback.title, feedback.content, "bug", "pending"
    )
    assert member.matching(feedback.space, {feedback.title}, mine=True) == [(feedback.id, feedback.title)]
    record.shot(drawer, "receipt-readback")


@pytest.mark.case("FBK-002")
def test_02_attachment_preview(record, feedback_image):
    image = feedback_image
    feedback = record.feedback("attachment", image=image)
    for role in ("member", "enterprise"):
        actor = record.actor(role)
        drawer = actor.detail(feedback, mine=role == "member")
        item = actor.item(feedback)
        assert len(item["attachments"]) == 1 and item["attachments"][0]["file_name"] == image.name
        assert item["attachments"][0]["object_key"]
        button(drawer, image.name).click()
        match = actor.page.wait_for_function("""() => [...document.images].find(img => {
          const box = img.getBoundingClientRect();
          return img.complete && img.naturalWidth === 320 && img.naturalHeight === 200 && box.width > 50 && box.height > 50;
        })""")
        preview = match.as_element()
        assert preview is not None, "图片预览没有显示已上传的图像"
        record.shot(preview, role + "-preview")


@pytest.mark.case("FBK-003")
def test_03_owner_edit_and_isolation(record):
    member, admin = record.actor("member"), record.actor("enterprise")
    own = record.feedback("owner")
    peer = record.feedback("peer", "memberB")
    panel = member.panel(MINE)
    expect(member.row(panel, own)).to_be_visible()
    expect(member.row(panel, peer)).to_have_count(0)
    assert member.matching(own.space, {own.title, peer.title}, mine=True) == [(own.id, own.title)]
    drawer = member.detail(own, mine=True)
    new_title, new_text = own.title + " 已编辑", "从详情编辑后的描述 " + own.receipt
    button(drawer, own.title).click()
    title = drawer.get_by_role("textbox", name="修改标题", exact=True)
    title.fill(new_title)
    assert member.save_item(own, lambda: title.press("Enter"))["title"] == new_title
    drawer.locator(".feedback-detail-body").click()
    content = drawer.get_by_role("textbox", name="修改详细描述", exact=True)
    content.fill(new_text)
    assert member.save_item(own, lambda: content.press("Tab"))["content"] == new_text
    feedback = replace(own, title=new_title, content=new_text)
    for actor, mine in ((member, True), (admin, False)):
        detail = actor.detail(feedback, mine=mine)
        expect(detail.get_by_text(new_text, exact=True)).to_be_visible()
        assert actor.item(feedback)["title"] == new_title
    admin.update(feedback, "status", "processing")
    detail = member.detail(feedback, mine=True)
    expect(detail.get_by_text("处理中", exact=True)).to_be_visible()
    expect(button(detail, "撤回")).to_have_count(0)
    expect(button(detail, new_title)).to_have_count(0)
    expect(button(detail, new_text)).to_have_count(0)


@pytest.mark.case("FBK-004")
def test_04_admin_triage(record):
    admin, member = record.actor("enterprise"), record.actor("member")
    feedback = record.feedback("triage")
    note = "处理备注 " + feedback.receipt
    for field, value in (("status", "processing"), ("priority", "high"), ("admin_note", note), ("status", "resolved")):
        admin.update(feedback, field, value)
        admin.detail(feedback)
        assert admin.item(feedback)[field] == value
    result = member.detail(feedback, mine=True)
    expect(result.get_by_text("已解决", exact=True)).to_be_visible()
    expect(result.get_by_text(note, exact=False)).to_be_visible()
    item = member.item(feedback)
    assert item["priority"] == "high" and item["admin_note"] == note
    assert str(item["resolver_user_id"]) == admin.user_id and item["resolved_at"]
    record.shot(result, "resolved")
    closed = record.feedback("closed")
    admin.update(closed, "status", "closed")
    expect(member.detail(closed, mine=True).get_by_text("已关闭", exact=True)).to_be_visible()
    assert member.item(closed)["status"] == "closed"


@pytest.mark.case("FBK-005")
def test_05_two_way_comments(record):
    member, admin = record.actor("member"), record.actor("enterprise")
    feedback = record.feedback("discussion")
    drawer = member.detail(feedback, mine=True)
    drawer.get_by_role("textbox", name="评论", exact=True).fill("  \n ")
    expect(button(drawer, "发送评论")).to_be_disabled()
    texts = ["提交人评论 " + feedback.receipt, "企管回复 " + feedback.receipt]
    member.comment(feedback, texts[0], mine=True)
    expect(admin.detail(feedback).get_by_text(texts[0], exact=True)).to_be_visible()
    admin.comment(feedback, texts[1], mine=False)
    for actor, mine in ((member, True), (admin, False)):
        detail = actor.detail(feedback, mine=mine)
        expect(detail.locator(".feedback-comment p")).to_have_text(texts)
        item = actor.item(feedback)
        assert item["status"] == "pending"
        assert [(c["content"], str(c["author_user_id"]), c["author_role"]) for c in item["comments"]] == [
            (texts[0], member.user_id, "submitter"), (texts[1], admin.user_id, "admin")
        ]
    record.shot(detail, "discussion")


@pytest.mark.case("FBK-006")
def test_06_withdraw_and_lock(record):
    member = record.actor("member")
    feedback = record.feedback("withdraw")
    history = "撤回前的评论 " + feedback.receipt
    member.comment(feedback, history, mine=True)
    drawer = member.detail(feedback, mine=True)
    confirm = member.page.get_by_role("dialog", name=re.compile("撤回后该反馈不再处理"))
    button(drawer, "撤回").click()
    button(confirm, re.compile(r"^取\s*消$")).click()
    expect(confirm).to_be_hidden()
    assert member.item(feedback)["status"] == "pending"
    button(drawer, "撤回").click()
    item = member.save_item(feedback, lambda: button(confirm, re.compile(r"^撤\s*回$")).click())
    assert item["status"] == "withdrawn"
    for role in ("member", "enterprise", "super"):
        actor = record.actor(role)
        detail = actor.detail(feedback, mine=role == "member")
        expect(detail.get_by_text("已撤回", exact=True).first).to_be_visible()
        expect(detail.get_by_text(feedback.content, exact=True)).to_be_visible()
        expect(detail.get_by_text(history, exact=True)).to_be_visible()
        expect(button(detail, "发送评论")).to_have_count(0)
        expect(detail.get_by_role("region", name="管理员操作", exact=True)).to_have_count(0)
        assert actor.item(feedback)["status"] == "withdrawn"
    record.shot(detail, "super-withdrawn")


@pytest.mark.cross_enterprise
@pytest.mark.case("FBK-007")
def test_07_enterprise_scope(record):
    super_admin = record.actor("super")
    admins = (record.actor("enterprise"), record.actor("enterprise2"))
    granted = (record.actor("memberB"), record.actor("member2B"))
    a, b = pair = (record.feedback("tenant-a"), record.feedback("tenant-b", "other"))
    with ExitStack() as cleanup:
        for target in granted:
            cleanup.enter_context(restore_grant(super_admin, target))
        for ix, (admin, target) in enumerate(zip(admins, granted)):
            own, foreign = pair[ix], pair[1 - ix]
            check_list(admin, [own], [foreign])
            assert admin.matching(own.space, {a.title, b.title}, mine=False) == [(own.id, own.title)]
            dialog = admin.add_dialog(admin.panel(HANDLERS))
            search = dialog.get_by_role("textbox", name="搜索名称或 ID")
            search.fill(target.user_id)
            expect(dialog.locator(".feedback-handlers-result").get_by_role("checkbox")).to_be_enabled()
            search.fill(granted[1 - ix].user_id)
            expect(dialog.get_by_text(f"没有找到“{granted[1 - ix].user_id}”", exact=True)).to_be_visible()
            expect(dialog.locator(".feedback-handlers-result")).to_have_count(0)
            super_admin.grant(target, "r")
            check_list(target, [own], [foreign])
            assert target.matching(own.space, {a.title, b.title}, mine=False) == [(own.id, own.title)]
        check_list(super_admin, [a, b])
        assert set(super_admin.matching(a.space, {a.title, b.title}, mine=False)) == {(a.id, a.title), (b.id, b.title)}
        for own, admin in zip(pair, admins):
            super_admin.update(own, "status", "processing")
            assert admin.item(own)["status"] == "processing"
    record.note("cleanup", "两企业临时授权已移除并读回")


@pytest.mark.parametrize("role", ["super", "enterprise"])
@pytest.mark.case("FBK-008")
def test_08_grant_edit_remove(record, role):
    admin, target = record.actor(role), record.actor("memberB")
    feedback = record.feedback("grant-" + role)
    with restore_grant(admin, target):
        record.actor("member").comment(feedback, "权限校验历史评论 " + feedback.receipt, mine=True)
        admin.grant(target, "r")
        detail = target.detail(feedback)
        check_tabs(target, manage=True)
        expect(detail.get_by_text("权限校验历史评论 " + feedback.receipt, exact=True)).to_be_visible()
        expect(detail.get_by_role("region", name="管理员操作", exact=True)).to_have_count(0)
        expect(button(detail, "发送评论")).to_have_count(0)
        admin.grant(target, "rw")
        target.update(feedback, "priority", "high")
        assert admin.item(feedback)["priority"] == "high"
        admin.remove(target)
        target.refresh()
        check_tabs(target)
    record.note("cleanup", "直接授权已移除，成员刷新后只保留基础入口")


@pytest.mark.case("FBK-009")
def test_09_submit_preserves_history(record):
    member, admin = record.actor("member"), record.actor("super")
    prior = record.feedback("previous")
    other = record.feedback("other-owner", "memberB")
    baseline = {feedback.id: admin.item(feedback) for feedback in (prior, other)}
    current = record.feedback("new")
    assert len({prior.id, other.id, current.id}) == 3
    assert len({prior.receipt, other.receipt, current.receipt}) == 3
    check_list(admin, [prior, other, current])
    assert member.item(prior) == baseline[prior.id]
    for feedback in (prior, other):
        assert admin.item(feedback) == baseline[feedback.id]
    assert admin.item(current)["title"] == current.title


@pytest.mark.case("FBK-010")
def test_10_double_click_single_record(record):
    member, admin = record.actor("member"), record.actor("super")
    title = record.title("double-click")
    submitted_ids = []

    def observe(request):
        if request.method == "POST" and request.url.split("?")[0].endswith(DOCS):
            _, item = sent_item(request)
            if item.get("title") == title:
                submitted_ids.append(item.get("feedback_id"))

    member.page.on("request", observe)
    try:
        feedback = record.feedback("double-click", double=True)
        member.detail(feedback, mine=True)
        admin.detail(feedback)
        actual = {actor.role: actor.matching(feedback.space, {title}, mine=mine)
                  for actor, mine in ((member, True), (admin, False))}
    finally:
        member.page.remove_listener("request", observe)
    record.note("submit_requests", submitted_ids)
    record.note("backend_matches", actual)
    assert actual == {"member": [(feedback.id, title)], "super": [(feedback.id, title)]}
    assert submitted_ids == [feedback.id], "同一表单双击向后端发出了多次保存"


@pytest.fixture(scope="module")
def permission_feedback(live, feedback_evidence):
    return feedback_evidence.submit(live("member"), "permission-fixture", "权限组合自动化专用反馈")


@pytest.mark.parametrize("mask", ["", "r", "w", "rw", "x", "rx", "wx", "rwx"],
                         ids=["none", "r", "w", "rw", "x", "rx", "wx", "rwx"])
@pytest.mark.case("FBK-011")
def test_11_permission_matrix(record, permission_feedback, mask):
    admin, target = record.actor("super"), record.actor("memberB")
    feedback = permission_feedback
    can_view = "r" in mask or "w" in mask
    can_write, can_grant = "w" in mask, "x" in mask
    with restore_grant(admin, target):
        if mask:
            admin.grant(target, mask)
        target.refresh()
        tabs = check_tabs(target, can_view, can_grant)
        record.note("tabs", tabs)
        if can_view:
            detail = target.detail(feedback)
            expect(detail.get_by_text(feedback.content, exact=True)).to_be_visible()
            assert (feedback.id, feedback.title) in target.matching(feedback.space, {feedback.title}, mine=False)
            controls = detail.get_by_role("region", name="管理员操作", exact=True)
            if can_write:
                expect(controls).to_be_visible()
                expect(button(detail, "发送评论")).to_be_visible()
                before = admin.item(feedback)["priority"]
                requested = "low" if before == "high" else "high"
                try:
                    target.update(feedback, "priority", requested)
                    assert admin.item(feedback)["priority"] == requested
                    record.note("priority_saved", requested)
                finally:
                    if admin.item(feedback)["priority"] != before:
                        admin.update(feedback, "priority", before)
                    assert admin.item(feedback)["priority"] == before
            else:
                expect(controls).to_have_count(0)
                expect(button(detail, "发送评论")).to_have_count(0)
        if can_grant:
            delegate = record.actor("member")
            with restore_grant(admin, delegate):
                target.grant(delegate, "r")
                assert admin.masks(delegate) == ["r"]
                target.remove(delegate)
                assert admin.masks(delegate) == []
                record.note("delegation", "通过 x 实际添加并移除 r，超管独立读回")
    target.refresh()
    check_tabs(target)
    record.note("cleanup", "初始直接授权已恢复并读回")
