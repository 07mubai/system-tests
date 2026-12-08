"""Exercise the Agent's saved report through the actual message preview UI."""
import time
from playwright.sync_api import expect


def _open_report(ui, filename):
    # Message Markdown anchors can use a React click handler without href,
    # so they have no link role. Keep the fallback scoped to actual anchors.
    entry=ui.main.get_by_role('link').filter(has_text=filename).or_(
        ui.main.locator('a').filter(has_text=filename)).or_(
        ui.main.get_by_role('button').filter(has_text=filename)).or_(
        ui.main.get_by_role('button',name='预览 '+filename,exact=True))
    expect(entry.last).to_be_visible(timeout=30000)
    entry.last.click()
    deadline=time.monotonic()+45
    reference_opened=False
    while time.monotonic()<deadline:
        # Some message entries first open the referenced-file chooser. Complete
        # its visible file action before waiting for the actual HTML preview.
        chooser=ui.page.get_by_role('dialog',name='引用文件',exact=True)
        if not reference_opened and chooser.is_visible():
            chooser.get_by_role('button',name='打开 '+filename,exact=True).click()
            reference_opened=True
            ui.data.note('html_reference_file_opened',filename=filename)
        for frame in ui.page.frames:
            if frame!=ui.page.main_frame and frame.locator('#release-report').count():
                expect(frame.locator('#release-report')).to_be_visible()
                return frame
        ui.page.wait_for_timeout(300)
    ui.data.note('html_preview_frames_missing',frame_count=len(ui.page.frames))
    raise AssertionError('[BUSINESS] Message report entry did not open a rendered interactive HTML preview')


def verify_report_from_chat(ui, filename, marker):
    expected={'海棠':('31','27','4'),'青禾':('19','16','3'),
              '梧桐':('30','21','9'),'银杏':('20','16','4')}
    for attempt in (1,2):
        frame=_open_report(ui,filename)
        body=frame.locator('body');report=frame.locator('#release-report')
        expect(frame.get_by_role('heading',name='发版验收交互报告',exact=True)).to_be_visible()
        expect(body).to_contain_text(marker)
        expect(body).to_contain_text('林杉')
        for key,value in [('planned','100'),('completed','80'),('remaining','20')]:
            expect(frame.locator('#kpi-'+key)).to_have_text(value)
        visible_rows=frame.locator('#project-rows tr:visible')
        expect(visible_rows).to_have_count(4)
        for project,values in expected.items():
            cells=frame.locator('#project-rows tr[data-project="'+project+'"]').locator('td')
            for i,value in enumerate((project,*values)):
                expect(cells.nth(i)).to_have_text(value)
        metrics=report.evaluate("""el => {
            const h=el.querySelector('h1'), k=el.querySelector('#kpi-planned');
            const hs=getComputedStyle(h), ks=getComputedStyle(k), bs=getComputedStyle(document.body);
            return {headingSize:parseFloat(hs.fontSize),kpiSize:parseFloat(ks.fontSize),
                headingColor:hs.color,background:bs.backgroundColor,color:bs.color,
                styleRules:document.querySelectorAll('style').length,
                viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth,
                chart:!!el.querySelector('svg,[role="img"],.chart,[class*="bar"],[class*="chart"]')};
        }""")
        assert metrics['styleRules']>0 and metrics['headingSize']>=24 and metrics['kpiSize']>=20,'[BUSINESS] Report typography/CSS did not render: '+str(metrics)
        assert metrics['chart'],'[BUSINESS] Expected a rendered completion chart'
        assert metrics['scrollWidth']<=metrics['viewport']+2,'[BUSINESS] Report overflows preview horizontally'
        frame.locator('#project-filter').select_option('青禾')
        expect(visible_rows).to_have_count(1);expect(visible_rows).to_contain_text('青禾')
        report.screenshot(path=str(ui.data.artifact_dir/f'html-filtered-{attempt}.png'))
        frame.locator('#project-filter').select_option('all');expect(visible_rows).to_have_count(4)
        frame.locator('#sort-remaining').click()
        expect(visible_rows.first).to_have_attribute('data-project','梧桐')
        expect(visible_rows.last).to_have_attribute('data-project','青禾')
        frame.locator('#theme-toggle').click()
        expect(frame.locator('html')).to_have_attribute('data-theme','dark')
        expect(body).not_to_have_css('background-color',metrics['background'])
        expect(body).not_to_have_css('color',metrics['color'])
        panel=frame.locator('#detail-panel');expect(panel).to_be_hidden()
        frame.locator('#detail-toggle').click();expect(panel).to_be_visible()
        for source in ('项目说明.md','验收明细.txt'):expect(panel).to_contain_text(source)
        report.screenshot(path=str(ui.data.artifact_dir/f'html-dark-details-{attempt}.png'))
        frame.locator('#detail-toggle').click();expect(panel).to_be_hidden()
        frame.locator('#theme-toggle').click()
        expect(frame.locator('html')).to_have_attribute('data-theme','light')
        expect(body).to_have_css('background-color',metrics['background'])
        report.screenshot(path=str(ui.data.artifact_dir/f'html-report-{attempt}.png'))
        ui.data.note('html_preview_interactions_verified',attempt=attempt,metrics=metrics,
                     checks=['source_facts','computed_totals','four_project_rows','rendered_styles','chart',
                             'filter_and_reset','sort_remaining','dark_light_theme','details_expand_collapse'])
        # Resolve the actual hosting window from its iframe, never close the chat.
        # frame_element() returns an ElementHandle, which has no locator API.
        # Match its iframe in the parent frame and keep the close action locator based.
        parent=frame.parent_frame
        element=None
        for candidate in parent.locator('iframe').all():
            handle=candidate.element_handle()
            if handle and handle.content_frame()==frame:
                element=candidate
                break
        assert element is not None,'[OBSERVATION] Report host iframe could not be resolved'
        host=element.locator('xpath=ancestor::*[contains(concat(" ",normalize-space(@class)," ")," ds-window ")][1]')
        if not host.count():
            host=element.locator('xpath=ancestor::*[@role="dialog"][1]')
        expect(host).to_be_visible()
        host.get_by_role('button',name='关闭',exact=True).first.click()
        expect(host).to_be_hidden()
