"""보류를 화면에 보일 모양으로 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.core.clock import get_today_kst
from foms.core.order_doc import read_doc
from foms.services.datetime_kst import format_datetime_kst
from foms.services.order_hold.access import is_owned_by_partner, staff_can_change
from foms.services.order_hold.dates import can_set_date, why_not_clear
from foms.services.order_hold.items import held_lines, names_of
from foms.services.order_hold.owners import HEAD_OFFICE, owner_choices
from foms.services.order_hold.reasons import (
    PARTNER_REASONS,
    SALES,
    STAFF_REASONS,
    STAGE_NAMES,
    STAGE_TEAMS,
    TEAM_NAMES,
    can_hold,
    partner_stage,
    stage_of,
)
from foms.services.order_hold.scope import NONE, SOME, hold_scope, read_hold_doc
from foms.services.order_hold.settle import Actor
from foms.services.orders.construction_schedule import first_order_date
from foms.services.orders.item_construction_done import item_lines
from models import Order

DEFAULT_WAIT = datetime.timedelta(days=7)


def _days_held(held_on: str) -> int:
    return (get_today_kst() - datetime.date.fromisoformat(held_on)).days if held_on else 0


def show_hold(sd: dict[str, Any], status: Any, partner_org_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    """지금 보류. 보류하지 않았으면 None 이다. 이미 읽은 주문만 쓰고 조회하지 않아 목록에서도 부른다.

    ``partner_org_id`` 를 주면 그 협력사에 보일 모양이다. 직원 메모를 싣지 않고, 다른 담당은 '본사'로 바꾼다.
    """
    scope, hold = hold_scope(sd, status), read_hold_doc(sd)
    if scope == NONE:
        return None
    held_on = format_datetime_kst(hold.get("held_at"), "%Y-%m-%d") or "" if hold.get("held_at") else ""
    check_date = hold.get("check_date") or ""
    shown = {
        "scope": scope, "reason": hold.get("reason") or "", "owner": hold.get("owner"), "check_date": check_date,
        "is_overdue": bool(check_date) and check_date < get_today_kst().isoformat(),
        "held_on": held_on, "days": _days_held(held_on), "stage": hold.get("stage") or "",
        "items": names_of(held_lines(sd, status)) if scope == SOME else [],
        "was_construction_date": hold.get("was_construction_date") or "",
    }
    if partner_org_id is None:
        return {**shown, "by_side": hold.get("by_side") or "staff", "memo": hold.get("memo") or "",
                "partner_memo": hold.get("partner_memo") or ""}
    owner = hold["owner"] if is_owned_by_partner(sd, partner_org_id) else HEAD_OFFICE
    return {**shown, "owner": owner, "memo": hold.get("partner_memo") or ""}


def show_order(order: Order) -> dict[str, Any]:
    """창 제목 아래에 보일 주문. 고객 이름과 취소하지 않은 제품 이름이다."""
    names = [line.name for line in item_lines(read_doc(order.structured_data))]
    return {"order_id": order.id, "customer_name": order.customer_name or "", "product": ", ".join(names) or order.product or ""}


def _reasons(order: Order, owners: list[dict[str, Any]], is_partner: bool) -> list[dict[str, Any]]:
    """고를 까닭과, 까닭마다 먼저 골라 둘 확인 담당."""
    if is_partner:
        texts = PARTNER_REASONS.get(partner_stage(order), ())
        return [{"text": text, "owner": owners[0], "clears_date": False} for text in texts]
    by_team = {owner["id"]: owner for owner in owners if owner["kind"] == "team"}
    seller = by_team.get(SALES) or next(owner for owner in owners if owner["kind"] != "team")
    return [{"text": reason.text, "owner": by_team.get(reason.team, seller), "clears_date": reason.clears_date}
            for reason in STAFF_REASONS.get(stage_of(order) or "", ())]


def _items(sd: dict[str, Any], status: Any) -> list[dict[str, Any]]:
    held = {line.ref for line in held_lines(sd, status)} if hold_scope(sd, status) != NONE else set()
    return [{"ref": line.ref, "name": line.name, "held": line.ref in held,
             "construction_date": line.dates[0] if line.dates else ""} for line in item_lines(sd)]


def show_dialog(db: Any, order: Order, actor: Actor) -> dict[str, Any]:
    """보류 창 · 더 기다리기 창 · 보류 풀기 창이 읽는 값."""
    sd, is_partner = read_doc(order.structured_data), actor.is_partner
    hold = show_hold(sd, order.status, order.partner_org_id if is_partner else None)
    owners = owner_choices(db, order, is_partner)
    is_allowed = is_owned_by_partner(sd, order.partner_org_id) if is_partner else staff_can_change(actor.user)
    can_start = hold is None and can_hold(order, is_partner) and (is_partner or is_allowed)
    stage, why_not = stage_of(order), "시공일은 본사에서 바꿉니다." if is_partner else why_not_clear(order)
    team = HEAD_OFFICE["name"] if is_partner else TEAM_NAMES[STAGE_TEAMS[stage]] if stage else ""
    return {
        **show_order(order), "version": order.mutation_version, "stage_team": team,
        "stage": stage or "", "stage_name": partner_stage(order) if is_partner else STAGE_NAMES.get(stage or "", "완료"),
        "hold": hold, "can_hold": can_start, "can_change": hold is not None and is_allowed,
        "reasons": _reasons(order, owners, is_partner), "owners": owners, "items": _items(sd, order.status),
        "check_date": (get_today_kst() + DEFAULT_WAIT).isoformat(),
        "construction": {"date": first_order_date(sd), "can_clear": not why_not, "why_not_clear": why_not,
                         "can_set": can_set_date(order)},
    }
