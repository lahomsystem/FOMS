"""part_thumb.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from flask import Response, abort, g, redirect, request

from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.part_board import is_part_thumb_image
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.part_thumb import (
    PART_THUMB_CACHE_CONTROL,
    part_thumb_key,
    render_part_thumb,
)
from foms.services.files.part_thumb_schedule import (
    part_thumb_worker_enabled,
    schedule_part_thumb,
)
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order


def _current_entry(order: Order, key: str) -> Optional[dict[str, Any]]:
    """그 주문 지금 확정 도면 안의 항목(없으면 None — 교체된 옛 key · 남의 주문 key)."""
    for entry in resolve_final_drawing_files(order.structured_data or {}):
        if entry.get("key") == key:
            return entry
    return None


def _thumb_bytes(key: str) -> Optional[bytes]:
    """저장된 작은 그림을 쓰고, 없으면 원본에서 만들어 한 번 저장한다. 원본이 없거나 그림이 아니면 None."""
    storage = get_storage()
    thumb_key = part_thumb_key(key)
    if storage.object_exists(thumb_key):
        cached = storage.read_file_bytes(thumb_key)
        if cached:
            return cached
    raw = storage.read_file_bytes(key)
    if not raw:
        return None
    try:
        data = render_part_thumb(raw)
    except (OSError, ValueError):
        return None
    storage.put_private_bytes(thumb_key, data, "image/jpeg")  # 로컬 저장소 · 저장 실패면 다음에 다시 만든다
    return data


def _worker_thumb_response(key: str):
    """스위치 켜짐: 저장본이 있으면 그 바이트, 없으면 워커에 예약하고 이번만 원본으로 ``no-store`` 302. web 은 그림을 줄이지 않는다.

    로컬 저장소(개발)는 서명 주소가 없어 지금 길(web 이 만듦)로 간다. 원본이 없으면 404.
    """
    storage = get_storage()
    if getattr(storage, 'storage_type', None) not in ('r2', 's3'):
        data = _thumb_bytes(key)
        if data is None:
            abort(404)
        return _image_response(data)
    thumb_key = part_thumb_key(key)
    cached = storage.read_file_bytes(thumb_key) if storage.object_exists(thumb_key) else None
    if cached:
        return _image_response(cached)
    schedule_part_thumb(key)  # 큐가 없거나 막히면 조용히 건너뜀(원본이 계속 나간다)
    url = storage.get_download_url(key, expires_in=3600)
    if not url:
        abort(404)
    response = redirect(url)
    response.headers['Cache-Control'] = 'no-store, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


def _image_response(data: bytes) -> Response:
    """작은 그림 바이트 응답(30일 immutable 캐시)."""
    response = Response(data, mimetype='image/jpeg')
    response.headers['Cache-Control'] = PART_THUMB_CACHE_CONTROL
    return response


@login_required
def erp_production_part_thumb(order_id: int):
    """도면 카드 작은 그림(긴 변 720px JPEG). 생산 화면을 볼 수 없는 사람 403, 읽을 수 없는 주문 · 지금 확정 도면이 아닌 key · 그림이 아니면 404."""
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    order = (
        get_db().query(Order)
        .filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True))
        .first()
    )
    # 읽을 수 없는 주문(협력사 밖 · 켜진 프리랜서의 남의 주문)은 없는 주문과 같은 404 — 있는지 알리지 않는다(작업 시트와 같은 답).
    if order is None or not user_can_read_order(user, order):
        abort(404)
    key = (request.args.get('key') or '').strip()
    entry = _current_entry(order, key) if key else None
    if entry is None or not is_part_thumb_image(entry):
        abort(404)
    if part_thumb_worker_enabled():
        return _worker_thumb_response(key)
    data = _thumb_bytes(key)
    if data is None:
        abort(404)
    return _image_response(data)
