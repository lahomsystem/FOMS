"""단계 할 일을 읽고 만들고 승인하는 주소."""

import copy
import datetime

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_quest.service.approve import approve_quest_from_payload
from foms.areas.order_quest.service.approve_steps import _audit_quest
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.erp_policy import (
    STAGE_LABELS,
    STAGE_NAME_TO_CODE,
    create_quest_from_template,
    get_quest_template_for_stage,
    get_stage,
)
from foms.services.error_logging import log_handled_exception
from foms.services.orders.quest_approve_authz import find_stage_quest as _find_stage_quest
from foms.services.orders.quest_approve_cta import display_quest_title
from models import Order, User


@login_required
def api_order_quest_get(order_id):
    """현재 단계의 Quest 조회"""
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        sd = order.structured_data or {}
        current_stage_code = get_stage(sd)  # 영문 코드 (예: 'RECEIVED')

        if not current_stage_code:
            return jsonify({'success': True, 'quest': None, 'stage': None})

        # 도면 단계는 퀘스트 승인 흐름을 사용하지 않음 (도면 전달/고객컨펌 완료 흐름으로 관리)
        if current_stage_code == 'DRAWING':
            return jsonify({
                'success': True,
                'quest': None,
                'stage': current_stage_code,
                'stage_label': STAGE_LABELS.get(current_stage_code, current_stage_code),
                'message': '도면 단계 퀘스트는 비활성화되었습니다.'
            })

        # 영문 코드를 한글 단계명으로 변환 (quest의 stage는 한글 단계명으로 저장될 수 있음)
        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)

        # 현재 단계의 quest 찾기 (한글 단계명 또는 영문 코드 모두 확인)
        quests = sd.get("quests") or []
        current_quest = None
        for q in quests:
            if isinstance(q, dict):
                quest_stage = q.get("stage")
                if quest_stage == current_stage_name or quest_stage == current_stage_code:
                    current_quest = q
                    break

        # quest가 없으면 템플릿에서 표시용으로 합성만 한다 (비영속).
        # GET은 순수 read — 저장/생성은 기존 mutation(POST/PUT) 경로에서만 수행한다.
        if not current_quest:
            quest_tpl = get_quest_template_for_stage(current_stage_code)
            if quest_tpl:
                owner_person = session.get('username') or ''
                current_quest = create_quest_from_template(current_stage_code, owner_person, sd)
        if current_quest:
            current_quest = {**current_quest, "title": display_quest_title(current_stage_code, current_quest.get("title"))}

        return jsonify({
            'success': True,
            'quest': current_quest,
            'stage': current_stage_code,
            'stage_label': STAGE_LABELS.get(current_stage_code, current_stage_code),
        })
    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_create(order_id):
    """Quest 생성 (현재 단계 기준)"""
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        stage = payload.get('stage') or get_stage(order.structured_data or {})

        if not stage:
            return jsonify({'success': False, 'message': '단계가 지정되지 않았습니다.'}), 400

        # 도면 단계는 퀘스트 생성 비활성화
        stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
        if stage_code == 'DRAWING':
            return jsonify({'success': False, 'message': '도면 단계 퀘스트는 비활성화되었습니다.'}), 400

        # 이미 해당 단계의 quest가 있는지 확인 — quest.stage 는 한글명('실측')으로도, 코드('MEASURE')로도
        # 저장돼 있어 별칭 두 가지를 모두 본다(정확 일치만 보면 한글 저장형이 있는데 하나 더 만든다).
        sd = copy.deepcopy(order.structured_data or {})
        if not sd.get("quests"):
            sd["quests"] = []

        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        stage_name = CODE_TO_STAGE_NAME.get(stage_code, stage_code)
        existing, _existing_index = _find_stage_quest(sd, stage_name, stage_code)

        if existing:
            return jsonify({'success': False, 'message': '이미 해당 단계의 Quest가 존재합니다.'}), 400

        # Quest 생성
        owner_person = payload.get('owner_person') or session.get('username') or ''
        new_quest = create_quest_from_template(stage, owner_person, sd)

        if not new_quest:
            return jsonify({'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}), 400

        sd["quests"].append(new_quest)
        # 프로젝트 규약(deepcopy → 수정 → 재대입 → flag_modified)을 따른다. 예전 버그는 로드된 dict 를
        # 제자리에서 고쳐 같은 객체를 재대입해 dirty 가 안 잡힌 것.
        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = datetime.datetime.now()
        _audit_quest(order, "QUEST_CREATED", session.get('user_id'), note=stage,
                     extra={"stage": stage, "owner": owner_person})
        db.commit()
        # P1-2: quest 생성은 structured_data.quests 에 한 줄을 더할 뿐 단계를 바꾸지 않는다.
        # quests 는 7 family 캐시 DTO 어디에도 없다(퀘스트 배지는 캐시 밖 행 DTO 가 만든다).
        # broad 대신 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'quest': new_quest})
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_approve(order_id):
    """팀별/담당자 Quest 승인 — 요청 본문 · 세션 사용자 · ``Idempotency-Key`` 머리글을 읽어 본체에 넘긴다.

    본체는 :func:`approve_quest_from_payload`(승인 대기 '단계 넘기기' 실행기와 같은 본체 — D206).
    """
    body, status = approve_quest_from_payload(
        order_id, request.get_json(silent=True) or {}, session.get('user_id'), session.get('username'),
        idempotency_header=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_update_status(order_id):
    """Quest 상태 수동 업데이트 (OPEN, IN_PROGRESS, COMPLETED)"""
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        status = payload.get('status')
        owner_person = payload.get('owner_person')
        reason = str(payload.get('reason') or '').strip()

        if status not in ['OPEN', 'IN_PROGRESS', 'COMPLETED']:
            return jsonify({'success': False, 'message': '유효하지 않은 상태입니다.'}), 400

        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        # 수동 COMPLETED 는 승인 없이 단계 게이트를 여는 행위라 관리자만, 사유 필수.
        if status == 'COMPLETED':
            role = (user.role or '').strip().upper()
            if role not in ('ADMIN', 'MANAGER'):
                return jsonify({
                    'success': False,
                    'code': 'ROLE_REQUIRED',
                    'message': '퀘스트 수동 완료는 관리자만 할 수 있습니다.',
                }), 403
            if not reason:
                return jsonify({
                    'success': False,
                    'code': 'REASON_REQUIRED',
                    'message': '사유를 입력하세요.',
                }), 400

        sd = copy.deepcopy(order.structured_data or {})
        current_stage_code = get_stage(sd)

        if not current_stage_code:
            return jsonify({'success': False, 'message': '현재 단계가 없습니다.'}), 400

        # quest.stage 는 한글명 또는 코드 — approve 라우트와 같은 별칭 매칭(정확 일치만 보면
        # '고객컨펌' 저장형을 stage CONFIRM 에서 못 찾아 404 였다).
        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)
        quest, quest_index = _find_stage_quest(sd, current_stage_name, current_stage_code)

        if not quest:
            return jsonify({'success': False, 'message': 'Quest를 찾을 수 없습니다.'}), 404

        now = datetime.datetime.now()
        new_q = dict(quest)
        new_q["status"] = status
        new_q["updated_at"] = now.isoformat()

        if owner_person:
            new_q["owner_person"] = owner_person

        if status == "COMPLETED":
            if not new_q.get("completed_at"):
                new_q["completed_at"] = now.isoformat()
            new_q["manual_status"] = {
                "status": status, "by": user_id, "at": now.isoformat(), "reason": reason,
            }

        quests = list(sd.get("quests") or [])
        quests[quest_index] = new_q
        sd["quests"] = quests
        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = now
        _audit_quest(order, "QUEST_STATUS_CHANGED", user_id, note=status,
                     extra={"status": status, "reason": reason})
        db.commit()
        # P1-2: 이 경로는 quests[i] 의 status·owner_person 만 바꾸고 단계는 그대로다(전이는
        # approve 라우트 몫). quests 는 7 family 캐시 DTO 에 없으므로 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'quest': new_q})
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500
