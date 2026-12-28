"""생산 홈 카드의 자재 칸 값 — 줄마다 ``row['mat']``(설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §5 · 시안 탭 ②).

* 스위치(``FOMS_PRODUCTION_MATERIALS``)가 꺼져 있으면 아무것도 읽지 않고 달지 않는다 — 칸이 없고 HTML 은 스위치 전과 바이트까지 같다.
* 켜져 있으면 화면에 나가는 줄의 주문을 모아 :func:`~foms.services.production.materials.material_progress_by_order` 를 **한 번** 부른다
  (쿼리 1번 — 장 수는 이미 읽은 행의 ``structured_data`` 로 센다).
* 날짜 나눔 주문은 날마다 값(``days``)도 같이 실어 두고, 날짜 줄 사본이 그 날 값으로 바꾼다(:func:`day_cell` — 사장님 2026-12-24).
* 칸 값 ``{"done", "total", "summary"}`` — 확정 도면이 없는 줄(N = 0)은 넣을 장이 없어 칸을 그리지 않는다(``mat`` = None).

칸 그리기는 ``templates/production/partials/materials_macros.html`` 의 ``mat_cell``(태블릿 날짜 줄 · PC 공정 칸이 같이 쓴다).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from foms.services.production import materials
from foms.services.production.home_access import can_view_production_home
from foms.services.production.home_scope import production_home_mine_only

#: 자재 칸을 그리는 탭 — 태블릿 · PC 날짜 탭(날 장 줄)과 PC 찾기 탭(PC 줄도 같은 공정 칸 매크로).
_TABS = ("date",)


def user_may_use(user: Any) -> bool:
    """이 사람에게 자재 칸 · 창을 붙이는지 — 스위치 켬 + 자재 API 문지기와 같은 판정(:func:`can_view_production_home`) +
    켜진 프리랜서 · 협력사 계정이 아님(그 사람들은 자재 API 를 못 쓰니 눌러도 막다른 길이다). 스위치가 꺼졌으면 사람은 보지 않는다."""
    return (materials.enabled() and bool(user) and getattr(user, "partner_org_id", None) is None
            and can_view_production_home(user) and not production_home_mine_only(user))


def wants_cells(tab: str, pc_view: bool, user: Any = None) -> bool:
    """이 응답이 자재 칸을 그리는지 — 쓰는 사람 + 날짜 탭(PC 는 찾기 탭도)."""
    return user_may_use(user) and (tab in _TABS or (pc_view and tab == "all"))


def attach_material_cells(db: Any, rows: list[dict[str, Any]], *, tab: str, pc_view: bool, user: Any = None) -> None:
    """화면 줄마다 ``row['mat']`` 를 단다(쿼리 1번). 스위치가 꺼졌거나 칸이 없는 탭이면 아무것도 안 한다(쿼리 0).

    Args:
        db: 세션.
        rows: 생산 홈 행(dict — ``id`` · ``structured_data``). 실측 전 줄(``home_pre``)은 빼고 센다.
        tab: 지금 탭.
        pc_view: PC 화면인지.
        user: 보는 사람(프리랜서 · 협력사 · 생산 화면을 못 보는 사람이면 칸을 달지 않는다).
    """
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
    """날짜 줄 사본의 자재 칸 값 — 그 날 몫 + ``day``. 그 날 도면이 없으면 None(칸 없음), 나눔 값이 없으면 받은 그대로."""
    if not cell or "days" not in cell:
        return cell
    mine = cell["days"].get(day)
    return {**mine, "day": day} if mine and mine["total"] else None


def material_cell(db: Any, order: Any, user: Any = None) -> dict[str, Any] | None:
    """주문 하나의 자재 칸 값(PC 공정 칸을 다시 그릴 때 — part_sheet API). 스위치가 꺼졌거나 쓰는 사람이 아니면 None(쿼리 0)."""
    if not user_may_use(user):
        return None
    cell = materials.material_progress_by_order(db, [order]).get(int(order.id))
    return cell if cell and cell["total"] else None


__all__ = ["attach_material_cells", "day_cell", "material_cell", "user_may_use", "wants_cells"]
