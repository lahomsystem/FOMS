"""시공 화면 도면 칸 한 줄(``drawing_glance``) — 최종 도면 N장 · 날짜 / 도면 바뀜 · 날짜 / 없음.

장 수 = ``drawing_current_files``(최종 도면) 가운데 도면 파일만(실측 사진 key 는 뺀다 — 시공 카드 도면 목록과 같은 거름).
'도면 바뀜' = 생산 '바뀐 것' 화면과 같은 바로 반영 판정(``is_hotfix_transfer``)이 최근 14일 안에 있을 때.
"""
from __future__ import annotations

import datetime

from foms.services.construction.drawing_glance import HOTFIX_RECENT_DAYS, drawing_glance
from foms.services.production_change_alerts import is_hotfix_transfer

TODAY = datetime.date(2026, 12, 16)
FILES = [{"key": "orders/7/drawing/a.png"}, {"key": "orders/7/drawing/b.png"},
         {"key": "orders/7/attachments/measure.jpg"}]  # 마지막은 실측 사진 — 세지 않는다


def _sd(*history: dict, files=FILES) -> dict:
    return {"drawing_current_files": list(files), "drawing_transfer_history": list(history)}


def test_legacy_history_without_final_list_is_not_red() -> None:
    """확정 목록이 빈 옛 주문 — 전달 기록이 있으면 빨간 '없음' 대신 '도면 있음 · 날짜'."""
    g = drawing_glance({"drawing_transfer_history": [{"action": "TRANSFER", "transferred_at": "2026-12-10 01:00:00"}]},
                       today=TODAY)
    assert g == {"text": "도면 있음 · 12/10", "missing": False, "changed": False, "count": 0, "date": "12/10"}


def test_no_drawing_at_all_is_missing() -> None:
    """대조군: 전달 기록도 확정 목록도 없으면 '최종 도면 없음'."""
    g = drawing_glance({}, today=TODAY)
    assert g == {"text": "최종 도면 없음", "missing": True, "changed": False, "count": 0, "date": ""}


def test_count_and_last_transfer_date_in_kst() -> None:
    sd = _sd({"action": "TRANSFER", "transferred_at": "2026-12-01 02:00:00"},
             {"action": "REQUEST_REVISION", "at": "2026-12-14 02:00:00"},  # 수정 요청은 날짜에 안 든다
             {"action": "TRANSFER", "transferred_at": "2026-12-14 16:30:00"})  # UTC 16:30 = 한국 12/15 01:30
    g = drawing_glance(sd, today=TODAY)
    assert g["text"] == "최종 도면 2장 · 12/15" and g["count"] == 2 and not g["missing"] and not g["changed"]


def test_last_drawing_transfer_fallback_and_no_date() -> None:
    sd = {"drawing_current_files": FILES[:1], "last_drawing_transfer": {"transferred_at": "2026-12-03 03:00:00"}}
    assert drawing_glance(sd, today=TODAY)["text"] == "최종 도면 1장 · 12/3"
    assert drawing_glance({"drawing_current_files": FILES[:1]}, today=TODAY)["text"] == "최종 도면 1장"


def test_recent_hotfix_shows_changed_and_old_hotfix_does_not() -> None:
    recent = _sd({"action": "TRANSFER", "transferred_at": "2026-12-14 16:00:00", "hotfix": True})
    g = drawing_glance(recent, today=TODAY)
    assert g["changed"] is True and g["text"] == "도면 바뀜 · 12/15" and g["count"] == 2
    old_day = TODAY - datetime.timedelta(days=HOTFIX_RECENT_DAYS)
    old = _sd({"action": "TRANSFER", "transferred_at": f"{old_day.isoformat()} 03:00:00", "hotfix": True})
    assert drawing_glance(old, today=TODAY)["changed"] is False  # 대조군: 14일 지난 바로 반영
    plain = _sd({"action": "TRANSFER", "transferred_at": "2026-12-15 03:00:00"})
    assert drawing_glance(plain, today=TODAY)["changed"] is False  # 대조군: 그냥 재전달


def test_is_hotfix_transfer_only_transfer_rows_marked_hotfix() -> None:
    assert is_hotfix_transfer({"action": "TRANSFER", "hotfix": True})
    assert not is_hotfix_transfer({"action": "TRANSFER"})
    assert not is_hotfix_transfer({"action": "REQUEST_REVISION", "hotfix": True})
    assert not is_hotfix_transfer(None)


def test_phone_card_drawing_button_shows_change_and_drawing_wait_has_no_start(app) -> None:
    """폰 카드 — 도면 단추 글이 '도면 바뀜 · 12/15'(노랑), '도면 대기' 집은 [시공 시작]이 없다. 대조군: 바뀜 없는 집은 '도면'."""
    with app.test_request_context():
        mod = app.jinja_env.get_template("construction/partials/mobile_site_card.html").module
        base = {"id": 5, "customer": "홍길동", "day": "2026-12-16", "drawing_missing": False}
        html = str(mod.site_card({**base, "phase": "production", "phase_label": "도면 대기", "drawing_wait": True,
                                  "start_blocked": True, "drawing_changed": True,
                                  "drawing_text": "도면 바뀜 · 12/15"}, can=True))
        plain = str(mod.site_card({**base, "phase": "wait", "phase_label": "시공 대기", "drawing_changed": False,
                                   "drawing_text": "최종 도면 2장 · 12/15"}, can=True))
    # 세 칸 단추 줄에서 넘치지 않게 '도면 바뀜' 과 날짜를 두 줄로 나눠 그린다(2026-12-16).
    assert "fld-btn--changed" in html and "도면 바뀜<small>12/15</small>" in html and "startConstruction" not in html
    assert "fld-btn--changed" not in plain and "startConstruction" in plain
