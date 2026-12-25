"""휴지통 목록의 한 줄을 만들고 되살린다."""

import logging

from flask import flash
from sqlalchemy import inspect as sa_inspect

from foms.areas.order_trash.service.soft_delete import restore_order
from foms.areas.order_rules.schemas.document import _ensure_dict
from foms.services.erp_display import apply_erp_display_fields
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.order_display_utils import format_options_for_display
from foms.services.orders.draft_guard import DRAFT_NOT_RESTORABLE_MESSAGE, is_unrestorable_trashed_draft
from models import Order

logger = logging.getLogger(__name__)


def _build_erp_order_options_summary(structured_data):
    """ERP Order item 옵션을 read-only 표시용 요약 문자열로 변환."""
    sd = _ensure_dict(structured_data)
    raw_items = sd.get("items") or []
    if isinstance(raw_items, dict):
        raw_items = [raw_items]
    if not isinstance(raw_items, list) or not raw_items:
        return ""

    first_item = raw_items[0]
    if not isinstance(first_item, dict):
        return ""

    label_map = {
        "standard": "Spec",
        "internal": "Internal",
        "color": "Color",
        "option_detail": "Option",
        "handle": "Handle",
        "misc": "Misc",
    }
    summary_parts = []
    for key, label in label_map.items():
        value = first_item.get(key)
        if isinstance(value, str):
            value = value.strip()
        if value:
            summary_parts.append(f"{label}: {value}")
    return ", ".join(summary_parts)


#: 휴지통 표시 행이 싣는 칸 — ``Order`` 의 매핑 컬럼 **전부**. 예전 표시 사본(ORM 인스턴스
#: ``deepcopy``)과 같은 속성 집합이라 템플릿·``apply_erp_display_fields`` 가 읽는 칸이 빠질 수
#: 없다(빠지면 Jinja 는 예외 없이 빈칸을 그린다 — 그래서 고르지 않고 전부 싣는다).
_TRASH_ROW_KEYS = tuple(attr.key for attr in sa_inspect(Order).column_attrs)
_TRASH_COLUMNS = tuple(getattr(Order, key) for key in _TRASH_ROW_KEYS)


class TrashDisplayRow:
    """휴지통 목록 표시용 **분리된** 행(ORM 인스턴스 아님).

    예전에는 ORM 주문을 행마다 ``copy.deepcopy`` 해서 표시 속성을 덧입혔다 — 세션에 붙은
    인스턴스를 고치지 않으려는 것이었는데, ``structured_data`` 까지 통째 깊은 복사라 스테이징
    343행에서 표시 준비만 약 120ms 였다(2026-10-05, 성능 원장 P3-6). 이 행은 컬럼 조회 결과로
    만들어 처음부터 세션 밖이라 복사할 것이 없다. 표시 속성(``display_options``·
    ``apply_erp_display_fields`` 가 채우는 칸)은 그냥 속성으로 붙는다.
    """

    def __init__(self, values: dict):
        self.__dict__.update(values)


def _trash_display_row(order) -> TrashDisplayRow:
    """조회 행(컬럼 결과 ``Row`` 또는 ORM 주문) → 표시 행. 컬럼 값은 얕게 옮긴다."""
    return TrashDisplayRow({key: getattr(order, key) for key in _TRASH_ROW_KEYS})


def _build_trash_display_orders(orders):
    """휴지통 목록 표시 행에 ERP Order display 정보를 덧입힌다.

    입력 행은 고치지 않는다 — 표시 속성은 :class:`TrashDisplayRow` 에만 붙는다.
    ``structured_data`` 는 읽기만 하므로(``apply_erp_display_fields``·옵션 요약 모두 읽기
    전용) 사본을 만들지 않는다.
    """
    display_orders = []
    for order in orders:
        order_display = _trash_display_row(order)
        order_display.display_options = format_options_for_display(order.options)
        # 복원 술어(restore_orders)와 같은 판정 — 화면에서 미리 막고 이유를 보여 준다.
        order_display.is_unrestorable_draft = is_unrestorable_trashed_draft(order)

        if is_erp_order_record(order) and getattr(order, "structured_data", None):
            order_display.structured_data = _ensure_dict(order.structured_data)
            apply_erp_display_fields(order_display)

            options_summary = _build_erp_order_options_summary(order_display.structured_data)
            if options_summary:
                order_display.display_options = options_summary
                order_display.options = options_summary
            elif str(getattr(order_display, "options", "") or "").strip() in {"''", '""', "-", "ERP Order"}:
                order_display.options = ""
        elif getattr(order_display, "display_options", None):
            order_display.options = order_display.display_options

        display_orders.append(order_display)
    return display_orders


def _invalidate_dashboard_caches_after_delete(reason: str) -> None:
    """삭제/복원 commit 뒤 대시보드 캐시를 무효화한다(실패는 로그만 남기고 무시).

    캐시 무효화 실패가 삭제 자체(이미 commit 됨)를 실패로 만들면 안 되므로 fail-open이며,
    묵시적 무시가 아니라 warning 로그로 남긴다.

    Args:
        reason: 무효화 사유(AS 추천 캐시 로그용).
    """
    try:
        from foms.services.common.dashboard_cache import (
            invalidate_dashboard_caches_after_delete_transition,
        )

        invalidate_dashboard_caches_after_delete_transition(reason)
    except Exception:
        logger.warning("post %s dashboard cache invalidate failed", reason, exc_info=True)


def _restore_trashed_order(db, order, actor_user_id) -> dict:
    """휴지통 행 1건을 복원하고 감사용 전후 값을 돌려준다(커밋은 호출부).

    Args:
        db: 요청 세션.
        order: 휴지통 행(초안이 아님 — 호출부가 :func:`is_unrestorable_trashed_draft` 로 걸렀다).
        actor_user_id: 복원한 사람.

    Returns:
        ``{'from_status', 'to_status', 'original_status'}``.
    """
    from_status = str(order.status or "")
    original_status = order.original_status
    if from_status == "DELETED":
        # transition: status 축을 'DELETED'로 덮은 주문(legacy web bulk·DELETE-BULK
        # 전이기 미러·cron cleanup). 원상태로 되돌린다 — restore_order 만으로는
        # status='DELETED' 가 잔존해 active_filter(status!='DELETED' AND deleted_at
        # IS NULL) 에서 제외되는 ghost 가 된다. DELETE-BULK 미러는 무접근(제거 안 함).
        order.status = order.original_status or "RECEIVED"
        order.original_status = None
        order.deleted_at = None
    else:
        # canonical soft_delete_order 로 삭제(status 실상태 보존) → delete 축만 clear,
        # main/logistics/hold/AS overlay 보존.
        restore_order(db, order_id=order.id, actor_user_id=actor_user_id)
    return {
        "from_status": from_status,
        "to_status": str(order.status or ""),
        "original_status": original_status,
    }


def _flash_restore_result(restored_count: int, rejected_draft_ids: list) -> None:
    """복원 결과 안내. 초안을 뺐으면 번호와 이유를 함께 알린다."""
    if restored_count or not rejected_draft_ids:
        flash(f"{restored_count}개 주문이 성공적으로 복원되었습니다.", "success")
    if rejected_draft_ids:
        ids_text = ", ".join(f"#{oid}" for oid in rejected_draft_ids)
        flash(f"{ids_text}: {DRAFT_NOT_RESTORABLE_MESSAGE}", "warning")
