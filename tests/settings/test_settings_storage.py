"""Storage usage page agrees with the personal usage API (read-only)."""
import pytest
pytestmark = [pytest.mark.settings, pytest.mark.pre_release, pytest.mark.serial]


def _size(nbytes):
    units = ["B", "KB", "MB", "GB", "TB"]
    value, index = float(nbytes), 0
    while value >= 1024 and index < len(units) - 1:
        value /= 1024
        index += 1
    shown = str(round(value)) if value >= 100 else f"{value:.1f}"
    return shown, units[index]


@pytest.mark.case("SETTINGS-007")
def test_storage_usage_matches_api(desk):
    member = desk("member")
    usage = member.data("GET", "/users/me/space-usage")
    assert isinstance(usage.get("total_bytes"), int) and usage["total_bytes"] > 0, \
        "接口未返回有效用量"

    member.section("空间存储", wait_rows=False)
    member.page.wait_for_timeout(3000)
    text = " ".join(member.page.locator("body").inner_text().split())

    value, unit = _size(usage["total_bytes"])
    has_size = f"{value} {unit}" in text or f"{value}{unit}" in text
    has_files = str(usage["file_count"]) in text
    assert any(word in text for word in ("已用", "总用量", "占用")), "页面未出现用量相关文案"
    assert has_size or has_files, \
        f"页面数字与接口不一致：接口 {value} {unit} / {usage['file_count']} 个文件"
