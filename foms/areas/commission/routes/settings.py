"""수수료 받는 사람과 요율을 정하는 주소. 보기는 회계팀과 관리자, 고치기는 관리자만 한다."""

from __future__ import annotations

import logging
from typing import Any

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.commission.routes.access import SAVE_FAILED, accounting_user, fail, ok, signed_in_user
from foms.areas.commission.service.freelancers import settings_state
from foms.core.db import get_db
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.auth.freelancer_designation import apply_designation_side_effects, disconnect_realtime
from foms.services.sales_commission.links import resync_freelancer_links
from foms.services.sales_commission.settings import FreelancerSettingsError, add_rate, save_freelancer
from models import SecurityLog

logger = logging.getLogger(__name__)


def _admin():
    user, denied = signed_in_user()
    if denied:
        return None, denied
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role != "ADMIN" or getattr(user, "partner_org_id", None) is not None:
        return None, fail(403, "관리자만 고칠 수 있어요.")
    return user, None


def _body() -> dict[str, Any]:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def api_list_freelancers():
    """설정 한 덩어리(읽기만)."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    data = settings_state(db)
    db.rollback()
    return ok(data)


def api_save_freelancer():
    """프리랜서 추가 · 고치기 — 감사 한 줄(바뀐 칸 이름만)."""
    actor, denied = _admin()
    if denied:
        return denied
    body = _body()
    actor_id = int(actor.id)
    db = get_db()
    try:
        version, config, changed = save_freelancer(db, body.get("user_id"), body, base_version=body.get("version"),
                                                   actor_user_id=actor_id)
        # 3단계 보기 범위: 맞출 이름 · 켜고 끔이 바뀌면 그 사람의 주문 연결을 같은 트랜잭션에서 다시 맞춘다(알림 없음).
        links = resync_freelancer_links(db, config.user_id)
        # 겹 5: 켜진 프리랜서면 옛 알림 숨김(연결을 다시 맞춘 뒤 — 남길 알림 판정이 새 연결을 본다).
        side = (apply_designation_side_effects(db, config.user_id, actor_id) if config.active
                else {"notifications_hidden": 0})
        db.add(SecurityLog(
            user_id=actor_id, action="SALES_FREELANCER_SAVED", target_type="user", target_id=config.user_id,
            message=f"프리랜서 설정 저장: {config.match_name}",
            detail={"user_id": config.user_id, "version": version, "changed": changed,
                    "links_added": links["added"], "links_removed": links["removed"], **side},
        ))
        db.commit()
    except FreelancerSettingsError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[SALES_FREELANCER] 설정 저장 실패 user=%s", body.get("user_id"))
        return fail(500, SAVE_FAILED)
    if config.active:
        invalidate_badge_cache_for_user_ids([config.user_id])  # 숨긴 알림이 종 숫자에 남지 않게
        disconnect_realtime(config.user_id)  # 열린 실시간 연결을 끊는다(다시 연결하면 개인 알림 방만)
    data = settings_state(db)
    db.rollback()
    return ok(data)


def api_add_rate(user_id: int):
    """요율 한 줄 더하기 — 감사 한 줄(적용 달만, 요율 숫자는 설정 이력에 남는다)."""
    actor, denied = _admin()
    if denied:
        return denied
    body = _body()
    actor_id = int(actor.id)
    db = get_db()
    try:
        version, config, rate = add_rate(db, user_id, body, base_version=body.get("version"), actor_user_id=actor_id)
        db.add(SecurityLog(
            user_id=actor_id, action="SALES_FREELANCER_RATE_ADDED", target_type="user", target_id=config.user_id,
            message=f"프리랜서 요율 추가: {config.match_name} {rate.effective_month}부터",
            detail={"user_id": config.user_id, "version": version, "effective_month": rate.effective_month},
        ))
        db.commit()
    except FreelancerSettingsError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[SALES_FREELANCER] 요율 저장 실패 user=%s", user_id)
        return fail(500, SAVE_FAILED)
    data = settings_state(db)
    db.rollback()
    return ok(data)


NEW_VIEWS = {
    "sales_freelancers_admin_api.list_freelancers": api_list_freelancers,
    "sales_freelancers_admin_api.save_freelancer": api_save_freelancer,
    "sales_freelancers_admin_api.add_rate": api_add_rate,
}
