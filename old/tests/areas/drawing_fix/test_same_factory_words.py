"""제품마다의 공장 장 수 · 꼬리표와, 고르기 확인의 드문 값을 옛것과 새것에 똑같이 넣어 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

import foms.api.drawing.erp_orders_drawing_fix as old_fix
import foms.areas.drawing_fix.service.factory_items as new_items
import foms.areas.drawing_fix.service.fix as new_fix
import foms.areas.drawing_fix.service.hotfix_factory as new_hotfix
import foms.areas.drawing_fix.service.marks as new_marks
import foms.services.orders.drawing_factory_items as old_items
import foms.services.orders.drawing_fix_marks as old_marks
import foms.services.orders.drawing_hotfix_factory as old_hotfix
from tests.areas.drawing_fix.same_call import UPLOADED, ask, drawing, order_of, person, same, sheets_of

NAMED = [drawing("s0", item_uids=["a"]), drawing("s1", item_uids=["a", "b"]), {**UPLOADED, "item_uids": ["b"]}]
FACTORIES: dict[str, tuple[Any, str]] = {
    "빈 값": (None, ""), "글": ("글", ""), "표 없음": ({"drawing_current_files": NAMED}, ""),
    "시트만": (sheets_of(drawing_current_files=NAMED), "mixed"),
    "파일만": (sheets_of(drawing_current_files=NAMED, drawing_factory={"sheets": {}, "files": {UPLOADED["key"]: 2}}), "mixed"),
    "모두 2공장": (sheets_of(drawing_current_files=NAMED[:2], second=("s0", "s1")), "only2"),
    "지금 없는 장": (sheets_of(drawing_current_files=NAMED, second=("s9",)), ""),
}


@pytest.mark.parametrize("name", FACTORIES)
def test_factories_of_items(name: str) -> None:
    sd, tag = FACTORIES[name]
    counts = same(old_items, new_items, "factory_by_item", sd)
    assert bool(counts) is bool(tag)
    assert same(old_items, new_items, "factory_tag", sd) == tag


@pytest.mark.parametrize("sd, name", [
    ({"parties": {"customer": {"name": " 홍길동 "}}}, "홍길동"), ({"parties": {"customer": None}}, "김철수"), (None, "김철수")])
def test_customer_name(sd: Any, name: str) -> None:
    order = SimpleNamespace(structured_data=sd, customer_name="김철수")
    assert same(old_fix, new_fix, "_customer", order) == name
    assert same(old_fix, new_fix, "_customer", SimpleNamespace(structured_data={}, customer_name=None)) == ""


def test_long_drawing_key_is_cut() -> None:
    assert same(old_marks, new_marks, "_target_of", {"key": f" {'가' * 600} "}) == ("", "가" * 500)


@pytest.mark.parametrize("stage", ["CONSTRUCTION", "모르는 단계", None])
def test_leaving_production(stage: str | None) -> None:
    """생산을 떠나면 이름을 모르는 단계나 빈 단계로 가도 열린 요청을 같은 글로 닫는다."""
    sd = sheets_of(drawing_fix_requests=[ask()])
    session = SimpleNamespace(add=lambda _row: None, get=lambda *_a: None)
    same(old_marks, new_marks, "release_on_stage_exit", session, 7, sd, from_stage="PRODUCTION", to_stage=stage, user_id=None, at="시각")


@pytest.mark.parametrize("stage", ["PRODUCTION", "모르는 단계"])
@pytest.mark.parametrize("raw", ["글", [{}] * 1000, [{"sheet_id": "s0", "factory": 2}], []], ids=["글", "너무 많음", "한 장", "없음"])
def test_factory_pick_is_checked(monkeypatch: pytest.MonkeyPatch, raw: Any, stage: str) -> None:
    """모양이 틀리면 같은 답으로 거절하고, 모르는 단계에서도 멈추지 않는다."""
    for module in (old_hotfix, new_hotfix):
        monkeypatch.setattr(module, "log_access", lambda *_a, **_k: None, raising=False)
    db = SimpleNamespace(rollback=lambda: None, commit=lambda: None, add=lambda _row: None)
    sd = sheets_of(stage=stage)
    files = sd["drawing_current_files"]
    same(old_hotfix, new_hotfix, "check_hotfix_factory", db, order_of(sd, stage), sd, person("drawer"), raw,
         updated_files=files, old_files=files, pairs={})
