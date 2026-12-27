"""주문 하나를 고치는 주소들이 함께 쓰는 문지기와 저장. 저장(commit)과 되감기는 여기서 한다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, NamedTuple, TypeVar

from flask import jsonify, request
from flask.typing import ResponseReturnValue
from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.confirm_partial import PartialConfirmError
from foms.areas.drawing_confirm.service.remove_one import DrawingRemoveError
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.core.auth import current_user
from foms.core.order_doc import RevisionError, execute_order_mutation
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import Order, User

logger = logging.getLogger(__name__)

Saved = TypeVar("Saved")


class WriteAsked(NamedTuple):
    """어느 주문을 누가 고치는가. 앞의 두 값은 요청 머리글에서 읽는다."""

    versions: dict[int, int] | None  # 화면이 보고 있던 판 번호. 없으면 견주지 않는다
    repeat_key: str | None  # 같은 요청을 두 번 저장하지 않으려고 화면이 붙인 열쇠
    order_id: int
    user_id: int
    policy_id: str


def allowed_user(policy_id: str) -> User | Refusal:
    """이 일을 해도 되는 로그인한 사람. 안 되면 거절하는 답을 준다."""
    user = current_user()
    if user is None:
        return Refusal("로그인이 필요해요.", 401)
    decision = evaluate_policy(POLICY_REGISTRY[policy_id], user)
    if not decision.allowed:
        return Refusal(decision.reason, decision.status, decision.code)
    return user


def read_write_headers(order_id: int, user: User, policy_id: str) -> WriteAsked:
    """요청 머리글에서 판 번호와 열쇠를 읽는다."""
    version = (request.headers.get("If-Match") or "").strip().strip('"')
    return WriteAsked(
        versions={order_id: int(version)} if version.isdigit() else None,
        repeat_key=(request.headers.get("Idempotency-Key") or "").strip() or None,
        order_id=order_id, user_id=user.id, policy_id=policy_id)


def save_order_write(
    db: Session, asked: WriteAsked, hashes: tuple[str, str], write: Callable[[Session, Order], Saved], *, failed: str,
) -> Saved | Refusal | None:
    """주문을 잠그고 ``write`` 를 한 번 부른 뒤 저장한다. 하나라도 어긋나면 모두 되감는다.

    Args:
        db: DB 세션.
        asked: 어느 주문을 누가 고치는가.
        hashes: 무엇에 대한 요청인지와 요청 내용을 줄인 값.
        write: 잠근 주문을 고치는 일.
        failed: 뜻밖의 오류가 났을 때 보여 줄 글.
    Returns:
        ``write`` 가 준 값, 또는 거절하는 답. 같은 열쇠로 이미 저장한 요청이면 ``write`` 를 부르지 않고 ``None`` 이다.
    """
    done: list[Saved] = []

    def mutate(session: Session, locked: list[Order]) -> dict[int, list[str]]:
        """잠근 주문을 고치고, 다시 읽어야 할 화면을 알려 준다."""
        done.append(write(session, locked[0]))
        return {locked[0].id: [f"ORDER_DETAIL:{locked[0].id}", "ORDERS_INDEX"]}

    scope_hash, request_hash = hashes
    try:
        execute_order_mutation(
            db, actor_user_id=asked.user_id, policy_id=asked.policy_id, order_ids=[asked.order_id],
            expected_versions=asked.versions, idempotency_key=asked.repeat_key,
            scope_hash=scope_hash, request_hash=request_hash, mutation=mutate)
        db.commit()
    except PartialConfirmError as exc:
        db.rollback()
        return Refusal(str(exc), 400, exc.code)
    except DrawingRemoveError as exc:
        db.rollback()
        return Refusal(str(exc), exc.status, exc.code)
    except RevisionError as exc:
        db.rollback()
        return Refusal(str(exc), exc.status_code, exc.error_code)
    except Exception as exc:
        db.rollback()
        logger.exception("[%s] order %s: %s", asked.policy_id, asked.order_id, exc)
        return Refusal(failed, 500)
    return done[0] if done else None


def refused(refusal: Refusal) -> ResponseReturnValue:
    """거절하는 답."""
    code = {} if refusal.code is None else {"code": refusal.code}
    return jsonify({"success": False, "data": None, "error": refusal.message, **code}), refusal.status


def saved_answer(data: dict[str, Any]) -> ResponseReturnValue:
    """저장했다는 답."""
    return jsonify({"success": True, "data": data, "error": None})
