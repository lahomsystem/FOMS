"""학습 요약을 나눈 새 코드가 옛 코드와 같은 답을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import hashlib
import random
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.drawing_agent.service import digest as new
from foms.areas.drawing_agent.service import note_page as new_page
from foms.services import drawing_agent_digest as old
from foms.web.drawing import agent_note as old_page
from tests.areas.drawing_agent import world

TOKEN = "지어낸-토큰-" + "x" * 40
PRINT = hashlib.sha256(TOKEN.encode()).hexdigest()

LINES = [
    "[SR] 60*2440=2", "[ s r ]", "[스라]", "[도어]", "[ 도 어 ] 483x2160 : 4", "[door] ㄴ피닉스바 2EA", "[EP] 70=1", "[옷봉] 900=3",
    "[마이다] 80=2", "[모르는 것] 100=1", "[이름이 아주 길어서 머리글이 아닌 것] 10=1", "[]", "[SR] [도어] 60=1", "[SR] 메모",
    "60*2440=2", "120 × 2440 ＝ 1 ea", "483X2160:4EA", "900=3", "1=1", "12345=1", "60*2440=1234", "ㄴ 피닉스바 12 EA",
    "피닉스바 3ea", "피닉스바", "", "   ", "고객메모 010-0000-0000", "  70*80=9  ",
]


def test_bom_lines_reads_every_kind_of_line() -> None:
    texts: list[Any] = ["\n".join(LINES), "60*2440=2", None, 7, ["[SR]\n1=1"], "[SR]\n\n60=1", "[SR] 60=1\r\n[도어]\r70=2", ""]
    found = new.bom_lines(texts)
    assert [list(item.items()) for item in found] == [list(item.items()) for item in old.bom_lines(texts)]
    assert {item["sec"] for item in found} == {"SR", "EP", "옷봉", "마이다", "기타", "DOOR"}
    assert any("b" in item for item in found) and any("ea" in item for item in found)


def test_bom_lines_with_mixed_lines() -> None:
    pick = random.Random(19)
    for _ in range(400):
        texts = ["\n".join(pick.choices(LINES, k=pick.randint(0, 9))) for _ in range(pick.randint(0, 4))]
        assert new.bom_lines(texts) == old.bom_lines(texts), texts


@pytest.mark.parametrize("stored", [None, "", "  ", PRINT, PRINT.upper(), f"  {PRINT}\n", PRINT[:-1], PRINT + "0", "z" * 64, "지어낸 글"])
def test_token(monkeypatch: pytest.MonkeyPatch, stored: str | None) -> None:
    if stored is None:
        monkeypatch.delenv(old.TOKEN_ENV, raising=False)
    else:
        monkeypatch.setenv(old.TOKEN_ENV, stored)
    asked = [None, "", TOKEN, f"Bearer {TOKEN}", f"Bearer  {TOKEN} ", f"bearer {TOKEN}", f"Basic {TOKEN}", "Bearer short",
             f"Bearer {TOKEN}x", "Bearer " + "x" * 257]
    assert new.token_configured() is old.token_configured()
    assert [new.token_ok(a) for a in asked] == [old.token_ok(a) for a in asked]
    good = bool(stored) and stored.strip().lower() == PRINT
    assert new.token_configured() is good and new.token_ok(f"Bearer {TOKEN}") is good and not new.token_ok(None)


@pytest.mark.parametrize(("size", "good"), [(31, False), (32, True), (256, True), (257, False)])
def test_token_size(monkeypatch: pytest.MonkeyPatch, size: int, good: bool) -> None:
    monkeypatch.setenv(old.TOKEN_ENV, hashlib.sha256(b"x" * size).hexdigest())
    assert new.token_ok("Bearer " + "x" * size) is old.token_ok("Bearer " + "x" * size) is good


def _sheet(name: str, **rest: Any) -> dict[str, Any]:
    return {"id": "s", "name": name, "form": {"phone": "010-0000-0000"}, "objects": [
        {"type": "image", "key": "orders/1/a.png", "x": 1, "y": 2.5, "w": True, "h": "4", "locked": True,
         "part": {"label": "사진", "src": "user", "memo": "버릴 글"}},
        {"type": "text", "text": "[SR] 60*2440=2\n버릴 글"}, "깨진 것"], **rest}


def _orders_with_sheets() -> list[int]:
    shapes = [
        world.wizard(_sheet("주방", product_index=0), "깨진 시트", _sheet("", product_index=1), None,
                     _sheet("", product_index=True, calc={"in": {"W": 1}, "out": "[EP]\n60=1", "mode": "m"},
                            review={"off": ["dup"], "seen": "깨짐"}),
                     _sheet("", product_index=9), items=[{"product_name": "냉장고장"}, "깨진 제품", {"name": "싱크대"}]),
        world.wizard(_sheet("", product_index=0), items="깨짐"),
        world.wizard(),
        {"drawing_wizard": {"sheets": {"a": 1}}},
        {"drawing_wizard": ["깨짐"]},
        {},
        world.wizard(_sheet("", product_index=2), items=[{}, {}, {"name": "홈바"}]),
        world.wizard(_sheet("", product_index=0)),
        world.wizard(_sheet("", product_index=0), items={"가": {"name": "주방"}}),
        ["깨짐"],
        None,
    ]
    ids = [world.order(shape, product=product) for shape, product in zip(shapes, ["붙박이장", "", "장", "장", "장", "장", "기타", "장", "장", "장", "장"], strict=True)]
    ids.append(world.order(world.wizard(_sheet("시험")), name="CLAUDE-TEST-시트"))
    for step, order_id in enumerate(ids):
        for key in ("a", "b"):
            world.memory(order_id, key, None, "사진", at=world.LAST_WEEK + timedelta(days=step))
    world.order(world.wizard(_sheet("그림 기억이 없는 주문")))
    return ids


def test_sheets_page(app: Any) -> None:
    ids = _orders_with_sheets()
    pages = [world.same(lambda q=q: old.sheets_page(db_session, **q), lambda q=q: new.sheets_page(db_session, **q)) for q in [
        {"since": None, "after": 0, "limit": 50},
        {"since": None, "after": 0, "limit": 2},
        {"since": None, "after": ids[1], "limit": 50},
        {"since": world.LAST_WEEK + timedelta(days=1), "after": 0, "limit": 6},
        {"since": world.LAST_WEEK + timedelta(days=99), "after": 0, "limit": 50},
    ]]
    assert [(i["order"], i["sheet"], i["family"]) for i in pages[0]["items"]] == [
        (ids[0], 0, "냉장고장"), (ids[0], 2, "붙박이장"), (ids[0], 4, "붙박이장"), (ids[0], 5, "붙박이장"),
        (ids[1], 0, "그 밖 장"), (ids[6], 0, "주방"), (ids[7], 0, "그 밖 장"), (ids[8], 0, "그 밖 장")]
    assert pages[1]["next"] == ids[1] and pages[2]["items"][0]["order"] == ids[6] and pages[4] == {"items": [], "next": None}


def test_memory_page_and_summary(app: Any) -> None:
    worker = world.person()
    ids = [world.memory(world.order({}), "a", world.vector(n), "사진", updated_by=worker.id, ai=["사진", "서랍 단면", None][n % 3],
                        src=["user", "ai"][n % 2], active=n != 4) for n in range(6)]
    for query in ({"since": None, "after": 0, "limit": 4}, {"since": world.LAST_WEEK, "after": ids[2], "limit": 9}):
        page = world.same(lambda q=query: old.memory_page(db_session, secret="s", **q),
                          lambda q=query: new.memory_page(db_session, secret="s", **q))
        assert page["items"]
    assert world.same(lambda: old.summary(db_session), lambda: new.summary(db_session))["memory"]["total"] == 6


def _side(number: int, **rest: Any) -> dict[str, Any]:
    return {"mem": number, "order": number, "key": f"orders/{number}/가 나.png", "label": "사진", **rest}


NOTES = [
    {"id": "2026-W01", "title": "", "stats": None, "review": None, "changes": None, "questions": None},
    {"id": "2026-W02", "title": "1월 1주", "window": ["a", "b"], "stats": {"labels": 1}, "changes": [{"date": "2026-01-01", "text": "글"}],
     "review": {"head": {"seen": 2}, "모르는 것": {"off": 1}}, "questions": [
        {"id": "q1", "sim": 0.987, "a": _side(1), "b": _side(2), "answer": {"choice": "a", "by": 5, "name": "지어낸 직원", "at": "t"}},
        {"id": "q2", "sim": None, "a": None, "b": _side(3, key=None), "answer": None},
        {"id": "q3", "a": _side(4, order=None), "answer": "깨진 답"},
        {"id": "q4", "sim": 0.95, "answer": {"choice": "없는 답"}},
        {"id": "q5", "answer": {}}]},
    {"id": "2026-W03"},
]


def test_questions_on_the_page_and_in_the_digest(app: Any) -> None:
    world.store_book({"notes": NOTES, "asked": []})
    items = world.same(lambda: old.notes_digest(db_session, "s"), lambda: new.notes_digest(db_session, "s"))["items"]
    assert [q["answer"] and q["answer"]["choice"] for q in items[1]["questions"]] == ["a", None, None, "없는 답", None]
    shown = [world.same(lambda n=n: old_page.note_view(n), lambda n=n: new_page.note_view(n)) for n in NOTES]
    assert [bool(q["answer"]) for q in shown[1]["questions"]] == [True, False, False, True, False]


@pytest.mark.parametrize(("user", "allowed"), [
    (None, False), (SimpleNamespace(role="STAFF", team=None), False), (SimpleNamespace(role="STAFF", team="drawing"), True),
    (SimpleNamespace(role="ADMIN", team=None), True), (SimpleNamespace(role="MANAGER", team="CS"), False), (SimpleNamespace(), False)])
def test_who_can_answer(user: Any, allowed: bool) -> None:
    assert new_page.can_answer(user) is old_page.can_answer(user) is allowed
