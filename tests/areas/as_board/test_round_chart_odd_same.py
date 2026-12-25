"""값이 비었거나 꼴이 어긋난 옛 자료에서도 기록 창의 새 셈이 옛 셈과 같은지 본다.

여러 갈래를 섞은 주문을 만든 다음, 아무 자리나 골라 빈 값 · 숫자 · 목록 같은 어긋난 값으로 바꾼다.
답이 같아야 하고, 옛 셈이 멈추는 자료에서는 새 셈도 멈춰야 한다. 어긋난 자리가 둘이면 먼저 닿는 쪽이 다를 수 있어
멈춘 까닭까지는 견주지 않는다.
"""

from __future__ import annotations

import copy
import random
from typing import Any

import pytest

from foms.areas.as_board.service import round_chart as new
from foms.areas.as_board.service import round_parts
from foms.services.orders import as_round_chart as old
from tests.areas.as_board.test_round_chart_same import ONE, TODAY, TWO, _entry, _files, _mixed_order, _order

ODD = [None, None, "", " ", "  글 n0  ", "글\n둘째 줄", 0, 1, 7, True, False, [], {}, ["글"], {"a": 1}, "2026-12-09", "가" * 60, "가" * 61]
BILLINGS = [
    {"type": "paid", "confirmed": True, "note": "부품비"}, {"type": "free", "confirmed": True}, {"type": "paid"},
    {"type": "free", "note": " 줄\n바꿈 "}, {"confirmed": True}, {"type": "모름", "confirmed": True}, None, "유상", 3, [],
]
BILLING_LINES = [
    "유상 확정: 부품비", "무상 확정", "무상 확정: ", "유상 확정", "비용 미정 처리", "미정 처리: 다시 봄", "유상 전환", "무상 전환: 하자",
    "비용 확정: 유상", "방문일 취소", "방문일 확정: ", "방문일 변경: 2026-12-09", "가능시간: ", "가능시간 초기화",
    "유상 확정: 부품: 경첩 ", "비용 미정 처리:  다시: 봄 ", "방문일 확정:2026-12-09", "방문일 확정: 2026-12-09 : 오전",
]

AVAILABLE = [
    None, {}, [], "주말", 3, ["주말"], {"days": " 주말 ", "time": " 오전 ", "note": " 전화 먼저 "}, {"time": "오후"},
    {"days": 6, "time": 10, "note": 7}, {"days": None, "time": None, "note": None}, {"note": "글"},
]


def _places(node: Any) -> list[tuple[Any, Any]]:
    """바꿔 끼울 수 있는 자리 모두."""
    keys = list(node) if isinstance(node, dict) else list(range(len(node))) if isinstance(node, list) else []
    return [(node, key) for key in keys] + [found for key in keys for found in _places(node[key])]


def _broken(pick: random.Random) -> dict:
    """한두 자리가 어긋난 주문."""
    sd = _mixed_order(pick)
    sd["shipment"]["as_billing"] = copy.deepcopy(pick.choice(BILLINGS))
    for entry in sd["shipment"]["as_log"]:
        if entry["type"] == "system":
            entry["text"] = pick.choice(BILLING_LINES)
        if pick.random() < 0.15:
            entry.pop(pick.choice(["ts", "text", "by", "type", "id"]))
    sd = copy.deepcopy(sd)
    for _ in range(pick.randint(1, 3)):
        node, key = pick.choice(_places(sd))
        node[key] = copy.deepcopy(pick.choice(ODD))
    return sd


def _with_number_ids(node: Any) -> Any:
    """건 번호와 줄 번호를 글자 대신 숫자로 적은 옛 자료."""
    if isinstance(node, dict):
        ids = ("id", "cycle_id", "current_cycle_id")
        return {key: int("".join(filter(str.isdigit, value)) or 0) if key in ids and isinstance(value, str)
                else _with_number_ids(value) for key, value in node.items()}
    return [_with_number_ids(one) for one in node] if isinstance(node, list) else node


def _padded(pick: random.Random, node: Any) -> Any:
    """글마다 어쩌다 앞뒤에 빈칸이나 줄 바꿈이 붙은 자료."""
    if isinstance(node, dict):
        return {key: _padded(pick, value) for key, value in node.items()}
    if isinstance(node, list):
        return [_padded(pick, one) for one in node]
    return pick.choice([" {} ", "\n{}", "{}\n "]).format(node) if isinstance(node, str) and pick.random() < 0.1 else node


def _answer(module: Any, sd: Any, files: Any) -> Any:
    """답이나, 멈췄다는 표시."""
    try:
        return module.build_as_round_chart_view(copy.deepcopy(sd), today=TODAY, attachments_by_log_id=files)
    except (AttributeError, KeyError, TypeError, ValueError):
        return "멈춤"


def _attached(sd: Any) -> dict:
    try:
        return _files(sd)
    except (AttributeError, KeyError, TypeError):
        return {}


