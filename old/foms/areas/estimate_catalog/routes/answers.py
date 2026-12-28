"""단가표 주소가 함께 쓰는 답과 기록. 답 모양은 주문 화면도 읽으므로 옛것 그대로 `{success, message}` 다."""
from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable

from flask import Response, jsonify, session

from foms.areas.estimate_catalog.service.refusal import CatalogRefusedError
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_action

logger = logging.getLogger("foms.api.wdcalculator.blueprint")
_KINDS = {
    "product": "제품", "category": "카테고리", "option": "옵션",
    "notes_category": "비고 카테고리", "notes_option": "비고 옵션", "spec_field_preset": "규격 프리셋",
}


def refused(message: str) -> Response:
    """고치지 않았다는 답."""
    return jsonify({"success": False, "message": message})


def saved(message: str, **extra: Any) -> Response:
    """고쳤다는 답."""
    return jsonify({"success": True, "message": message, **extra})


def catalog_change(view: Callable[..., Response]) -> Callable[..., Response]:
    """거절은 까닭을, 뜻밖의 오류는 기록을 남기고 200 으로 답한다. 화면이 `success` 만 보고 알림을 띄운다."""
    @wraps(view)
    def answered(*args: Any, **kwargs: Any) -> Response:
        try:
            return view(*args, **kwargs)
        except CatalogRefusedError as refusal:
            return refused(str(refusal))
        except Exception:
            logger.exception("WDC 설정/견적 요청 처리 실패")
            return refused("요청 처리 중 오류가 발생했습니다.")
    return answered


def record_change(kind: str, *, deleted: bool = False, item_id: Any = None, name: str | None = None) -> None:
    """누가 단가표를 고쳤는지 남긴다. 단가는 견적 금액으로 바로 이어진다. 값은 빼고 무엇을 고쳤는지만 적는다."""
    action = "CATALOG_ITEM_DELETED" if deleted else "CATALOG_ITEM_SAVED"
    log_access(
        describe_action(action, target_label=f"단가표 {_KINDS[kind]}", note=name),
        session.get("user_id"),
        action=action, target_type="wdc_catalog",
        target_id=item_id if isinstance(item_id, int) else None,
        detail={"kind": kind, "item_id": item_id, "name": name},
    )
