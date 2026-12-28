"""엣지는 보기만(사장님 2026-12-10 "엣지 과정은 필요가 없다 — 화면에 보여 주기만, 공정에서는 빼" · "단추 없애고 보기만" ·
"엣지 과정은 표기를 빼") · 재단 카드 색 이름표("재단 탭에서도 엣지 탭처럼 위에 컬러 표기").

* 막는 규칙(남은 공정 · 검수 앞 조건)과 공정 칸 표시는 일하는 공정(재단 · 조립 · 검수)만 본다.
* 누구도 엣지에 표시를 쓰지 못한다 — 쓰기 API 는 403(파트 표시 ``PART_VIEW_ONLY`` · 공정 칸 ``STEP_VIEW_ONLY``).
* 색 이름표는 엣지와 재단 카드에만.
"""
from __future__ import annotations

from types import SimpleNamespace

from foms.api.production.part_marks import PART_VIEW_ONLY, MarkRefusal, _work_part
from foms.services.production import part_access
from foms.services.production.part_color import card_color
from foms.services.production.part_constants import (
    COLOR_LABEL_PARTS,
    PRODUCTION_PART_KEYS,
    VIEW_ONLY_PARTS,
    WORK_PART_KEYS,
)
from foms.services.production.part_progress import INSPECT_PREREQ_PARTS
from foms.services.production_home_read_model import PRODUCTION_HOME_STEP_DEFS
from foms.services.production.steps import (
    PRODUCTION_WORK_STEP_KEYS,
    VIEW_ONLY_STEP_KEYS,
    production_steps_missing,
    set_production_step,
)

AT = "2026-12-10T01:00:00+00:00"


def test_view_only_is_edge_and_work_parts_are_the_other_three_in_order() -> None:
    assert set(VIEW_ONLY_PARTS) == set(VIEW_ONLY_STEP_KEYS) == {"edge"}
    assert WORK_PART_KEYS == PRODUCTION_WORK_STEP_KEYS == ("cut", "assemble", "inspect")
    assert "edge" in PRODUCTION_PART_KEYS  # 엣지 탭 · 엣지 파트 계정은 그대로
    assert INSPECT_PREREQ_PARTS == ("cut", "assemble")


def test_home_step_columns_have_no_edge() -> None:
    assert [key for key, _ in PRODUCTION_HOME_STEP_DEFS] == ["cut", "assemble", "inspect"]


def test_steps_missing_ignores_edge() -> None:
    sd: dict = {}
    for key in ("cut", "assemble", "inspect"):
        set_production_step(sd, key, True, by_name="반장", at_iso=AT)
    assert production_steps_missing(sd) == []  # 엣지를 안 켜도 다 끝남

    only_edge: dict = {}
    set_production_step(only_edge, "edge", True, by_name="반장", at_iso=AT)
    assert production_steps_missing(only_edge) == []  # 옛 엣지 칸만 켜진 주문 = 공정 칸을 안 쓴 주문


def test_nobody_writes_edge(monkeypatch) -> None:
    for mode in (part_access.VIEW_ADMIN, part_access.VIEW_SUB):
        monkeypatch.setattr(part_access, "part_view_mode", lambda _u, m=mode: m)
        assert "edge" not in part_access.writable_parts(SimpleNamespace())
    monkeypatch.setattr(part_access, "part_view_mode", lambda _u: part_access.VIEW_PART)
    monkeypatch.setattr(part_access, "part_account_parts", lambda _u: ("edge", "assemble"))
    assert part_access.writable_parts(SimpleNamespace()) == ("assemble",)


def test_mark_api_refuses_edge_with_view_only_code() -> None:
    try:
        _work_part("edge")
    except MarkRefusal as refusal:
        assert (refusal.status, refusal.code) == (403, PART_VIEW_ONLY)
    else:  # pragma: no cover
        raise AssertionError("엣지 쓰기가 막히지 않았다")
    assert _work_part("cut") == "cut"


def test_color_label_on_cut_and_edge_only() -> None:
    assert COLOR_LABEL_PARTS == ("cut", "edge")
    sd = {"items": [{"product_name": "장", "color": "포그 그레이"}]}
    entry = {"key": "a.png", "item_uids": ["idx:0"]}
    assert card_color(sd, entry, "", "cut")["text"] == card_color(sd, entry, "", "edge")["text"]
    assert card_color(sd, entry, "", "assemble") is None
    assert card_color(sd, entry, "", "inspect") is None