@pytest.mark.parametrize("seed", range(12))
def test_odd_values_give_the_same_answer(seed):
    pick = random.Random(1000 + seed)
    drawn = 0
    for _ in range(250):
        sd = _broken(pick)
        files = _attached(sd)
        expected = _answer(old, sd, files)
        assert _answer(new, sd, files) == expected, sd
        drawn += isinstance(expected, dict)
    assert drawn > 100, "멈추는 자료끼리만 견주면 안 됩니다"


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("cycles", ["그대로", "하나만", "없음"])
def test_padded_words_and_number_ids_give_the_same_answer(seed, cycles):
    pick = random.Random(2000 + seed)
    drawn = 0
    for _ in range(150):
        sd = _mixed_order(pick)
        life = sd.get("as_lifecycle")
        if cycles != "그대로" and isinstance(life, dict):
            life["cycles"] = life["cycles"][:1] if cycles == "하나만" else pick.choice([None, []])
            life["current_cycle_id"] = pick.choice([life["cycles"][0]["cycle_id"] if life["cycles"] else None, "c9", None])
        if pick.random() < 0.3:
            for entry in sd["shipment"]["as_log"]:
                entry.pop("cycle_id", None)
        sd = _padded(pick, copy.deepcopy(sd))
        sd = _with_number_ids(sd) if pick.random() < 0.4 else sd
        expected = _answer(old, sd, _attached(sd))
        assert _answer(new, sd, _attached(sd)) == expected, sd
        drawn += isinstance(expected, dict)
    assert drawn > 75, "멈추는 자료끼리만 견주면 안 됩니다"


@pytest.mark.parametrize("available", AVAILABLE)
@pytest.mark.parametrize("time", [None, " 10:00 ", 10, ""])
@pytest.mark.parametrize("old_date", [None, " 2026-12-15 ", 20261215])
def test_visit_words_are_the_same(available, time, old_date):
    schedule = {"as_visit": {"date": None, "time": time, "availability": available}}
    sd = _order([_entry("a", "plan")], ONE, "c1", schedule=schedule, shipment={"as_visit_date": old_date})
    assert _answer(new, sd, {}) == _answer(old, sd, {})


@pytest.mark.parametrize("content", [None, "", "글 a", 5, " 글 a "])
@pytest.mark.parametrize("text", [None, "", "글 a", 5, " 글 a "])
@pytest.mark.parametrize("deleted", [True, False])
def test_symptom_words_are_the_same(content, text, deleted):
    log = [_entry("a", "reception", text=text, deleted=deleted, cycle_id="c1"), _entry("b", "reception", text="글 a", cycle_id="c1")]
    for entries in (log[:1], log):
        sd = copy.deepcopy(_order(entries, ONE, "c1", shipment={"as_content": content}))
        sd["as_lifecycle"]["cycles"][0]["initial_content"] = content
        assert _answer(new, sd, {}) == _answer(old, sd, {})


@pytest.mark.parametrize("first", [None, "", "첫 접수", " 첫 접수\n", 5])
@pytest.mark.parametrize("text", [None, "", "  ", "첫 접수", " 첫 접수 ", "지난 처리 ", 5])
def test_words_older_than_the_first_visit_are_the_same(first, text):
    log = [_entry("a", legacy=True, text=text), _entry("b", cycle_id="c2")]
    sd = copy.deepcopy(_order(log, TWO, "c2"))
    sd["as_lifecycle"]["cycles"][0]["initial_content"] = first
    assert _answer(new, sd, {}) == _answer(old, sd, {})


@pytest.mark.parametrize("length", [39, 40, 41, 59, 60, 61, 119, 120, 121])
@pytest.mark.parametrize("filler", ["가", "가 ", "가\n"])
def test_long_texts_are_cut_the_same(length, filler):
    text = (filler * length)[:length]
    log = [_entry(f"n{at}", kind, text=text, cycle_id="c1", round=at + 1, verdict="unresolved")
           for at, kind in enumerate(["reception", "plan", "memo", "verdict", "completion", "system"])]
    sd = _order(log, ONE, "c1", content=text)
    assert _answer(new, sd, {}) == _answer(old, sd, {})


@pytest.mark.parametrize("line", BILLING_LINES)
@pytest.mark.parametrize("billing", BILLINGS)
def test_billing_is_said_the_same(billing, line):
    sd = _order([_entry("a", "system", text=line), _entry("b", "plan")], ONE, "c1", shipment={"as_billing": billing})
    assert _answer(new, sd, {}) == _answer(old, sd, {})


@pytest.mark.parametrize("text", ["방문일 확정:2026-12-09", "방문일 확정:  2026-12-09 : 오전 ", " 방문일 확정: ", "방문일 취소", None])
def test_visit_day_in_a_round_is_read_the_same(text):
    lines = [{"text": "방문일 확정: 2026-12-01"}, {"text": text}]
    assert round_parts._round_visit_date(lines) == old._round_visit_date(lines)
