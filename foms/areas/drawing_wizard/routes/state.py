"""도면 마법사의 주소."""

import hashlib
import json
import logging
from typing import Callable

from flask import jsonify, request, session
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_as.service.drawing import apply_sheet_lock
from foms.areas.drawing_base.service.factory import factory_by_sheet
from foms.areas.drawing_handoff.service.assignee_write import maybe_auto_assign_wizard_saver
from foms.areas.drawing_wizard.queries.common import _load_order
from foms.areas.drawing_wizard.queries.state import _build_measure_photos
from foms.areas.drawing_wizard.routes.common import _audit_auto_assign, _audit_wizard
from foms.areas.drawing_wizard.service.common import (
    _can_save_wizard,
    _invalidate_after_auto_assign,
    _load_structured_data,
)
from foms.areas.drawing_wizard.service.defaults import build_wizard_defaults, resolve_assignee_drew_en
from foms.areas.drawing_wizard.service.pending_versions import _pending_list
from foms.areas.drawing_wizard.service.state import (
    _build_products,
    _parse_item_index,
    _project_wizard_state,
    _WizardStaleError,
)
from foms.areas.drawing_wizard.service.validate import _validate_wizard_state
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.revision import MutationResult, RevisionError, execute_order_mutation
from foms.services.shipment.orderer_logos import load_entries as load_logo_entries
from foms.services.shipment.orderer_logos import logo_options
from models import User

logger = logging.getLogger(__name__)

_MSG_NOT_FOUND = '주문을 찾을 수 없습니다.'
_MSG_FORBIDDEN = '도면 담당자·도면팀 또는 관리자만 저장할 수 있습니다.'

#: 클라가 기대한 서버 wizard 상태가 사라졌을 때의 409 문구(``conflict_reason='vanished'``).
_MSG_STATE_VANISHED = '서버에 저장된 도면 상태를 찾을 수 없습니다. 새로고침해 다시 확인해 주세요.'

#: REV-00 receipt·idempotency scope 용 정책 id. authz POLICY_REGISTRY 의 DRAWING_ASSIGNED
#: (route 권한 판정)와는 별개이며 receipt 저장 scope 만 식별한다.
DRAWING_WIZARD_PUT_POLICY_ID = 'DRAWING_WIZARD_PUT'


