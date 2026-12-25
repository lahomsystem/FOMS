"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from flask import request, session

from foms.areas.production_base.service.complete_order import complete_production
from foms.areas.production_base.service.part_access import (
    COMPLETE_LEAD_ONLY_MESSAGE,
    can_complete_order,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db


@login_required
@_production_steps_edit_required
@lead_or_admin_required(COMPLETE_LEAD_ONLY_MESSAGE, allow=can_complete_order)  # + 검수 파트 계정(도면 카드 "제작 완료할까요?" 길)
def api_production_complete(order_id):
    """제작 완료 (제작중/PRODUCTION → CONSTRUCTION), transition_order(PRODUCTION_COMPLETE) 경유.

    6단계 하드 게이트: 존재(404) → team 권한(데코레이터 403) → 제작중 stage(INVALID_STAGE 409)
    → 보류(HOLD_ACTIVE 409, release_hold 예외) → 현재 stage quest 완료(QUEST_INCOMPLETE 409)
    → **검수까지 끝남**(STEPS_INCOMPLETE 409 — 공정 4칸 재단 · 엣지 · 조립 · 검수가 모두 켜져야 한다.
    사용자 결정 2026-11-21 "검수까지 끝나기 전엔 막는다 — 서버도 막기, 모든 화면 같은 규칙").
    판정은 :func:`foms.services.production.part_progress.complete_ready` 하나 — 작업 시트 회색 단추와 같은 함수다
    (카드를 쓴 주문은 표시 줄로, 2026-11-23 §4-3).
    칸이 없는 옛 주문도 막힌다(4칸 모두 꺼짐). 비상구: 공정 칸 켜기(작업 시트 · 옆 시트 · 폰 공정 시트 · 첫 화면
    내 공정 탭), ADMIN ``admin_override``(사유) 로 이 게이트 뚫기, ADMIN/MANAGER 단계 강제 변경(이 규칙을 타지 않음).
    same-key 재요청은 전이/side-effect 없이 replay. 전이 후 same-tx 로 history·재제작 표식 해제·
    보류해제·PRODUCTION_COMPLETED event 보강·current run 종결(COMPLETED)을 반영한다. 불량 보고(defect)는
    완료 게이트가 아니다.
    """
    # 본문은 서비스 한 곳(foms/services/production/complete_order.complete_production — 공장 완료 API 와 같이 쓴다, 2026-11-23
    # §4-14). 게이트 순서: 존재 → 제작중 → 보류 → 승인 → 검수까지(판정 = complete_block_body 한 곳).
    body = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    return complete_production(get_db(), order_id, get_user_by_id(user_id), user_id, body, _idempotency_key(body),
                               audit=_audit_production, route="erp_orders_production.api_production_complete")
