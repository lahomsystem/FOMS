"""도면 마법사의 주소."""

import logging
from typing import Optional

from flask import jsonify, request, session

from foms.areas.drawing_wizard.queries.common import _load_order
from foms.areas.drawing_wizard.queries.part_memory import save_items
from foms.areas.drawing_wizard.queries.presets import WIZ_PRESET_POLICY_ID, current_presets_version
from foms.areas.drawing_wizard.routes.state import _MSG_FORBIDDEN, _MSG_NOT_FOUND
from foms.areas.drawing_wizard.service import part_memory
from foms.areas.drawing_wizard.service.bom_rules import (
    BOM_RULES_POLICY_ID,
    BomRulesError,
    load_bom_rules,
    update_bom_rules,
)
from foms.areas.drawing_wizard.service.bom_rules import (
    DEFAULT_RULES as BOM_DEFAULT_RULES,
)
from foms.areas.drawing_wizard.service.common import _can_save_wizard
from foms.areas.drawing_wizard.service.presets import WizardPresetError, load_wizard_presets, update_wizard_presets
from foms.areas.drawing_wizard.service.validate import _PART_HEAD_RE, _PART_LABELS
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy

logger = logging.getLogger(__name__)


def _preset_if_match(data: dict) -> Optional[int]:
    """If-Match 헤더 또는 body ``settings_version`` 에서 정수 version 을 읽는다(형식 오류=None)."""
    raw = (request.headers.get('If-Match') or '').strip().strip('"')
    if not raw and isinstance(data, dict) and data.get('settings_version') is not None:
        raw = str(data.get('settings_version')).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@login_required
