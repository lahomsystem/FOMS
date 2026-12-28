"""그림 조각 기억의 새 코드가 옛 코드와 같고, 사람 기억을 한 벌만 드는지 견준다."""

from __future__ import annotations

import base64
from typing import Any

import numpy as np
import pytest

from db import db_session
from foms.api.drawing.wizard import _PART_HEAD_RE, _PART_LABELS
from foms.services import drawing_wizard_part_memory as old
from models import DrawingPartMemory
from tests.areas.drawing_wizard import world

from foms.areas.drawing_wizard.queries import part_memory as new_queries  # isort: skip
from foms.areas.drawing_wizard.service import part_memory as new  # isort: skip

KEY = "drawing_part_memory"
HEAD = "h1-0123abcd"
STORED = [None, "글", [], {}, {"store": False, "follow": "아니오", "min_sim": 0.7}, {"min_sim": True, "min_sim_door": 1, "strict_conf": 0.4},
          {"min_sim": 0.5, "spread": 0, "strict_conf": 1.01, "모르는 칸": 1}]


@pytest.fixture(autouse=True)
def fresh(app: Any) -> Any:
    """시험마다 DB 가 새것이라 들고 있던 기억도 비운다."""
    old._INDEX.reset()
    yield
    old._INDEX.reset()


@pytest.fixture
def both(monkeypatch: pytest.MonkeyPatch) -> Any:
    """같은 함수를 두 쪽에서 부른다. 들고 있던 기억은 쪽마다 비우고 시작한다."""
    def run(call: Any) -> Any:
        def side(code: Any) -> Any:
            old._INDEX.reset()
            return call(code)

        return world.same(monkeypatch, lambda: side(old), lambda: side(new))[0]

    return run


def _vector(seed: int, near: np.ndarray | None = None, sim: float = 1.0) -> np.ndarray:
    """길이가 1 인 특징. ``near`` 를 주면 그것과 닮음이 ``sim`` 이다."""
    found = np.random.default_rng(seed).standard_normal(768).astype(np.float32)
    if near is not None:
        found -= found.dot(near) * near
        found = sim * near + np.sqrt(1 - sim ** 2) * found / np.linalg.norm(found)
    return found / np.linalg.norm(found)


def _b64(vector: np.ndarray) -> str:
    return base64.b64encode(np.asarray(vector, dtype="<f2").tobytes()).decode()


def _key(order_id: int, name: str) -> str:
    return f"orders/{order_id}/drawing_wizard/assets/{name}.png"


def _remember(order_id: int, name: str, vector: np.ndarray | None, label: str, **changed: Any) -> None:
    values = {"feat_v": "f1", "src": "user", "active": True, "created_at": world.NOW, "updated_at": world.NOW, **changed}
    db_session.add(DrawingPartMemory(order_id=order_id, asset_key=_key(order_id, name), label=label,
                                     feat=None if vector is None else vector.astype("<f2").tobytes(), **values))
    db_session.commit()


def test_one_memory_for_both() -> None:
    assert new._INDEX is old._INDEX
    assert new.DEFAULT_POLICY is old.DEFAULT_POLICY


@pytest.mark.parametrize("value", STORED)
def test_policy(both: Any, value: Any) -> None:
    assert both(lambda code: code.load_policy(db_session)) == old.DEFAULT_POLICY
    world.store(KEY, value)
    both(lambda code: code.load_policy(db_session))


def test_policy_is_a_copy() -> None:
    new.load_policy(db_session)["follow"] = "바뀜"
    assert old.DEFAULT_POLICY["follow"] is True


GOOD = {"key": _key(1, "a"), "f": _b64(_vector(1)), "fv": "f1", "label": "사진", "src": "user", "ai": "사진", "conf": 1, "head": HEAD}
BAD = {"key": ["orders/2/drawing_wizard/assets/a.png", None, _key(1, "../a")], "f": ["글", None, _b64(_vector(1) * 2)], "fv": ["F 1", None],
       "label": ["없는 종류", None], "src": ["남", None], "ai": ["없는 종류", None], "conf": [True, "글", -0.1, 1.1, None],
       "head": ["글", None, 3]}


@pytest.mark.parametrize("items", [
    [GOOD], [{"key": GOOD["key"]}], [GOOD, {"key": _key(1, "b"), "ai": "사진"}], [{**GOOD, "conf": 0}], None, [], "글", [3], [GOOD, 3],
    [GOOD] * 30, [GOOD] * 31, *[[{k: v for k, v in GOOD.items() if k != name}] for name in GOOD],
    *[[{**GOOD, name: value}] for name, values in BAD.items() for value in values],
])
def test_parse_items(both: Any, items: Any) -> None:
    both(lambda code: code.parse_items(1, items, labels=_PART_LABELS, head_re=_PART_HEAD_RE))


def test_first_wrong_cell_is_told(both: Any) -> None:
    """여러 칸이 틀렸을 때 먼저 알리는 칸도 같다."""
    names = ["key", "f", "label", "ai", "conf", "head"]
    told = [both(lambda code, i=i: code.parse_items(
        1, [{**GOOD, **{name: BAD[name][0] for name in names[i:]}}], labels=_PART_LABELS, head_re=_PART_HEAD_RE)) for i in range(len(names))]
    assert [answer[0] for answer in told] == ["PartMemoryError"] * len(names)
    assert len({answer[1] for answer in told}) == len(names)


def _ask(vector: np.ndarray, key: str = "", **changed: Any) -> dict[str, Any]:
    return {"id": "o1", "vec": vector, "fv": "f1", "key": key, "ai": "정면·내부", "label": "정면·내부", "conf": 0.4, **changed}


