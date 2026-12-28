"""주간 노트를 나눈 새 코드가 옛 코드와 같은 답 · 같은 저장 · 같은 알림을 남기는지 나란히 돌려 본다."""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pytest

from db import db_session
from foms.areas.drawing_agent.service import notes as new
from foms.services import drawing_agent_notes as old
from models import DrawingPartMemory, SystemSetting
from tests.areas.drawing_agent import world
from tests.areas.drawing_agent.world import LAST_WEEK, NOW

LABELS = ["정면·내부", "정면·도어", "입체·내부", "입체·도어", "사진", "서랍 단면"]
START, END = old.week_start(NOW) - timedelta(days=7), old.week_start(NOW)


@pytest.fixture(autouse=True)
def frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    """답한 때를 멈춰, 옛 코드와 새 코드가 적는 시각을 견줄 수 있게 한다."""
    for code in (old, new):
        monkeypatch.setattr(code, "now_utc_naive", lambda: NOW)


def both(run: Callable[[Any], Any]) -> Any:
    """같은 일을 옛 노트 코드와 새 노트 코드에 시켜 견준다."""
    return world.same(lambda: run(old), lambda: run(new))


def test_changes_come_from_the_same_file() -> None:
    """밤 작업과 새 코드가 다른 파일을 읽으면 노트의 '바뀐 것' 이 비거나 갈린다."""
    assert new._CHANGES.is_file() and new._CHANGES.samefile(old._CHANGES)
    assert new.load_changes() == old.load_changes() != []


