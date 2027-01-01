"""생산 파트 도면 카드 작은 그림 길 — 설계서 §15.6 '작은 그림 길'(P15-5).

``GET /erp/production/parts/thumb/<order_id>?key=`` — 확정 도면 한 장의 긴 변 720px JPEG(품질 85).

* 왜 새 길인가: 지금 그림 길(``/api/files/view/<key>``)은 ``no-store`` 302 라 카드를 다시 그릴 때마다 앱 요청 + R2 원본 전체
  내려받기가 다시 난다(§15.2 ④). key 는 올릴 때마다 새 이름이라 내용이 안 바뀌므로 작은 그림은 오래 캐시해도 된다.
* 문지기: 생산 첫 화면을 볼 수 있는 사람(:func:`can_view_production_home`) + 그 주문 읽기 범위(:func:`user_can_read_order`) +
  key 가 그 주문 **지금** 확정 도면 안(교체된 옛 key · 남의 주문 key 는 404) + 그림 확장자만(그 밖 404 → 카드는 파일 표).
* 만들기: 처음 요청 때 원본을 읽어 **흰 바탕에 얹고**(투명 칸이 검정이 되는 함정 — ``storage.py`` 의 RGB 바로 바꾸기를 쓰지
  않는 까닭) 긴 변 720px 로 줄여 원본 옆 ``pthumb720_<이름>.jpg`` 로 R2 에 한 번 저장한다. 그 뒤로는 저장본 바이트.
  로컬 저장소는 비공개 저장을 받지 않으므로(``put_private_bytes``) 매번 만든다(개발용).
* 응답 ``Cache-Control: private, max-age=2592000, immutable`` — 같은 기기는 장마다 처음 한 번만 서버에 온다.
* 스위치 ``FOMS_PART_THUMB_WORKER``(기본 꺼짐, 설계서 2026-12-19-image-work-off-web §8): 켜면 저장본이 없을 때 web 이 그림을
  줄이지 않고 워커에 예약한 뒤 이번만 원본으로 ``no-store`` 302 를 보낸다. 꺼져 있거나 로컬 저장소면 위 길 그대로.
  이름 · 그리기 · 워커 본체는 ``foms/services/files/part_thumb.py``.
* ``size=big`` — 크게 보기 · 펜이 쓰는 긴 변 1,920px WebP(``pview1920_<이름>.webp``). 문지기 · 캐시 · 스위치가 모두 같다.
  ``note=<key>`` — 그 주문의 살아 있는 생산 기록(펜을 합친 그림) 첨부만. 지금 도면이 아닌 이전 기록도 보인다.
  주소를 나누지 않은 까닭: 시공팀 이동 제한 · 프리랜서 차단이 이 주소 앞부분으로 걸려 있다.

``blueprint.py`` 의 Blueprint(``erp_production_page``)에 라우트만 더한다 — ``foms/web/production/__init__.py`` 가 import.
"""

from __future__ import annotations

from typing import Any, Optional
from urllib.parse import quote

from flask import Response, abort, g, redirect, request

from db import get_db
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.cpu_offload import run_cpu
from foms.services.files.part_thumb import (  # noqa: F401  # 옛 import 자리(시험 · 다른 모듈)를 살리려고 다시 내보낸다
    PART_THUMB_CACHE_CONTROL,
    PART_THUMB_LONG_EDGE,
    PART_THUMB_PREFIX,
    PART_THUMB_QUALITY,
    part_thumb_key,
    render_part_thumb,
)
from foms.services.files.part_thumb_schedule import part_thumb_worker_enabled, schedule_part_thumb, schedule_part_view
from foms.services.files.part_view import PART_VIEW_CONTENT_TYPE, part_view_key, render_part_view
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.production.drawing_notes_read import PRODUCTION_CATEGORY
from foms.services.production.home_access import can_view_production_home
from foms.services.production.part_board import is_part_thumb_image
from foms.services.storage import get_storage
from foms.web.auth import login_required
from foms.web.production.blueprint import erp_production_page_bp
from models import Order, OrderAttachment


def _current_entry(order: Order, key: str) -> Optional[dict[str, Any]]:
    """그 주문 지금 확정 도면 안의 항목(없으면 None — 교체된 옛 key · 남의 주문 key)."""
    for entry in resolve_final_drawing_files(order.structured_data or {}):
        if entry.get("key") == key:
            return entry
    return None


