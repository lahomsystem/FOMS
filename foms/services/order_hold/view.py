"""보류를 화면에 보일 모양으로 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.core.clock import get_today_kst
from foms.core.order_doc import read_doc
from foms.services.order_hold.access import can_change_hold, is_owned_by_partner
from foms.services.order_hold.dates import DATE_BY_OFFICE, can_set_date, may_move_date, why_not_clear
from foms.services.order_hold.items import held_lines
from foms.services.order_hold.owners import owner_choices
from foms.services.order_hold.reasons import (
    PARTNER_REASONS,
    SALES,
    STAFF_REASONS,
    STAGE_NAMES,
    can_hold,
    partner_stage,
    stage_of,
    stage_team,
)
from foms.services.order_hold.scope import NONE, hold_scope, with_badge
from foms.services.order_hold.settle import Actor
from foms.services.order_hold.shown import HEAD_OFFICE, show_hold
from foms.services.orders.construction_schedule import first_order_date
from foms.services.orders.item_construction_done import item_lines
from foms.services.orders.team_labels import TEAM_LABELS
from models import Order

DEFAULT_WAIT = datetime.timedelta(days=7)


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
    sd, is_partner = with_badge(read_doc(order.structured_data), order.status), actor.is_partner
    hold = show_hold(sd, order.status, order.partner_org_id if is_partner else None)
    owners = owner_choices(db, order, is_partner)
    is_allowed = is_owned_by_partner(sd, order.partner_org_id) if is_partner else can_change_hold(actor.user)
    can_start = hold is None and can_hold(order, is_partner) and (is_partner or is_allowed)
    stage, may_date = stage_of(order), may_move_date(actor.user, is_partner)
    why_not = "시공일은 본사에서 바꿉니다." if is_partner else why_not_clear(order) if may_date else DATE_BY_OFFICE
    team = HEAD_OFFICE["name"] if is_partner else TEAM_LABELS[stage_team(order)] if stage else ""
    return {
        **show_order(order), "version": order.mutation_version, "stage_team": team,
        "stage": stage or "", "stage_name": partner_stage(order) if is_partner else STAGE_NAMES.get(stage or "", "완료"),
        "hold": hold, "can_hold": can_start, "can_change": hold is not None and is_allowed,
        "reasons": _reasons(order, owners, is_partner), "owners": owners, "items": _items(sd, order.status),
        "check_date": (get_today_kst() + DEFAULT_WAIT).isoformat(),
        "construction": {"date": first_order_date(sd), "can_clear": not why_not, "why_not_clear": why_not,
                         "can_set": may_date and can_set_date(order)},
    }