def test_changes_file_missing_or_broken(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    for name, body in {"없음": None, "깨짐": "{", "섞임": '[1, {"date": "2026-01-01"}, {"date": "2026-01-01", "text": "글"}]'}.items():
        path = tmp_path / f"{name}.json"
        if body is not None:
            path.write_text(body, encoding="utf-8")
        for code in (old, new):
            monkeypatch.setattr(code, "_CHANGES", path)
        assert new.load_changes() == old.load_changes()


def _reviewed(*reviews: Any) -> dict[str, Any]:
    return world.wizard(*[{"id": str(n), "review": review} for n, review in enumerate(reviews)])


def test_review_stats(app: Any) -> None:
    good = {"off": ["dup", "dup:1"], "seen": ["dup", "head:phone", "head:address", "bom", "모르는 메모:x", 7]}
    shapes = [_reviewed(good, None, "깨짐", {"seen": None}, {"off": ["text"]}), _reviewed(good), {"drawing_wizard": {"sheets": None}},
              {"drawing_wizard": {"sheets": ["깨짐", 3]}}, {"drawing_wizard": []}, {}, ["목록"], None]
    for shape in shapes:
        world.memory(world.order(shape), "a", None, "사진", src="ai")
    world.memory(world.order(_reviewed(good), name="CLAUDE-TEST-검수"), "a", None, "사진")
    for at in (START - timedelta(seconds=1), END):
        world.memory(world.order(_reviewed({"seen": ["outside"]})), "a", None, "사진", at=at)
    world.memory(world.order(_reviewed({"seen": ["unsorted"]})), "a", None, "사진", at=START)
    stats = both(lambda code: code.review_stats(db_session, START, END))
    assert list(stats.items()) == [
        ("bom", {"seen": 2, "off": 0}), ("dup", {"seen": 2, "off": 2}), ("head", {"seen": 2, "off": 0}),
        ("text", {"seen": 0, "off": 1}), ("unsorted", {"seen": 1, "off": 0})]
    assert both(lambda code: code.review_stats(db_session, END + timedelta(days=30), END + timedelta(days=37))) == {}


def _pair(seed: int, noise: float, left: str, right: str, **changed: Any) -> tuple[int, int]:
    base = world.vector(seed)
    return (world.memory(world.order({}), "a", base, left, **changed),
            world.memory(world.order({}), "b", world.vector(seed + 1000, base, noise), right, **changed))


def _asked(found: list[dict[str, Any]]) -> list[set[int]]:
    return [{q["a"]["mem"], q["b"]["mem"]} for q in found]


def ask(asked: list[str], now: datetime = NOW) -> list[dict[str, Any]]:
    return both(lambda code: code.find_questions(db_session, now, asked))


def test_find_questions_with_too_few_rows(app: Any) -> None:
    assert ask([]) == []
    world.memory(world.order({}), "a", world.vector(1), "사진")
    assert ask([]) == []
    world.memory(world.order({}), "a", world.vector(1), "서랍 단면", feat_v="f0")
    assert ask([]) == []


def test_find_questions_leaves_out_what_is_not_worth_asking(app: Any) -> None:
    good = _pair(1, 0.005, "사진", "서랍 단면")
    _pair(2, 0.005, "사진", "사진")
    _pair(3, 0.012, "정면·내부", "정면·도어")
    _pair(4, 0.012, "입체·도어", "입체·내부")
    close_door = _pair(5, 0.001, "정면·내부", "정면·도어")
    _pair(6, 0.03, "사진", "서랍 단면")
    _pair(7, 0.001, "사진", "서랍 단면", src="ai")
    _pair(8, 0.001, "사진", "서랍 단면", active=False)
    _pair(9, 0.001, "사진", "서랍 단면", at=NOW - timedelta(days=28, seconds=1))
    _pair(10, 0.001, "사진", "서랍 단면", feat_v="f0")
    for key, feat in (("x", None), ("y", b""), ("z", b"12")):
        world.memory(world.order({}), key, feat, "사진")
    assert _asked(ask([])) == [set(close_door), set(good)]
    assert _asked(ask([f"{min(good)}-{max(good)}"])) == [set(close_door)]
    assert _asked(ask([f"{max(good)}-{min(good)}", "다른 글"])) == [set(close_door), set(good)]


def test_find_questions_uses_the_most_common_features(app: Any) -> None:
    """이름이 뒤인 판이 아니라 줄이 많은 판을 고른다."""
    many = _pair(1, 0.005, "사진", "서랍 단면", feat_v="f1")
    world.memory(world.order({}), "c", world.vector(3), "사진", feat_v="f1")
    _pair(2, 0.001, "사진", "서랍 단면", feat_v="f9")
    assert _asked(ask([])) == [set(many)]


def test_find_questions_with_the_same_key_or_order(app: Any) -> None:
    """같은 주문의 다른 그림과, 다른 주문의 이름만 같은 그림은 서로 다른 그림이다. 문 그림이 아니면 덜 닮아도 묻는다."""
    left, right = world.order({}), world.order({})
    same_key = {world.memory(n, "a", v, label, asset_key="같은 이름.png")
                for n, v, label in ((left, world.vector(1), "사진"), (right, world.vector(11, world.vector(1), 0.005), "서랍 단면"))}
    same_order = {world.memory(left, "b", world.vector(2), "사진"),
                  world.memory(left, "c", world.vector(12, world.vector(2), 0.009), "서랍 단면")}
    found = ask([])
    assert _asked(found) == [same_key, same_order] and 0.95 <= found[1]["sim"] < 0.985


def test_find_questions_asks_right_at_the_line(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """닮은 정도가 기준과 똑같으면 묻고, 기준이 조금이라도 높으면 묻지 않는다."""
    pair = _pair(1, 0.003, "정면·내부", "정면·도어")
    rows = [db_session.get(DrawingPartMemory, number) for number in pair]
    feats = np.stack([np.frombuffer(row.feat, dtype="<f2").astype(np.float32) for row in rows])
    alike = float((feats @ feats.T)[0, 1])
    for name in ("MIN_SIM", "MIN_SIM_DOOR"):
        for line, found in ((alike, [set(pair)]), (alike + 0.0001, [])):
            for code in (old, new):
                monkeypatch.setattr(code, "MIN_SIM", 0.95)
                monkeypatch.setattr(code, "MIN_SIM_DOOR", 0.985)
                monkeypatch.setattr(code, name, line)
            assert _asked(ask([])) == found


def test_limits_on_how_much_is_read(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for code in (old, new):
        monkeypatch.setattr(code, "MAX_REVIEW_ORDERS", 2)
        monkeypatch.setattr(code, "MAX_ASK_ROWS", 2)
    for n in range(3):
        order_id = world.order(_reviewed({"seen": ["dup"]}))
        for key in ("a", "b"):
            world.memory(order_id, key, world.vector(n, world.vector(50), 0.002), f"{key}{n}", at=LAST_WEEK + timedelta(minutes=n))
    assert both(lambda code: code.review_stats(db_session, START, END)) == {"dup": {"seen": 2, "off": 0}}
    assert len(ask([])) == 1


def test_find_questions_asks_at_most_three_and_a_picture_once(app: Any) -> None:
    pairs = [_pair(20 + n, 0.002 + n / 1000, "사진", "서랍 단면", at=NOW - timedelta(days=28) + timedelta(hours=n)) for n in range(5)]
    base = world.vector(20)
    world.memory(world.order({}), "c", world.vector(99, base, 0.004), "입체·내부")
    found = ask([])
    assert _asked(found) == [set(p) for p in pairs[:3]] and [q["id"] for q in found] == ["q1", "q2", "q3"]


def test_find_questions_with_mixed_pictures(app: Any) -> None:
    pick = random.Random(7)
    orders = [world.order({}) for _ in range(6)]
    bases = [world.vector(200 + n) for n in range(6)]
    for n in range(60):
        world.memory(pick.choice(orders), f"k{n}", world.vector(300 + n, pick.choice(bases), pick.choice([0.0, 0.003, 0.006, 0.012])),
                     pick.choice(LABELS), feat_v=pick.choice(["f1", "f1", "f0"]), at=LAST_WEEK + timedelta(minutes=pick.randint(0, 40)))
    asked: list[str] = []
    for _ in range(6):
        found = ask(asked)
        assert found
        asked += [f"{min(ids)}-{max(ids)}" for ids in _asked(found)]


@pytest.mark.parametrize("value", [None, [], "깨짐", {}, {"notes": "깨짐", "asked": 3}, {"notes": [{"id": "x"}], "asked": ["1-2"]}])
def test_load_book(app: Any, value: Any) -> None:
    assert both(lambda code: code.load_book(db_session))["version"] == 0
    world.store_book(value)
    assert both(lambda code: code.load_book(db_session))["version"] == 3


def test_store_keeps_only_recent(app: Any) -> None:
    world.store_book({"notes": [], "asked": [], "버릴 칸": 1})
    book = {"notes": [{"id": n} for n in range(30)], "asked": [str(n) for n in range(510)]}
    both(lambda code: code._store(db_session, book))
    new._store(db_session, book)
    kept = db_session.get(SystemSetting, new.SETTING_KEY)
    assert list(kept.setting_value) == ["notes", "asked"] and kept.version == 4
    assert [len(kept.setting_value["notes"]), kept.setting_value["notes"][0]["id"], len(kept.setting_value["asked"])] == [26, 4, 500]


@pytest.mark.parametrize("first", [None, {"notes": [{"id": "2026-W10", "created_at": "2026-03-03T01:00:00"}], "asked": ["998-999"]},
                                   {"notes": [{"id": "2026-W11"}], "asked": []}])
def test_weekly_note(app: Any, first: Any) -> None:
    world.person()
    _pair(1, 0.005, "사진", "서랍 단면", ai="사진")
    if first is not None:
        world.store_book(first)

    def run(code: Any) -> Any:
        made = code.create_weekly_note(db_session, NOW)
        return made, code.create_weekly_note(db_session, NOW + timedelta(days=1)), code.load_book(db_session)

    made, again, book = both(run)
    assert again is None and (made is None) == (first is not None and first["notes"][0]["id"] == "2026-W11")
    assert made is None or (len(made["questions"]) == 1 and book["notes"][-1] == made)


def _answerable() -> tuple[Any, int, int]:
    worker = world.person()
    left, right = _pair(1, 0.005, "사진", "서랍 단면")
    old.create_weekly_note(db_session, NOW)
    db_session.commit()
    return worker, left, right


@pytest.mark.parametrize("picks", [["a"], ["b"], ["both"], ["a", "b"], ["b", "a"], ["a", "both"], ["a", "a"], ["both", "b", "both"]])
def test_answer(app: Any, picks: list[str]) -> None:
    worker, left, right = _answerable()

    def run(code: Any) -> Any:
        return [code.answer(db_session, "2026-W11", "q1", pick, worker) for pick in picks] + [world.saved()]

    result = both(run)
    chosen = result[0]["questions"][0]["answer"]
    assert chosen == {"choice": picks[0], "by": worker.id, "name": worker.name, "at": "2026-03-10T01:00:00"}
    labels = {row[1] for row in result[-1]["memories"]}
    assert len(labels) == (2 if picks[-1] == "both" else 1)


def test_answer_after_the_memory_changed(app: Any) -> None:
    worker, left, right = _answerable()

    def run(code: Any) -> Any:
        code.answer(db_session, "2026-W11", "q1", "a", worker)
        for row in db_session.query(new.DrawingPartMemory).filter(new.DrawingPartMemory.id.in_([left, right])):
            row.label = "입체·내부"
        db_session.flush()
        code.answer(db_session, "2026-W11", "q1", "both", worker)
        return world.saved()

    assert {row[1] for row in both(run)["memories"]} == {"입체·내부"}


@pytest.mark.parametrize("picks", [["a", "b"], ["b", "a"], ["both", "a"]])
def test_answer_after_the_memory_is_gone(app: Any, picks: list[str]) -> None:
    worker, left, right = _answerable()

    def run(code: Any) -> Any:
        db_session.query(DrawingPartMemory).filter(DrawingPartMemory.id.in_([left, right])).delete()
        return [code.answer(db_session, "2026-W11", "q1", pick, worker)["questions"][0]["answer"]["choice"] for pick in picks]

    assert both(run) == picks


def test_first_answer_leaves_what_people_already_fixed(app: Any) -> None:
    """앞 답이 없으면 되돌릴 것도 없다. 물은 뒤 사람이 두 그림의 이름표를 같게 고쳤어도 그대로 둔다."""
    worker, left, right = _answerable()

    def run(code: Any, label: str) -> Any:
        for number in (left, right):
            db_session.get(DrawingPartMemory, number).label = label
        db_session.flush()
        code.answer(db_session, "2026-W11", "q1", "both", worker)
        return world.saved()

    for label in ("사진", "서랍 단면"):
        assert {row[1] for row in both(lambda code, label=label: run(code, label))["memories"]} == {label}


@pytest.mark.parametrize(("asked", "status"), [(("2026-W11", "q1", "c"), 400), (("2026-W11", "q9", "a"), 404), (("2020-W01", "q1", "a"), 404)])
def test_wrong_answers(app: Any, asked: tuple[str, str, str], status: int) -> None:
    worker, *_ = _answerable()
    kind, (_, got) = both(lambda code: code.answer(db_session, *asked, worker))
    assert kind == "NoteError" and got == status
