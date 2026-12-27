"""주문 상세에 내려줄 자료를 만든다."""

from foms.areas.order_rules.service.display_utils import ensure_dict
from foms.areas.order_rules.service.quest_display import (
    load_assignee_user_map_batch,
    resolve_order_role_assignees,
)


def _slim_structured_data(sd: dict) -> dict:
    """상세 패널에 실제 필요한 필드만 추출하여 payload 크기를 줄인다.

    Args:
        sd: Order.structured_data 전체 딕셔너리

    Returns:
        상세 패널 렌더링에 필요한 핵심 필드만 포함한 딕셔너리
    """
    workflow = sd.get('workflow') or {}
    return {
        'schedule': sd.get('schedule', {}),
        'items': sd.get('items', []),
        'payment': sd.get('payment', {}),
        'payments': sd.get('payments', {}),
        'totals': sd.get('totals', {}),
        'parties': sd.get('parties', {}),
        'workflow': {
            'stage': workflow.get('stage'),
            'stage_updated_at': workflow.get('stage_updated_at'),
            'history': workflow.get('history', []),
        },
        'checklist': sd.get('checklist', {}),
        'shipment': sd.get('shipment', {}),
        'site': sd.get('site', {}),
        'quests': sd.get('quests', []),
        'assignments': sd.get('assignments', {}),
        'notes': sd.get('notes', {}),
        'flags': sd.get('flags', {}),
        'drawing_status': sd.get('drawing_status'),
        'drawing_assignees': sd.get('drawing_assignees', []),
        'drawing_current_files': sd.get('drawing_current_files', []),
    }


def _extract_row_id_and_structured_data(row):
    """row(ORM 인스턴스 또는 dict)에서 order_id와 structured_data를 추출한다.

    Args:
        row: Order ORM 인스턴스 또는 dict

    Returns:
        tuple[int | None, dict]: (order_id, structured_data)
    """
    if isinstance(row, dict):
        return row.get("id"), ensure_dict(row.get("structured_data"))
    return getattr(row, "id", None), ensure_dict(getattr(row, "structured_data", None))


def build_order_detail_payload_map(db, rows):
    """작업 목록의 줄마다 상세 화면이 미리 받아 둘 내용을 만든다.

    받은 줄의 ``structured_data`` 를 줄여서 담을 뿐 DB 를 읽지 않는다. ``db`` 는 부르는 쪽에 맞춰 둔 자리다.

    Args:
        db: DB 세션(쓰지 않는다).
        rows: 주문 객체나 dict 의 목록.

    Returns:
        dict[int, dict]: {order_id: {"success": True, "structured_data": ...}}
    """
    structured_map = {}
    order_ids = []

    for row in rows or []:
        order_id, structured_data = _extract_row_id_and_structured_data(row)
        if not order_id:
            continue
        structured_map[order_id] = structured_data
        order_ids.append(order_id)

    if not order_ids:
        return {}

    order_by_id = {}
    for row in rows or []:
        order_id, _ = _extract_row_id_and_structured_data(row)
        if order_id and not isinstance(row, dict):
            order_by_id[order_id] = row

    user_map = load_assignee_user_map_batch(db, list(structured_map.values())) if db else {}

    return {
        order_id: {
            "success": True,
            "structured_data": _slim_structured_data(structured_map.get(order_id, {})),
            "role_assignees": resolve_order_role_assignees(
                structured_map.get(order_id, {}),
                order=order_by_id.get(order_id),
                user_map=user_map,
            ),
        }
        for order_id in order_ids
    }
