"""도면팀이 함께 쓰는 문구와 자재표 계산 규칙, 그림 종류 기억의 주소."""

import logging
from typing import Any, Optional

from flask import Response, jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.drawing_wizard.queries.common import load_order
from foms.areas.drawing_wizard.queries.part_memory import save_items
from foms.areas.drawing_wizard.queries.presets import WIZ_PRESET_POLICY_ID, current_presets_version
from foms.areas.drawing_wizard.routes.state import MSG_FORBIDDEN, MSG_NOT_FOUND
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
from foms.areas.drawing_wizard.service.common import can_save_wizard
from foms.areas.drawing_wizard.service.presets import WizardPresetError, load_wizard_presets, update_wizard_presets
from foms.areas.drawing_wizard.service.validate import PART_HEAD_RE, PART_LABELS
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import User

logger = logging.getLogger(__name__)

#: 주소가 주는 답과 상태 번호.
Answer = tuple[Response, int]


def _preset_if_match(data: dict) -> Optional[int]:
    """화면이 보고 있던 판 번호. ``If-Match`` 헤더나 ``settings_version`` 에서 읽고, 없거나 정수가 아니면 None."""
    raw = (request.headers.get('If-Match') or '').strip().strip('"')
    if not raw and isinstance(data, dict) and data.get('settings_version') is not None:
        raw = str(data.get('settings_version')).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _fail(message: str, status: int, **more: Any) -> Answer:
    """거절하거나 실패한 답. ``error`` 와 ``message`` 에 같은 글을 싣는다."""
    return jsonify({'success': False, 'data': None, 'error': message, 'message': message, **more}), status


def _setting_editor(policy_id: str) -> tuple[Any, Answer | None]:
    """``(지금 사용자, 거절 답)``. 이 설정을 고칠 수 있는 사람이면 거절 답은 None 이다."""
    user = get_user_by_id(session.get('user_id'))
    decision = evaluate_policy(POLICY_REGISTRY[policy_id], user)
    if decision.allowed:
        return user, None
    return user, _fail(decision.reason, decision.status, code=decision.code)


def _setting_refused(err: WizardPresetError | BomRulesError) -> Answer:
    """설정을 저장하지 못한 까닭. 다른 사람이 먼저 저장했으면 지금 판 번호도 싣는다."""
    current = getattr(err, 'current_version', None)
    more = {} if current is None else {'current_version': current}
    return _fail(str(err), err.status_code, code=err.error_code, **more)


