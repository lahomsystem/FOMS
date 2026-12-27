"""생산 첫 화면 줄에 자재 칸을 단다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from foms.areas.production_base.service import materials
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.home_scope import production_home_mine_only

#: 자재 칸을 그리는 탭. PC 는 찾기 탭에도 그린다.
_TABS = ("date",)


def user_may_use(user: Any) -> bool:
    """자재 칸과 창을 쓸 수 있는 사람인지. 자재 API 가 거절하는 프리랜서 · 협력사 계정에는 눌러도 막히는 칸을 보이지 않는다."""
    return (materials.enabled() and bool(user) and getattr(user, "partner_org_id", None) is None
            and can_view_production_home(user) and not production_home_mine_only(user))


def wants_cells(tab: str, pc_view: bool, user: Any = None) -> bool:
    """이 응답이 자재 칸을 그리는지."""
    return user_may_use(user) and (tab in _TABS or (pc_view and tab == "all"))


def attach_material_cells(db: Any, rows: list[dict[str, Any]], *, tab: str, pc_view: bool, user: Any = None) -> None:
    """화면 줄마다 ``row['mat']`` 를 단다. 실측 전 줄(``home_pre``)은 뺀다. 자재 칸을 안 그리는 탭이나 사람이면 쿼리 없이 끝난다."""
    if not wants_cells(tab, pc_view, user):
        return
    shown = [row for row in rows if row.get("id") and not row.get("home_pre")]
    if not shown:
        return
    found = materials.material_progress_by_order(
        db, [SimpleNamespace(id=row["id"], structured_data=row.get("structured_data") or {}) for row in shown],
        days={int(row["id"]): {group.day: list(group.keys) for group in row["date_groups"]} for row in shown if row.get("date_groups")})
    for row in shown:
        cell = found.get(int(row["id"]))
        row["mat"] = cell if cell and cell["total"] else None


def day_cell(cell: dict[str, Any] | None, day: str) -> dict[str, Any] | None:
    """날짜를 나눈 줄의 자재 칸 — 그 날 몫에 ``day`` 를 더한 값. 그 날 도면이 없으면 None, 날마다의 값이 없으면 받은 그대로."""
    if not cell or "days" not in cell:
        return cell
    mine = cell["days"].get(day)
    return {**mine, "day": day} if mine and mine["total"] else None


def material_cell(db: Any, order: Any, user: Any = None) -> dict[str, Any] | None:
    """주문 하나의 자재 칸 값(PC 공정 칸을 다시 그릴 때). 쓸 수 없는 사람이면 None."""
    if not user_may_use(user):
        return None
    cell = materials.material_progress_by_order(db, [order]).get(int(order.id))
    return cell if cell and cell["total"] else None
