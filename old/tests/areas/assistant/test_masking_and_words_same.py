"""가리기 결과와, AI 에 보내는 글 · 설정 칸 · 상품 짝이 옛것과 새것에서 글자까지 같은지 견준다."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from foms.areas.assistant.schemas.masking import contacts, words
from foms.areas.assistant.service.ai.brand import BRAND_MARK, with_brand
from foms.services.cs_agent import masking_contacts, masking_words
from tests.areas.assistant.old_and_new import NEW, OLD, outcome, plain
from tests.domains import test_cs_mask as examples

TESTS = Path(__file__).resolve().parents[2]
SOURCES = sorted({*TESTS.glob("domains/test_cs_*.py"), *TESTS.glob("support/cs_*.py")})


def _written(path: Path) -> set[str]:
    """시험 파일에 적힌 글 모두."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}


def _masked(side, text, names):
    module = side.masking
    masked = outcome(module.mask, text, **names)
    return (masked, module.leak_counts(text), outcome(module.leak_counts, masked[1]), outcome(module.require_masked, text),
            outcome(module.call_with_masked, lambda given: given, [text], **names))


@pytest.mark.parametrize("path", SOURCES, ids=lambda path: path.stem)
def test_every_text_in_the_area_tests_is_masked_the_same(path):
    for text in _written(path):
        for names in ({}, {"customer_names": ["김가나"], "staff_names": ["이다라"]}):
            assert _masked(OLD, text, names) == _masked(NEW, text, names)


def _built():
    """실행할 때 이어 만드는 전화 · 계좌 예문까지 담은 (글, 이름)."""
    yield from ((row[1], row[2]) for row in examples.BAD)
    for name in ("NEAR", "KEEP_NUMBERS", "INCIDENTS_1028"):
        rows = getattr(examples, name)
        for row in rows.values() if isinstance(rows, dict) else rows:
            yield from ((text, {}) for text in ([row] if isinstance(row, str) else row) if isinstance(text, str))


def test_every_masking_example_is_the_same():
    seen = list(_built())
    assert len(seen) > 200
    for text, names in seen:
        assert _masked(OLD, text, names) == _masked(NEW, text, names)
    joined = "\n".join(text for text, _ in seen)
    assert _masked(OLD, joined, {}) == _masked(NEW, joined, {})


PAIRS = [
    (masking_contacts, contacts), (masking_words, words), (OLD.masking, NEW.masking), (OLD.ask, NEW.ask),
    (OLD.calc, NEW.calc), (OLD.step, NEW.step), (OLD.store, NEW.store), (OLD.settings, NEW.settings),
    (OLD.rule_settings, NEW.rule_settings), (OLD.knowledge_doc, NEW.knowledge_doc), (OLD.order_block, NEW.order_block),
    (OLD.check, NEW.check),
]


def _constants(module):
    """대문자로 적은 값. 함수를 담은 칸은 이름만 견준다."""
    def shown(value):
        if callable(value):
            return getattr(value, "__name__", type(value).__name__)
        if isinstance(value, (list, tuple)):
            return [shown(item) for item in value]
        if isinstance(value, dict):
            return {key: shown(item) for key, item in value.items()}
        if hasattr(value, "__dataclass_fields__"):
            return {name: shown(getattr(value, name)) for name in value.__dataclass_fields__}
        return plain(value)
    return {name: shown(value) for name, value in vars(module).items() if len(name) > 1 and name.strip("_").isupper()}


@pytest.mark.parametrize("old, new", PAIRS, ids=lambda module: module.__name__.rsplit(".", 1)[-1])
def test_words_and_settings_are_the_same(old, new):
    was, now = _constants(old), _constants(new)
    if BRAND_MARK in now.get("INSTRUCTIONS", ""):  # 새 지시문은 보낼 때 브랜드 이름을 넣는다
        now["INSTRUCTIONS"] = with_brand(now["INSTRUCTIONS"])
    assert was and {name: now.get(name) for name in was} == was
