"""실측 화면의 발송 띠가 옛 띠와 같은 HTML 을 그리는지 견준다. 이름과 번호는 모두 지어낸 것이다."""

from __future__ import annotations

import re
from typing import Any

import pytest
from flask import Flask, render_template

OLD = "measurement/partials/naver_dispatch_strip.html"
NEW = "naver_act/dispatch_strip.html"
DESK = "naver_desk/list/bulk_dispatch.html"
OLD_SCRIPT = re.compile(r"<script>.*?</script>", re.S)
NEW_SCRIPT = re.compile(r'<script src="[^"]*dist/naver-act\.js[^"]*" defer></script>')
RETRY = 'data-naver-dispatch-retry="1"'

#: 오늘 두 집을 실측했고 아직 아무것도 보내지 않은 날.
DAY: dict[str, Any] = {
    "show": True, "date": "2026-09-15", "is_today": True, "state": "pending", "count": 2, "eligible": 2, "blocked": 0,
    "day_total": 2, "sent": 0, "failed": 0, "last_sent_time": "", "day_rows": [], "unlinked": 0, "unlinked_rows": [],
    "unlinked_excluded": 0, "unlinked_excluded_closed": 0, "foreign": [], "unknown": [], "coverage_from": "",
    "auto": {"enabled": False, "at": "16:50"},
}
ROW: dict[str, Any] = {
    "link_id": 1, "order_no": "N-1", "order_ids": [11, 12], "customer": "홍길동", "product_orders": 5, "sendable_orders": 3,
    "claim_excluded": 0, "sent_orders": 2, "measurement_done": True, "eligible": False, "reason": "", "state": "pending",
    "sent_at": "", "sent_by_naver": False, "failure_reason": "", "superseded_by": "", "superseded_at": "",
}
LINKED = {"order_no": "N-2", "links": 2, "order_id": 21, "customer": "김철수 & <가족>", "reason": "이름과 전화가 같습니다"}
LONE = {"order_id": 31, "customer": "이영희", "received_date": "2026-08-01"}
NOTHING = {"state": "none", "count": 0, "eligible": 0, "day_total": 0}

#: 머리와 안내가 갈리는 날들. (바꿀 값, 꼭 보여야 할 글)
DAYS: dict[str, tuple[dict[str, Any], str]] = {
    "아직 안 보냄": ({}, "보낼 수 있음 2집"),
    "일부 보냄": ({"state": "partial", "sent": 1, "count": 1, "eligible": 1}, "1집 발송됨 · 1집 남음"),
    "막힌 집 있음": ({"blocked": 1, "eligible": 1}, "먼저 해결할 집 1집"),
    "보낼 수 있는 집 없음": ({"blocked": 2, "eligible": 0}, "미리보기이며"),
    "다 보냄": ({"state": "done", "sent": 2, "count": 0, "eligible": 0, "last_sent_time": "12:01"}, "(12:01)"),
    "다 보냈지만 때를 모름": ({"state": "done", "sent": 2, "count": 0, "eligible": 0}, "오늘 2집 네이버 발송처리 완료"),
    "지난날 다 보냄": ({"state": "done", "sent": 2, "count": 0, "eligible": 0, "is_today": False}, "2026-09-15 2집"),
    "지난날": ({"is_today": False}, "지난 날짜입니다"),
    "안 붙은 집만": ({**NOTHING, "unlinked": 1, "unlinked_rows": [LINKED]}, "수집분을 주문에 붙이면 대상이 됩니다"),
    "지난날 안 붙은 집만": ({**NOTHING, "is_today": False, "unlinked": 1, "unlinked_rows": [LINKED]}, "2026-09-15 — 주문에 안 붙은"),
    "뺀 집만": ({**NOTHING, "unlinked_excluded": 2}, "취소·반품 확정 2집은 제외했습니다"),
    "끝난 집을 뺌": ({"unlinked_excluded_closed": 3}, "이미 끝난 집 3집은 제외했습니다"),
    "실패한 집 있음": ({"failed": 1}, "발송처리 실패 1집"),
    "안 붙은 집도 있음": ({"unlinked": 1, "unlinked_rows": [LINKED]}, "#21 김철수 &amp; &lt;가족&gt;"),
    "못 보내는 건": ({"foreign": [LONE, LONE], "coverage_from": "2026-07-01"}, "여기서는 못 보내는 건 2건"),
    "모르는 건": ({"unknown": [LONE]}, "확인이 필요한 건 1건"),
    "저절로 발송": ({"auto": {"enabled": True, "at": "17:10"}}, "평일 17:10에"),
    "저절로 발송 값이 없음": ({"auto": None}, "보낼 수 있음 2집"),
}

