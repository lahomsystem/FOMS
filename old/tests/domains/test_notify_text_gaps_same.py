"""알림 글의 드문 갈래(이름 가리기 · 긴 글 자르기 · 날짜 옮김 · 취소 글 · 갈 곳)가 옛 함수와 똑같은지 본다."""

import datetime
import itertools

import pytest

from foms.areas.notify.schemas import (
    brain_change_notice, cs_draft_link, date_change, drawing_deadline_push, installer_text, notice_push, partner_push,
    push_text,
)
from foms.services.notifications import (
    brain_change_notice as old_brain, cs_draft_link as old_draft, date_change as old_dates,
    drawing_deadline_push as old_deadline, installer_notice_text as old_installer, notice_push as old_notice,
    partner_push as old_partner, push_text as old_text,
)

TODAY = datetime.date(2026, 3, 5)
AT = datetime.datetime(2026, 12, 7, 5, 4)
DAYS = [None, "", "2026-03-02", "2026-03-09", "2026-03-02, 2026-03-09", "2026/03/10", "2026.03.10", "글", "2026-03-20 2026-03-09",
        ["2026-03-09", "2026-03-12"]]
ORDER_IDS = [None, 0, 7, "7", "-1", -1, "글", [], [1]]


def _same(new, old, name, *args):
    seen = []
    for module in (old, new):
        try:
            seen.append(getattr(module, name)(*args))
        except (TypeError, ValueError) as exc:
            seen.append((type(exc).__name__, str(exc)))
    assert (seen[1], repr(seen[1])) == (seen[0], repr(seen[0])), (name, args)
    return seen[1]


def test_brain_change_notice():
    for number, applied, pending in itertools.product((1, "12", 999), (0, 1, 3), (0, 1, 2)):
        text = _same(brain_change_notice, old_brain, "notice_message", number, applied, pending)
        assert _same(brain_change_notice, old_brain, "request_link", text) == f"/brain/requests/{number}"
        assert ("승인을 기다려요" in text) is bool(pending)
    for text in (None, "", "다른 글", " [문장으로 고치기] /brain/requests/1", "앞줄\n[문장으로 고치기] /brain/requests/12",
                 "[문장으로 고치기] /brain/requests/1234567890123", "[문장으로 고치기] /brain/requests/1 뒤"):
        _same(brain_change_notice, old_brain, "request_link", text)


def test_cs_draft_link():
    for turn, chat in itertools.product((3, "12", "글", None), ("chat_1-A", "", "가나", "a" * 64, "a" * 65)):
        path = _same(cs_draft_link, old_draft, "send_path", turn, chat)
        _same(cs_draft_link, old_draft, "edit_path", turn, chat)
        text = _same(cs_draft_link, old_draft, "alert_message", str(path), "https://desk.example/1")
        for name in ("cs_send_link", "cs_draft_chat"):
            _same(cs_draft_link, old_draft, name, text)
    message = cs_draft_link.alert_message(cs_draft_link.send_path(3, "chat_1-A"), "https://desk.example/1")
    assert cs_draft_link.cs_draft_chat(message) == "chat_1-A"
    assert cs_draft_link.edit_path(3, "chat_1-A") == "/cs-agent/turns/3/edit?c=chat_1-A"


@pytest.fixture
def fixed_today(monkeypatch):
    for module in (date_change, old_dates):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)


def test_date_change(fixed_today):
    moves = [None, (None, None), ("2026-03-02", None), (None, "2026-03-09"), ("2026-03-02", "2026-03-09")]
    for before, after, move in itertools.product(DAYS, DAYS, moves):
        _same(date_change, old_dates, "date_change_fields", before, after, move)
    assert date_change.date_change_fields("2026-03-02", "2026-03-09") == {"date_from": "2026-03-02", "date_to": "2026-03-09"}
    assert date_change.date_change_fields("2026/03/10", None) == {"date_from": "2026-03-10"}
    for value in DAYS:
        days = _same(date_change, old_dates, "iso_dates", value)
        _same(date_change, old_dates, "pick_day", [*days, None])


