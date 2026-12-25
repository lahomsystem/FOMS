"""견적 — 붙박이장이 아닌 가구인데 계산기에 맞는 제품이 없으면 붙박이장 기본 값 대신 사람에게(12-16 사장님 결정, 시험 3553).

설계서 ``docs/specs/2026-12-16-quote-non-wardrobe-handoff_SPEC.md``. 붙박이장 · 모름 손님은 예전처럼 기본 제품 값(사장님 12-06
'되묻지 말 것'), 다른 가구라도 계산기 제품을 골랐으면 예전처럼 계산한다. 금액 숫자는 적지 않는다.
"""

from __future__ import annotations

import json

from tests.support.assistant_paths import quote_brain as qb, quote_calc as qc
from tests.support.cs_quote_support import MOLD, OTHER, ask, catalog, evaluate, space

ANSWER = {"quote_request": True, "brand": "LAHOM", "unknown": [], "size_in_attachment": False,
          "spaces": [{"space": "거실", "product_ids": [], "width_mm": 3500, "width_max_mm": 0, "height_mm": 0,
                      "door": "unknown", "handle": "unknown"}]}


def test_other_furniture_without_a_calculator_product_goes_to_a_person_without_wardrobe_amounts():
    outcome = evaluate(ask(space(None, furniture="other")))
    assert (outcome.status, outcome.code) == (qc.STATUS_HUMAN, qc.HUMAN_NO_PRODUCT)
    assert outcome.allowed == () and outcome.lines == ()


def test_other_furniture_goes_to_a_person_even_before_the_width_is_known():
    """계산기에 없는 가구는 가로를 물어도 값을 낼 수 없다 — 묻지 않고 바로 사람에게."""
    outcome = evaluate(ask(space(None, width=0, furniture="other")))
    assert (outcome.status, outcome.code) == (qc.STATUS_HUMAN, qc.HUMAN_NO_PRODUCT)


def test_other_furniture_with_a_calculator_product_is_priced_as_before():
    picked = evaluate(ask(space(OTHER["id"], furniture="other")))
    assert picked.status == qc.STATUS_OK and qc.DEFAULT_LINE not in picked.lines
    mixed = evaluate(ask(space(MOLD["id"], furniture="wardrobe"), space(None, space="거실", furniture="other")))
    assert (mixed.status, mixed.code) == (qc.STATUS_HUMAN, qc.HUMAN_NO_PRODUCT)  # 한 공간이라도 값을 못 내면 사람에게


def test_wardrobe_and_unknown_furniture_still_get_the_default_products():
    for kind in ("wardrobe", "unknown"):
        outcome = evaluate(ask(space(None, furniture=kind)))
        assert outcome.status == qc.STATUS_OK and outcome.lines[-1] == qc.DEFAULT_LINE, kind
        assert len(outcome.allowed) == len(qc.DEFAULT_PRODUCTS["unknown"]), kind


def test_the_schema_and_instructions_carry_furniture_and_old_answers_read_as_unknown():
    schema = qb.quote_schema(catalog())
    item = schema["properties"]["spaces"]["items"]
    assert item["properties"]["furniture"] == {"type": "string", "enum": list(qb.FURNITURE)}
    assert "furniture" in item["required"] and "furniture:" in qb.INSTRUCTIONS
    assert qb.QuoteSpace(space="안방", product_ids=(), width_mm=0, width_max_mm=0, height_mm=0, door="unknown",
                         handle="unknown").furniture == "unknown"

    def read(**extra):
        answer = {**ANSWER, "spaces": [{**ANSWER["spaces"][0], **extra}]}
        return qb.read_ask(json.dumps(answer), catalog()).spaces[0].furniture

    assert read() == "unknown"  # 칸이 없던 옛 출력 · 시험 다시 읽기
    assert read(furniture="other") == "other" and read(furniture="wardrobe") == "wardrobe"
    assert read(furniture="sofa") == "unknown"
