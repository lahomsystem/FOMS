"""견적 주소가 함께 쓰는 답과 기록."""
from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable

from flask import jsonify, request, session

from foms.areas.estimate.service.refusal import EstimateRefusedError, HiddenFromFreelancerError
from foms.core.auth import log_access
from foms.core.db import get_db, get_estimate_db
from foms.services.audit_message_display import describe_action

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


def answered(failed: str, message: str = "요청 처리 중 오류가 발생했습니다.") -> Callable[..., Any]:
    """거절은 까닭을, 뜻밖의 오류는 `failed` 를 기록하고 `message` 를 200 으로 답한다. 화면이 `success` 만 본다."""
    def wrap(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return view(*args, **kwargs)
            except HiddenFromFreelancerError as refusal:
                text = str(refusal)
                return jsonify({"success": False, "data": None, "error": text, "message": text}), 404
            except EstimateRefusedError as refusal:
                return jsonify({"success": False, "message": str(refusal)})
            except Exception:
                logger.exception("%s path=%s", failed, request.path)
                get_estimate_db().rollback()
                get_db().rollback()
                return jsonify({"success": False, "message": message})
        return run
    return wrap


def record(action: str, label: str, *, target: tuple[str, int], detail: dict[str, Any], note: str | None = None) -> None:
    """누가 견적을 고쳤는지 남긴다. 부르면 그때까지 쓴 것이 저장되므로 견적을 저장한 뒤에 부른다."""
    target_type, target_id = target
    log_access(describe_action(action, target_label=label, note=note), session.get("user_id"),
               action=action, target_type=target_type, target_id=target_id, detail=detail)