@login_required
def api_get_drawing_wizard_presets() -> Response | Answer:
    """도면팀이 함께 쓰는 문구 목록을 준다. 주문과 상관없이 모두 같은 것을 본다.

    ``version`` 은 저장할 때 화면이 되돌려 보내는 판 번호다. 한 번도 저장하지 않았으면 0 이다.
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
        return jsonify({'success': False, 'message': '프리셋을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_post_drawing_wizard_presets() -> Response | Answer:
    """도면팀이 함께 쓰는 문구 목록을 저장한다. 도면팀과 관리자만 할 수 있다.

    화면은 ``{presets, settings_version?}`` 를 보내고, 판 번호는 ``If-Match`` 헤더로도 보낼 수 있다. 그 사이 다른 사람이
    저장했으면 덮어쓰지 않고 409 를 준다. ``Idempotency-Key`` 헤더가 같은 요청은 다시 와도 한 번만 저장한다.
    """
    current_user, refused = _setting_editor(WIZ_PRESET_POLICY_ID)
    if refused:
        return refused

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
        return _setting_refused(err)
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard presets POST failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': '프리셋을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500

    return jsonify({
        'success': True,
        'data': {
            'presets': result.presets,
            'version': result.version,
            'mutation_receipt': result.receipt_id,
        },
    })


@login_required
def api_get_drawing_wizard_bom_rules() -> Response | Answer:
    """자재표 계산 규칙의 숫자와 기본값, 고칠 수 있는 사람인지를 준다. 주문과 상관없이 모두 같은 것을 본다.

    ``version`` 은 저장할 때 화면이 되돌려 보내는 판 번호다. 한 번도 저장하지 않았으면 0 이다.
    """
    try:
        db = get_db()
        current_user = get_user_by_id(session.get('user_id'))
        can_edit = evaluate_policy(POLICY_REGISTRY[BOM_RULES_POLICY_ID], current_user).allowed
        data = dict(load_bom_rules(db), defaults=BOM_DEFAULT_RULES, can_edit=can_edit)
        return jsonify({'success': True, 'data': data, 'error': None})
    except Exception as e:
        logger.error("drawing-wizard bom-rules GET failed: %s", e, exc_info=True)
        return _fail('계산 규칙을 불러오지 못했습니다.', 500)


@login_required
def api_post_drawing_wizard_bom_rules() -> Response | Answer:
    """자재표 계산 규칙의 숫자를 저장한다. 도면팀과 관리자만 할 수 있다.

    화면은 ``{rules, settings_version?}`` 를 보내고, 판 번호는 ``If-Match`` 헤더로도 보낼 수 있다. 값이 틀리면 400,
    판 번호가 없으면 428, 그 사이 다른 사람이 저장했으면 지금 판 번호와 함께 409 를 준다.
    """
    current_user, refused = _setting_editor(BOM_RULES_POLICY_ID)
    if refused:
        return refused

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
        return _setting_refused(err)
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard bom-rules POST failed: %s", e, exc_info=True)
        return _fail('계산 규칙을 저장하지 못했습니다.', 500)

    return jsonify({'success': True, 'data': dict(result, defaults=BOM_DEFAULT_RULES), 'error': None})


#: 그림 종류 기억이 한 번에 받는 크기(바이트).
_PART_MEMORY_MAX_BODY = 128 * 1024


def _part_memory_guard(order_id: int) -> tuple[tuple[Session, User, dict, dict] | None, Answer | None]:
    """주문 · 권한 · 보낸 크기를 확인한다. ``((db, 지금 사용자, 설정, 보낸 값), None)`` 이나 ``(None, 거절 답)`` 을 준다."""
    db = get_db()
    order = load_order(db, order_id)
    if not order:
        return None, _fail(MSG_NOT_FOUND, 404)
    current_user = get_user_by_id(session.get('user_id'))
    if not can_save_wizard(current_user, order):
        return None, _fail(MSG_FORBIDDEN, 403)
    if (request.content_length or 0) > _PART_MEMORY_MAX_BODY:
        return None, _fail('한 번에 보낼 수 있는 크기를 넘었습니다.', 413)
    data = request.get_json(silent=True)
    return (db, current_user, part_memory.load_policy(db), data if isinstance(data, dict) else {}), None


@login_required
def api_post_drawing_wizard_part_memory(order_id: int) -> Response | Answer:
    """그림의 특징과 사람이 고른 종류를 그림마다 기억해 둔다. 같은 그림이면 덮어쓴다.

    화면은 ``{items: [{key, f?, fv?, label?, src?, ai?, conf?, head?}]}`` 를 30줄까지 보낸다. 답의 ``missing`` 은 아직 특징이 없는
    그림이라, 화면이 그 그림의 특징만 다시 보낸다. 기능이 꺼져 있으면 ``enabled: false`` 를 준다.
    """
    ctx, error = _part_memory_guard(order_id)
    if error:
        return error
    db, current_user, policy, data = ctx
    if not policy['store']:
        return jsonify({'success': True, 'data': {'enabled': False, 'saved': 0, 'missing': []}, 'error': None})
    try:
        rows = part_memory.parse_items(order_id, data.get('items'), labels=PART_LABELS, head_re=PART_HEAD_RE)
        result = save_items(db, order_id, getattr(current_user, 'id', None), rows)
        db.commit()
    except part_memory.PartMemoryError as err:
        db.rollback()
        return _fail(str(err), 400)
    except Exception as e:
        db.rollback()
        logger.error("drawing-wizard part-memory POST failed: %s", e, exc_info=True)
        return _fail('그림 종류 기억을 남기지 못했습니다.', 500)
    return jsonify({'success': True, 'data': dict(result, enabled=True), 'error': None})


@login_required
def api_post_drawing_wizard_part_memory_match(order_id: int) -> Response | Answer:
    """기억해 둔 것에서 닮은 그림을 찾는다. 읽기만 한다.

    ``mode`` 가 ``follow`` 면 새 그림마다 따를 종류를 ``{items: {id: {label, sim, n, conflict, scope} 또는 null}}`` 로,
    ``spread`` 면 고친 그림과 닮아 함께 고칠 그림을 ``{ids: [{id, sim}]}`` 로 준다. 기능이 꺼져 있으면 ``enabled: false`` 를 준다.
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
            items = part_memory.parse_follow_items(data.get('items'), labels=PART_LABELS)
            result = {'enabled': True, 'items': part_memory.follow(db, order_id, items, policy)}
        else:
            req = part_memory.parse_spread(order_id, data, labels=PART_LABELS)
            result = {'enabled': True, 'ids': part_memory.spread(db, order_id, req, policy)}
    except part_memory.PartMemoryError as err:
        return _fail(str(err), 400)
    except Exception as e:
        logger.error("drawing-wizard part-memory match failed: %s", e, exc_info=True)
        return _fail('그림 종류 기억을 찾지 못했습니다.', 500)
    return jsonify({'success': True, 'data': result, 'error': None})
