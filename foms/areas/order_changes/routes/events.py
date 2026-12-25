"""주문에 있었던 일과 바뀐 칸을 보여 주는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.event_words import translate_event_type_to_korean
from foms.areas.order_changes.service.field_restore import describe_restorability
from foms.areas.order_changes.service.reasons import reasons_for_change_sets
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_change, is_first_fill_row, path_label, resolve_mirror_rows
from foms.services.datetime_kst import format_datetime_kst
from foms.services.error_logging import log_handled_exception
from models import Order, OrderEvent, OrderFieldChange, User


@login_required
def api_order_events(order_id):
    """주문 이벤트 스트림 조회(최근 N개).

    ``event_type`` 쿼리 파라미터(쉼표 구분)로 종류를 좁힐 수 있다 — 알림톡 발송 흔적 칩의
    이력 패널처럼 한 종류만 필요한 화면이 200건을 받아 클라이언트에서 거르지 않게 한다.

    사람이 읽을 라벨(``event_label``)과 보낸 사람 이름(``created_by_name``)을 함께 준다.
    이름은 id 집합 한 번의 조회로 붙인다(N+1 금지).
    """
    try:
        db = get_db()
        limit = int(request.args.get('limit', 50))
        limit = max(1, min(limit, 200))

        query = db.query(OrderEvent).filter(OrderEvent.order_id == order_id)
        wanted = [t.strip() for t in (request.args.get('event_type') or '').split(',')]
        wanted = [t for t in wanted if t]
        if wanted:
            query = query.filter(OrderEvent.event_type.in_(wanted))
        rows = query.order_by(OrderEvent.created_at.desc()).limit(limit).all()

        user_ids = {r.created_by_user_id for r in rows if r.created_by_user_id}
        names = {}
        if user_ids:
            names = {
                uid: name
                for uid, name in db.query(User.id, User.name).filter(User.id.in_(user_ids)).all()
            }

        events = []
        for r in rows:
            events.append({
                'id': r.id,
                'order_id': r.order_id,
                'event_type': r.event_type,
                'event_label': translate_event_type_to_korean(r.event_type),
                'payload': r.payload,
                'created_by_user_id': r.created_by_user_id,
                'created_by_name': names.get(r.created_by_user_id),
                'created_at': format_datetime_kst(r.created_at) if r.created_at else None
            })
        return jsonify({'success': True, 'events': events})
    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


#: 한 번에 돌려줄 change set(저장 묶음) 상한. 주문 하나의 이력이라 페이지네이션 없이도
#: 충분하지만, 오래 산 주문은 저장이 수백 번이라 상한은 필요하다.
_FIELD_CHANGE_SET_LIMIT = 50

#: change set 하나가 담을 수 있는 변경 행 상한(대량 저장이 응답을 덮지 않게).
_FIELD_CHANGE_ROW_LIMIT = 200


@login_required
def api_order_field_changes(order_id: int):
    """주문 1건의 필드 변경 이력을 저장 묶음(change set)별로 돌려준다 (ORDER-DIFF-02).

    원장(:class:`~models.OrderFieldChange`)에는 경로와 값만 있고 사람 라벨은 없다 —
    라벨·문장은 표시 SSOT(:mod:`foms.services.audit_message_display`)가 **읽는 시점에** 붙인다
    (라벨을 고치면 과거 이력까지 함께 고쳐진다).

    가시성은 기존 ``/change-events`` 규약을 그대로 따른다: **ADMIN 은 전체, 그 외는 본인이
    바꾼 것만**. 감사 화면(ADMIN 전용)과 달리 이 탭은 현장 직원도 여는 화면이다.

    :param order_id: 대상 주문 id.
    :return: ``{'success': True, 'data': {'change_sets': [...], 'truncated': bool}}``.
    """
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'error': '주문을 찾을 수 없습니다.'}), 404

        user = db.query(User).filter(User.id == session.get('user_id')).first()
        if not user:
            return jsonify({'success': False, 'error': '사용자를 찾을 수 없습니다.'}), 401

        # 최신 change set 부터 상한만큼 고른다(원장 전체를 읽지 않는다).
        set_query = (
            db.query(OrderFieldChange.change_set_id, OrderFieldChange.created_at)
            .filter(OrderFieldChange.order_id == order_id)
        )
        if user.role != 'ADMIN':
            set_query = set_query.filter(OrderFieldChange.actor_user_id == user.id)

        ordered_sets: list[str] = []
        seen: set[str] = set()
        for change_set_id, _created_at in (
            set_query.order_by(OrderFieldChange.id.desc())
            .limit(_FIELD_CHANGE_SET_LIMIT * _FIELD_CHANGE_ROW_LIMIT)
            .all()
        ):
            if change_set_id in seen:
                continue
            seen.add(change_set_id)
            ordered_sets.append(change_set_id)
            if len(ordered_sets) >= _FIELD_CHANGE_SET_LIMIT:
                break

        if not ordered_sets:
            return jsonify({'success': True, 'data': {'change_sets': [], 'truncated': False}})

        rows = (
            db.query(OrderFieldChange)
            .filter(OrderFieldChange.order_id == order_id)
            .filter(OrderFieldChange.change_set_id.in_(ordered_sets))
            .order_by(OrderFieldChange.id)
            .all()  # perf-ok: bounded by change set limit above
        )
        # 되돌리기 가능 판정은 "현재 값" 과 대조해야 하므로 주문 sd 를 한 번만 읽어 돌려쓴다.
        current_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        actor_ids = {row.actor_user_id for row in rows if row.actor_user_id}
        actors = {}
        if actor_ids:
            actors = {
                u.id: {'name': u.name, 'username': u.username}
                for u in db.query(User).filter(User.id.in_(actor_ids)).all()  # perf-ok: batched
            }

        # 파생 totals 와 입력 payment 가 같은 값을 말하면 화면은 한 줄만 낸다(원장은 둘 다 보존).
        mirror_dropped: set = set()
        mirror_labels: dict = {}
        by_set: dict[str, list] = {}
        for row in rows:
            by_set.setdefault(row.change_set_id, []).append(row)
        for set_rows in by_set.values():
            dropped, labels = resolve_mirror_rows([
                {'id': r.id, 'path': r.path, 'before': r.before_value, 'after': r.after_value}
                for r in set_rows
            ])
            mirror_dropped |= dropped
            mirror_labels.update(labels)

        grouped: dict[str, dict] = {}
        for row in rows:
            if row.id in mirror_dropped:
                continue
            bucket = grouped.setdefault(row.change_set_id, {
                'change_set': row.change_set_id,
                'at': format_datetime_kst(row.created_at) if row.created_at else None,
                'actor': actors.get(row.actor_user_id),
                'changes': [],
                'truncated': 0,
            })
            if len(bucket['changes']) >= _FIELD_CHANGE_ROW_LIMIT:
                bucket['truncated'] += 1
                continue
            payload = {
                'path': row.path,
                'before': row.before_value,
                'after': row.after_value,
                'op': row.op,
                'item': row.item_name,
            }
            # RESTORE-GUI-01 T1: 화면이 버튼을 켤지 끌지 판단하려면 되돌리기 가능 여부와
            # 그 이유가 함께 와야 한다(눌러 보고 400 을 받는 UI 는 만들지 않는다).
            override_label = mirror_labels.get(row.id)
            entry = {
                'id': row.id,
                'label': override_label or path_label(row.path),
                'text': describe_change(payload, label_override=override_label),
                'item': row.item_name,
                # 최초 입력(빈칸→첫 값)은 화면이 접어 둔다 — 원장에는 그대로 남고
                # 펼치면 되돌리기도 그대로 쓸 수 있다(은닉이 아니라 접기).
                'first_fill': is_first_fill_row(row.op, row.before_value),
            }
            entry.update(describe_restorability(row, current_sd))
            bucket['changes'].append(entry)

        # ORDER-REASON-00: "왜" 는 별도 원장에 있다 — change set 단위로 한 번에 붙인다.
        reasons = reasons_for_change_sets(db, grouped.keys())
        for change_set_id, bucket in grouped.items():
            bucket['reason'] = reasons.get(change_set_id)

        return jsonify({'success': True, 'data': {
            'change_sets': [grouped[key] for key in ordered_sets if key in grouped],
            # 상한에 걸렸다면 더 오래된 이력이 남아 있다는 뜻이다(화면이 그 사실을 표시한다).
            'truncated': len(ordered_sets) >= _FIELD_CHANGE_SET_LIMIT,
        }})
    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'error': str(e)}), 500
