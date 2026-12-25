"""도면 바닥에서 DB 를 읽거나 쓰는 함수를 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import copy
import datetime as dt
import json
import random
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import inspect as sa_inspect

import app as _app  # noqa: F401 — 옛 모듈끼리 서로 부르는 차례를 앱이 풀어 준다
import foms.api.notifications as old_api
import foms.areas.drawing_base.service.confirm_cleanup as new_cleanup
import foms.areas.drawing_base.service.file_removed as new_removed
import foms.areas.drawing_base.service.handed_to_production as new_handed
import foms.areas.drawing_base.service.key_safety as new_safety
import foms.areas.drawing_base.service.notice_rows as notice_rows
import foms.areas.drawing_base.service.order_change_alert as new_alert
import foms.services.drawing_confirm_cleanup as old_cleanup
import foms.services.notifications.drawing_file_removed as old_removed
import foms.services.notifications.drawing_handed_to_production as old_handed
import foms.services.notifications.drawing_order_change as old_alert
import foms.services.notifications.push_sender as old_push
import foms.services.notifications.realtime_notifications as old_live
import foms.services.orders.drawing_key_safety as old_safety
from db import db_session
from foms.services.files.list_thumb import list_thumb_key
from models import Notification, NotificationUserState, Order, OrderAttachment, ProductionInspectPhoto, User

NOW = dt.datetime(2026, 1, 5, 3, 0, 0)


def _order(**kw: Any) -> Order:
    row = Order(**{"received_date": "2026-01-05", "customer_name": "K", "phone": "010", "address": "서울",
                   "product": "장", "status": "DRAWING", "is_erp_order": True, "structured_data": {}, **kw})
    db_session.add(row)
    db_session.flush()
    return row


def _user(name: str, team: str) -> User:
    row = User(username=name, password="x", name=name, role="STAFF", team=team, is_active=True)
    db_session.add(row)
    db_session.flush()
    return row


def _rows(model: Any, skip: tuple[str, ...] = ("id", "created_at", "updated_at", "notification_id")) -> list[Any]:
    """표의 모든 줄을 글자로. 차례마다 달라지는 번호와 때는 뺀다."""
    names = [c.key for c in sa_inspect(model).column_attrs if c.key not in skip]
    return [{n: str(getattr(r, n)) for n in names} for r in db_session.query(model).order_by(model.id)]


# ── 지난 도면 · 지워도 되는 key ──────────────────────────────────────────


def _file(oid: int, name: str, sheet: str = "") -> dict[str, str]:
    return {"key": f"orders/{oid}/drawing/{name}.png", "sheet_id": sheet}


@pytest.fixture
def shelves(app: Any) -> tuple[list[int], dict[int, Any]]:
    """옛 도면이 있는 주문 셋과 없는 주문 하나. 첨부는 산 것 · 지운 것 · 도면이 아닌 것을 섞는다."""
    docs: dict[int, Any] = {}
    for n in range(4):
        oid = _order().id
        history = [] if n == 3 else [
            {"action": "TRANSFER", "files": [_file(oid, "옛", "s1"), _file(oid, "둘")]},
            {"action": "REQUEST_REVISION", "files": [_file(oid, "참고")]},
            {"action": "TRANSFER", "files": [_file(oid, "새", "s1")], "previous_current_files": [_file(oid, "옛", "s1")]},
        ]
        docs[oid] = {"drawing_current_files": [_file(oid, "새", "s1")] if n != 2 else [],
                     "drawing_transfer_history": history}
        db_session.get(Order, oid).structured_data = docs[oid]
        for i, (name, category, gone) in enumerate([
                ("새", "drawing", None), ("옛", "drawing", None), ("옛", "photo", None), ("둘", "Drawing", NOW),
                ("둘", "DRAWING", None), ("참고", "drawing", None), ("따로", "drawing", None), ("따로2", "drawing", None)]):
            key = _file(oid, name)["key"]
            db_session.add(OrderAttachment(
                order_id=oid, filename=f"{name}.png", file_type="image", category=category, storage_key=key,
                thumbnail_key=f"orders/{oid}/drawing/작은{i}.png" if i % 2 else None, deleted_at=gone,
                created_at=NOW + dt.timedelta(minutes=i % 3)))
        for name, gone in (("검수", None), ("지운검수", NOW)):
            db_session.add(ProductionInspectPhoto(
                order_id=oid, drawing_ident="가", drawing_key="가", factory=1, filename="p.jpg", file_size=1,
                storage_key=f"orders/{oid}/production/{name}.jpg", deleted_at=gone))
    db_session.commit()
    return list(docs), docs


def test_superseded_rows_are_the_same(shelves: tuple[list[int], dict[int, Any]]) -> None:
    ids, docs = shelves
    seen = []
    for picked in (docs, {ids[0]: docs[ids[0]]}, {ids[3]: docs[ids[3]]}, {}, {ids[1]: None, ids[0]: docs[ids[0]]}):
        out = []
        for side in (old_cleanup, new_cleanup):
            query = db_session.query(OrderAttachment).order_by(OrderAttachment.id)
            rows = query.all()
            left = [r.id for r in side.exclude_superseded_drawing_rows(query, picked)]
            counts = side.superseded_drawing_row_counts(db_session, picked)
            minus = side.discount_superseded_drawing_rows(db_session, dict.fromkeys(ids, 2), picked)
            dropped = [r.id for r in side.drop_superseded_drawing_rows(
                db_session, rows, structured_data_by_order=picked)]
            out.append((left, counts, minus, dropped))
        assert out[0] == out[1]
        seen.append(out[0])
    assert seen[0][1] and len(seen[0][0]) < len(ids) * 7
    assert not seen[2][1]


def test_stray_rows_are_the_same(shelves: tuple[list[int], dict[int, Any]]) -> None:
    ids, docs = shelves
    db_session.add(OrderAttachment(
        order_id=ids[0], filename="빈칸.png", file_type="image", category="drawing",
        storage_key=f" {_file(ids[0], '옛')['key']} ", created_at=NOW))
    db_session.commit()
    found = []
    for oid in ids:
        old, new = ([r.id for r in side.stray_drawing_rows(db_session, oid, docs[oid])]
                    for side in (old_cleanup, new_cleanup))
        assert old == new
        found.append(len(old))
    assert found[0] == 2 and found[2] == 0


def test_deletable_keys_are_the_same(shelves: tuple[list[int], dict[int, Any]]) -> None:
    ids, docs = shelves
    oid = ids[0]
    photo = f"orders/{oid}/production/검수.jpg"
    # 다른 주문의 줄만 가리키는 파일은 이 주문이 쓰는 파일이 아니다.
    lone, lone_photo = _file(oid, "남이쓴것")["key"], f"orders/{oid}/production/남이쓴검수.jpg"
    db_session.add(OrderAttachment(order_id=ids[1], filename="a.png", file_type="image", category="drawing",
                                   storage_key=lone, created_at=NOW))
    db_session.add(ProductionInspectPhoto(order_id=ids[1], drawing_ident="가", drawing_key="가", factory=1,
                                          filename="p.jpg", file_size=1, storage_key=lone_photo))
    db_session.commit()
    keys = [_file(oid, n)["key"] for n in ("새", "옛", "둘", "참고", "따로", "없음", "작은1", "작은3", "작은5")]
    keys += [photo, list_thumb_key(photo), f"orders/{oid}/production/지운검수.jpg", f"orders/{ids[1]}/drawing/새.png",
             "", None, f" {photo} ", f"orders/{oid}/../x.png", lone, lone_photo]
    row_ids = [r.id for r in db_session.query(OrderAttachment).filter(OrderAttachment.order_id == oid)]
    reasons: set[str] = set()
    rnd = random.Random(6)
    for _ in range(150):
        picked = rnd.sample(keys, rnd.randint(0, len(keys)))
        leave_out = rnd.choice([(), None, rnd.sample(row_ids, 3), [None, row_ids[1]], row_ids])
        doc, scope = rnd.choice([docs[oid], {}, None]), rnd.choice(["any", "drawing"])
        out = []
        for side in (old_safety, new_safety):
            why: dict[str, str] = {}
            pair = side.split_deletable_keys(db_session, oid, doc, picked, scope=scope,
                                             exclude_attachment_ids=leave_out, reasons_out=why)
            out.append((pair, why))
        assert out[0] == out[1]
        reasons.update(out[0][1].values())
    assert len(reasons) == 5


# ── 주문이 바뀌었다는 알림 ───────────────────────────────────────────────


def _entry(actor: int | None, at: str, path: str, **extra: Any) -> dict[str, Any]:
    change = {"path": path, "label": "앞", "from": "1", "to": "2"}
    return {"action": "ERP_ORDER_CHANGED", "by_user_id": actor, "by_user_name": "앞사람", "at": at, "note": "앞",
            "changed_fields": [path], "changes": [change], "acked": True, **extra}


JUST_NOW, LONG_AGO = "2026-01-05 02:59:30", "2026-01-05 02:58:59"
HISTORIES: dict[str, Any] = {
    "없음": lambda me: None,
    "방금 같은 사람": lambda me: [{"action": "TRANSFER"}, _entry(me, JUST_NOW, "items.0.color")],
    "방금 도면과 무관": lambda me: [_entry(me, JUST_NOW, "payment.deposit")],
    "방금 다른 사람": lambda me: [_entry(-1, JUST_NOW, "items.0.color")],
    "한참 전": lambda me: [_entry(me, LONG_AGO, "items.0.color")],
    "변경 칸이 없는 옛 줄": lambda me: [{"action": "ERP_ORDER_CHANGED", "by_user_id": me, "at": JUST_NOW, "더": 1}],
    "뒤에 다른 일": lambda me: [_entry(me, JUST_NOW, "items.0.color"), {"action": "TRANSFER"}],
}
ITEM = {"product_name": "장", "spec_width": "1000", "color": "백색"}
CHANGES: dict[str, tuple[Any, Any]] = {
    "색": ({"items": [ITEM]}, {"items": [{**ITEM, "color": "회색"}]}),
    "치수와 결제": ({"items": [ITEM], "payment": {"deposit": 1}},
                {"items": [{**ITEM, "spec_width": "900"}], "payment": {"deposit": 2}}),
    "결제만": ({"payment": {"deposit": 1}}, {"payment": {"deposit": 2}}),
    "그대로": ({"items": [ITEM]}, {"items": [ITEM]}),
    "문서 아님": ({"items": [ITEM]}, None),
    "옛 문서 없음": (None, {"items": [ITEM], "parties": {"customer": {"name": "가"}}}),
}


@pytest.mark.parametrize("prior_notice", ["없음", "방금", "한참 전", "다른 사람"])
@pytest.mark.parametrize("history", list(HISTORIES))
def test_order_change_alert_is_the_same(
        app: Any, monkeypatch: pytest.MonkeyPatch, history: str, prior_notice: str) -> None:
    """이력 줄(칸의 차례까지) · 배지 · 알림 줄 · 받는 사람 줄이 모두 같아야 한다."""
    for side in (old_alert, new_alert):
        monkeypatch.setattr(side, "now_utc_naive", lambda: NOW)
    me, other = _user("나", "SALES").id, _user("남", "DRAWING").id
    order_id = _order().id
    if prior_notice != "없음":
        db_session.add(Notification(
            order_id=order_id, notification_type="ERP_ORDER_CHANGED", target_team="DRAWING", title="앞", message="앞",
            created_by_user_id=other if prior_notice == "다른 사람" else me,
            created_at=NOW - dt.timedelta(seconds=30 if prior_notice != "한참 전" else 61)))
    db_session.commit()

    def run(side: ModuleType, change: str, actor: int | None, stage: str) -> Any:
        old_doc, new_doc = copy.deepcopy(CHANGES[change])
        past = HISTORIES[history](me)
        if isinstance(old_doc, dict) and past is not None:
            old_doc["drawing_transfer_history"] = past
        for doc in (old_doc, new_doc):
            if isinstance(doc, dict):
                doc["workflow"] = {"stage": stage}
        kept = copy.deepcopy(old_doc)
        order = db_session.get(Order, order_id)
        notice, created = side.apply_drawing_order_change_alert(
            db_session, order, old_doc, new_doc, actor_user_id=actor, actor_name="나",
            old_notes="a", new_notes="a", old_is_regional=False, new_is_regional=change == "결제만")
        db_session.flush()
        assert old_doc == kept
        out = (notice is not None, created, json.dumps(new_doc, ensure_ascii=False),
               _rows(Notification), _rows(NotificationUserState))
        db_session.rollback()
        return out

    made = set()
    for change in CHANGES:
        for actor in (me, other, None):
            for stage in ("DRAWING", "MEASURE"):
                want = run(old_alert, change, actor, stage)
                assert run(new_alert, change, actor, stage) == want, (change, actor, stage)
                made.add(want[:2])
    assert (True, True) in made or (True, False) in made
    assert (False, False) in made


# ── 도면이 빠졌다 · 생산으로 넘겼다는 알림 줄 ──────────────────────────────


@pytest.mark.parametrize("kind", ["removed", "handed"])
def test_notice_rows_are_the_same(app: Any, kind: str) -> None:
    """누가 담당이든 만드는 알림 줄 · 받는 사람 줄 · 돌려주는 차례가 모두 같아야 한다."""
    me, sales = _user("김철수", "SALES").id, _user("이영희", "SALES").id
    drawers = [_user(f"도면{i}", "DRAWING").id for i in (1, 2)]
    docs: dict[str, Any] = {
        "담당 둘": {"assignments": {"drawing_assignee_user_ids": [*drawers, drawers[0]],
                                 "sales_assignee_user_ids": [sales, me, sales]}},
        "내가 담당": {"assignments": {"drawing_assignee_user_ids": [me], "sales_assignee_user_ids": [me]}},
        "담당 없음": {"parties": {"manager": {"name": "이영희"}, "customer": {"name": "홍길동"}}},
        "협력사": {"assignments": {"sales_assignee_user_ids": [sales]}, "source": "PARTNER"},
        "빈 문서": {},
    }
    ids = {name: _order(structured_data=doc, customer_name="" if name == "담당 없음" else "홍길동").id
           for name, doc in docs.items()}
    db_session.commit()

    def run(side: ModuleType, name: str, actor: int | None, sheet: Any) -> Any:
        order = db_session.get(Order, ids[name])
        if kind == "removed":
            made = side.apply_drawing_file_removed_alert(
                db_session, order, filename="가.png", reason="잘못 올림", actor_user_id=actor,
                actor_name="김철수" if actor else "", sheet_no=sheet)
        else:
            made = side.apply_drawing_handed_to_production_alert(
                db_session, order, actor_user_id=actor, actor_name="김철수" if actor else "")
        assert all(row.id for row in made)
        out = [(row.target_type, row.target_team, row.target_user_id) for row in made], _rows(Notification), \
            _rows(NotificationUserState)
        db_session.rollback()
        return out

    old, new = {"removed": (old_removed, new_removed), "handed": (old_handed, new_handed)}[kind]
    counts = set()
    for name in docs:
        for actor in (me, None):
            for sheet in (3, 0, None):
                want = run(old, name, actor, sheet)
                assert run(new, name, actor, sheet) == want, (name, actor, sheet)
                counts.add(len(want[0]))
    assert len(counts) >= 2, counts


# ── 커밋 뒤 내보내기 ─────────────────────────────────────────────────────


@pytest.mark.parametrize("broken", [None, "push", "badge", "live"])
@pytest.mark.parametrize("kind", ["removed", "handed"])
def test_sending_after_commit_is_the_same(
        app: Any, monkeypatch: pytest.MonkeyPatch, kind: str, broken: str | None) -> None:
    """한 줄이 어디서 넘어져도 나머지 줄은 같은 차례로 나간다."""
    old, new = {"removed": (old_removed, new_removed), "handed": (old_handed, new_handed)}[kind]
    notes = [SimpleNamespace(id=i, order_id=9, title=f"제목{i}", message=f"글{i}") for i in (1, 2, 3)]

    def run(side: ModuleType, patched: ModuleType, rows: Any, with_badges: bool) -> list[Any]:
        calls: list[Any] = []

        def note(step: str) -> Any:
            def call(*args: Any, **kwargs: Any) -> None:
                calls.append((step, args, kwargs))
                if step == broken and len([c for c in calls if c[0] == step]) == 2:
                    raise RuntimeError("일부러")
            return call

        monkeypatch.setattr(patched, "enqueue_push_for_notification", note("push"))
        monkeypatch.setattr(patched, "emit_erp_notification_to_users", note("live"))
        monkeypatch.setattr(patched, "resolve_recipients_for_notification", lambda db, n: [(n.id, "a"), (7, "b")])
        name = {"removed": "finalize_drawing_file_removed_alert",
                "handed": "finalize_drawing_handed_to_production_alert"}[kind]
        getattr(side, name)("세션", rows, **({"invalidate_badges": note("badge")} if with_badges else {}))
        return calls

    for rows in (notes, [], None):
        for with_badges in (True, False):
            want = run(old, old, rows, with_badges)
            assert run(new, notice_rows, rows, with_badges) == want
            assert bool(want) == bool(rows)


def test_order_change_sending_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """새로 만든 알림만 폰으로 보내고, 합친 알림은 배지와 실시간 신호만 보낸다."""
    calls: list[Any] = []

    def note(step: str, answer: Any = None) -> Any:
        def call(*args: Any, **kwargs: Any) -> Any:
            calls.append((step, args, kwargs))
            return answer
        return call

    names = {"enqueue_push_for_notification": (old_push, None), "emit_erp_notification_to_users": (old_live, None),
             "invalidate_badge_cache_for_user_ids": (old_api, None),
             "resolve_notification_recipient_user_ids": (old_api, [4, 7])}
    for name, (old_home, answer) in names.items():
        for home in (old_home, new_alert):
            monkeypatch.setattr(home, name, note(name, answer))
    row = SimpleNamespace(id=3, order_id=9, title="제목", message="글")
    for notice, created, steps in ((row, True, 4), (row, False, 3), (None, True, 0)):
        got = []
        for side in (old_alert, new_alert):
            calls.clear()
            side.finalize_drawing_order_change_alert("세션", notice, created_new=created)
            got.append(list(calls))
        assert got[0] == got[1]
        assert len(got[0]) == steps


@pytest.mark.parametrize("name, parties", [
    ("  가 ", None), ("", {"customer": {"name": " 나 "}}), (None, {"customer": "글자"}), (None, "글자"), ("", {})])
def test_customer_name_is_the_same(name: Any, parties: Any) -> None:
    for doc in ({"parties": parties}, None, "글자"):
        order = SimpleNamespace(customer_name=name, structured_data=doc)
        assert notice_rows.customer_name(order) == old_removed._customer_name(order) == old_handed._customer_name(order)


@pytest.mark.parametrize("case", [
    {}, {"production": False}, {"configured": False}, {"room": ""}, {"room": None, "manager": [None, " "]},
    {"manager": ["도면방", " 개인 ", "개인", 5]}, {"manager": RuntimeError("조회")}, {"send": RuntimeError("보내기")},
    {"send": {"success": False}}, {"send": "글자"}, {"blocks": RuntimeError("글")}])
def test_room_message_is_the_same(monkeypatch: pytest.MonkeyPatch, case: dict[str, Any]) -> None:
    given = {"production": True, "configured": True, "room": " 도면방 ", "manager": ["개인"],
             "send": {"success": True}, "blocks": ["글"], **case}

    def run(side: ModuleType) -> Any:
        calls: list[Any] = []

        def step(name: str, answer: Any) -> Any:
            def call(*args: Any, **kwargs: Any) -> Any:
                calls.append((name, args, kwargs))
                if isinstance(answer, Exception):
                    raise answer
                return answer
            return call

        manager = given["manager"]
        monkeypatch.setattr(side, "is_production", lambda: given["production"])
        monkeypatch.setattr(side, "channel_client", SimpleNamespace(
            is_configured=lambda: given["configured"], send_group_message=step("send", given["send"])))
        monkeypatch.setattr(side, "get_routing_group_id", step("room", given["room"]))
        monkeypatch.setattr(side, "resolve_manager_room", step(
            "manager", manager if isinstance(manager, Exception) else SimpleNamespace(group_ids=manager)))
        monkeypatch.setattr(side, "build_message_blocks", step("blocks", given["blocks"]))
        return side.send_drawing_room_message("세션", SimpleNamespace(id=3), "글"), calls

    assert run(new_removed) == run(old_removed)
