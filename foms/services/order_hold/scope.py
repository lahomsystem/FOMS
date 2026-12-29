"""보류가 주문 전체인지 일부 제품인지 가른다. 주문 문서만 읽는다.

단계를 읽는 코드가 이 파일을 부르므로, 여기서는 주문의 다른 코드를 부르지 않는다.
"""

from __future__ import annotations

from typing import Any

from foms.services.datetime_kst import now_utc_naive

ALL, SOME, NONE = "all", "some", "none"
ON_HOLD = "ON_HOLD"


def read_hold_doc(sd: Any) -> dict[str, Any]:
    """걸려 있는 보류. 보류하지 않았으면 빈 dict 다."""
    workflow = sd.get("workflow") if isinstance(sd, dict) else None
    hold = workflow.get("hold") if isinstance(workflow, dict) else None
    return hold if isinstance(hold, dict) and hold.get("active") else {}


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