def test_deadline_push():
    titles = [None, "", "모르는 제목", *sorted(drawing_deadline_push.TITLES), *(drawing_deadline_push.bundle_title(n) for n in (1, 3, 12))]
    for title, order_id, name in itertools.product(titles, ORDER_IDS, (None, "", " ", "홍길동")):
        _same(drawing_deadline_push, old_deadline, "drawing_deadline_push_text", title, order_id, name)
    for order_id in ORDER_IDS:
        _same(drawing_deadline_push, old_deadline, "drawing_deadline_deep_link", order_id)
    for kind in (None, "", drawing_deadline_push.NOTIFICATION_TYPE, f" {drawing_deadline_push.NOTIFICATION_TYPE.lower()} "):
        _same(drawing_deadline_push, old_deadline, "is_drawing_deadline_type", kind)


def test_installer_text():
    for customer, who in itertools.product((None, "", "홍길동", "가" * 20, "가" * 21), (None, "", "  ", " 김철수 ")):
        _same(installer_text, old_installer, "undone_message", customer, who, AT)
    assert installer_text.undone_message("홍길동", "김철수", AT) == "[시공 완료 취소] 홍길동 · 김철수 님이 취소했습니다 · 12/7 05:04"
    for value in (None, "", "글", "2026-02-30", "2026-12-23", " 2026-12-23T10:00", datetime.date(2026, 12, 20), AT):
        _same(installer_text, old_installer, "day_label", value)
        for order_id in ORDER_IDS:
            _same(installer_text, old_installer, "construction_home_link", value, order_id)


@pytest.mark.parametrize("length", [0, 1, 119, 120, 121, 300])
def test_notice_title_is_cut(length):
    body = _same(notice_push, old_notice, "notice_push_text", "가" * length)[1]
    assert len(body) == min(length, 120) or not length
    _same(notice_push, old_notice, "notice_push_text", "가 \n 나" * length)


def test_partner_push():
    masked = {name: _same(partner_push, old_partner, "mask_customer_name", name)
              for name in (None, "", " ", "홍", "홍길", "홍길동", " 홍길동 ", "홍길동아무개")}
    assert [masked[name] for name in ("홍", "홍길", "홍길동")] == ["홍", "홍*", "홍*동"]
    for kind, message in itertools.product([None, "", "모름", *partner_push.PARTNER_PUSH_TITLES, " partner_as_visit "], (None, " ", "글")):
        _same(partner_push, old_partner, "partner_push_text", kind, message)
        _same(partner_push, old_partner, "is_partner_notification_type", kind)


def test_production_short():
    kinds = ["drawing_hotfix", "construction_date", "drawing_resent", "drawing_revision_requested", "item_cancelled",
             "order_cancelled", "모름", None]
    rest = [{}, {"sheets": [1, 2]}, {"count": 3}, {"count": 0}, {"date_from": "2026-03-02", "date_to": "2026-03-09"},
            {"date_from": "2026-03-02"}, {"date": "2026-03-05"}, {"date_to": "2026-03-09", "date": "2026-03-05"},
            {"date_from": "2026-03-02", "date": "2026-03-05"}]
    seen = {_same(push_text, old_text, "production_short", "", {"kind": kind, **more}) for kind in kinds for more in rest}
    assert {"도면 다시 옴", "도면 수정 중", "제품 3개 취소", "품목 취소", "주문 취소", "생산 주문 변경"} <= seen
    for count in range(5):
        _same(push_text, old_text, "merged_production_body", "홍길동", 7, ["하나", "둘", "셋", "넷"][:count])


def test_order_changed_particle():
    for words in (["치수"], ["색상"], ["품목"], ["ABC"], ["치수", "색상"], [1], [], None, "치수"):
        _same(push_text, old_text, "_order_changed", {"fields": words})
    assert [push_text._iga(word) for word in ("치수", "색상", "A", "")] == ["가", "이", "이", "이"]
