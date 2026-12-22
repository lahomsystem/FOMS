"""완료 탭 화면 — 재시공하러 다시 가서 끝낸 날 줄(2026-12-22)."""
from __future__ import annotations

import pytest

from tests.domains import test_completion_work_day_rows as rows


@pytest.mark.parametrize("view", ["field", "boss"])
def test_finished_remake_row_is_green_and_opens_that_days_photos(monkeypatch, view) -> None:
    """재시공을 끝낸 날 줄: '재시공 완료' 배지(미완료 아님), PC 가운데 칸 · 폰 사진 창에 그날 사진."""
    base = rows._payload

    def with_redone(v, today):
        body = base(v, today)
        body["work_days"].append(rows._vis("wd-7009-d1", today, order_id=7009, customer_name="재시공끝집", kind="redone", note="신발장", installer="이가짜"))
        return body

    monkeypatch.setattr(rows, "_payload", with_redone)
    p, browser, page, errors = rows._open(view)
    try:
        row = page.locator("#erp-completion-list .foms-cmp-row", has_text="재시공끝집").first
        row.wait_for(state="attached")
        text = " ".join(row.inner_text().split())
        assert "재시공 완료 · 사진 1" in text and "신발장 · 이가짜" in text and "미완료" not in text
        assert "as-ok" in row.get_attribute("class")
        html = page.evaluate("() => FomsCompletion.visitDetailHtml(FomsCompletion.findVisit('wd-7009-d1'), {})")
        assert "다시 시공한 제품" in html and "미완료" not in html
        row.click()
        page.locator("text=재시공 완료").first.wait_for(state="attached")
        assert errors == []
    finally:
        browser.close()
        p.stop()
