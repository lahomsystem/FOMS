"""협력사 화면에서 나눈 업무 함수가 옛 함수와 같은 일을 하는지 통째로 견준다.

같은 자료에서 옛 함수를 돌려 답과 디비의 모든 표를 적고 되돌린 다음 새 함수를 돌린다. 표를 가리지 않으므로 이력 · 감사 ·
알림 줄이 하나만 달라도 걸린다. 문서는 칸 차례까지 본다. 시각과 임의 번호는 꼴만 남긴다. 이름과 값은 모두 지어낸 것이다.
"""
from __future__ import annotations

import copy
import datetime
import re
from importlib import import_module
from typing import Any, Callable

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Base, Order, PartnerOrg, User
from tests.security.partner_fixtures import _PAYLOAD, _create, _send_first_drawing, _to_confirm, _to_stage
from tests.security.partner_fixtures import world  # noqa: F401 — 시험 준비물
from tests.security.test_partner_item_options import SHEET, _item, priced  # noqa: F401 — 시험 준비물

_UUID = re.compile(r"\b[0-9a-f]{8}-?(?:[0-9a-f]{4}-?){3}[0-9a-f]{12}\b")
_CLOCK = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?|datetime\.datetime\([^)]*\)")
FULL = [{"product_name": "붙박이장", "width": "2400", "depth": "600", "height": "2300", "quantity": "1"}]


def _pair(name: str) -> tuple[Any, Any]:
    return (import_module(f"foms.services.partners.{name}"), import_module(f"foms.areas.partner_portal.service.{name}"))


def _shape(value: Any) -> str:
    """값을 글로. 시각은 자릿수 꼴만, 임의 번호는 표시만 남긴다."""
    text = _UUID.sub("<번호>", repr(value))
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    for before in (0, 1):  # 접수 시각은 분까지만 적힌다. 옛것과 새것 사이에 분이 넘어가도 같은 글로 본다
        text = text.replace(f"'{now - datetime.timedelta(minutes=before):%H:%M}'", "'<지금>'")
    return _CLOCK.sub(lambda m: "<시각>" if m[0].startswith("datetime") else re.sub(r"\d+", "9", m[0]), text)


def _tables() -> dict[str, list[str]]:
    """디비의 모든 표, 모든 줄."""
    return {t.name: sorted(_shape(tuple(row)) for row in db_session.execute(t.select())) for t in Base.metadata.sorted_tables}


def _plain(answer: Any) -> Any:
    return (type(answer).__name__, answer.id) if hasattr(answer, "__table__") else answer


def _outcome(work: Callable[[], Any]) -> tuple:
    """답이나 오류, 그리고 디비의 모습. 끝나면 되돌린다."""
    try:
        answer = _plain(work())
        db_session.flush()
        result: tuple = ("답", _shape(answer), _tables())
    except ValueError as exc:
        db_session.rollback()
        result = ("오류", type(exc).__name__, str(exc), getattr(exc, "status", None), getattr(exc, "missing", None), _tables())
    db_session.rollback()
    db_session.expire_all()
    return result


def _compare(module: str, call: Callable[[Any], Any], name: str) -> str:
    old, new = _pair(module)
    was, now = _outcome(lambda: call(old)), _outcome(lambda: call(new))
    assert now[:-1] == was[:-1], name
    for table, rows in was[-1].items():
        assert now[-1][table] == rows, f"{name} — {table}"
    return was[0]


def _apply(write: Any, order_id: int) -> Any:
    """고칠 준비가 돌려준 함수를 문서 사본에 써 보고, 고친 문서를 돌려준다."""
    doc = copy.deepcopy(db_session.get(Order, order_id).structured_data)
    write(doc, 1)
    return doc


def _user(user_id: int) -> User:
    return db_session.get(User, user_id)


def _order(app, w, **payload) -> int:
    resp = _create(app, w["partner_a"], {**_PAYLOAD, **payload})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]["order_id"]


def _edit(order_id: int, **changes) -> None:
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd.update(changes)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


@pytest.fixture(autouse=True)
def _quiet(app):
    with app.test_request_context("/"):
        yield


