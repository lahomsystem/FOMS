"""PC 생산 첫 화면 줄 품목 칸의 제품별 공장 칩 글감(사장님 2026-12-07 "PC에선 1공장 2공장 구분이 안 되는데 제품마다 표시").

**순수 계산 · 쿼리 0** — 이미 읽은 행의 주문 JSON(품목 · 확정 도면 · 공장 표)만 쓴다. 2공장 그림이 켜진 화면(``scene_on`` 참)에서만 부른다 —
꺼진 화면은 행에 아무 칸도 안 생겨 바이트 그대로다.

행에 다는 칸 ``fac_items`` = ``[{"name": "슬라이딩 붙박이", "labels": ["1공장"]}, …]`` — 품목 칸 글(``v3_product_label``)과 같은 이름 · 같은 순서.

* 확정 도면 장이 모두 한 공장이면 연결이 없어도 모든 제품이 그 공장.
* 장이 두 공장에 걸리면 장의 ``item_uids`` (없으면 마법사 시트의 제품 번호)로 제품마다 공장을 찾는다. 한 제품이 두 공장 장에 걸리면 칩 둘.
  연결이 없는 제품은 칩 없음(``labels`` 빈 목록).
* 확정 도면이 없으면(도면 · 컨펌 기다림) 칸을 안 단다.
"""

from __future__ import annotations

from typing import Any, Iterable

from foms.services.orders.drawing_confirm_partial import file_item_uids, is_item_cancelled, item_ref
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.item_no_drawing import is_no_drawing
from foms.services.production.factory_constants import factory_label
from foms.services.production_dashboard_display import _production_product_label

#: 칩을 다는 줄 종류 — 만들 것 · 제작 완료(도면 · 컨펌 기다림 줄은 확정 도면이 없다).
_CHIP_VIEWS = ("prod", "done")


def item_factory_chips(sd: Any, refs: set[str] | None = None) -> list[dict[str, Any]] | None:
    """제품마다 공장 글(``"1공장"``) 목록 — 칩을 달 것이 없으면 None.

    Args:
        sd: 주문 ``structured_data``.
        refs: 날짜 나눔 줄이면 그 날 제품 열쇠(``item_ref``) — 그 제품만 싣는다(품목 칸 글이 그 날 제품만인 것과 같게).

    Returns:
        ``[{name, labels}]``(품목 칸 글과 같은 순서) 또는 None(확정 도면 없음 · 이름 있는 제품 없음).
    """
    sd = sd if isinstance(sd, dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    named = [(i, _production_product_label([it])) for i, it in enumerate(raw) if isinstance(it, dict) and not is_item_cancelled(it) and not is_no_drawing(it)]
    named = [(i, name) for i, name in named if name and (refs is None or item_ref(raw, i) in refs)]
    sheets = current_factories(sd)
    if not named or not sheets:
        return None
    factories = {f for _entry, f in sheets}
    by_ref: dict[str, set[int]] = {}
    if len(factories) > 1:
        for entry, factory in sheets:
            for uid in file_item_uids(sd, entry):
                by_ref.setdefault(uid, set()).add(factory)
    out = []
    for index, name in named:
        found = factories if len(factories) == 1 else by_ref.get(item_ref(raw, index), set())
        out.append({"name": name, "labels": [factory_label(f) for f in sorted(found)]})
    return out


def attach_item_factory_chips(rows: Iterable[dict[str, Any]]) -> None:
    """만들 것 · 제작 완료 행에 ``fac_items`` 를 단다(PC 에서 2공장 그림이 켜졌을 때만 부른다).

    Args:
        rows: 첫 화면 행(``home_view`` · ``structured_data`` 가 있다).
    """
    for row in rows:
        if row.get("home_view") not in _CHIP_VIEWS:
            continue
        chips = item_factory_chips(row.get("structured_data"))
        if chips:
            row["fac_items"] = chips


__all__ = ["attach_item_factory_chips", "item_factory_chips"]