@login_required
def api_get_drawing_wizard(order_id):
    """도면 마법사 상태·자동채움 기본값·저장권한을 반환한다."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

    sd = _load_structured_data(order)
    current_user = get_user_by_id(session.get('user_id'))
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    item_index = _parse_item_index(request.args.get('item'))

    return jsonify({
        'success': True,
        'data': {
            'order_id': order_id,
            'customer_name': customer_name,
            'state': sd.get('drawing_wizard') or None,
            'defaults': build_wizard_defaults(order, sd, current_user, item_index=item_index),
            'products': _build_products(db, order),
            'measure_photos': _build_measure_photos(db, order),
            'drew_assignee_en': resolve_assignee_drew_en(sd),
            'can_save': _can_save_wizard(current_user, order),
            'drew_default': current_user.name if current_user else '',
            'pending_count': len(_pending_list(sd)),
            # 장의 공장(설계서 2026-11-23 §6-3) — 서버가 읽어 준다(마법사 상태에 안 넣음). 2공장 시트만 열쇠, 없으면 1공장.
            'factory_by_sheet': factory_by_sheet(sd),
            # 로고 팝업 버튼 — 출고 설정 '발주사 로고' 에 등록한 발주사들(하우드 · 라홈은 팝업에 늘 있다).
            'logo_options': logo_options(load_logo_entries(db)),
        },
    })


def _run_wizard_mutation(
    db: Session, order_id: int, current_user: User, data: dict, mutation: Callable
) -> MutationResult:
    """REV-00 :func:`execute_order_mutation` 을 wizard PUT 파라미터로 호출한다.

    optional ``If-Match`` 헤더(mutation_version)를 낙관적 잠금 precondition 으로 넘기고,
    receipt scope/request 해시를 구성한다. idempotency key 는 쓰지 않는다(도면 저장은
    멱등 재요청 대상이 아님).

    :param db: 활성 세션(호출자가 commit 을 소유).
    :param order_id: 대상 주문 id.
    :param current_user: 저장 actor(receipt 소유자).
    :param data: 요청 JSON(request_hash 계산용).
    :param mutation: ``FOR UPDATE`` 락 아래에서 실행할 콜러블.
    :returns: :class:`MutationResult`.
    """
    if_match_raw = (request.headers.get('If-Match') or '').strip().strip('"')
    expected_versions = {order_id: int(if_match_raw)} if if_match_raw.isdigit() else None
    scope_hash = hashlib.sha256(f'{DRAWING_WIZARD_PUT_POLICY_ID}:{order_id}'.encode()).hexdigest()
    request_hash = hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()
    return execute_order_mutation(
        db,
        actor_user_id=current_user.id,
        policy_id=DRAWING_WIZARD_PUT_POLICY_ID,
        order_ids=[order_id],
        expected_versions=expected_versions,
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=mutation,
    )


@login_required
def api_put_drawing_wizard(order_id):
    """도면 마법사 시트 상태를 REV-00 row lock·projection 으로 원자 저장한다.

    저장은 REV-00 :func:`execute_order_mutation` 을 경유해 ``FOR UPDATE`` 직렬화 ·
    mutation_version bump · receipt 를 한 transaction 에 원자화한다(동시 PUT lost update
    차단). 락 아래에서 서버 상태를 새로 읽어 base_updated_at 낙관적 잠금으로 stale 탭을
    409 로 막고, :func:`_project_wizard_state` 로 허용 필드(v·sheets)만 반영해 서버 소유
    pending·versions 의 소실·주입(P0-4)을 근본 차단한다. optional ``If-Match`` 헤더는
    mutation_version 기반 추가 방어다.
    """
    db = None
    try:
        db = get_db()
        order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        data = request.get_json(silent=True) or {}
        state = data.get('state')
        base_updated_at = data.get('base_updated_at')

        error = _validate_wizard_state(state, order_id)
        if error:
            return jsonify({'success': False, 'message': error}), 400

        captured: dict = {'updated_at': None, 'sheets_before': None, 'objects_before': None,
                          'auto_assigned': None, 'sheet_lock': None}

        def _mutate(sess: Session, orders: list) -> dict:
            """FOR UPDATE 락 아래: 최신 상태 재조회 → stale 확인 → projection → updated_* 기록."""
            o = orders[0]
            sess.refresh(o)  # 락 획득 후 최신 커밋 상태를 읽어 stale 판정·projection 을 race-free 화
            sd = _load_structured_data(o)
            saved = sd.get('drawing_wizard')
            if isinstance(saved, dict):
                if saved.get('updated_at') != (base_updated_at or None):
                    raise _WizardStaleError(saved.get('updated_at'), saved.get('updated_by_name'))
            elif base_updated_at:
                # 클라이언트는 서버 상태 위에서 편집 중인데 그 상태가 사라졌다 — 덮어쓰지 않는다.
                # 2026-09-10 주문 5177: 폼 전체 저장(PUT /structured, mode=full)이
                # structured_data['drawing_wizard'] 키를 통째로 지웠고, 종전 검사는
                # ``isinstance(saved, dict) and ...`` 라서 saved 가 None 이면 통째로
                # 건너뛰었다. 그래서 상태가 사라진 직후의 첫 저장이 무조건 200 이 됐고
                # _project_wizard_state 가 빈 dict 에서 새 상태(빈 캔버스)를 만들어
                # 사라진 자리를 덮었다. base_updated_at 이 없으면(진짜 최초 저장) 그대로
                # 통과시킨다 — 정상 최초 저장을 막으면 기능이 죽는다.
                raise _WizardStaleError(None, None, reason='vanished')
            # 락 아래의 직전 값 — 감사 한 행만으로 "몇 개에서 몇 개가 됐는지"를 읽게 한다.
            prev_sheets = (saved.get('sheets') or []) if isinstance(saved, dict) else []
            captured['sheets_before'] = len(prev_sheets)
            captured['objects_before'] = sum(
                len(sh.get('objects') or [])
                for sh in prev_sheets if isinstance(sh, dict)
            )
            projected = _project_wizard_state(saved, state)
            # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §3-3): 시공이 끝난 주문은
            # 원래 시트·지난 차수 시트를 저장된 그대로 지키고, 열린 차수의 새 시트에 차수 표시를 붙인다.
            # 거절(409) 대신 서버값을 지킨다 — 자동 저장이 실패를 반복하면 도면팀 화면이 멈춘다.
            locked_sheets, lock_report = apply_sheet_lock(
                o, sd, prev_sheets, projected.get('sheets'),
                actor_id=current_user.id, actor_name=current_user.name,
                now_iso=now_utc_naive().isoformat(),
            )
            if any(lock_report.values()):
                projected['sheets'] = locked_sheets
                captured['sheet_lock'] = lock_report
            elif locked_sheets != (projected.get('sheets') or []):
                projected['sheets'] = locked_sheets
            projected['updated_at'] = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
            projected['updated_by'] = current_user.id
            projected['updated_by_name'] = current_user.name
            sd['drawing_wizard'] = projected
            # 담당 미지정 주문을 도면팀이 저장하면 그 사람을 담당으로(2026-09-30 사용자 결정) —
            # 잠근 최신 sd 위에서, 같은 트랜잭션·같은 버전 +1 로.
            captured['auto_assigned'] = maybe_auto_assign_wizard_saver(sess, o.id, sd, current_user)
            o.structured_data = sd
            flag_modified(o, 'structured_data')
            captured['updated_at'] = projected['updated_at']
            if captured['auto_assigned']:
                return {o.id: ['ORDERS_INDEX', f'ORDER_DETAIL:{o.id}']}
            return {o.id: [f'ORDER_DETAIL:{o.id}']}

        try:
            outcome = _run_wizard_mutation(db, order_id, current_user, data, _mutate)
            _audit_wizard(order, "DRAWING_WIZARD_SAVED", extra={
                # 자동저장/수동저장 구분은 서버가 가진 유일한 근거다(payload 최상위 `auto`).
                # 2026-09-10 조사는 이 값이 없어 "SHEET_SAVED 감사행 부재 + 45초 정각 일치"
                # 라는 정황 추론에 기댔다. 규모는 before/after 를 함께 남긴다 — 한 행만으로
                # "몇 장 몇 개에서 몇 개가 됐는지"가 읽혀야 다음 사고를 정황 없이 판정한다.
                "auto": bool(data.get('auto')),
                "sheets_before": captured['sheets_before'],
                "objects_before": captured['objects_before'],
                "sheets": len(state.get('sheets') or []),
                "objects": sum(
                    len(s.get('objects') or [])
                    for s in (state.get('sheets') or []) if isinstance(s, dict)
                ),
            })
            _audit_auto_assign(order, captured['auto_assigned'])
            db.commit()
        except _WizardStaleError as stale:
            db.rollback()
            return jsonify({
                'success': False,
                'error': 'conflict',
                'message': (_MSG_STATE_VANISHED if stale.reason == 'vanished'
                            else '다른 사용자가 먼저 저장했습니다.'),
                'server_updated_at': stale.server_updated_at,
                'server_updated_by_name': stale.server_updated_by_name,
                'conflict_reason': stale.reason,
            }), 409
        except RevisionError as rev:
            db.rollback()
            return jsonify({
                'success': False,
                'error': rev.error_code,
                'message': str(rev),
            }), rev.status_code

        _invalidate_after_auto_assign(captured['auto_assigned'])
        resources = outcome.body.get('resources') or [{}]
        resp = jsonify({
            'success': True,
            'data': {'updated_at': captured['updated_at'],
                     'auto_assigned': captured['auto_assigned'],
                     'sheet_lock': captured['sheet_lock']},
            'mutation_receipt': outcome.read_receipt_id,
            'mutation_version': resources[0].get('resulting_version'),
        })
        for header, value in outcome.headers.items():
            resp.headers[header] = value
        return resp
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("drawing-wizard PUT rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard PUT failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500