@pytest.fixture
def remembered() -> tuple[int, int, np.ndarray]:
    """두 주문에 남긴 사람 기억과, 세면 안 되는 시험 주문 · AI 이름표 줄."""
    base = _vector(1)
    mine, other, fake = world.order({}), world.order({}), world.order({}, name="CLAUDE-TEST-점검")
    _remember(mine, "a", _vector(2, base, 0.99), "사진")
    _remember(other, "b", _vector(3, base, 0.97), "사진")
    _remember(fake, "c", base, "부품 상세")
    _remember(other, "d", base, "부품 상세", src="ai")
    _remember(other, "e", _vector(9), "정면·도어")
    return mine, other, base


def test_follow(both: Any, remembered: Any) -> None:
    mine, other, base = remembered
    policy = dict(old.DEFAULT_POLICY)

    def ask(order_id: int, item: dict[str, Any]) -> Any:
        return both(lambda code: code.follow(db_session, order_id, [item], policy))["o1"]

    first = ask(mine, _ask(base))
    assert (first["label"], first["scope"], first["n"]) == ("사진", "order", 2)
    own = ask(mine, _ask(base, _key(mine, "a")))
    assert (own["scope"], own["n"]) == ("other", 1)  # 자기 자신은 닮은 것으로 치지 않는다
    assert ask(other, _ask(base, _key(mine, "a")))["n"] == 2  # 키가 같아도 다른 주문이면 남이다
    assert ask(mine, _ask(base, label="사진", ai="사진")) is None
    assert ask(mine, _ask(base, fv="f9")) is None
    assert ask(mine, _ask(_vector(50))) is None


def test_follow_when_memories_disagree(both: Any, remembered: Any) -> None:
    mine, other, base = remembered
    _remember(other, "f", _vector(7, base, 0.98), "부품 상세")
    answer = both(lambda code: code.follow(db_session, mine, [_ask(base), _ask(_vector(50), id="o2")], dict(old.DEFAULT_POLICY)))
    assert answer["o1"]["conflict"] is True and answer["o2"] is None
    assert list(answer) == ["o1", "o2"]


def test_follow_looks_at_eight(both: Any) -> None:
    base, mine = _vector(1), world.order({})
    for number in range(12):
        _remember(mine, f"n{number}", _vector(100 + number, base, 0.99 - number / 1000), "사진")
    for key in ("", _key(mine, "n0"), _key(mine, "n11")):
        assert both(lambda code, key=key: code.follow(db_session, mine, [_ask(base, key)], dict(old.DEFAULT_POLICY)))["o1"]["n"] == 8


def test_follow_shares_what_the_other_side_read(remembered: Any) -> None:
    mine, _, base = remembered
    first = old.follow(db_session, mine, [_ask(base)], dict(old.DEFAULT_POLICY))
    held = old._INDEX.mats
    assert held and new.follow(db_session, mine, [_ask(base)], dict(old.DEFAULT_POLICY)) == first
    assert old._INDEX.rows


def test_spread(both: Any) -> None:
    mine, base = world.order({}), _vector(1)
    _remember(mine, "a", base, "사진")
    cases = {"b": (0.99, {"src": "ai"}), "c": (0.97, {"src": "ai"}), "d": (0.99, {"src": "user"}), "e": (0.99, {"src": "ai", "feat_v": "f2"}),
             "f": (0.5, {"src": "ai"})}
    for seed, (name, (sim, changed)) in enumerate(cases.items(), start=20):
        _remember(mine, name, _vector(seed, base, sim), "정면·내부", **changed)
    _remember(mine, "g", None, "정면·내부", src="ai")
    # 같은 그림 키가 다른 주문에 남아 있어도 이 주문의 것으로 치지 않는다.
    db_session.add(DrawingPartMemory(order_id=world.order({}), asset_key=_key(mine, "z"), label="정면·내부", src="ai", feat_v="f1",
                                     feat=_vector(30, base, 0.99).astype("<f2").tobytes(), created_at=world.NOW, updated_at=world.NOW))
    db_session.commit()
    items = [{"id": name, "key": _key(mine, name), "label": "정면·내부"} for name in "cbdefgaz"]

    def ask(key: str, label: str) -> Any:
        req = {"key": _key(mine, key), "label": label, "items": items}
        return both(lambda code: code.spread(db_session, mine, req, dict(old.DEFAULT_POLICY)))

    assert [row["id"] for row in ask("a", "사진")] == ["b", "c"]
    assert [row["id"] for row in ask("a", "정면·도어")] == ["b"]  # 내부와 도어 사이는 더 닮아야 한다
    assert ask("a", "정면·내부") == [] and ask("g", "사진") == [] and ask("z", "사진") == []


def test_real_orders(both: Any, remembered: Any) -> None:
    def keys(code: Any) -> list[str]:
        return [key for key, in code.real_orders(db_session.query(DrawingPartMemory.asset_key)).order_by(DrawingPartMemory.id)]

    assert len(both(keys)) == 4


def test_save_items(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    mine, who = world.order({}), world.person().id
    _remember(mine, "a", None, "미분류", src="ai")
    rows = [{"key": _key(mine, "a"), "label": "사진", "src": "user"}, {"key": _key(mine, "b"), "feat": _vector(1).astype("<f2").tobytes(), "fv": "f1"}]
    answer, tables = world.same(monkeypatch, lambda: old.save_items(db_session, mine, who, rows),
                                lambda: new_queries.save_items(db_session, mine, who, rows))
    assert answer == {"saved": 2, "missing": [_key(mine, "a")]}
    assert [row["label"] for row in tables["drawing_part_memory"]] == ["사진", "미분류"]