#: 표의 한 줄. (바꿀 값, 꼭 보여야 할 글)
ROWS: dict[str, tuple[dict[str, Any], str]] = {
    "보냄": ({"state": "sent", "sent_at": "2026-09-15 12:01"}, "발송 상품주문 2건"),
    "판매자센터에서 보냄": ({"state": "sent", "sent_at": "2026-09-15 12:01", "sent_by_naver": True}, "판매자센터에서 보낸 건입니다"),
    "빼고 보냄": ({"state": "sent", "claim_excluded": 1}, "취소·반품 1건은 빼고 보냈습니다"),
    "다시 결제한 집으로 보냄": ({"state": "superseded", "superseded_by": "N-9", "superseded_at": "2026-09-14 10:00"}, "N-9 · 2026-09-14 10:00"),
    "다시 결제한 집으로 보낸 때를 모름": ({"state": "superseded", "superseded_by": "N-9"}, "취소된 결제 · 상품주문 5건"),
    "실패": ({"state": "failed", "eligible": True, "failure_reason": "네이버 오류"}, "네이버 오류"),
    "보낼 수 있음": ({"eligible": True}, "보낼 상품주문 3건"),
    "빼고 보낼 수 있음": ({"eligible": True, "claim_excluded": 2}, "클레임 2건은 빼고 보냅니다"),
    "보낼 수 없음": ({"reason": "발주확인을 먼저 하세요"}, "발주확인을 먼저 하세요"),
    "실패한 뒤 보낼 수 없음": ({"reason": "취소됨", "failure_reason": "네이버 오류"}, "직전 실패: 네이버 오류"),
    "실측 완료 표시 없음": ({"measurement_done": False}, "완료 표시 없음"),
    "네이버 주문번호와 주문이 없음": ({"order_no": "", "order_ids": []}, "<td> - <div"),
}


def _draw(app: Flask, name: str, day: dict[str, Any] | None, *, is_on: bool = True) -> str:
    with app.test_request_context("/erp/measurement"):
        return render_template(name, bulk_dispatch=day, naver_bulk_dispatch_enabled=is_on)


def _plain(page: str, script: re.Pattern[str]) -> str:
    """스크립트를 표시 하나로 바꾸고, 설명글이 있던 자리의 빈 줄을 없앤다."""
    return re.sub(r"\s+", " ", script.sub("[단추 스크립트]", page)).strip()


def _same(app: Flask, day: dict[str, Any] | None, *, is_on: bool = True) -> str:
    before = _plain(_draw(app, OLD, day, is_on=is_on), OLD_SCRIPT)
    after = _plain(_draw(app, NEW, day, is_on=is_on), NEW_SCRIPT)
    assert after == before
    return after


@pytest.mark.parametrize("is_on", [True, False])
@pytest.mark.parametrize("case", DAYS)
def test_머리와_안내가_같다(app: Flask, case: str, is_on: bool) -> None:
    changes, words = DAYS[case]
    assert words in _same(app, {**DAY, **changes}, is_on=is_on)


@pytest.mark.parametrize("is_on", [True, False])
@pytest.mark.parametrize("case", ROWS)
def test_집마다_한_줄이_같다(app: Flask, case: str, is_on: bool) -> None:
    changes, words = ROWS[case]
    row = {**ROW, **changes}
    day = {**DAY, "day_rows": [row, {**ROW, "link_id": 2}], "failed": int(row["state"] == "failed")}
    assert words in _same(app, day, is_on=is_on)


#: (바꿀 값, 발송 기능을 켰는지, 한꺼번에 보내는 단추가 있는지, 다시 보내는 단추와 스크립트가 있는지)
BUTTONS: dict[str, tuple[dict[str, Any], bool, bool, bool]] = {
    "보낼 집이 있음": ({}, True, True, True),
    "실패한 집만 있음": ({"eligible": 0}, True, False, True),
    "보낼 집도 실패한 집도 없음": ({"eligible": 0, "failed": 0}, True, False, False),
    "지난날": ({"is_today": False}, True, False, False),
    "발송 기능을 끔": ({}, False, False, False),
}


@pytest.mark.parametrize("case", BUTTONS)
def test_단추는_보낼_수_있을_때만_있다(app: Flask, case: str) -> None:
    changes, is_on, can_run, can_act = BUTTONS[case]
    failed = {**ROW, "state": "failed", "failure_reason": "네이버 오류"}
    page = _same(app, {**DAY, "failed": 1, "day_rows": [failed], **changes}, is_on=is_on)
    assert ("data-naver-bulk-dispatch-run" in page) is can_run
    assert (RETRY in page) is can_act
    assert page.count("[단추 스크립트]") == page.count("data-naver-bulk-dispatch-status") == int(can_act)


@pytest.mark.parametrize("day", [None, {**DAY, "show": False}])
def test_보일_것이_없으면_그리지_않는다(app: Flask, day: dict[str, Any] | None) -> None:
    assert _same(app, day) == ""


@pytest.mark.parametrize(("changes", "loads"), [({}, 1), ({"eligible": 0, "failed": 1}, 1), ({"eligible": 0}, 0)])
def test_작업대도_같은_단추_스크립트를_싣는다(app: Flask, changes: dict[str, int], loads: int) -> None:
    page = _draw(app, DESK, {**DAY, **changes})
    assert len(NEW_SCRIPT.findall(page)) == loads and not OLD_SCRIPT.search(page)
