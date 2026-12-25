"""승인 한 번을 처리한다."""

import datetime

from flask import jsonify
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_quest.service.approve_steps import (
    _COMMAND_REQUIRED_STAGES,
    _MEASURE_DONE_FIELD,
    _advance_after_approve,
    _already_transitioned_into,
    _approved_next_stage_name,
    _audit_quest,
    _complete_cs_after_approve,
    _complete_quest_record,
    _finalize_handed_alert,
    _handed_alert_rows,
    _mark_measure_done_after_approve,
    _record_assignee_approval,
    _record_team_approval,
    _transition_error_response,
)
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE, create_quest_from_template, get_stage
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.error_logging import log_handled_exception
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.confirm_drawing_gate import confirm_exit_block, normalize_stage_code
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.quest_approve_authz import (
    approval_slot_team as _approval_slot_team,
    authorize_quest_approve as _authorize_quest_approve,
)
from foms.services.orders.quest_transition_service import find_stage_quest_for_approve, stage_advance_target
from foms.services.orders.revision import RevisionError, lock_order_row
from foms.services.orders.team_labels import team_label
from foms.web.auth import log_access
from models import User


def approve_quest_from_payload(order_id, payload, user_id, username, *, idempotency_header=None):
    """팀별/담당자 Quest 승인 (권한 게이트 + 승인 기록). 상태 전이는 STATE-QUEST-01 하류.

    지금 길(:func:`api_order_quest_approve`)과 승인 대기 실행기(``foms/api/erp_action_runners.py``)가 같은
    본체를 부른다(설계서 2026-11-14-foms-graft 3.12). 떼어 낼 때 바꾼 것은 요청 본문 · 세션 사용자 번호 ·
    세션 아이디 · ``Idempotency-Key`` 머리글을 인자로 받은 것뿐이다 — 판정 · 순서 · 글 · 로그 · 커밋 자리는
    그대로다. 로그인 · 역할(장식자)과 앞 문지기(주문 정책 가드)는 부르는 쪽 몫이다.

    Args:
        order_id: 대상 주문 번호.
        payload: 요청 본문 dict(``team`` · ``emergency_override`` · ``admin_override`` …).
        user_id: 승인하는 사용자 번호(지금 길은 ``session['user_id']``).
        username: 승인하는 사람 아이디(지금 길은 ``session['username']`` — ``approved_by_name`` 등에 남는다).
        idempotency_header: ``Idempotency-Key`` 머리글 값(없으면 본문 ``idempotency_key`` 만 본다).

    Returns:
        Flask 답(지금 길이 그대로 돌려준다).
    """
    try:
        db = get_db()
        # 첫 조회부터 행 잠금 — 판정(도면 게이트 포함)·승인 기록·전이가 모두 같은 잠금 아래다.
        # 잠그기 전에 읽은 sd 로 판정하면 승인 도중 커밋된 수정요청(RETURNED)을 덮는다(2a-2).
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        team = (payload.get('team') or '').strip()
        emergency_override = payload.get('emergency_override', False)
        override_reason = payload.get('override_reason', '').strip()

        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        actor_team = normalize_team(user.team)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        # admin_override(업무 게이트 축)와 emergency_override(권한 소유 축)는 서로 독립이다.
        admin_err = admin_override_error(user, payload)
        if admin_err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=admin_err[0].get_json().get('code'),
                route='quest.api_order_quest_approve', user=user)
            return admin_err
        admin_override = resolve_admin_override(user, payload)
        # 승격 전 초안: 승인 기록부터 초안 sd 에 쓰므로 전이 백스톱만으로는 늦다(draft_guard).
        # 관리자 뚫기로도 못 넘는다 — 저장(승격)이 먼저다.
        if is_unpromoted_draft(order):
            return jsonify(draft_not_promoted_body(order_id)), 409
        punched: list = []

        sd = order.structured_data or {}
        current_stage_code = get_stage(sd)

        if not current_stage_code:
            return jsonify({'success': False, 'message': '현재 단계가 없습니다.'}), 400
        # DRAWING 단독 승인은 전용 경로(도면 전달·수령확정)로만 — command-required 거부.
        # 관리자가 admin_override 를 켜면 이 게이트만 건너뛴다. 하류 전이가 409 를 내면
        # 그대로 돌려준다(그 계층에는 override 를 넘기지 않는다).
        if current_stage_code in _COMMAND_REQUIRED_STAGES:
            if admin_override is None:
                return jsonify({
                    'success': False,
                    'code': 'COMMAND_REQUIRED',
                    'message': (
                        f'{STAGE_LABELS.get(current_stage_code, current_stage_code)} 단계는 '
                        f'단독 퀘스트 승인이 아니라 전용 command로 진행해야 합니다.'
                    ),
                }), 409
            punched.append('COMMAND_REQUIRED')

        # 고객컨펌 → 생산 도면 게이트(C21·M3, 2a-2): 도면이 고객컨펌 완료(CONFIRMED)이 아니면
        # 일반 승인·재전이 모두 막는다. 단계값은 한글('고객컨펌')도 정규화해 본다. 관리자는
        # admin_override(사유)로만 뚫고, 그때만 전이 엔진 방어선을 waive 한다.
        current_stage_norm = normalize_stage_code(current_stage_code)
        drawing_block = confirm_exit_block(sd) if current_stage_norm == 'CONFIRM' else None
        if drawing_block is not None:
            if admin_override is None:
                return jsonify({
                    'success': False, 'code': drawing_block.code,
                    'message': drawing_block.reason, 'drawing_status': drawing_block.drawing_status,
                }), 409
            punched.append(drawing_block.code)
        drawing_gate_waived = 'DRAWING_STATUS' in punched

        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)

        # 같은 단계 quest 가 여럿이면 표시 SSOT 와 같은 규칙(활성 최신 → 완료 최신)으로 고른다.
        current_quest, quest_index = find_stage_quest_for_approve(sd, current_stage_name, current_stage_code)

        if not current_quest:
            # 전이 직후의 stale 재요청(연타·같은 키·옛 화면) 방어. 예: 고객 컨펌 최종 승인으로
            # stage 가 PRODUCTION 이 된 뒤 같은 버튼이 다시 오면 현 단계 quest 가 없어
            # 템플릿으로 PRODUCTION quest 를 만들고 무관한 팀 승인을 남겨 제작 완료 게이트를
            # 잠갔다(2026-09-20 CEO 판정 P1). 팀을 명시하지 않은 요청이고, 이미 종결된 quest 의
            # 다음 단계가 지금 단계면 그 요청은 이미 처리된 것이다.
            if not team and _already_transitioned_into(sd, current_stage_code):
                return jsonify({
                    'success': False,
                    'code': 'ALREADY_TRANSITIONED',
                    'message': (
                        f'이미 {STAGE_LABELS.get(current_stage_code, current_stage_code)} '
                        f'단계로 넘어간 주문입니다. 화면을 새로고침하세요.'
                    ),
                }), 409
            owner_person = username or ''
            current_quest = create_quest_from_template(current_stage_name, owner_person, sd)
            if not current_quest:
                return jsonify({'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}), 400
            if not sd.get("quests"):
                sd["quests"] = []
            sd["quests"].append(current_quest)
            quest_index = len(sd["quests"]) - 1

        # ── 권한 게이트 (AUTH-QUEST-01): 권한만 판정. 상태 전이·기록은 하지 않는다. ──
        allowed, deny_status, deny_msg = _authorize_quest_approve(
            db, user, order, current_stage_code, current_quest,
            emergency_override=emergency_override, override_reason=override_reason,
        )
        if not allowed:
            return jsonify({'success': False, 'message': deny_msg}), deny_status

        # 고객컨펌 → 생산: 최종 도면을 다 올려야 넘긴다(2026-12-15). 권한 판정 뒤에 둬서
        # 넘길 권한이 없는 사람(영업 등)은 지금처럼 403 을 받는다. 관리자는 사유로만 뚫는다.
        final_block = final_drawing_block(order, sd=sd, stage=current_stage_norm)
        if final_block is not None:
            if admin_override is None:
                return jsonify({
                    'success': False, 'code': final_block.code,
                    'message': final_block.reason, 'drawing_status': final_block.drawing_status,
                }), 409
            punched.append(final_block.code)
            drawing_gate_waived = True

        username = username or ''
        now = datetime.datetime.now()

        # ── 재전이: 강제 단계 변경(regress)으로 되돌아온 뒤 완료 quest 가 그대로 남아 있으면
        # 승인 기록(assignee_approval·team_approvals·completed_at)은 손대지 않고 전이만 다시 건다.
        # 예전엔 이 경로가 승인 기록을 actor 로 덮어쓰고 가짜 QUEST_APPROVAL_CHANGED 를 남겼다
        # (2026-09-20 스테이징 #4382). 다음 단계가 없는 COMPLETED(PRODUCTION/CS 등)는 대상이 아니다.
        # 활성 quest 가 있으면 그 quest 를 잡아 정상 승인 경로를 탄다(2026-09-20 리뷰 P2).
        quest_done = str(current_quest.get('status', 'OPEN')).upper() == 'COMPLETED'
        # CS 는 _STAGE_ADVANCE 밖이지만 완료 quest 인데 CS 에 남은 주문(CS-AUTO-COMPLETE-01 전
        # 승인분·보류로 막혔던 건)을 같은 버튼으로 최종 완료까지 다시 보낸다.
        if quest_done and current_stage_code == 'CS':
            _audit_quest(order, 'QUEST_APPROVED', user_id, note='재전이',
                         extra={'team': team, 'retransition': True})
            completed, blocked, failed = _complete_cs_after_approve(
                db, order, user, user_id, payload, idempotency_header)
            if failed is not None:
                return failed
            db.commit()
            from foms.services.common.dashboard_cache import invalidate_all_dashboard_slice_caches

            invalidate_all_dashboard_slice_caches()
            return jsonify({
                'success': True,
                'quest': current_quest,
                'all_approved': True,
                'missing_teams': [],
                'auto_transitioned': completed,
                'retransitioned': True,
                'completion_blocked': blocked,
                'next_stage': CODE_TO_STAGE_NAME.get('COMPLETED', 'COMPLETED') if completed else None,
            })

        is_retransition = (
            quest_done
            and stage_advance_target(current_stage_code) is not None
        )
        if is_retransition:
            _audit_quest(order, 'QUEST_APPROVED', user_id, note='재전이',
                         extra={'team': team, 'retransition': True})
            try:
                transition_result = _advance_after_approve(
                    db, order, user_id, payload, idempotency_header,
                    f'{current_stage_name} 재전이(완료 quest, 강제 단계 변경 뒤)', now, drawing_gate_waived,
                )
            except (TransitionError, RevisionError) as exc:
                db.rollback()
                return _transition_error_response(exc)
            if admin_override is not None and punched:
                record_admin_override_event(
                    db, order, override=admin_override, gates=punched,
                    route='quest.api_order_quest_approve', axis='QUEST',
                    from_value='', to_value='')
            handed_rows = _handed_alert_rows(db, order, current_stage_code, transition_result, user)
            db.commit()
            _finalize_handed_alert(db, handed_rows)
            # P1-2: 재전이는 transition_order → execute_order_mutation 이라 MUT-CACHE-01 리스너가
            # 커밋 직후 떠난/도착한 단계 family 를 비운다(도메인 탭 없는 단계가 끼면 broad).
            # 승인 기록은 건드리지 않으므로 여기서는 orders 만 여유로 비운다.
            from foms.services.common.dashboard_cache import (
                DASHBOARD_FAMILY_ORDERS,
                invalidate_dashboard_families,
            )

            invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
            next_code = order.erp_stage_code
            return jsonify({
                'success': True,
                'quest': current_quest,
                'all_approved': True,
                'missing_teams': [],
                'auto_transitioned': transition_result is not None and not transition_result.replayed,
                'retransitioned': True,
                'next_stage': CODE_TO_STAGE_NAME.get(next_code, next_code),
            })

        # 승인 슬롯 팀: actor 의 소속 팀이 아니라 **필수 팀 중 actor 가 자격을 갖는 팀**이다.
        # 완료 판정(check_quest_approvals_complete)이 필수 팀 이름으로 정확 일치만 보기 때문에,
        # 경리팀(ACCOUNTING)이 CS 필수 quest 를 승인하면 슬롯 키는 CS 여야 그 칸이 채워진다.
        # 실제로 누른 팀은 아래 슬롯 값의 by_team 에 원문 그대로 남긴다.
        effective_team = _approval_slot_team(
            db, user, order, current_stage_code, current_quest,
            payload_team=team, emergency_override=emergency_override,
        ) or actor_team

        approval_mode = current_quest.get("approval_mode", "team")

        if approval_mode == "assignee":
            is_complete, missing_teams = _record_assignee_approval(
                db, order, current_quest, user_id, username, now, current_stage_code,
                current_stage_name, current_stage_norm, emergency_override, override_reason)

        else:
            if not effective_team:
                return jsonify({'success': False, 'message': '팀이 지정되지 않았습니다.'}), 400

            is_complete, missing_teams = _record_team_approval(
                db, order, sd, user, user_id, username, now, current_quest, effective_team,
                current_stage_code, current_stage_name, current_stage_norm,
                emergency_override, override_reason)

        _complete_quest_record(
            sd, quest_index, current_quest, is_complete, current_stage_norm, username, now)

        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = now
        sync_erp_flat_columns(order, sd)
        _audit_quest(order, "QUEST_APPROVED", user_id, note=team, extra={"team": team})

        # 최종 승인 → stage 전이(STATE-QUEST-01). 라우트는 stage 를 직접 쓰지 않고 정본 서비스에
        # 위임한다. 승인 기록을 먼저 order 에 반영해 두어야 전이 엔진의 structured_data 스냅샷에
        # 승인이 포함된다(승인·전이가 한 tx·한 commit 에 원자적으로 남는다).
        # RECEIVED→MEASURE, MEASURE→DRAWING, CONFIRM→PRODUCTION 만 advance 하고 그 밖의 stage 는
        # None(no-op).
        auto_transitioned = False
        transition_result = None
        if is_complete:
            try:
                transition_result = _advance_after_approve(
                    db, order, user_id, payload, idempotency_header,
                    f'{current_stage_name} 최종 승인', now, drawing_gate_waived,
                )
            except (TransitionError, RevisionError) as exc:
                db.rollback()
                return _transition_error_response(exc)
            auto_transitioned = transition_result is not None and not transition_result.replayed

        # CS 최종 승인 = 최종 완료(CS-AUTO-COMPLETE-01). 완료 정본 서비스를 같은 tx 로 탄다.
        cs_completed = False
        completion_blocked = None
        if is_complete and current_stage_code == 'CS':
            cs_completed, completion_blocked, failed = _complete_cs_after_approve(
                db, order, user, user_id, payload, idempotency_header)
            if failed is not None:
                return failed
            auto_transitioned = auto_transitioned or cs_completed

        if admin_override is not None and punched:
            record_admin_override_event(
                db, order, override=admin_override, gates=punched,
                route='quest.api_order_quest_approve', axis='QUEST',
                from_value='', to_value='')

        # MEASURE→DRAWING 이 실제로 일어났으면 실측완료 표시도 같은 tx 에서 켠다.
        # 체크박스 경로와 **같은 공용 writer** 를 써서 원장 path·OrderEvent 타입이 갈라지지
        # 않게 한다(감사 화면이 한 축으로 읽는다). replay 는 side effect 가 없어야 하므로
        # auto_transitioned(=전이 발생, replay 아님)만 통과시킨다.
        checklist_change_set = _mark_measure_done_after_approve(
            db, order, user_id, auto_transitioned, current_stage_code)
        handed_rows = _handed_alert_rows(db, order, current_stage_code, transition_result, user)

        db.commit()
        _finalize_handed_alert(db, handed_rows)
        # P1-2: 승인 기록(quests·blueprint.customer_confirmed)은 7 family 캐시 DTO 에 없다 —
        # 승인 배지·고객확인 표시는 캐시 밖 행 DTO 가 만든다. 최종 승인이 단계를 옮기면 그 전이는
        # transition_order → execute_order_mutation 이라 MUT-CACHE-01 리스너가 떠난/도착한 단계
        # family 를 비우고(실측→도면이면 실측완료 체크도 떠난 실측 family 로 함께 비워진다),
        # 도메인 탭 없는 단계가 끼면 broad 로 비운다. 그래서 여기서는 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        if checklist_change_set:
            # 원장과 같은 change_set 으로 묶어야 관리자 감사 화면이 조인한다(AUDIT-GAP-01).
            checklist_audit_context = order_audit_context(order)
            log_access(
                describe_field_change(
                    order_id=order.id, field=_MEASURE_DONE_FIELD,
                    before=False, after=True, has_before=True, **checklist_audit_context,
                ),
                user_id,
                action="ORDER_CHECKLIST_UPDATED", target_type="order", target_id=order.id,
                detail={"field": _MEASURE_DONE_FIELD, "before": False, "after": True,
                        "change_set": checklist_change_set, **checklist_audit_context},
            )

        next_stage_for_response = None
        if is_complete:
            next_stage_for_response = _approved_next_stage_name(
                order, current_stage_name, transition_result, cs_completed)

        return jsonify({
            'success': True,
            'quest': current_quest,
            'all_approved': is_complete,
            'missing_teams': missing_teams,
            'missing_team_labels': [team_label(t) for t in missing_teams],
            'auto_transitioned': auto_transitioned,
            'retransitioned': False,
            'completion_blocked': completion_blocked,
            'next_stage': next_stage_for_response,
        })
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500
