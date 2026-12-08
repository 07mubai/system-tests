"""Message-owned business integrations; live UI actions plus persisted contracts."""
import re,time
import pytest
from playwright.sync_api import expect
from support.message import rows
from support.auth_api import result,require_success
from tests.message.test_message_content import wait_for

pytestmark=[pytest.mark.message,pytest.mark.pre_release,pytest.mark.post_release,pytest.mark.serial]

@pytest.mark.case('MESSAGE-044')
def test_share_text_to_private_dynamic_like_comment_delete(pair,message_data):
    a,b,g=pair;text='消息动态来源 '+g['name'];m=a.send(g,text)
    a.menu(text,'分享到动态');d=a.page.get_by_role('dialog',name='分享到动态',exact=True)
    expect(d).to_contain_text('私密');comment='分享说明 '+g['name']
    d.get_by_role('textbox').fill(comment)
    with a.page.expect_response(lambda r:r.url.endswith('/dynamics/from-message') and r.request.method=='POST') as pending:
        d.get_by_role('button',name=re.compile(r'^分\s*享$')).click()
    dynamic=require_success(result(pending.value),'UI share to dynamic');did=str(dynamic['id'])
    message_data.dynamics.append(did);message_data.persist()
    actual=a.api.ok('GET','/dynamics/'+did)
    assert actual['visibility']=='private' and text in actual['content'] and comment in actual['content']
    assert not actual.get('images') and not actual.get('media')
    denied=b.api.call('GET','/dynamics/'+did)
    assert not denied.ok or not denied.data,'[BUSINESS] Another user can read private dynamic'
    a.navigate('动态')
    card=a.win.get_by_role('region',name='动态广场').get_by_role('button').filter(has=a.page.get_by_text(comment+' '+text,exact=True)).first
    expect(card).to_be_visible(timeout=15000)
    with a.page.expect_response(lambda r:r.url.endswith('/likes') and r.request.method=='POST') as pending:
        card.get_by_role('button',name='点赞',exact=True).click()
    require_success(result(pending.value),'UI dynamic like')
    assert a.api.ok('GET','/dynamics/'+did)['liked'] is True
    card.get_by_role('button',name='评论',exact=True).click();reply='动态评论 '+g['name']
    a.win.get_by_role('textbox',name='写评论…',exact=True).fill(reply)
    a.win.get_by_role('textbox',name='写评论…',exact=True).press('Enter')
    comments=wait_for(a,lambda:[x for x in rows(a.api.ok('GET',f'/dynamics/{did}/comments')) if x.get('content')==reply],'Dynamic comment not persisted')
    assert len(comments)==1
    # Comment persistence and the updated card count are independently verified.
    expect(card.get_by_role('button',name='评论',exact=True)).to_contain_text('1')
    card.get_by_role('button',name='删除',exact=True).click()
    tip=a.page.get_by_role('tooltip').filter(has=a.page.get_by_role('button',name='删除',exact=True)).last
    tip.get_by_role('button',name='删除',exact=True).click()
    with a.page.expect_response(lambda r:r.url.endswith('/dynamics/'+did) and r.request.method=='DELETE') as pending:
        tip.get_by_role('button',name='删除',exact=True).click()
    require_success(result(pending.value),'UI delete dynamic')
    check=a.api.call('GET','/dynamics/'+did)
    assert not check.ok or not check.data,'[BUSINESS] Deleted dynamic remains readable'
    message_data.dynamics.remove(did);message_data.note('private_dynamic_lifecycle_verified',dynamic_id=did,source_message_id=m['message_id'])