def api_get_drawing_wizard_presets():
    """도면팀 공유 사용자 프리셋 목록을 반환한다(주문 무관 전역).

    저장 시 optimistic lock 에 되보낼 ``version`` 을 동봉한다(저장 없으면 0).
    """
    try:
        db = get_db()
        presets = load_wizard_presets()
        return jsonify({
            'success': True,
            'data': {'presets': presets, 'version': current_presets_version(db)},
        })
    except Exception as e:
        logger.error("drawing-wizard presets GET failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@login_required
def api_post_drawing_wizard_presets():
    """도면팀 공유 사용자 프리셋을 저장한다(전역 SystemSetting, WIZ-PRESET-01).

    DRAWING team + Admin 정책(in-handler ``evaluate_policy``)만 저장할 수 있고, exact
    schema(``label``/``text`` 외 임의 필드 거부) + optimistic lock(If-Match/version) +
    idempotency + SecurityLog audit 를 한 transaction 에 적용한다. version 불일치는 409
    (silent global overwrite 차단). Order 는 건드리지 않는다.

    Body: ``{presets, settings_version?}``. optional 헤더 ``If-Match``·``Idempotency-Key``.
    """
    current_user = get_user_by_id(session.get('user_id'))
    decision = evaluate_policy(POLICY_REGISTRY[WIZ_PRESET_POLICY_ID], current_user)
    if not decision.allowed:
        return jsonify({
            'success': False, 'data': None,
            'error': decision.reason, 'message': decision.reason, 'code': decision.code,
        }), decision.status

    data = request.get_json(silent=True) or {}
    if_match = _preset_if_match(data)
    idempotency_key = (request.headers.get('Idempotency-Key') or '').strip() or None

    db = get_db()
    try:
        result = update_wizard_presets(
            db,
            actor_user_id=getattr(current_user, 'id', None),
            payload=data.get('presets'),
            if_match_version=if_match,
            idempotency_key=idempotency_key,
        )
        db.commit()
    except WizardPresetError as err:
        db.rollback()
        payload = {
            'success': False, 'data': None, 'error': str(err),
            'message': str(err), 'code': err.error_code,
        }
        current = getattr(err, 'current_version', None)
        if current is not None:
            payload['current_version'] = current
        return jsonify(payload), err.status_code
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard presets POST failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500

    return jsonify({
        'success': True,
        'data': {
            'presets': result.presets,
            'version': result.version,
            'mutation_receipt': result.receipt_id,
        },
    })


@login_required
def api_get_drawing_wizard_bom_rules():
    """자재표 계산 규칙 숫자(주문 무관 전역)와 기본값·고치기 권한을 반환한다(설계서 §3.6).

    ``version`` 은 저장 때 If-Match 로 되보낸다(저장 없으면 0, 판 이름 ``d1``).
    """
    try:
        db = get_db()
        current_user = get_user_by_id(session.get('user_id'))
        can_edit = evaluate_policy(POLICY_REGISTRY[BOM_RULES_POLICY_ID], current_user).allowed
        data = dict(load_bom_rules(db), defaults=BOM_DEFAULT_RULES, can_edit=can_edit)
        return jsonify({'success': True, 'data': data, 'error': None})
    except Exception as e:
        logger.error("drawing-wizard bom-rules GET failed: %s", e, exc_info=True)
        msg = '계산 규칙을 불러오지 못했습니다.'
        return jsonify({'success': False, 'data': None, 'error': msg, 'message': msg}), 500


@login_required
def api_post_drawing_wizard_bom_rules():
    """자재표 계산 규칙 숫자를 저장한다(전역 SystemSetting, 도면팀·관리자, 설계서 §3.6).

    Body: ``{rules, settings_version?}`` · optional 헤더 ``If-Match``. 형식 위반 400 ·
    version 누락 428 · 불일치 409(현재 version 동봉) · SecurityLog 감사. Order 는 건드리지 않는다.
    """
    current_user = get_user_by_id(session.get('user_id'))
    decision = evaluate_policy(POLICY_REGISTRY[BOM_RULES_POLICY_ID], current_user)
    if not decision.allowed:
        return jsonify({
            'success': False, 'data': None,
            'error': decision.reason, 'message': decision.reason, 'code': decision.code,
        }), decision.status

    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    db = get_db()
    try:
        result = update_bom_rules(
            db,
            actor_user_id=getattr(current_user, 'id', None),
            payload=data.get('rules'),
            if_match_version=_preset_if_match(data),
        )
        db.commit()
    except BomRulesError as err:
        db.rollback()
        payload = {
            'success': False, 'data': None, 'error': str(err),
            'message': str(err), 'code': err.error_code,
        }
        current = getattr(err, 'current_version', None)
        if current is not None:
            payload['current_version'] = current
        return jsonify(payload), err.status_code
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard bom-rules POST failed: %s", e, exc_info=True)
        msg = '계산 규칙을 저장하지 못했습니다.'
        return jsonify({'success': False, 'data': None, 'error': msg, 'message': msg}), 500

    return jsonify({'success': True, 'data': dict(result, defaults=BOM_DEFAULT_RULES), 'error': None})


# --------------------------------------------------------------------------- #
# 그림 종류 기억(실시간 학습) — 설계 정본 docs/plans/2026-10-26-drawing-part-memory-spec.md
# --------------------------------------------------------------------------- #
_PART_MEMORY_MAX_BODY = 128 * 1024


def _part_memory_guard(order_id: int):
    """주문·권한·몸 크기 확인 → (db, current_user, policy, data) 또는 (None, 응답)."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return None, (jsonify({'success': False, 'data': None, 'error': _MSG_NOT_FOUND,
                               'message': _MSG_NOT_FOUND}), 404)
    current_user = get_user_by_id(session.get('user_id'))
    if not _can_save_wizard(current_user, order):
        return None, (jsonify({'success': False, 'data': None, 'error': _MSG_FORBIDDEN,
                               'message': _MSG_FORBIDDEN}), 403)
    if (request.content_length or 0) > _PART_MEMORY_MAX_BODY:
        msg = '한 번에 보낼 수 있는 크기를 넘었습니다.'
        return None, (jsonify({'success': False, 'data': None, 'error': msg, 'message': msg}), 413)
    data = request.get_json(silent=True)
    return (db, current_user, part_memory.load_policy(db), data if isinstance(data, dict) else {}), None


@login_required
def api_post_drawing_wizard_part_memory(order_id):
    """그림 종류 기억 남기기 — 특징 숫자(float16 base64) · 이름표를 주문·그림 키마다 덮어쓴다(설계서 §3.2 · §3.7-1).

    Body ``{items: [{key, f?, fv?, label?, src?, ai?, conf?, head?}]}`` 최대 30줄. 응답 ``{saved, missing}``
    — missing 은 특징이 아직 없는 그림 키(브라우저가 모델이 있으면 특징만 다시 보낸다). 꺼져 있으면 ``enabled: false``.
    """
    ctx, error = _part_memory_guard(order_id)
    if error:
        return error
    db, current_user, policy, data = ctx
    if not policy['store']:
        return jsonify({'success': True, 'data': {'enabled': False, 'saved': 0, 'missing': []}, 'error': None})
    try:
        rows = part_memory.parse_items(order_id, data.get('items'), labels=_PART_LABELS, head_re=_PART_HEAD_RE)
        result = save_items(db, order_id, getattr(current_user, 'id', None), rows)
        db.commit()
    except part_memory.PartMemoryError as err:
        db.rollback()
        return jsonify({'success': False, 'data': None, 'error': str(err), 'message': str(err)}), 400
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard part-memory POST failed: %s", e, exc_info=True)
        msg = '그림 종류 기억을 남기지 못했습니다.'
        return jsonify({'success': False, 'data': None, 'error': msg, 'message': msg}), 500
    return jsonify({'success': True, 'data': dict(result, enabled=True), 'error': None})


@login_required
def api_post_drawing_wizard_part_memory_match(order_id):
    """그림 종류 기억 찾기(읽기만) — 새 그림이 따를 사람 종류(follow) · 같이 고칠 닮은 그림(spread).

    Body ``{mode: 'follow', items: [{id, f, fv, key?, ai?, conf?}]}`` → ``{items: {id: {label, sim, n, conflict, scope}|null}}``
    · ``{mode: 'spread', key, label, items: [{id, key, label}]}`` → ``{ids: [{id, sim}]}``. 꺼져 있으면 ``enabled: false``.
    """
    ctx, error = _part_memory_guard(order_id)
    if error:
        return error
    db, _current_user, policy, data = ctx
    mode = data.get('mode')
    if mode not in ('follow', 'spread') or not policy[mode]:
        return jsonify({'success': True, 'data': {'enabled': False}, 'error': None})
    try:
        if mode == 'follow':
            items = part_memory.parse_follow_items(data.get('items'), labels=_PART_LABELS)
            result = {'enabled': True, 'items': part_memory.follow(db, order_id, items, policy)}
        else:
            req = part_memory.parse_spread(order_id, data, labels=_PART_LABELS)
            result = {'enabled': True, 'ids': part_memory.spread(db, order_id, req, policy)}
    except part_memory.PartMemoryError as err:
        return jsonify({'success': False, 'data': None, 'error': str(err), 'message': str(err)}), 400
    except Exception as e:
        logger.error("drawing-wizard part-memory match failed: %s", e, exc_info=True)
        msg = '그림 종류 기억을 찾지 못했습니다.'
        return jsonify({'success': False, 'data': None, 'error': msg, 'message': msg}), 500
    return jsonify({'success': True, 'data': result, 'error': None})
