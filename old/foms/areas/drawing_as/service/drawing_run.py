"""AS 도면 명령 하나를 잠근 주문 위에서 돌리고 저장한다."""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from typing import Any, NamedTuple

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_as.service.drawing import ASDrawingError, round_no, round_view, transfer_round
from foms.areas.drawing_as.service.drawing_notify import enqueue_as_drawing_push, notify_as_drawing
from foms.areas.drawing_as.service.drawing_steps import actor_of, clear_boards, now_text, request_hashes, write_audit
from foms.areas.drawing_base.service.notice_target import drawing_notice_target
from foms.core.db import get_db
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.orders.manager_names import order_manager_label
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order

logger = logging.getLogger(__name__)

#: 중복 방지 영수증에 적는 정책 이름(권한을 가릴 때는 쓰지 않는다).
RECEIPT_POLICY_ID = "AS_DRAWING"


class Refusal(NamedTuple):
    """저장하지 못한 까닭. 화면에 보일 글 · HTTP 상태 · 화면이 가르는 값."""

    message: str
    status: int
    code: str | None = None


def run_command(order_id: int, user: Any, command: str, body: dict,
                apply: Callable[[Any, Order, dict], dict], *,
                if_match: str | None, idempotency_key: str | None) -> tuple[dict | None, Refusal | None]:
    """잠근 행 위에서 ``apply(sess, order, sd)`` 를 돌리고 감사 1행과 함께 commit 한다.

    Args:
        if_match: ``If-Match`` 헤더 글자 그대로. 숫자가 아니면 버전을 견주지 않는다.
        idempotency_key: ``Idempotency-Key`` 헤더 글자 그대로.

    Returns:
        ``(결과 dict, None)`` 또는 ``(None, 거절)``.
    """
    version = (if_match or "").strip().strip('"')
    expected = {order_id: int(version)} if version.isdigit() else None
    scope_hash, request_hash = request_hashes(command, order_id, body)
    captured: dict = {}

    def _mutate(sess: Any, locked: list[Order]) -> dict:
        order = locked[0]
        sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
        result = apply(sess, order, sd)
        captured["notices"] = result.pop("_notices", None) or []   # 감사 기록에 싣지 않는다
        captured["result"] = result
        order.structured_data = sd
        flag_modified(order, "structured_data")
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    db = get_db()
    try:
        outcome = execute_order_mutation(
            db, actor_user_id=user.id, policy_id=RECEIPT_POLICY_ID, order_ids=[order_id],
            expected_versions=expected, idempotency_key=(idempotency_key or "").strip() or None,
            scope_hash=scope_hash, request_hash=request_hash, mutation=_mutate,
        )
        write_audit(db, order_id, user, command, body, captured.get("result") or {})
        db.commit()
    except (ASDrawingError, RevisionError) as exc:
        db.rollback()
        return None, _refusal(exc)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌린 뒤 거절로 바꾼다
        db.rollback()
        logger.exception("[AS_DRAWING] %s order %s: %s", command, order_id, exc)
        return None, Refusal("AS 도면을 저장하지 못했어요.", 500)
    clear_boards(order_id)
    enqueue_as_drawing_push(db, captured.get("notices"))
    # AS 도면 칸은 주문 폼이 못 바꾸므로(SERVER_LOCKED_KEYS) 화면이 번호를 이어받아도 되돌려지지 않는다.
    return {**(captured.get("result") or {}), **outcome.version_step()}, None


def _refusal(exc: ASDrawingError | RevisionError) -> Refusal:
    """규칙 위반과 버전 충돌을 거절로 바꾼다."""
    if isinstance(exc, ASDrawingError):
        return Refusal(str(exc), exc.status, exc.code)
    return Refusal(str(exc), exc.status_code, exc.error_code)


def run_transfer(order_id: int, user: Any, note: str = "", *, if_match: str | None,
                 idempotency_key: str | None) -> tuple[dict | None, Refusal | None]:
    """이번 차수 AS 시트 대기함 그림과 올린 파일을 보낸다. 권한은 부르는 쪽이 판정한다.

    Returns:
        ``(결과 dict, None)`` 또는 ``(None, 거절)``.
    """
    note = str(note or "").strip()[:500]
    actor_id, actor_name = actor_of(user)

    def _apply(sess: Any, locked_order: Order, sd: dict) -> dict:
        out = transfer_round(sd, actor_id=actor_id, actor_name=actor_name, now_iso=now_text(), note=note)
        rnd = out["round"]
        locked_order.structured_data = sd  # 알림 본문이 최신 값을 읽게
        # 영업 쪽 수신은 도면 전달 알림과 같은 규칙(담당 영업 본인 · 자체 상표는 CS · 협력사는 CS).
        sales_target = drawing_notice_target(sess, order_manager_label(sd), partner=is_partner_sd(sd),
                                             order_id=order_id)
        notices = notify_as_drawing(sess, locked_order, "transfer", round_no=round_no(sd, rnd), actor=user,
                                    text=note, sales_target=sales_target)
        return {"round": round_view(sd, rnd), "sent": len(out["files"]), "replaced": out["replaced"],
                "_notices": notices}

    return run_command(order_id, user, "transfer", {"note": note}, _apply,
                       if_match=if_match, idempotency_key=idempotency_key)
