"""누가 무엇을 했는지 보안 기록에 남긴다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import has_request_context, session

from foms.core.db import get_db
from foms.core.records.audit import normalize_security_detail
from foms.core.records.errors import log_handled_exception
from models import SecurityLog

logger = logging.getLogger("foms.services.security_log_writer")


def with_impersonator(detail: dict | None, user_id: object) -> dict | None:
    """관리자가 직원 계정으로 바꿔 들어가 한 일이면 그 관리자의 번호를 함께 남긴다."""
    if not has_request_context():
        return detail
    admin_id = session.get('impersonating_from')
    if not admin_id or user_id is None or str(user_id) != str(session.get('user_id')):
        return detail
    return {**(detail or {}), 'impersonated_by': admin_id}


def merge_audit_detail(additional_data: object, detail: dict | None) -> dict | None:
    """두 가지 덧붙임을 하나로 합친다. 같은 이름이 있으면 ``detail`` 을 따른다.

    ``additional_data`` 가 묶음이 아니면 버리지 않고 그 이름 아래에 그대로 담는다.
    """
    merged = {}
    if isinstance(additional_data, dict):
        merged.update(additional_data)
    elif additional_data is not None:
        merged['additional_data'] = additional_data
    if detail:
        merged.update(detail)
    return merged or None


def record_security_log(action_message: str, user_id: Optional[int] = None,
                        additional_data: Any = None, auto_commit: bool = True,
                        *, action: Optional[str] = None, target_type: Optional[str] = None,
                        target_id: Optional[int] = None, detail: Optional[dict] = None,
                        db: Any = None) -> None:
    """보안 기록 한 줄을 요청이 쓰는 DB 연결에 남긴다. 화면 코드가 부르는 ``log_access`` 가 이 함수다.

    기록하지 못해도 하던 일은 이어지고 까닭은 서버 로그에 남는다.
    ``auto_commit=False`` 면 저장을 확정하는 것은 부르는 쪽의 몫이다.
    DB 연결을 인자로 받아 쓰는 함수는 그 연결을 ``db`` 로 꼭 넘긴다. 넘기지 않으면 요청의 연결이 새로 붙고,
    요청이 끝날 때 그 연결이 닫히면서 부르는 쪽이 들고 있던 주문까지 더는 읽지 못한다.
    ``detail`` 에는 비밀번호와 손님 정보를 그대로 적지 않는다.
    """
    session_db = None
    try:
        session_db = db if db is not None else get_db()
        log = SecurityLog(
            user_id=user_id,
            message=action_message,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=normalize_security_detail(
                with_impersonator(merge_audit_detail(additional_data, detail), user_id)),
        )
        # 기록이 실패하면 기록 한 줄만 되돌린다. 부르는 쪽이 방금 만든 주문까지 사라지면 안 된다.
        savepoint = session_db.begin_nested()
        try:
            session_db.add(log)
            session_db.flush()
        except Exception:
            savepoint.rollback()
            raise
        savepoint.commit()
        if auto_commit:
            session_db.commit()
    except Exception:
        logger.warning("[LOG ERROR] SecurityLog 기록 실패: action=%s", action_message, exc_info=True)
        # auto_commit=False 면 부르는 쪽이 하던 일이 섞여 있어 여기서 되돌리지 않는다.
        if auto_commit and session_db is not None:
            try:
                session_db.rollback()
            except Exception:  # noqa: BLE001 — 되돌리기가 실패해도 하던 요청은 이어 가고 까닭만 로그에 남긴다
                log_handled_exception("security log rollback")