def _live_note_entry(order_id: int, key: str) -> Optional[dict[str, Any]]:
    """그 주문의 살아 있는 생산 기록 그림인지 첨부에서 본다(지운 기록 · 다른 분류 · 남의 주문이면 None)."""
    row = (
        get_db().query(OrderAttachment.storage_key)
        .filter(OrderAttachment.order_id == order_id, OrderAttachment.storage_key == key,
                OrderAttachment.category == PRODUCTION_CATEGORY, OrderAttachment.deleted_at.is_(None))
        .first()
    )
    return {"key": row.storage_key} if row is not None else None


def _thumb_bytes(key: str, big: bool = False) -> Optional[bytes]:
    """저장된 작은 그림을 쓰고, 없으면 원본에서 만들어 한 번 저장한다. 원본이 없거나 그림이 아니면 None."""
    storage = get_storage()
    thumb_key = part_view_key(key) if big else part_thumb_key(key)
    if storage.object_exists(thumb_key):
        cached = storage.read_file_bytes(thumb_key)
        if cached:
            return cached
    raw = storage.read_file_bytes(key)
    if not raw:
        return None
    try:
        data = run_cpu(render_part_view if big else render_part_thumb, raw)  # 그리는 동안 다른 요청이 멈추지 않게
    except (OSError, ValueError):
        return None
    storage.put_private_bytes(thumb_key, data, PART_VIEW_CONTENT_TYPE if big else "image/jpeg")  # 로컬 저장소 · 저장 실패면 다음에 다시 만든다
    return data


def _worker_thumb_response(key: str, big: bool = False):
    """스위치 켜짐: 저장본이 있으면 그 바이트, 없으면 워커에 예약하고 이번만 원본으로 ``no-store`` 302. web 은 그림을 줄이지 않는다.

    로컬 저장소(개발)는 서명 주소가 없어 지금 길(web 이 만듦)로 간다. 원본이 없으면 404.
    """
    storage = get_storage()
    if getattr(storage, 'storage_type', None) not in ('r2', 's3'):
        return _made_response(key, big)
    thumb_key = part_view_key(key) if big else part_thumb_key(key)
    cached = storage.read_file_bytes(thumb_key) if storage.object_exists(thumb_key) else None
    if cached:
        return _image_response(cached, big)
    (schedule_part_view if big else schedule_part_thumb)(key)  # 큐가 없거나 막히면 조용히 건너뜀(원본이 계속 나간다)
    url = storage.get_download_url(key, expires_in=3600)
    if not url:
        abort(404)
    return _original_response(url)


def _original_response(url: str):
    """이번만 원본으로 — 다음에는 가벼운 그림을 다시 묻게 ``no-store`` 302."""
    response = redirect(url)
    response.headers['Cache-Control'] = 'no-store, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


def _made_response(key: str, big: bool):
    """web 이 만든 그림. 못 만들면 작은 그림은 404(카드는 파일 표), 크게 보기는 원본(빈 화면이 되지 않게)."""
    data = _thumb_bytes(key, big)
    if data is not None:
        return _image_response(data, big)
    if not big:
        abort(404)
    return _original_response(f"/api/files/view/{quote(key)}")


def _image_response(data: bytes, big: bool = False) -> Response:
    """그림 바이트 응답(30일 immutable 캐시)."""
    response = Response(data, mimetype=PART_VIEW_CONTENT_TYPE if big else 'image/jpeg')
    response.headers['Cache-Control'] = PART_THUMB_CACHE_CONTROL
    return response


@erp_production_page_bp.route('/production/parts/thumb/<int:order_id>')
@login_required
def erp_production_part_thumb(order_id: int):
    """도면 카드 작은 그림(긴 변 720px JPEG). ``size=big`` 은 크게 보기 그림(긴 변 1,920px WebP), ``note=`` 는 생산 기록 그림의 크게 보기.

    생산 화면을 볼 수 없는 사람 403, 읽을 수 없는 주문 · 지금 확정 도면이 아닌 key · 그림이 아니면 404.
    """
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
    note = (request.args.get('note') or '').strip()
    key = note or (request.args.get('key') or '').strip()
    big = bool(note) or request.args.get('size') == 'big'
    entry = _live_note_entry(order_id, note) if note else _current_entry(order, key) if key else None
    if entry is None or not is_part_thumb_image(entry):
        abort(404)
    if part_thumb_worker_enabled():
        return _worker_thumb_response(key, big)
    return _made_response(key, big)
