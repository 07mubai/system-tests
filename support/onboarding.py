"""Dismiss optional product tours through their visible product controls."""
from playwright.sync_api import expect


def install_tour_skipper(page, on_skip=None):
    """Handle delayed multi-step tours and one-step acknowledgement tours."""
    if getattr(page, '_zleap_tour_skipper_installed', False):
        return

    def skip_tour(tour):
        skip = tour.locator('.zl-tour-skip:visible')
        done = tour.locator('.driver-popover-done-btn:visible')
        if skip.is_visible():
            control, button = 'skip', skip
        elif done.is_visible():
            control, button = 'finish', done
        else:
            control, button = 'close', tour.locator('.driver-popover-close-btn:visible')
        button.click()
        expect(page.locator('.driver-overlay')).not_to_be_visible(timeout=5000)
        if on_skip:
            on_skip(control)

    def skip_folder_intro(dialog):
        # The Files welcome flow uses a modal rather than the driver tour.
        # Dismiss only its explicit optional-tour control.
        dialog.get_by_role('button', name='跳过引导', exact=True).click()
        expect(dialog).not_to_be_visible(timeout=5000)
        if on_skip:
            on_skip('folder_intro_skip')

    page.add_locator_handler(page.locator('.zl-tour-popover:visible').first, skip_tour)
    page.add_locator_handler(
        page.get_by_role('dialog', name='从一份文件开始，让资料流动起来', exact=True),
        skip_folder_intro,
    )

    def skip_agent_intro(dialog):
        # The Messages first-run guide is a five-step modal with an explicit
        # optional control; dismiss only that control, never a business dialog.
        dialog.get_by_role('button', name='跳过引导', exact=True).click()
        expect(dialog).not_to_be_visible(timeout=5000)
        if on_skip:
            on_skip('agent_intro_skip')

    page.add_locator_handler(
        page.get_by_role('dialog', name='认识你的第一支 AI 小队', exact=True),
        skip_agent_intro,
    )
    page._zleap_tour_skipper_installed = True