ORDERS: dict[str, Any] = {
    "바로 도면": {},
    "실측 예정": {"measured_done": False},
    "실측 예정 · 날짜 없음": {"measured_done": False, "measured_on": ""},
    "실측 마침이라 함": {"measured_done": True},
    "치수 빠짐": {"items": [{"product_name": "붙박이장", "width": "2400"}]},
    "희망 시공일": {"requested_construction_date": "2026-11-20", "requested_construction_time": "오전"},
    "희망 시각만": {"requested_construction_time": "오전", "measured_time": "14:00"},
    "날짜가 틀림": {"measured_on": "2026-13-40", "requested_construction_date": "글자"},
    "품목 둘 · 줄 둘": {"items": FULL + [_item()]},
    "마쳤나가 글자": {"measured_done": "예"},
    "메모 없음": {"memo": ""},
    "이름 없음": {"customer_name": "  "},
    "주소 없음": {"address": None},
    "품목 없음": {"items": []},
    "품목이 글자": {"items": "글자"},
}


def test_create_order_matches_old(app, world):  # noqa: F811 — 시험 준비물
    kinds = {_compare("orders", lambda m, p=p: m.create_partner_order(
        db_session, _user(world["partner_a"]), db_session.get(PartnerOrg, world["org_a"]), p), name)
        for name, p in [(n, {**_PAYLOAD, **c}) for n, c in ORDERS.items()] + [("빈 값", None), ("목록", [])]}
    assert kinds == {"답", "오류"}


OPTIONS: dict[str, Any] = {
    "고름": {"lines": [{"key": "r4", "qty": 2}], "customs": [{"text": "선반"}]},
    "없음": {"state": "none"},
    "상담 후": {"state": "later"},
    "안 고름": {},
    "다른 제품 옵션": {"lines": [{"key": "r7", "qty": 1}]},
    "수가 틀림": {"lines": [{"key": "r4", "qty": "가"}]},
}


def test_create_order_with_options_matches_old(app, priced):  # noqa: F811 — 시험 준비물
    org = priced["org_a"]
    kinds = {_compare("orders", lambda m, o=o: m.create_partner_order(
        db_session, _user(priced["partner_a"]), db_session.get(PartnerOrg, org), {**_PAYLOAD, "items": [_item(**o)]}), name)
        for name, o in OPTIONS.items()}
    assert kinds == {"답", "오류"}


def test_drawing_request_matches_old(app, world):  # noqa: F811 — 시험 준비물
    ready = _order(app, world, measured_done=False)
    bare = _order(app, world, measured_done=False, measured_on="", items=[{"product_name": "붙박이장"}])
    passed = _order(app, world)
    no_quest = _order(app, world, measured_done=False)
    _edit(no_quest, quests=[], partner_intake=None)
    received = _order(app, world, measured_done=False)
    _to_stage(received, "RECEIVED")
    kinds = {_compare("drawing_request", lambda m, o=oid, u=user: m.request_partner_drawing(db_session, _user(u), o), name)
             for name, oid, user in (("됨", ready, world["partner_a"]), ("조건 모자람", bare, world["partner_a"]),
                                     ("이미 도면", passed, world["partner_a"]), ("할 일 없음", no_quest, world["partner_a2"]),
                                     ("접수 단계", received, world["partner_a"]),
                                     ("남의 주문", ready, world["partner_b"]), ("없는 주문", 987654, world["partner_a"]))}
    assert kinds == {"답", "오류"}


def test_approval_matches_old(app, world):  # noqa: F811 — 시험 준비물
    ready, unsent, early = (_order(app, world) for _ in range(3))
    _to_confirm(ready)
    _to_confirm(unsent, drawing_status="TRANSFERRED")
    odd = _order(app, world)
    _to_confirm(odd)
    _edit(odd, blueprint="글자", quests=[{"stage": "CONFIRM", "status": "OPEN", "team_approvals": {}}])
    asked = _order(app, world)
    _to_confirm(asked)
    _edit(asked, blueprint={"customer_confirmed": True})
    kinds = {_compare("drawing_confirm", lambda m, o=oid, u=user: m.approve_partner_drawing(db_session, _user(u), o), name)
             for name, oid, user in (("됨", ready, world["partner_a"]), ("같은 회사 다른 직원", ready, world["partner_a2"]),
                                     ("모양이 다른 문서", odd, world["partner_a"]), ("이미 요청함", asked, world["partner_a"]),
                                     ("도면 미확정", unsent, world["partner_a"]), ("단계 아님", early, world["partner_a"]),
                                     ("남의 주문", ready, world["partner_b"]), ("없는 주문", 987654, world["partner_a"]))}
    assert kinds == {"답", "오류"}


