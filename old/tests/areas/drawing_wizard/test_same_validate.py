"""저장 값을 검사하는 새 코드가 틀린 자료마다 옛 코드와 같은 글로 거절하는지 견준다."""

from __future__ import annotations

import copy
import logging
import random
from collections.abc import Iterator
from typing import Any

import pytest

from foms.api.drawing import wizard as old
from tests.areas.drawing_wizard import world
from tests.support.drawing_new_names import found_names, in_code

from foms.areas.drawing_wizard.service import validate as new  # isort: skip

ORDER = 77
GONE = object()
RED = "#Ff0000"
BASE = {"rotation": 10, "locked": False, "flipX": True, "flipY": False}
BOX = {"x": 1, "y": 2.5, "w": 30, **BASE}
PART = {"label": "사진", "src": "ai", "ai": "미분류", "conf": 0.5, "head": "v1.2_a-b", "arr": [0, 0, 10, 10]}
TEXT = {"id": "o-1", "type": "text", **BOX, "text": "가나", "size": 14, "color": RED, "bold": True, "align": "left",
        "autoWidth": False, "runs": [{"t": "가", "c": RED, "b": True}, {"t": "나", "c": "#000000", "b": False}]}
IMAGE = {"id": "o-2", "type": "image", **BOX, "h": 40, "key": f"orders/{ORDER}/drawing_wizard/a.png",
         "natural_w": 100, "natural_h": 200, "part": PART}
RECT = {"id": "o-3", "type": "rect", **BOX, "h": 40, "stroke": RED, "strokeWidth": 2}
OVAL = {**RECT, "id": "o-4", "type": "ellipse"}
ARROW = {"id": "o-5", "type": "arrow", **BOX, "points": [0, 0, 10, 10], "stroke": RED, "strokeWidth": 1}
LINE = {**ARROW, "id": "o-6", "type": "line"}
PEN = {**ARROW, "id": "o-7", "type": "pen", "strokeWidth": 7, "opacity": 0.5}
CALC_IN = {"line": "mold", "handle": "other", "nomold": "std", "W": 2400, "D": 600, "H": 2300, "zone": 10, "door_h": 2000,
           "ep": 2, "sr_l": 5, "sr_r": 6, "mods": [{"w": 800, "doors": 2, "drawers": 1, "rods": 1}]}
SHEET = {"id": "s-1", "name": "도면 1", "product_index": 0, "attachment_id": 5,
         "calc": {"in": CALC_IN, "out": "[SR] 60*2440", "rules": "v1", "mode": "insert"},
         "review": {"off": ["가:1"], "seen": ["a_b", "c.d-e"]},
         "form": {"memo": "메모", "checks": {"a": True}, "cell_font": 14,
                  "layout": {"cols": [41, 700, 1439], "addr": 500, "top": 200, "rows": [900, 999]}},
         "objects": [TEXT, IMAGE, RECT, OVAL, ARROW, LINE, PEN]}
STATE = {"v": 1, "sheets": [SHEET]}

STRANGE = [GONE, None, True, False, 0, 1, -1, 0.5, 1.0001, "", "글", "1", "data:x", RED + "\n", [], {}, [None], ["가", "가"],
           {"엉뚱한": 1}, float("nan"), float("inf")]
EDGES = [-2001, -2000, 4000, 4001, -361, -360, 360, 361, 3000, 3001, 5000, 5001, 2, 3, 4, 5, 6, 7, 9, 10, 20, 21, 28, 29,
         40, 41, 99, 100, 199, 200, 899, 900, 980, 981, 999, 1000, 1439, 1440, 20000, 20001]
LONG = ["가" * n for n in (16, 17, 50, 51, 500, 501, 2000, 2001)] + ["a" * 16, "a" * 17, "a" * 40, "a" * 41]


