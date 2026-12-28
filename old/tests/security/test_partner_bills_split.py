"""나눈 함수 셋이 옛 함수와 답 · 저장한 값 · 오류 글까지 같은지 통째로 견준다.

옵션 고치기 · 옵션 채우기는 같은 주문에서 옛 함수를 돌려 결과를 적고 되돌린 다음 새 함수를 돌린다. 뺀 폭 이어 붙이기는
명세서 줄을 여러 꼴로 지어 견준다. 단가와 이름은 모두 지어낸 것이다.
"""
from __future__ import annotations

import copy
import random
from typing import Any, Callable

import pytest

from db import db_session
from foms.areas.partner_bills.service import option_correct as new_correct
from foms.areas.partner_bills.service import option_fill as new_fill
from foms.areas.partner_bills.service import statement_edits as new_edits
from foms.services.partners import option_correct as old_correct
from foms.services.partners import option_fill as old_fill
from foms.services.partners import statement_edits as old_edits
from models import Order, PartnerStatement
from tests.security.partner_fixtures import world  # noqa: F401 — 시험 준비물
from tests.security.test_partner_item_options import _item, _rows, priced  # noqa: F401 — 시험 준비물
from tests.security.test_partner_option_fill import _old_order
from tests.security.test_partner_statements import _confirmed_order, _cs, _draft


def _saved(order_id: int) -> dict[str, Any]:
    """디비에 적힌 옵션 줄 · 주문 문서 · 명세서."""
    rows = sorted((r.item_uid, r.stage, r.state, r.base_key, r.lines, r.customs, r.changes, r.price_list_id, r.updated_by)
                  for r in _rows(order_id))
    order = db_session.get(Order, order_id)
    stmts = [(s.id, s.status, s.version, s.groups, str(s.supply), str(s.vat), str(s.total))
             for s in db_session.query(PartnerStatement).filter_by(order_id=order_id).order_by(PartnerStatement.id)]
    return {"rows": copy.deepcopy(rows), "sd": copy.deepcopy(order.structured_data), "statements": copy.deepcopy(stmts)}


def _outcome(work: Callable[[], Any], order_id: int) -> tuple:
    """답이나 오류, 그리고 저장된 모습. 끝나면 되돌린다."""
    try:
        answer: Any = work()
        db_session.flush()
        result: tuple = ("답", answer, _saved(order_id))
    except ValueError as exc:
        db_session.rollback()
        result = ("오류", type(exc).__name__, str(exc), getattr(exc, "status", None), _saved(order_id))
    db_session.rollback()
    return result


CORRECTIONS: dict[str, Any] = {
    "수 바꾸고 더함": [{"lines": [{"key": "r4", "qty": 2}, {"key": "r8", "qty": 3}], "reason": "폭 때문"}, None],
    "모두 뺌": [{"state": "none", "reason": "없는 옵션"}, None],
    "두 품목 함께": [{"lines": [{"key": "r8", "qty": 1}], "reason": "가"}, {"lines": [{"key": "r7", "qty": 2}], "reason": "나"}],
    "하나만 바뀜": [{"lines": [{"key": "r4", "qty": 1}]}, {"state": "none", "reason": "뺌"}],
    "위치 글만": [{"lines": [{"key": "r4", "qty": 1, "memo": "왼쪽"}]}, None],
    "직접 적은 옵션": [{"lines": [{"key": "r4", "qty": 1}], "customs": [{"text": "선반"}], "reason": "추가"}, None],
    "그대로": [{"lines": [{"key": "r4", "qty": 1}]}, None],
    "이유 없음": [{"lines": [{"key": "r4", "qty": 2}], "reason": " "}, None],
    "상담 후": [{"state": "later", "reason": "가"}, None],
    "없는 옵션": [{"lines": [{"key": "r99", "qty": 1}], "reason": "가"}, None],
    "다른 제품 옵션": [{"lines": [{"key": "r7", "qty": 1}], "reason": "가"}, None],
    "모양이 틀림": ["글자", None],
    "둘째가 틀림": [{"lines": [{"key": "r4", "qty": 3}], "reason": "가"}, {"lines": [{"key": "r7", "qty": "가"}], "reason": "나"}],
}


def _seen_correct(module: Any, stmt: dict[str, Any], raw: Any, version: Any = None) -> tuple:
    def work() -> Any:
        got, detail = module.correct_options(db_session, stmt["id"], raw, version or stmt["version"], None)
        return got.id, got.version, detail
    return _outcome(work, stmt["order_id"])


def test_correct_options_matches_old(app, priced):  # noqa: F811 — 시험 준비물
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}]),
                                         _item(name="침대 붙박이장", lines=[{"key": "r7", "qty": 1}])])
    stmt = {**_draft(_cs(app), oid), "order_id": oid}
    uids = [it["uid"] for it in db_session.get(Order, oid).structured_data["items"]]
    before = _saved(oid)
    cases = {name: {uid: entry for uid, entry in zip(uids, entries) if entry is not None}
             for name, entries in CORRECTIONS.items()}
    cases.update({"빈 값": {}, "목록": [], "없는 품목": {"zz": {"state": "none"}},
                  "있는 품목 뒤에 없는 품목": {uids[0]: {"state": "none", "reason": "가"}, "zz": {}}})
    kinds = set()
    for name, raw in cases.items():
        old, new = _seen_correct(old_correct, stmt, raw), _seen_correct(new_correct, stmt, raw)
        assert new == old, name
        kinds.add(old[0])
        assert (old[2] == before) is False if old[0] == "답" else old[-1] == before, name
    assert kinds == {"답", "오류"}
    raw = cases["모두 뺌"]
    assert _seen_correct(new_correct, stmt, raw, 99) == _seen_correct(old_correct, stmt, raw, 99)
    gone = {**stmt, "id": 987654}
    assert _seen_correct(new_correct, gone, raw) == _seen_correct(old_correct, gone, raw)


