"""한 주문의 바뀜과 내가 한 바뀜을 차례로 보여 주는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.display_name import get_order_display_name
from foms.areas.order_changes.service.event_description import generate_change_description
from foms.areas.order_changes.service.event_words import (
    translate_event_type_to_korean,
    translate_reason_to_korean,
    translate_target_to_korean,
    translate_value_to_korean,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import format_datetime_kst
from foms.services.error_logging import log_handled_exception
from models import Order, OrderEvent, User


@login_required
def api_order_change_events(order_id):
    """변경 이벤트 로그 조회 (ADMIN: 전체, 일반: 본인 로그만)"""
    try:
        db = get_db()
        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        query = db.query(OrderEvent).filter(OrderEvent.order_id == order_id)
        if user.role != 'ADMIN':
            query = query.filter(OrderEvent.created_by_user_id == user_id)

        limit = int(request.args.get('limit', 100))
        limit = max(1, min(limit, 500))
        rows = query.order_by(OrderEvent.created_at.desc()).limit(limit).all()

        user_ids = list(set([r.created_by_user_id for r in rows if r.created_by_user_id]))
        users_map = {}
        if user_ids:
            users = db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: user_ids from limited event rows
            users_map = {u.id: {'name': u.name, 'team': u.team} for u in users}

        order = db.query(Order).filter(Order.id == order_id).first()
        customer_name = get_order_display_name(order) if order else f'주문 #{order_id}'

        events = []
        for r in rows:
            payload = r.payload or {}
            creator = users_map.get(r.created_by_user_id, {'name': 'Unknown', 'team': ''})

            event_label = translate_event_type_to_korean(r.event_type)
            target = payload.get('target', '')
            before = payload.get('before', '')
            after = payload.get('after', '')
            reason = translate_reason_to_korean(payload.get('reason', ''), r.event_type, payload)
            is_override = payload.get('is_override', False)

            target_kr = translate_target_to_korean(target)
            before_kr = translate_value_to_korean(target, before)
            after_kr = translate_value_to_korean(target, after)
            how_text = generate_change_description(r.event_type, target_kr, before_kr, after_kr, payload)

            events.append({
                'id': r.id,
                'when': format_datetime_kst(r.created_at) if r.created_at else '',
                'who_name': creator['name'],
                'who_team': creator['team'],
                'what_label': event_label,
                'how_text': how_text,
                'reason': reason,
                'is_override': is_override,
                'override_reason': payload.get('override_reason'),
                'event_type': r.event_type,
                'payload': payload,
            })

        return jsonify({
            'success': True,
            'events': events,
            'total': len(events),
            'customer_name': customer_name,
            'order_id': order_id
        })

    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
def api_my_change_events():
    """본인의 전체 변경 이벤트 로그 조회 (여러 주문 통합)"""
    try:
        db = get_db()
        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        limit = int(request.args.get('limit', 200))
        limit = max(1, min(limit, 1000))

        rows = db.query(OrderEvent).filter(
            OrderEvent.created_by_user_id == user_id
        ).order_by(OrderEvent.created_at.desc()).limit(limit).all()

        order_ids = list(set([r.order_id for r in rows if r.order_id]))
        orders_map = {}
        if order_ids:
            orders = db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: order_ids from limited event rows
            orders_map = {
                o.id: {
                    'customer_name': get_order_display_name(o),
                    'order_id': o.id
                }
                for o in orders
            }

        events = []
        for r in rows:
            payload = r.payload or {}
            order_info = orders_map.get(r.order_id, {'customer_name': f'주문 #{r.order_id}', 'order_id': r.order_id})

            event_label = translate_event_type_to_korean(r.event_type)
            target = payload.get('target', '')
            before = payload.get('before', '')
            after = payload.get('after', '')
            reason = translate_reason_to_korean(payload.get('reason', ''), r.event_type, payload)
            is_override = payload.get('is_override', False)

            target_kr = translate_target_to_korean(target)
            before_kr = translate_value_to_korean(target, before)
            after_kr = translate_value_to_korean(target, after)
            how_text = generate_change_description(r.event_type, target_kr, before_kr, after_kr, payload)

            events.append({
                'id': r.id,
                'order_id': r.order_id,
                'customer_name': order_info['customer_name'],
                'when': format_datetime_kst(r.created_at) if r.created_at else '',
                'what_label': event_label,
                'how_text': how_text,
                'reason': reason,
                'is_override': is_override,
                'event_type': r.event_type,
            })

        return jsonify({'success': True, 'events': events, 'total': len(events)})

    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500