def test_approval_with_options_matches_old(app, priced):  # noqa: F811 — 시험 준비물
    oid = _order(app, priced, items=[_item(state="later"), _item(lines=[{"key": "r4", "qty": 1}])])
    _to_confirm(oid)
    first, second = [i["uid"] for i in db_session.get(Order, oid).structured_data["items"]]
    cases = {"고름": {first: {"lines": [{"key": "r4", "qty": 2}]}}, "뺌": {first: {"state": "none"}}, "안 고름": None,
             "또 상담 후": {first: {"state": "later"}}, "정한 것을 바꿈": {first: {"state": "none"}, second: {"state": "none"}},
             "틀린 옵션": {first: {"lines": [{"key": "r7", "qty": 1}]}}, "글자": "글자", "품목이 글자": {first: "글자"}}
    kinds = {_compare("drawing_confirm", lambda m, r=raw: m.approve_partner_drawing(
        db_session, _user(priced["partner_a"]), oid, options=r), name) for name, raw in cases.items()}
    assert kinds == {"답", "오류"}
    _compare("item_options", lambda m: m.confirm_partner_options(
        db_session, db_session.get(Order, oid), cases["고름"], None), "문서 없이 확정")
    review = {uid: {"state": "none", "reason": "뺌"} for uid in (first, second)}
    _compare("item_options", lambda m: m.option_review(db_session, db_session.get(Order, oid)), "옵션 견주기")
    _compare("item_options", lambda m: _apply(m.prepare_review_options(db_session, db_session.get(Order, oid), review), oid),
             "옵션 고칠 준비")


def test_receipt_matches_old(app, world):  # noqa: F811 — 시험 준비물
    oid = _order(app, world)
    keys = [f"orders/{oid}/drawing/{n}.pdf" for n in "ab"]
    _edit(oid, drawing_current_files=[{"key": k, "filename": k[-5:]} for k in keys])
    _send_first_drawing(oid)
    early = _order(app, world)
    cases = {"모두": None, "하나만": {"final_drawing_keys": keys[:1]}, "없는 도면": {"final_drawing_keys": ["x"]},
             "빈 목록": {"final_drawing_keys": []}, "글자": {"final_drawing_keys": "x"}}
    kinds = {_compare("drawing_confirm", lambda m, b=body: m.confirm_partner_drawing_receipt(
        db_session, _user(world["partner_a"]), oid, b), name) for name, body in cases.items()}
    kinds |= {_compare("drawing_confirm", lambda m, o=o, u=u: m.confirm_partner_drawing_receipt(
        db_session, _user(world[u]), o), name) for name, o, u in (("보낸 적 없음", early, "partner_a"), ("남의 주문", oid, "partner_b"))}
    assert kinds == {"답", "오류"}


def test_revision_matches_old(app, world):  # noqa: F811 — 시험 준비물
    oid = _order(app, world)
    _to_confirm(oid)
    sent = _order(app, world)
    _edit(sent, drawing_assignees=[{"id": world["staff"], "name": "도면 직원"}])
    _send_first_drawing(sent)
    early = _order(app, world)
    photo = [{"key": f"orders/{oid}/drawing_gateway/revisions/a.jpg", "filename": "a.jpg"}]
    kinds = {_compare("revision", lambda m, a=args: m.request_partner_revision(db_session, _user(world[a[0]]), *a[1:]), name)
             for name, args in {"글만": ("partner_a", oid, "문 폭", []), "사진": ("partner_a", oid, " 문 폭 ", photo),
                                "담당 있음": ("partner_a2", sent, "문 폭" * 900, []), "빈 글": ("partner_a", oid, " ", []),
                                "남의 사진": ("partner_a", sent, "가", photo), "때가 아님": ("partner_a", early, "가", []),
                                "남의 주문": ("partner_b", oid, "가", [])}.items()}
    assert kinds == {"답", "오류"}


INFO: dict[str, Any] = {
    "이름": {"customer_name": "김철수"}, "주소": {"address": "서울시 다른 곳 2"}, "실측일": {"measured_on": "2026-10-09"},
    "희망일": {"requested_construction_date": "2026-11-21"}, "그대로": {},
    "모두": {"customer_name": "김철수", "address": "서울시 다른 곳 2", "requested_construction_date": "2026-11-21"},
    "이름 비움": {"customer_name": ""}, "날짜가 틀림": {"requested_construction_date": "글자"},
}