FILLS: dict[str, list[Any]] = {
    "둘 다 채움": [{"base": "슬라이딩", "lines": [{"key": "r4", "qty": 2}]},
               {"base": " 침대 붙박이장 ", "lines": [{"key": "r7", "qty": 1}], "customs": [{"text": "선반"}]}],
    "옵션 없음": [{"base": "슬라이딩", "state": "none"}, {"base": "슬라이딩", "state": "none"}],
    "상담 후": [{"base": "슬라이딩", "state": "later"}, {"base": "슬라이딩", "state": "none"}],
    "제품 안 고름": [{"state": "none"}, {"base": "슬라이딩", "state": "none"}],
    "하나 빠짐": [{"base": "슬라이딩", "state": "none"}],
    "모양이 틀림": [{"base": "슬라이딩", "state": "none"}, "글자"],
    "아무것도 안 고름": [{"base": "슬라이딩"}, {"base": "슬라이딩"}],
}


def _seen_fill(module: Any, order_id: int, raw: Any) -> tuple:
    def work() -> Any:
        result = module.fill_options(db_session, order_id, raw, None)
        return {**result, "order": result["order"].id}
    return _outcome(work, order_id)


@pytest.mark.parametrize("stage", ["PRODUCTION", "DRAWING"])
def test_fill_options_matches_old(app, world, stage):  # noqa: F811 — 시험 준비물
    oid = _old_order(app, world, stage=stage)
    uids = [it["uid"] for it in db_session.get(Order, oid).structured_data["items"]]
    cases: dict[str, Any] = {name: dict(zip(uids, entries)) for name, entries in FILLS.items()}
    cases.update({"빈 값": None, "없는 품목": {**cases["옵션 없음"], "zz": {}}})
    kinds = set()
    for name, raw in cases.items():
        old, new = _seen_fill(old_fill, oid, raw), _seen_fill(new_fill, oid, raw)
        assert new == old, name
        kinds.add(old[0])
    assert kinds == {"답", "오류"}
    for module in (old_fill, new_fill):
        with pytest.raises(ValueError, match="주문을 찾을 수 없습니다"):
            module.fill_options(db_session, 987654, {}, None)
    db_session.rollback()
    new_fill.fill_options(db_session, oid, cases["옵션 없음"], None)
    db_session.commit()
    again = [_seen_fill(module, oid, cases["옵션 없음"]) for module in (old_fill, new_fill)]
    assert again[0] == again[1] and again[0][0] == "오류"


def _line(rng: random.Random, old: bool) -> dict[str, Any]:
    width = rng.choice([900, 1800, 3700])
    line = {"key": rng.choice(["r1", "r2"]), "name": rng.choice(["여닫이", "서랍"]), "unit": rng.choice(["자", "자", "자", "개"]),
            "spec": f"{width}*{rng.choice([600, 620])}", "row": rng.choice([None, 0, 1, 2]), "width": width, "qty": "3",
            "unit_price": rng.choice([1000, 90000, None]), "source": rng.choice(["auto", "auto", "auto", "custom"])}
    line["amount"] = None if line["unit_price"] is None else 3 * line["unit_price"]
    if old and rng.random() < 0.7:
        line.update(width_minus=rng.choice([50, 300, 1200, 5000]), width_reason=rng.choice(["", "벽 때문"]))
    if old and rng.random() < 0.3:
        line.update(source="edited", unit_price=rng.choice([5, 7000]), orig_unit_price=1000, reason="협의")
    return line


def _groups(rng: random.Random, old: bool) -> list[dict[str, Any]]:
    return [{"item_uid": uid, "lines": [_line(rng, old) for _ in range(rng.randint(0, 4))]} for uid in ("a", "b")]


def test_carry_edits_matches_old_on_many_shapes():
    rng = random.Random(1225)
    moved = failed = 0
    for no in range(4000):
        fresh, old = _groups(rng, False), _groups(rng, True)
        if rng.random() < 0.5:  # 옛 줄을 거의 그대로 다시 센 꼴
            fresh = copy.deepcopy(old)
            for line in (line for group in fresh for line in group["lines"]):
                line.pop("width_minus", None)
                line["source"] = "auto" if line["source"] == "edited" else line["source"]
                line["spec"] = rng.choice([line["spec"], line["spec"], "2000*600"])
        rules = rng.choice([None, {"ja_decimals": 2}])
        before = copy.deepcopy(old)
        mine, theirs = copy.deepcopy(fresh), copy.deepcopy(fresh)
        new_lost, old_lost = new_edits._carry_edits(mine, old, rules), old_edits._carry_edits(theirs, old, rules)
        assert (new_lost, mine) == (old_lost, theirs), no
        assert old == before
        moved += any("옮겨 붙였습니다" in text for text in old_lost)
        failed += any("가로 −" in text and "옮겨" not in text for text in old_lost)
    assert moved > 100 and failed > 100  # 옮겨 붙은 꼴과 못 붙은 꼴이 모두 넉넉히 나왔다
