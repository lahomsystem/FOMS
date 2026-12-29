"""완료 탭 '미완료로 다녀온 날' 줄 — 일부만 끝낸 날 · 못 한 날 · 재시공 날의 칸과 사진, 기간 · 사람 · 검색 거르기.

줄 전체를 견줘 칸 이름이나 값이 바뀌면 드러나게 한다. 이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import datetime
import json
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import text

from db import db_session
from models import Order, OrderConstructionAttempt
from tests.domains.test_completion_work_day_rows import TODAY, UID_A, UID_B, _att, _scope, visit_history
from tests.support.completion_paths import load_work_days

__all__ = ["visit_history"]

ITEMS = [{"uid": UID_A, "product_name": "시험 붙박이장"}, {"uid": UID_B, "product_name": "시험 화장대"}]
T = datetime.datetime


@contextmanager
def reversed_reads() -> Iterator[None]:
    """SQLite 에서는 순서를 안 정한 조회가 거꾸로 나오게 한다 — 순서를 빠뜨린 조회가 드러난다."""
    sqlite = db_session.get_bind().dialect.name == "sqlite"
    if sqlite:
        db_session.execute(text("PRAGMA reverse_unordered_selects = ON"))
    try:
        yield
    finally:
        if sqlite:
            db_session.execute(text("PRAGMA reverse_unordered_selects = OFF"))


def _order(history: Any = None, *, name: str = "시험손님가", items: list[Any] | None = None, **extra: Any) -> Order:
    sd = {"parties": {"customer": {"name": name}, "manager": {"name": "시험담당"}}, "items": items or ITEMS, **extra}
    if history is not None:
        sd["construction_fail_history"] = history
    order = Order(received_date="2026-11-01", customer_name="시험손님나", phone="010-0000-0000", address="서울 어딘가 1",
                  product="시험장", status="AS_COMPLETED", is_erp_order=True, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order


def _attempt(order: Order, status: str = "VISITED", **cells: Any) -> OrderConstructionAttempt:
    attempt = OrderConstructionAttempt(order_id=order.id, status=status, is_current=False, **cells)
    db_session.add(attempt)
    db_session.commit()
    return attempt


def _visit(order: Order, at: datetime.datetime, day: str | None = None, by: str = "시험기사가", **evidence: Any) -> Any:
    if day:
        evidence["visit"] = {"date": day, "item_uids": [UID_B, UID_A]}
    return _attempt(order, completed_by=by, completed_at=at, evidence=evidence)


def _fail(day: str, entry_id: int | None = None, by: str = "시험기사가", reason: str = "site_issue", **extra: Any) -> dict:
    return {"id": entry_id, "failed_at": f"{day}T02:00:00", "failed_by": by, "reason": reason, **extra}


def _days(period: str = "", **options: Any) -> list[dict[str, Any]]:
    return load_work_days(db_session, _scope(db_session), today=TODAY, period=period,
                          view_url=lambda key: f"보기/{key}", **options)


def _shots(*atts: Any) -> list[dict[str, Any]]:
    return [{"id": a.id, "view_url": f"보기/{a.storage_key}", "small_url": f"/api/files/thumb/{a.storage_key}"}
            for a in atts]


def test_partial_and_fail_rows_are_whole(app, visit_history) -> None:
    """일부만 끝낸 줄은 봉인 때 적은 시공일 · 전 → 후 → 서명 사진, 못 한 줄은 사유와 자세한 글을 싣는다."""
    with app.app_context():
        order = _order([_fail("2026-12-08", 7, "시험기사나", detail="  벽이 비뚦  ")])
        sign, after, before = (_att(db_session, order.id, f"{n}.jpg") for n in ("sign", "after", "before"))
        gone, as_shot = _att(db_session, order.id, "gone.jpg"), _att(db_session, order.id, "as.jpg", "as")
        gone.deleted_at = T(2026, 12, 9)
        theirs = _att(db_session, _order(name="시험손님다").id, "theirs.jpg")  # 줄이 없는 남의 집 사진
        visit = _visit(order, T(2026, 12, 11, 6, 30), "2026-12-09", before=[before.id, "글", gone.id, theirs.id],
                       after=[str(after.id), before.id, as_shot.id], signature_att_id=sign.id)
        same = {"order_id": order.id, "order_no": f"#{order.id}", "customer_name": "시험손님가", "manager_name": "시험담당"}
        assert _days() == [
            {"id": f"wd-{order.id}-v{visit.id}", "visit_date": "2026-12-09", "visit_time": "15:30", "kind": "partial",
             "installer": "시험기사가", "note": "시험 붙박이장, 시험 화장대", "remaining": "", "photo_count": 3,
             "photos": _shots(before, after, sign), **same},
            {"id": f"wd-{order.id}-f7", "visit_date": "2026-12-08", "visit_time": "11:00", "kind": "fail",
             "installer": "시험기사나", "note": "현장 문제 · 벽이 비뚦", "photo_count": 0, "photos": [], **same},
        ]


def test_partial_row_date_without_a_sealed_day(app, visit_history) -> None:
    """시공일이 안 적힌 방문은 닫은 때의 한국 날짜, 닫은 때가 없으면 시각 칸이 빈다."""
    with app.app_context():
        order = _order()
        _visit(order, T(2026, 12, 9, 20, 0))
        _visit(order, None, "2026-12-03", by=None)
        _visit(order, None, by="때도날도없음")
        _attempt(order, completed_by="", completed_at=T(2026, 12, 2, 3, 0), evidence=None)
        _attempt(order, completed_by="", completed_at=T(2026, 12, 1, 3, 0), evidence={"visit": "글"})
        _attempt(order, completed_by="", completed_at=None, evidence={"visit": {"date": 20261130}})
        _attempt(order, completed_by="", completed_at=T(2026, 11, 30, 3, 0), evidence={"visit": {}})
        _attempt(order, completed_by="", completed_at=None, evidence={"visit": {"date": "2026-11-29T15:00:00"}})
        assert [(r["visit_date"], r["visit_time"], r["installer"]) for r in _days()] == [
            ("20261130", "", ""), ("2026-12-10", "05:00", "시험기사가"), ("2026-12-03", "", ""),
            ("2026-12-02", "12:00", ""), ("2026-12-01", "12:00", ""), ("2026-11-30", "12:00", ""), ("2026-11-29", "", "")]


def test_fail_reason_names_and_unreadable_entries(app) -> None:
    with app.app_context():
        history = [_fail("2026-12-01", 1, reason="drawing_error"), _fail("2026-12-02", 2, reason="measurement_error"),
                   _fail("2026-12-03", 3, reason="product_defect", detail="문짝"), _fail("2026-12-04", reason="직접 적은 사유"),
                   _fail("2026-12-05", 5, reason="", by=None), "글만 든 줄", _fail("때 모름", 6), {"id": 8}]
        order = _order(json.dumps(history, ensure_ascii=False))
        rows = _days(focus_order_id=order.id)
        assert [(r["id"].rsplit("-", 1)[1], r["note"], r["installer"]) for r in rows] == [
            ("f5", "", ""), ("f11:00", "직접 적은 사유", "시험기사가"), ("f3", "제품 불량 · 문짝", "시험기사가"),
            ("f2", "실측 오류", "시험기사가"), ("f1", "도면 오류", "시험기사가")]


def test_fail_reason_that_is_not_text(app) -> None:
    with app.app_context():
        order = _order([_fail("2026-12-01", 1, reason=None), _fail("2026-12-02", 2, reason=5, detail=7),
                        _fail("2026-12-03", 3, reason=["직접"], by=9)])
        assert [(r["note"], r["installer"]) for r in _days(focus_order_id=order.id)] == [
            ("['직접']", "9"), ("5 · 7", "시험기사가"), ("", "시험기사가")]


def test_one_sealed_visit_goes_to_one_fail_only(app, visit_history) -> None:
    with app.app_context():
        order = _order([_fail("2026-12-05", 1), _fail("2026-12-08", 2)])
        sealed = _att(db_session, order.id, "sealed.jpg")
        _attempt(order, "REWORKED", fail_reason="site_issue", started_at=T(2026, 12, 2), evidence={"after": [sealed.id]})
        assert [(r["id"].rsplit("-", 1)[1], r["photo_count"]) for r in _days()] == [("f2", 0), ("f1", 1)]


def test_each_fail_takes_its_own_sealed_visit(app, visit_history) -> None:
    """사유가 같고 그 전에 시작한 봉인 줄 가운데 가장 늦은 것을 하나씩 가져간다."""
    with app.app_context():
        order = _order([_fail("2026-12-05", 1), _fail("2026-12-08", 2), _fail("2026-12-09", 3, reason="drawing_error")])
        shots = {n: _att(db_session, order.id, f"{n}.jpg") for n in ("early", "late", "after", "other")}
        for name, started, made, reason in (  # 'late' 는 첫 못 한 날과 같은 시각에 시작했고, 'early' 보다 먼저 만든 줄이다
                ("early", T(2026, 12, 2), 5, "site_issue"), ("late", T(2026, 12, 5, 2, 0), 4, "site_issue"),
                ("after", T(2026, 12, 7), 7, "site_issue"), ("other", T(2026, 12, 9), 1, "product_defect")):
            _attempt(order, "REWORKED", fail_reason=reason, started_at=started, created_at=T(2026, 12, made),
                     evidence={"after": [shots[name].id]})
        third = _att(db_session, order.id, "third.jpg")  # 시작 시각이 없으면 늦게 만든 줄이 먼저다
        _attempt(order, "REWORKED", fail_reason="drawing_error", created_at=T(2026, 12, 3), evidence={})
        _attempt(order, "REWORKED", fail_reason="drawing_error", created_at=T(2026, 12, 4), evidence={"after": [third.id]})
        assert [(r["id"].rsplit("-", 1)[1], [p["id"] for p in r["photos"]]) for r in _days()] == [
            ("f3", [third.id]), ("f2", [shots["after"].id]), ("f1", [shots["late"].id])]


def test_fail_without_a_reason_takes_the_visit_sealed_without_one(app, visit_history) -> None:
    with app.app_context():
        order = _order([_fail("때 모름", 9, reason=None), _fail("2026-12-05", 1, reason=None)])  # 날짜를 못 읽는 기록은 짝이 없다
        sealed = _att(db_session, order.id, "sealed.jpg")
        _attempt(order, "REWORKED", fail_reason=None, created_at=T(2026, 12, 1), evidence={"after": [sealed.id]})
        _attempt(order, "COMPLETED", created_at=T(2026, 12, 3), evidence={})  # 못 한 날 줄이 아니면 짝이 아니다
        assert [p["id"] for r in _days() for p in r["photos"]] == [sealed.id]


def test_period_chooses_which_fail_takes_the_sealed_photos(app, visit_history) -> None:
    """기간을 고르면 그 기간의 못 한 날끼리만 봉인 줄을 나눠 갖는다(옛 코드 그대로)."""
    with app.app_context():
        order = _order([_fail("2026-11-01", 1), _fail("2026-12-05", 2)])
        sealed = _att(db_session, order.id, "sealed.jpg")
        _attempt(order, "REWORKED", fail_reason="site_issue", evidence={"after": [sealed.id]})
        assert [[p["id"] for p in r["photos"]] for r in _days("recent")] == [[sealed.id]]
        assert [[p["id"] for p in r["photos"]] for r in _days()] == [[], [sealed.id]]


def test_customer_and_manager_cells_when_the_record_is_thin(app) -> None:
    """문서에 손님 이름이 없으면 주문의 이름을, 담당이 없으면 빈 칸을, 숫자 이름은 글자로 싣는다."""
    with app.app_context():
        bare = _order([_fail("2026-12-02", 1)], parties={"customer": {}})
        numbered = _order([_fail("2026-12-01", 1)], parties={"customer": {"name": 3}})
        nameless = _order([_fail("2026-11-30", 1)], parties={})
        nameless.customer_name = ""
        db_session.commit()
        assert [(r["order_id"], r["customer_name"], r["manager_name"]) for r in _days()] == [
            (bare.id, "시험손님나", ""), (numbered.id, "3", ""), (nameless.id, "", "")]


def test_fail_without_a_sealed_visit_takes_that_days_loose_photos(app, visit_history) -> None:
    with app.app_context():
        order, neighbor = _order([_fail("2026-12-08", 1)]), _order(name="시험손님다")
        loose = _att(db_session, order.id, "loose.jpg", created=T(2026, 12, 7, 16, 0))  # 한국 날짜로는 12-08
        sealed = _att(db_session, order.id, "sealed.jpg", created=T(2026, 12, 8, 1, 0))
        _att(db_session, order.id, "yesterday.jpg", created=T(2026, 12, 7, 1, 0))
        _att(db_session, order.id, "as.jpg", "as", created=T(2026, 12, 8, 1, 0))
        _att(db_session, neighbor.id, "neighbor.jpg", created=T(2026, 12, 8, 1, 0))
        _visit(neighbor, T(2026, 12, 8, 1, 0))
        theirs = _att(db_session, neighbor.id, "theirs.jpg")
        _attempt(neighbor, "REWORKED", fail_reason="site_issue", evidence={"after": [theirs.id]})
        _attempt(order, "READY", evidence={"after": [loose.id]})  # 다녀온 방문이 아닌 줄의 사진은 봉인으로 치지 않는다
        _visit(order, T(2026, 12, 3, 1, 0), "2026-12-03", after=[sealed.id])
        fail = next(r for r in _days() if r["kind"] == "fail" and r["order_id"] == order.id)
        assert (fail["photo_count"], fail["photos"]) == (1, _shots(loose))


def test_recent_and_older_split_on_the_first_recent_day(app, visit_history) -> None:
    with app.app_context():
        order = _order([_fail("2026-11-16", 1), _fail("2026-11-15", 2)])
        _visit(order, T(2026, 11, 16, 3, 0), by="첫날낮")
        _visit(order, T(2026, 11, 15, 16, 0), by="첫날새벽")
        _visit(order, T(2026, 11, 15, 14, 0), by="전날밤")
        _visit(order, T(2026, 11, 16, 5, 0), "2026-11-15", by="전날시공")
        _visit(order, T(2026, 11, 15, 9, 0), "2026-11-16", by="첫날시공")
        # 적은 시공일과 닫은 때가 이틀 넘게 벌어진 방문은 기간을 고르면 어느 쪽에도 안 나온다(옛 코드 그대로).
        _visit(order, T(2026, 12, 10, 3, 0), "2026-11-01", by="늦게닫음")
        _visit(order, T(2026, 11, 14, 12, 0), "2026-11-16", by="일찍닫음")
        _visit(order, T(2026, 11, 15, 0, 0), "2026-11-16", by="경계이른")  # 닫은 때가 첫날 하루 전 0시
        _visit(order, T(2026, 11, 17, 0, 0), "2026-11-15", by="경계늦은")  # 닫은 때가 첫날 하루 뒤 0시
        assert {"늦게닫음", "일찍닫음"} <= {r["installer"] for r in _days()}

        def names(period: str) -> list[str]:
            return sorted(f"{r['kind']} {r['visit_date'][5:]} {r['installer']}" for r in _days(period))

        assert names("recent") == ["fail 11-16 시험기사가", "partial 11-16 경계이른", "partial 11-16 첫날낮",
                                   "partial 11-16 첫날새벽", "partial 11-16 첫날시공"]
        assert names("older") == ["fail 11-15 시험기사가", "partial 11-15 전날밤", "partial 11-15 전날시공"]


def test_loose_photos_come_in_the_order_they_were_uploaded(app) -> None:
    with app.app_context():
        order = _order([_fail("2026-12-01", 1)])
        shots = [_att(db_session, order.id, f"{n}.jpg").id for n in ("first", "second")]
        with reversed_reads():
            assert [p["id"] for p in _days()[0]["photos"]] == shots


def test_one_order_and_search_word_narrow_the_rows(app, visit_history) -> None:
    with app.app_context():
        first, second = _order([_fail("2026-12-02", 1)]), _order(name="Test손님라")
        _visit(first, T(2026, 12, 1, 3, 0))
        _visit(second, T(2026, 12, 9, 3, 0))
        assert [r["order_id"] for r in _days()] == [second.id, first.id, first.id]
        assert [r["order_id"] for r in _days(focus_order_id=first.id)] == [first.id, first.id]
        assert [r["order_id"] for r in _days(query_text="  TEST손님 ")] == [second.id]
        assert [r["order_id"] for r in _days(query_text=f"시험손님가 {first.id}")] == [first.id, first.id]
        assert _days(query_text="없는 손님") == []
        assert len(_days(own_names=("시험기사가",))) == 3  # 넓은 조회 없이 이름만 주면 거르지 않는다


def test_handed_over_order_shows_only_the_days_i_went(app, visit_history) -> None:
    """지금은 남의 주문이어도 내가 다녀온 날은 보이고, 거르는 함수가 없으면 다 보인다."""
    with app.app_context():
        order = _order([_fail("2026-12-01", 1, "시험남 · Test Me "), _fail("2026-12-02", 2, "시험남")])
        _visit(order, T(2026, 12, 3, 3, 0), by="test me")
        _visit(order, T(2026, 12, 4, 3, 0), by="시험남")
        nobody = _scope(db_session).filter(Order.id == -1)
        options = {"today": TODAY, "wide_query": _scope(db_session), "own_names": (" TEST ME ", "")}
        mine = load_work_days(db_session, nobody, keep=lambda o: False, **options)
        assert [r["visit_date"] for r in mine] == ["2026-12-03", "2026-12-01"]
        kept = load_work_days(db_session, nobody, keep=lambda o: True, **options)
        assert len(kept) == 3 and "2026-12-04" not in [r["visit_date"] for r in kept]
        assert len(load_work_days(db_session, _scope(db_session), **options)) == 4
        assert _days(keep=lambda o: False) == []
        _visit(_order(name="시험손님다"), T(2026, 12, 3, 3, 0), by="test me")  # 내가 다녀온 다른 넘긴 주문
        focused = load_work_days(db_session, nobody, keep=lambda o: False, focus_order_id=order.id, **options)
        assert [r["visit_date"] for r in focused] == ["2026-12-03", "2026-12-01"]
        _visit(order, T(2026, 12, 5, 3, 0), by="")
        blank = load_work_days(db_session, _scope(db_session), keep=lambda o: False, today=TODAY,
                               wide_query=_scope(db_session), own_names=("  ",))
        assert blank == []  # 빈 이름만 주면 '내가 다녀온 날'로 치지 않는다
