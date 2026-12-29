"""보류가 주문 전체인지 일부 제품인지 가른다. 주문 문서만 읽는다.

단계를 읽는 코드가 이 파일을 부르므로, 여기서는 주문의 다른 코드를 부르지 않는다.
"""

from __future__ import annotations

from typing import Any

from foms.services.datetime_kst import now_utc_naive
from foms.services.feature_flags import env_bool

ALL, SOME, NONE = "all", "some", "none"
ON_HOLD = "ON_HOLD"
_OPEN_AS = ("RECEIVED", "IN_PROGRESS")


def enabled() -> bool:
    """스위치 ``FOMS_ORDER_HOLD`` 를 켰는지. 기본은 꺼짐이다."""
    return env_bool("FOMS_ORDER_HOLD", False)


def keeps_as_text(as_status: str) -> bool:
    """전체를 보류해도 ``order.status`` 에 AS 글을 남기는지.

    출고 · 생산의 AS 목록은 이 글로 주문을 찾는다. 보류로 덮으면 방문할 날이 잡힌 AS 가 목록에서 사라진다.
    """
    return enabled() and as_status in _OPEN_AS


def read_hold_doc(sd: Any) -> dict[str, Any]:
    """걸려 있는 보류. 보류하지 않았으면 빈 dict 다."""
    workflow = sd.get("workflow") if isinstance(sd, dict) else None
    hold = workflow.get("hold") if isinstance(workflow, dict) else None
    return hold if isinstance(hold, dict) and hold.get("active") else {}


def factory_badge(sd: Any) -> dict[str, Any]:
    """공장 화면에 켜져 있는 보류(``production.hold``). 꺼져 있으면 빈 dict 다."""
    production = sd.get("production") if isinstance(sd, dict) else None
    badge = production.get("hold") if isinstance(production, dict) else None
    return badge if isinstance(badge, dict) and badge.get("active") else {}


def held_uids(sd: Any) -> list[str]:
    """멈춘 제품의 uid. 주문 전체를 보류했거나 보류하지 않았으면 빈 목록이다."""
    uids = read_hold_doc(sd).get("items")
    return [uid for uid in uids if isinstance(uid, str)] if isinstance(uids, list) else []


def hold_scope(sd: Any, status: Any = None) -> str:
    """주문 전체를 보류했으면 ``all``, 일부 제품이면 ``some``, 보류하지 않았으면 ``none``.

    ``status`` 에 ``order.status`` 를 주면, 상태 글만 보류인 옛 주문도 전체 보류로 본다.
    """
    if held_uids(sd):
        return SOME
    return ALL if read_hold_doc(sd) or status == ON_HOLD else NONE


def with_badge(sd: dict[str, Any], status: Any) -> dict[str, Any]:
    """공장 화면의 보류만 켜져 있는 옛 주문이면, 그 까닭을 주문 보류처럼 읽을 수 있게 바꾼 사본. 그 밖에는 받은 문서 그대로다."""
    badge = factory_badge(sd)
    if not badge or hold_scope(sd, status) != NONE:
        return sd
    workflow = sd.get("workflow")
    return {**sd, "workflow": {**(workflow if isinstance(workflow, dict) else {}), "hold": {**badge, "held_at": badge.get("at")}}}


def status_text(order: Any) -> Any:
    """보류하기 전의 ``order.status``. 보류하지 않았거나 적어 둔 것이 없으면 지금 값 그대로다.

    주문 전체를 보류하면 ``order.status`` 가 ``ON_HOLD`` 로 덮인다. AS 나 출고 상태가 그 글에만 있는 옛 주문도 있어
    보류할 때 원래 글을 적어 둔다.
    """
    status = getattr(order, "status", None)
    before = read_hold_doc(getattr(order, "structured_data", None)).get("status_before")
    return before if status == ON_HOLD and before else status


def drop_gone_items(sd: dict[str, Any]) -> None:
    """취소했거나 지운 제품을 보류 목록에서 뺀다. 멈춘 제품이 하나도 안 남으면 보류를 끝낸다.

    ``sd`` 는 부르는 쪽이 고치는 중인 사본이다. 일부 보류만 다루므로 ``order.status`` 와 생산 배지는 바뀌지 않는다.
    """
    held = held_uids(sd)
    if not held:
        return
    alive = {item.get("uid") for item in sd.get("items") or []
             if isinstance(item, dict) and not isinstance(item.get("cancel"), dict)}
    left = [uid for uid in held if uid in alive]
    if not left:
        sd["workflow"]["hold"] = {"active": False, "released_at": now_utc_naive().isoformat()}
    elif left != held:
        sd["workflow"]["hold"]["items"] = left
