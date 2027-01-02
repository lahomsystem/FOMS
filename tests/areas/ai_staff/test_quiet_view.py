"""점검 질문 줄과 지시문 화면의 덧붙는 칸이 옛 자리와 새 자리에서 같은지 본다."""

from __future__ import annotations

from types import ModuleType
from typing import Any

import pytest

from foms.areas.ai_staff.service import instructions as new_instructions
from foms.areas.ai_staff.service.evals import view as new_view
from foms.services.ai_staff import evals_view as old_view
from foms.services.ai_staff import instructions as old_instructions
from tests.areas.ai_staff.evals_pair import share_imports


def cq_row(monkeypatch: pytest.MonkeyPatch, module: ModuleType, short: int) -> dict[str, Any]:
    """지식이 ``short`` 개 모자랄 때의 점검 질문 줄."""
    rows = [{"id": 1, "question": "합성 점검 질문", "state": "short", "lack": []}][:short]
    cq = {"answered": 3 - short, "total": 3, "untested": 0, "short": short, "human": 0, "rows": rows}
    monkeypatch.setattr(module, "ontology_summary", lambda *_args, **_kwargs: {"cq": cq})
    monkeypatch.setattr(module, "cq_exam", lambda _session: None)
    return module._cq_row(None, None, False)


@pytest.mark.parametrize("short", [0, 1])
def test_the_check_question_row_reads_the_same(monkeypatch: pytest.MonkeyPatch, short: int) -> None:
    share_imports(monkeypatch, old_view, new_view)
    old, new = (cq_row(monkeypatch, module, short) for module in (old_view, new_view))
    assert new == old
    assert len(new["short"]) == short


def sections(monkeypatch: pytest.MonkeyPatch, module: ModuleType, lookup: bool) -> list[dict[str, str]]:
    """주문 찾기가 켜졌거나 꺼진 때의 상담 AI 지시문 묶음."""
    fakes = {"read_settings": lambda _session, **_kwargs: {"draft_length": "보통"}, "onto_flags": lambda _cfg: None,
             "general_rule_mode": lambda _cfg: "off", "image_mode": lambda _cfg: "off", "order_lookup_on": lambda _cfg: lookup,
             "instructions": lambda brand, *_args: f"지시문 {brand}"}
    for name, fake in fakes.items():
        monkeypatch.setattr(module, name, fake)
    return module._cs_sections(None)


@pytest.mark.parametrize("lookup", [False, True])
def test_the_order_rules_are_added_only_when_lookup_is_on(app: Any, monkeypatch: pytest.MonkeyPatch, lookup: bool) -> None:
    share_imports(monkeypatch, old_instructions, new_instructions)
    old, new = (sections(monkeypatch, module, lookup) for module in (old_instructions, new_instructions))
    assert new == old
    assert (new[-1]["title"] == "주문을 찾았을 때 추가되는 규칙") is lookup