def _places(value: Any, where: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """값 안의 모든 자리."""
    yield where
    inside = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, found in inside:
        yield from _places(found, (*where, key))


PLACES = list(_places(STATE))


def _put(state: Any, where: tuple[Any, ...], value: Any) -> Any:
    """한 자리만 바꾼 새 사본. 그 자리가 이미 없어졌으면 그대로 둔다."""
    if not where:
        return {} if value is GONE else copy.deepcopy(value)
    changed = copy.deepcopy(state)
    try:
        spot = changed
        for key in where[:-1]:
            spot = spot[key]
        if value is GONE:
            del spot[where[-1]]
        else:
            spot[where[-1]] = copy.deepcopy(value)
    except (KeyError, IndexError, TypeError):
        return state
    return changed


def _said(code: Any, state: Any, caplog: pytest.LogCaptureFixture) -> list[Any]:
    """검사한 답이나 오류, 그리고 남긴 로그. 검사하면서 자료를 고쳤는지도 본다."""
    caplog.clear()
    given = copy.deepcopy(state)
    answer = world.tried(lambda: in_code(code, "_validate_wizard_state")(given, ORDER))
    return [answer, [(r.levelname, r.getMessage()) for r in caplog.records], repr(given) == repr(state)]


@pytest.fixture
def both(caplog: pytest.LogCaptureFixture) -> Any:
    """같은 자료를 옛 검사와 새 검사에 넣어 견주고 새 검사의 답을 준다."""
    caplog.set_level(logging.INFO)

    def run(state: Any) -> Any:
        was, now = (_said(code, state, caplog) for code in (old, new))
        assert now == was, repr(state)[:2000]
        return now[0][1] if now[0][0] == "답" else now[0]

    return run


def test_good_state_passes(both: Any) -> None:
    assert both(STATE) == "null"


@pytest.mark.parametrize("where", PLACES, ids=lambda where: ".".join(map(str, where)) or "전체")
def test_one_wrong_place(both: Any, where: tuple[Any, ...]) -> None:
    said = {str(both(_put(STATE, where, value))) for value in STRANGE + EDGES + LONG}
    # 객체의 id 는 검사하지 않는 칸이고, 나머지는 어떤 값이든 하나는 거절해야 견준 뜻이 있다.
    assert where[-1:] == ("id",) and "objects" in where or said != {"null"}


@pytest.mark.parametrize("seed", range(8))
def test_several_wrong_places(both: Any, seed: int) -> None:
    """여러 칸이 함께 틀리면 먼저 걸리는 것도 같아야 한다."""
    dice = random.Random(seed)
    said = set()
    for _ in range(400):
        state: Any = STATE
        for where in dice.sample(PLACES[3:], dice.randint(2, 4)):
            state = _put(state, where, dice.choice(STRANGE + EDGES))
        said.add(str(both(state)))
    assert len(said) > 25


@pytest.mark.parametrize("kind", ["text", "image", "rect", "ellipse", "arrow", "line", "pen", "star", ["text"], None])
@pytest.mark.parametrize("thing", SHEET["objects"], ids=lambda thing: thing["type"])
def test_other_kinds(both: Any, thing: dict[str, Any], kind: Any) -> None:
    """종류만 바꾸거나, 꼭 있어야 하는 칸만 남긴 객체."""
    bare = {key: value for key, value in thing.items() if key not in ("rotation", "locked", "flipX", "flipY", "x", "y", "w")}
    for body in (thing, bare):
        both(_put(STATE, ("sheets", 0, "objects"), [{**body, "type": kind}]))


def _many(count: int, value: Any) -> list[Any]:
    return [copy.deepcopy(value) for _ in range(count)]


OBJECTS = ("sheets", 0, "objects")
SMALL = {"type": "rect", "x": 1, "y": 1, "w": 1, "h": 1, "stroke": RED, "strokeWidth": 1}
LIMITS = [
    (("sheets",), lambda n: _many(n, {"id": "s", "name": "이름", "form": {}, "objects": []}), 10),
    (OBJECTS, lambda n: _many(n, SMALL), 200),
    ((*OBJECTS, 6, "points"), lambda n: _many(n, 1), 400),
    ((*OBJECTS, 0, "runs"), lambda n: [{"t": "가나" if i == 0 else "", "c": RED, "b": True} for i in range(n)], 60),
    (("sheets", 0, "calc", "in", "mods"), lambda n: _many(n, {"w": 1}), 24),
    (("sheets", 0, "review", "off"), lambda n: [f"k{i}" for i in range(n)], 40),
    (("sheets", 0, "form", "layout", "cols"), lambda n: _many(n, 100), 12),
    (("sheets", 0, "form", "layout", "rows"), lambda n: _many(n, 950), 6),
]


@pytest.mark.parametrize(("where", "make", "most"), LIMITS)
def test_most_allowed(both: Any, where: tuple[Any, ...], make: Any, most: int) -> None:
    assert both(_put(STATE, where, make(most))) == "null"
    assert both(_put(STATE, where, make(most + 1))) != "null"
    both(_put(STATE, where, make(most + 2)))


def test_pen_points_come_in_pairs(both: Any) -> None:
    assert [both(_put(STATE, (*OBJECTS, 6, "points"), _many(n, 1))) == "null" for n in range(2, 8)] == [
        False, False, True, False, True, False]


def test_long_runs(both: Any) -> None:
    """조각의 글자를 모두 더한 길이를 본다. 본문과 다른지는 그 뒤에 본다."""
    for size in (1000, 1001):
        runs = [{"t": "가" * size, "c": RED, "b": True}, {"t": "나" * 1000, "c": RED, "b": True}]
        state = _put(STATE, (*OBJECTS, 0, "runs"), runs)
        both(state)
        both(_put(state, (*OBJECTS, 0, "text"), "가" * size + "나" * 1000))


@pytest.mark.parametrize("letter", ["a", "가"])
def test_calc_size(both: Any, letter: str) -> None:
    """계산 칸은 바이트로 4096 까지다."""
    def calc(size: int) -> dict[str, Any]:
        return {"out": letter * size, "in": {"mods": _many(24, {"w": 1000.123456789012, "doors": 1.12345678901234, "drawers": 1.123456789012, "rods": 1.12})}}

    said = {both(_put(STATE, ("sheets", 0, "calc"), calc(size))) for size in range(0, 2002)}
    assert len(said) == 3


def test_whole_size(both: Any) -> None:
    """저장 값은 통틀어 64KB 까지다. 한 바이트 차이까지 견준다."""
    def state(extra: int) -> dict[str, Any]:
        return {"v": 1, "sheets": [], "덧붙임": "a" * extra}

    room = 64 * 1024 - len('{"v": 1, "sheets": [], "덧붙임": ""}'.encode())
    assert both(state(room)) == "null"
    assert "64KB" in both(state(room + 1))


def test_not_json(both: Any) -> None:
    assert "직렬화" in both({"v": 1, "sheets": [], "덧붙임": {1, 2}})
    loop: dict[str, Any] = {"v": 1, "sheets": []}
    loop["자기"] = loop
    said = [in_code(code, "_validate_wizard_state")(loop, ORDER) for code in (old, new)]
    assert said[0] == said[1] and "직렬화" in said[1]


def test_doubled_ids_are_only_logged(both: Any, caplog: pytest.LogCaptureFixture) -> None:
    """겹친 id 는 시트 사이에서도 세고, 막지 않고 기록만 한다."""
    odd = [{**SMALL, "id": value} for value in ("", None, 5, "o-1", "o-1")]
    assert both({"v": 1, "sheets": [SHEET, SHEET, {**SHEET, "objects": odd}]}) == "null"
    assert [r.getMessage() for r in caplog.records] == [f"DRAWING_WIZARD_DUP_OBJECT_ID order={ORDER} dup=9"]


def test_first_wrong_sheet_wins(both: Any) -> None:
    wrong = [_put(SHEET, where[2:], None) for where in PLACES if len(where) == 3]
    for one in wrong:
        for two in wrong:
            both({"v": 1, "sheets": [SHEET, one, two]})


def test_kept_names() -> None:
    """다른 파일과 시험이 가져다 쓰는 규칙 값도 그대로다."""
    from foms.areas.drawing_wizard.service import validate_calc

    names = [name for name in vars(old) if name.startswith("_") and name.upper() == name and not name.startswith("__")]
    found = {name: getattr(code, called) for code in (new, validate_calc) for name in names for called in found_names(code, name)}
    assert len(found) > 35
    assert found == {name: getattr(old, name) for name in found}