def test_info_edit_matches_old(app, world):  # noqa: F811 — 시험 준비물
    early = _order(app, world, measured_done=False)
    asked = _order(app, world, requested_construction_date="2026-11-20")
    closed = _order(app, world)
    _send_first_drawing(closed)
    built = _order(app, world)
    _edit(built, schedule={"construction": {"date": "2026-11-20"}})
    _to_stage(built, "CONSTRUCTION")
    base = {k: v for k, v in _PAYLOAD.items() if k not in ("items", "memo")}
    kinds = set()
    for where, oid in (("실측 예정", early), ("희망일 있음", asked), ("도면 받음", closed), ("시공", built)):
        for name, change in INFO.items():
            for whole in (True, False):  # 화면은 칸을 모두 보내기도, 희망일만 보내기도 한다
                data = {**base, **change} if whole else change
                kinds.add(_compare("info_edit", lambda m, o=oid, d=data: m.update_partner_info(
                    db_session, _user(world["partner_a"]), o, d), f"{where} · {name} · {whole}"))
    assert kinds == {"답", "오류"}
    _compare("info_edit", lambda m: m.update_partner_info(db_session, _user(world["partner_b"]), early, base), "남의 주문")
    _compare("info_edit", lambda m: m.update_partner_info(db_session, _user(world["partner_a"]), early, None), "빈 값")


def _sheets() -> dict[str, dict[str, Any]]:
    """고르는 목록을 만들 판 여러 꼴."""
    tree = copy.deepcopy(SHEET)
    rows = [row for cat in tree["categories"] for row in cat["rows"]]
    for row, place in zip(rows, (["붙박이장", "여닫이"], ["붙박이장"], [], ["옵션"])):
        row["tree"] = place
    tree["tree_order"] = ["침대", "붙박이장"]
    twice = copy.deepcopy(SHEET)
    twice["categories"].append(copy.deepcopy(twice["categories"][0]))
    hidden = copy.deepcopy(SHEET)
    hidden["categories"][0]["rows"][1]["item"] = {**(hidden["categories"][0]["rows"][1].get("item") or {}), "pickable": False}
    return {"그대로": SHEET, "분류 있음": tree, "같은 이름 둘": twice, "못 고르는 줄": hidden, "빈 판": {"categories": []}}


def test_pick_lists_and_tree_match_old():
    old, new = _pair("item_options")
    for name, sheet in _sheets().items():
        assert repr(new.pick_lists(sheet)) == repr(old.pick_lists(sheet)), name
        assert repr(new.product_tree(sheet)) == repr(old.product_tree(sheet)), name


def test_calendar_and_requests_match_old(app, world):  # noqa: F811 — 시험 준비물
    built = _order(app, world)
    _edit(built, schedule={"construction": {"date": "2026-11-20"}})
    _order(app, world, requested_construction_date="2026-11-21", requested_construction_time="오전")
    dropped = _order(app, world, requested_construction_date="2026-11-21")
    _to_stage(dropped, "CONSTRUCTION")
    day = datetime.date(2026, 11, 20)
    for org in ("org_a", "org_b"):
        for month in (None, "2026-10", "2026-11", "2026-12", "2027-01", "1999-01", "글자"):
            _compare("construction_calendar", lambda m, o=org, mo=month: m.partner_construction_calendar(
                db_session, world[o], mo, day), f"{org} {month}")
    dates = ["2026-11-20", "2026-11-21"]
    query = db_session.query(Order)
    for name in ("pending_request_ids_by_date", "pending_request_counts", "pending_request_rows"):
        _compare("schedule_request", lambda m, n=name: [tuple(r) if not isinstance(r, (int, str)) else r
                                                        for r in getattr(m, n)(query, dates)], name)
    _compare("schedule_request", lambda m: m.shipment_pending_requests(db_session), "출고 화면 목록")
    _compare("schedule_request", lambda m: m.recent_partner_schedule_changes(db_session), "바뀐 이력")
    old, new = _pair("schedule_request")
    for sd in (None, "글자", {}, {"partner_intake": "글자"}, {"partner_intake": {"requested_construction": "글자"}},
               {"partner_intake": {"requested_construction": {"date": "2026-11-21", "time": "오전"}}},
               {"partner_intake": {"requested_construction": {"date": "", "time": ""}}},
               {"schedule": {"construction": {"date": "2026-11-20"}},
                "partner_intake": {"requested_construction": {"date": "2026-11-21"}}}):
        for stage in ("MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED", ""):
            assert new.pending_request(sd, stage) == old.pending_request(sd, stage), (sd, stage)
            assert new.wish_day_request(sd, stage) == old.wish_day_request(sd, stage), (sd, stage)
