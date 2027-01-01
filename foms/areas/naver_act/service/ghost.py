"""네이버 결제가 모두 취소됐는데 남아 있는 주문을 휴지통에 보내거나 다시 결제 표시를 켜고 끈다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.ghost_orders import find_ghost_orders
from foms.areas.naver.service.repay_marks import (
    clear_repay_expected,
    clear_repay_settled,
    read_repay_expected,
    set_repay_expected,
    set_repay_settled,
)
from foms.areas.naver_act.service.saving import Refused, saving
from foms.core.auth import log_access
from foms.core.order_doc import lock_order_row
from foms.services.orders.soft_delete import soft_delete_order
from models import Order, User

__all__ = ["discard_ghost", "ghost_to_discard", "mark_repay_expected", "mark_repay_settled"]


def _listed_ghost(db: Session, order_id: int) -> dict[str, Any]:
    """'결제가 전부 취소된 주문' 목록에서 그 주문의 줄을 찾는다. 없으면 받지 않는다.

    아무 주문이나 받으면 이 주소로 어떤 주문이든 지우거나 고칠 수 있게 된다. 그 일은 주문 화면의 몫이고
    권한 규칙도 다르다.
    """
    ghosts = find_ghost_orders(db, limit=1000)
    target = next((row for row in ghosts["rows"] if row["order_id"] == int(order_id)), None)
    if target is None:
        raise Refused("이 주문은 '네이버 결제가 전부 취소된 주문' 목록에 없습니다.")
    return target


def ghost_to_discard(db: Session, order_id: int) -> dict[str, Any]:
    """휴지통에 보내도 되는 주문인지 보고, 되면 목록의 그 줄을 돌려준다.

    취소가 확정되기 전에 보내면, 네이버가 취소를 거절했을 때 살아 있어야 할 주문이 휴지통에 있게 된다.
    ``can_discard`` 에도 같은 판정이 들어 있지만, 목록 셈이 바뀌어도 열리지 않게 여기서 한 번 더 막는다.

    Raises:
        Refused: 목록에 없거나, 취소가 확정되지 않았거나, 다시 결제를 기다리거나, 다른 까닭으로 막혔을 때(400).
    """
    target = _listed_ghost(db, order_id)
    if target.get("claim_phase") != "done":
        raise Refused("네이버가 아직 취소를 확정하지 않았습니다.")
    if target.get("repay_expected"):
        raise Refused("재결제 예정으로 표시돼 있습니다 — 표시를 풀고 다시 누르세요.")
    if not target["can_discard"]:
        raise Refused(f"{target['discard_block']} — 재결제로 정리하세요.")
    return target


def _check_late_stage(target: dict[str, Any], note: str, is_admin: bool) -> None:
    """접수를 지난 주문은 관리자가 사유를 적어야 한다. 화면도 같은 조건으로 사유 칸을 띄운다."""
    if not target.get("discard_needs_reason"):
        return
    if not is_admin:
        raise Refused(f"{target['status_label']} 단계라 이력이 붙어 있습니다 — "
                      "관리자만 사유를 적고 접을 수 있습니다.", 403)
    if not note:
        raise Refused("왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 "
                      "실측·도면 기록이 함께 화면에서 사라집니다.")


def discard_ghost(db: Session, target: dict[str, Any], *, order_id: int, note: str,
                  user_id: int | None, is_admin: bool) -> dict[str, Any]:
    """주문을 휴지통에 보낸다. 휴지통에서 되살릴 수 있다.

    Args:
        target: :func:`ghost_to_discard` 가 돌려준 줄.
        note: 사람이 적은 사유. 접수 단계면 비어 있어도 된다.

    Raises:
        Refused: 접수를 지난 주문인데 관리자가 아니거나(403) 사유가 없을 때, 저장하지 못했을 때(400).
    """
    _check_late_stage(target, note, is_admin)
    reason = "네이버 결제 전부 취소 — 워크벤치에서 정리"
    if note:
        reason = f"{reason} ({note})"
    with saving(db, "[NAVER] 유령 주문 취소 처리 실패 order=%s: %s", order_id):
        soft_delete_order(db, order_id=int(order_id), actor_user_id=int(user_id or 0), reason=reason)
    log_access(
        f"네이버 유령 주문 취소 처리 (order {order_id}, 결제 전부 취소)",
        user_id,
        action="NAVER_INGEST_GHOST_DISCARD",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id),
                "naver_order_nos": target["naver_order_nos"],
                "naver_amount_total": target["naver_amount_total"],
                "stage": target["status"],
                "discard_note": note},
    )
    return {"order_id": int(order_id), "discarded": True}


def _order_to_mark(db: Session, order_id: int) -> Order:
    """표시를 고칠 주문을 잠그고 읽는다. 다른 사람이 저장하는 중이면 끝나기를 기다린다."""
    order = lock_order_row(db, int(order_id))
    if order is None:
        raise Refused("주문을 찾을 수 없습니다.")
    return order


def _actor(db: Session, user_id: int | None, username: str | None) -> dict[str, Any]:
    """표시에 남길 사람. 화면에 그대로 보이므로 이름을 먼저 쓰고, 없을 때만 로그인 아이디를 쓴다."""
    user = db.get(User, int(user_id or 0))
    return {"actor_user_id": int(user_id or 0),
            "actor_name": str(getattr(user, "name", "") or username or "")}


def mark_repay_expected(db: Session, order_id: int, *, expected: bool, note: str,
                        user_id: int | None, username: str | None) -> dict[str, Any]:
    """손님이 다시 결제하기로 한 주문에 표시를 켜거나 끈다. 켜져 있는 동안에는 휴지통에 보낼 수 없다.

    켤 때만 목록에 있는 주문인지 본다. 끌 때도 보면, 취소가 거절돼 목록에서 빠진 주문은 표시를 끌 길이
    없어진다. 취소가 확정되기 전에도 켤 수 있다.

    Raises:
        Refused: 목록에 없거나 주문이 없을 때(400).
    """
    if expected:
        _listed_ghost(db, order_id)
    order = _order_to_mark(db, order_id)
    mark = None
    if expected:
        mark = set_repay_expected(order, **_actor(db, user_id, username), note=note)
    else:
        clear_repay_expected(order)
    db.commit()
    log_access(
        f"네이버 유령 주문 재결제 예정 {'표시' if expected else '해제'} (order {order_id})",
        user_id,
        action="NAVER_INGEST_GHOST_REPAY_EXPECTED",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id), "expected": expected, "note": note},
    )
    return {"order_id": int(order_id), "repay_expected": mark}


def mark_repay_settled(db: Session, order_id: int, *, settled: bool, note: str,
                       user_id: int | None, username: str | None) -> dict[str, Any]:
    """네이버 밖에서 돈을 받은 주문을 '받음'으로 끝내거나 되돌린다.

    회사 계좌로 받은 돈은 네이버에 나타나지 않아 '재결제 예정' 표시가 저절로 풀리지 않는다. 그래서 사람이
    어떻게 받았는지 적고 끝낸다. 되돌릴 때는 막지 않는다.

    Raises:
        Refused: 주문이 없거나, 끝내려는데 '재결제 예정' 표시나 적은 글이 없을 때(400).
    """
    order = _order_to_mark(db, order_id)
    mark = None
    if settled:
        if not read_repay_expected(order):
            raise Refused("재결제 예정으로 표시된 주문만 받음 처리할 수 있습니다.")
        if not note:
            raise Refused("어떻게 받았는지 한 줄 적어 주세요 (예: 10-01 계좌 입금, 입금자 이름).")
        mark = set_repay_settled(order, **_actor(db, user_id, username), note=note)
    else:
        clear_repay_settled(order)
    db.commit()
    log_access(
        f"네이버 유령 주문 재결제 {'받음 처리' if settled else '받음 되돌리기'} (order {order_id})",
        user_id,
        action="NAVER_INGEST_GHOST_REPAY_SETTLED",
        target_type="order", target_id=int(order_id),
        detail={"order_id": int(order_id), "settled": settled, "note": note},
    )
    return {"order_id": int(order_id), "repay_settled": mark}
