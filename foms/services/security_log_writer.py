"""감사 원장(``security_logs``)에 본 세션으로 한 줄 남기는 서비스 층 기록기.

규칙은 SAVEPOINT 로 감사 행만 되감기 · 실패는 로그만 남기기 · 대리 로그인 표시다. 서비스 층(워커 발송 등)은
``foms.web`` 을 import 할 수 없어(레이어 래칫) 기록 본문을 여기 둔다. ``foms.web.auth.log_access`` 는
서명과 설명글만 두고 이 함수를 그대로 부른다 — 규칙은 이 파일 한 곳에서만 고친다. 감사 시험
(test_audit_failure_scope)은 이 함수의 본문을 직접 읽어 지킨다.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import has_request_context, session

from db import get_db
from foms.services.audit_writer import normalize_security_detail
from foms.services.error_logging import log_handled_exception
from models import SecurityLog

logger = logging.getLogger(__name__)


def with_impersonator(detail: dict | None, user_id: object) -> dict | None:
    """대리 로그인 세션에서 대상 계정 이름으로 남기는 기록이면 원 관리자 id 를 붙인다.

    전환 중 한 일이 대상 계정으로만 남아 누가 했는지 알 수 없었다(SESSION-REVOKE-01).
    """
    if not has_request_context():
        return detail
    admin_id = session.get('impersonating_from')
    if not admin_id or user_id is None or str(user_id) != str(session.get('user_id')):
        return detail
    return {**(detail or {}), 'impersonated_by': admin_id}


def merge_audit_detail(additional_data: object, detail: dict | None) -> dict | None:
    """``additional_data`` 와 ``detail`` 을 하나의 감사 detail dict 으로 합친다.

    T8 이전에 버려지던 ``additional_data`` 를 살리는 지점이다. dict 이 아닌 값(레거시
    호출부가 문자열/리스트를 넘길 수 있다)은 ``additional_data`` 키에 그대로 담아
    정보를 잃지 않는다. 충돌 시 명시 인자인 ``detail`` 이 이긴다.

    :param additional_data: 레거시 부가 정보(dict 또는 임의 값, ``None`` 허용).
    :param detail: 호출부가 명시한 구조화 detail dict(``None`` 허용).
    :return: 병합 dict, 또는 담을 게 없으면 ``None``.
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
    """SecurityLog 1건을 본 세션에 기록한다(인자 뜻은 ``foms.web.auth.log_access`` 와 같다).

    감사 기록 실패는 원 요청을 죽이지 않는다 — 스택을 로그로 남기고 넘어간다.
    ``auto_commit=False`` 면 트랜잭션 주인은 호출자다.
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
        # 감사 실패의 사정거리를 감사 행 하나로 묶는다(SAVEPOINT). 예전에는 except 분기가
        # 호출자 세션을 통째로 rollback 해서, auto_commit=False 로 호출자 트랜잭션에 얹는
        # 자리(초안 등록 등)는 감사 한 줄이 실패하면 **방금 만든 주문까지 사라지고도**
        # 호출부가 그대로 commit·200 을 돌려줬다. 이제 되감기는 감사 행뿐이다.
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
        # 감사 기록 실패가 원 요청을 죽이면 안 된다(fail-open) — 단 스택까지 반드시 로그.
        logger.warning("[LOG ERROR] SecurityLog 기록 실패: action=%s", action_message, exc_info=True)
        # auto_commit=False 면 트랜잭션 주인은 호출자다 — 여기서 되감으면 남의 것을 죽인다.
        # 세션 자체가 깨져 savepoint 조차 못 연 경우는 호출자의 commit 이 시끄럽게 실패한다.
        # 조용히 빈 커밋을 하는 것보다 그쪽이 낫다.
        if auto_commit and session_db is not None:
            try:
                session_db.rollback()
            except Exception:
                log_handled_exception("security log rollback")
