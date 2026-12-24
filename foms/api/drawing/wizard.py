"""도면 작업실 "도면 마법사" API (P1 백엔드).

- GET  ``/api/orders/<id>/drawing-wizard``        상태·자동채움 기본값·저장권한 조회
- PUT  ``/api/orders/<id>/drawing-wizard``         시트 상태 검증·낙관적 충돌 확인 후 저장
- POST ``/api/orders/<id>/drawing-wizard/asset``   이미지 에셋 업로드(R2-only, 참조 key 반환)

상태 JSON은 ``structured_data['drawing_wizard']`` 단일 키에 저장한다
(``copy.deepcopy`` + ``flag_modified`` 패턴). 이미지는 base64 인라인을 금지하고
반드시 ``orders/<id>/drawing_wizard/`` 접두 업로드 참조여야 한다(설계서 §1.3, §5).
"""

import copy
import hashlib
import io
import json
import logging
import os
import re
from functools import partial
from typing import Callable, Optional

from flask import Blueprint, Response, jsonify, request, session
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.datastructures import FileStorage

from db import get_db
from models import DrawingWizardPending, Order, OrderAttachment, OrderEvent, User
from foms.services.orders.revision import (
    MutationResult,
    RevisionError,
    execute_order_mutation,
    execute_single_order_write,
    lock_order_row,
)
from foms.services.orders.drawing_key_safety import split_deletable_keys
from foms.services.orders.drawing_assignee_write import maybe_auto_assign_wizard_saver
from foms.services.orders.drawing_transfer import clean_sheet_id, clean_sheet_sig
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.drawing_transfer_plan import pending_send_mode
from foms.services.orders.drawing_factory import factory_by_sheet
from foms.services.orders.drawing_blank_sheet import NO_SHEET_TO_SEND_MESSAGE, blank_sheet_ids
from foms.services.orders.item_no_drawing import is_no_drawing
from foms.services.shipment.orderer_logos import load_entries as load_logo_entries, logo_options
from foms.api.drawing.as_drawing import run_as_transfer
from foms.services.orders.as_drawing import (
    apply_sheet_lock,
    current_round as current_as_round,
    is_as_drawing_stage,
    sheet_png_block_reason,
)
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.orders.drawing_wizard_pending import (
    DrawingWizardPendingError,
    mark_delete_pending,
    record_pending,
)
from foms.services.files.cpu_offload import run_cpu
from foms.services.image_margin_trim import trim_uniform_margins
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.web.auth import login_required, get_user_by_id, log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.files.list_thumb import list_thumb_url
from foms.services.storage import get_storage
from foms.services.drawing_wizard_defaults import build_wizard_defaults, resolve_assignee_drew_en
from foms.services.drawing_wizard_bom_rules import (
    BOM_RULES_POLICY_ID,
    DEFAULT_RULES as BOM_DEFAULT_RULES,
    BomRulesError,
    load_bom_rules,
    update_bom_rules,
)
from foms.services.drawing_wizard_presets import (
    WIZ_PRESET_POLICY_ID,
    WizardPresetError,
    current_presets_version,
    load_wizard_presets,
    update_wizard_presets,
)
from foms.services import drawing_wizard_part_memory as part_memory
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.erp_product_items import build_product_items_for_order
from foms.services.erp_display import _erp_coerce_item_price_krw

logger = logging.getLogger(__name__)

erp_orders_drawing_wizard_bp = Blueprint(
    'erp_orders_drawing_wizard',
    __name__,
    url_prefix='/api/orders',
)

_MAX_STATE_BYTES = 64 * 1024
_MAX_SHEETS = 10
_MAX_OBJECTS_PER_SHEET = 200
_MAX_SHEET_NAME_LEN = 50
_MAX_FORM_VALUE_LEN = 500
_MAX_TEXT_LEN = 2000
_MAX_TEXT_RUNS = 60
_MAX_ASSET_BYTES = 10 * 1024 * 1024
# 버전 이력 — 전달 시점 시트 상태 스냅샷 포인터 최대 보관 수(초과 시 오래된 것부터 제거).
_MAX_VERSIONS = 30
_ALLOWED_ASSET_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.gif')
_ASSET_RAW_MIMETYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
}
_ALLOWED_TEXT_SIZES = (14, 17, 20, 24, 28, 32, 36, 40)
_ALLOWED_ALIGNS = ('left', 'center')
_ALLOWED_OBJECT_TYPES = ('text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen')
_ALLOWED_STROKE_WIDTHS = (1, 2, 3)
# 프리핸드 펜 획: points(x,y 쌍) 상한 = 200점(=400 coords). 64KB·200객체 캡 보호를 위해
# 프론트가 점 단순화(거리 threshold) + 상한 도달 시 자동 분할 커밋으로 협조한다.
_PEN_MAX_POINTS = 400
# 펜 선 굵기(px) 허용 범위 — 팔레트 2/4/7 + select 모드 도형 편집(1~3)까지 포용하는 양수 범위.
_PEN_MIN_WIDTH, _PEN_MAX_WIDTH = 1, 20
_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')

# 그림 종류 이름표(optional ``part``) — 브라우저 AI 자동 분류 결과와 사람 수정 기록.
# 설계 정본: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md §3.1
_PART_LABELS = (
    '정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판',
    '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류',   # 탑뷰 · 사이드뷰 2026-10-28(숫자키 없음)
)
_PART_SOURCES = ('ai', 'user')
# arr = 자동 배치가 놓은 자리 [x, y, w, h] — 지금 자리와 견줘 사람이 옮긴 거리를 잰다(설계서 §3.2 기록).
_PART_FIELDS = frozenset({'label', 'src', 'ai', 'conf', 'head', 'arr'})
_PART_HEAD_RE = re.compile(r'^[A-Za-z0-9._-]{1,16}$')
_PART_ARR_XY = (-2000, 5000)
_PART_ARR_WH = (1, 5000)

# AI 도면팀원 검수 메모 기록(optional 시트 ``review``) — 끈 메모 · 보인 메모 key 목록(학습 요약이 메모마다 센다).
# 설계 정본: docs/plans/2026-10-27-drawing-ai-teammate-spec.md §2 A1 · 브라우저 계약 static/js/drawing/review-memo.js
_REVIEW_FIELDS = ('off', 'seen')
_REVIEW_KEY_RE = re.compile(r'^[0-9A-Za-z가-힣:_.-]{1,40}$')
_MAX_REVIEW_KEYS = 40

# 자재표 계산 칸(optional 시트 ``calc``) — 입력값·마지막 계산 글자·규칙 판·모드(그림자/넣기).
# 설계 정본: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md §3.3 · §3.6
_CALC_FIELDS = frozenset({'in', 'out', 'rules', 'mode'})
_CALC_MODES = ('shadow', 'insert')
_CALC_RULES_RE = re.compile(r'^[A-Za-z0-9._-]{1,16}$')
_CALC_CHOICES = {
    'line': ('mold', 'nomold', 'slide', 'other'),
    'handle': ('phoenix', 'other'),
    'nomold': ('ceiling', 'std'),
}
_CALC_NUMBERS = {
    'W': (0, 20000), 'D': (0, 2000), 'H': (0, 5000), 'zone': (0, 3000),
    'door_h': (0, 5000), 'ep': (0, 4), 'sr_l': (0, 1000), 'sr_r': (0, 1000),
}
_CALC_MOD_NUMBERS = {'w': (0, 5000), 'doors': (0, 4), 'drawers': (0, 6), 'rods': (0, 3)}
_MAX_CALC_MODS = 24
_MAX_CALC_OUT_LEN = 2000
_MAX_CALC_BYTES = 4096

# 제품별 도면 시트 — 시트 승격 값(제품 리스트 인덱스)
_MAX_PRODUCT_INDEX = 199
# 실측 사진 사이드 참조 — 첨부 category(주문 상세 실측 이미지와 동일 3종)
_MEASURE_PHOTO_CATEGORIES = ('measurement', 'measure_photo', 'photo')

# 표 레이아웃(열/행 경계) 승격 값 — 서버는 타입·범위만 검증(증가순·간격은 클라 책임).
_LAYOUT_X_MIN, _LAYOUT_X_MAX = 41, 1439       # 외곽 40/1440 안쪽
_LAYOUT_Y_MIN, _LAYOUT_Y_MAX = 900, 999       # 외곽 899/1000 안쪽
_LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX = 100, 980   # 표 상단선(top) 이동 허용 범위(optional)
_MAX_LAYOUT_COLS = 12
_MAX_LAYOUT_ROWS = 6
_CELL_FONT_MIN, _CELL_FONT_MAX = 10, 28

_MSG_NOT_FOUND = '주문을 찾을 수 없습니다.'
_MSG_FORBIDDEN = '도면 담당자·도면팀 또는 관리자만 저장할 수 있습니다.'
#: 클라가 기대한 서버 wizard 상태가 사라졌을 때의 409 문구(``conflict_reason='vanished'``).
_MSG_STATE_VANISHED = '서버에 저장된 도면 상태를 찾을 수 없습니다. 새로고침해 다시 확인해 주세요.'

#: PUT 페이로드에서 클라이언트가 소유·갱신할 수 있는 wizard 상태 최상위 키(허용 목록).
#: 이 목록 밖 키(pending·versions·updated_* 등 서버 소유)는 클라가 덮거나 주입할 수 없다(P0-4).
_CLIENT_OWNED_STATE_KEYS = ('v', 'sheets')

#: REV-00 receipt·idempotency scope 용 정책 id. authz POLICY_REGISTRY 의 DRAWING_ASSIGNED
#: (route 권한 판정)와는 별개이며 receipt 저장 scope 만 식별한다.
DRAWING_WIZARD_PUT_POLICY_ID = 'DRAWING_WIZARD_PUT'
# 마법사 부가 쓰기 3곳(시트 PNG 대기 등록 · 대기 삭제 · 버전 스냅샷) — 행 잠금 + 버전 +1(2026-09-30).
DRAWING_WIZARD_SHEET_PNG_POLICY_ID = 'DRAWING_WIZARD_SHEET_PNG'
DRAWING_WIZARD_PENDING_DELETE_POLICY_ID = 'DRAWING_WIZARD_PENDING_DELETE'
DRAWING_WIZARD_SNAPSHOT_POLICY_ID = 'DRAWING_WIZARD_SNAPSHOT'


def _load_order(db, order_id):
    """활성 ERP 주문을 로드한다(soft-delete·draft 제외). 없으면 None."""
    return db.query(Order).filter(
        Order.id == order_id,
        Order.active_filter(),
        Order.is_erp_order.is_(True),
    ).first()


def _load_structured_data(order) -> dict:
    """order.structured_data를 dict로 정규화(deepcopy)한다. 문자열이면 json.loads, 실패 시 {}."""
    raw = order.structured_data
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return {}
    return {}


def _lock_active_order(db, order_id):
    """첫 조회를 행 잠금으로(2a-1② 패턴) — 활성 ERP 주문 판정은 잠근 최신 행 위에서. 없으면 None."""
    order = lock_order_row(db, order_id)
    if order is None:
        return None
    return _load_order(db, order_id)


def _write_structured(db, order_id: int, actor_user_id: int, policy_id: str, payload: dict,
                      sd: dict) -> None:
    """잠근 주문에 ``sd`` 를 재대입·``flag_modified`` 하고 엔진이 버전을 1 올린다(커밋은 호출자)."""
    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        db, order_id=int(order_id), actor_user_id=actor_user_id,
        policy_id=policy_id, payload=payload, write=_write,
    )


def _deletable_after(db, order_id: int, sd_after: dict, keys) -> list:
    """커밋 뒤 지울 후보 중 "지워도 되는 key"만(공통 판정 drawing_key_safety, 스코프 drawing)."""
    cands = [k for k in (keys or []) if isinstance(k, str) and k]
    if not cands:
        return []
    deletable, _retained = split_deletable_keys(db, order_id, sd_after, cands, scope='drawing')
    return [k for k in cands if k in deletable]


def _versions_prefix(order_id: int) -> str:
    """주문별 버전 스냅샷 R2 접두사(경로 격리 검증·업로드 폴더 공용, 끝에 ``/``)."""
    return f"orders/{order_id}/drawing_wizard/versions/"


def _can_save_wizard(current_user, order) -> bool:
    """ADMIN 또는 도면 작업실 참여자만 저장할 수 있다."""
    return bool(
        current_user
        and (current_user.role == 'ADMIN' or is_drawing_workbench_participant(current_user, order))
    )


def _audit_auto_assign(order, assigned: dict | None) -> None:
    """마법사 저장이 도면 담당을 자동 지정했으면 수동 지정과 같은 감사 행위로 남긴다(커밋은 호출자)."""
    if not assigned:
        return
    _audit_wizard(order, "DRAFTSMAN_ASSIGNED", note="1명 배정 (마법사 저장 자동)", extra={
        "assignee_user_ids": [assigned['user_id']], "bulk": False, "auto": True,
        "change_method": "WIZARD_AUTO",
    })


def _invalidate_after_auto_assign(assigned: dict | None) -> None:
    """자동 지정이 커밋됐으면 수동 지정 API 와 같이 도면·주문 목록 캐시를 비운다(best-effort)."""
    if not assigned:
        return
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    except Exception as err:  # fail-open: 캐시는 TTL 로 결국 맞춰진다
        logger.warning("wizard auto-assign cache invalidate failed: %s", err, exc_info=True)


def _parse_item_index(raw) -> int | None:
    """``?item=N`` 쿼리를 정수 인덱스로 파싱한다. 없거나 음수·비정수면 None(집계 모드)."""
    if raw is None:
        return None
    try:
        idx = int(raw)
    except (TypeError, ValueError):
        return None
    return idx if idx >= 0 else None


def _product_spec(item: dict) -> str:
    """제품 규격 표시값: width×depth×height(셋 다 있을 때), 아니면 ``spec`` 원문."""
    width = item.get('width')
    depth = item.get('depth')
    height = item.get('height')
    if width and depth and height:
        return f"{width}×{depth}×{height}"
    return str(item.get('spec') or '').strip()


def _product_price(item: dict) -> int | None:
    """제품 금액(원) 정수. 값이 없으면 None(가격 미입력)."""
    raw = item.get('price')
    if raw is None or raw == '' or raw is False:
        return None
    return _erp_coerce_item_price_krw(item)


def _build_products(db, order) -> list[dict]:
    """마법사 좌측 제품 리스트 소스 [{index, name, spec, price}] 를 구성한다.

    ``build_product_items_for_order`` 정규화 결과(이름/규격/가격)를 재사용한다.
    "도면 없음" 품목은 ``no_drawing: True`` 를 더한다(아닌 품목은 키 없음 — 설계서 2026-12-16 (B)).
    품목 번호(index)는 주문 품목 순서 그대로라 빼지 않고 표시만 한다.
    """
    products = []
    for idx, item in enumerate(build_product_items_for_order(db, order)):
        row = {
            'index': idx,
            'name': str(item.get('product_name') or '').strip(),
            'spec': _product_spec(item),
            'price': _product_price(item),
        }
        if is_no_drawing(item):
            row['no_drawing'] = True
        products.append(row)
    return products


def _build_measure_photos(db, order) -> list[dict]:
    """실측 사진 사이드 참조 소스 [{key, filename, item_index, thumb_url}] 를 구성한다.

    주문 실측 첨부(``measurement``/``measure_photo``/``photo``)를 최신순으로 모아,
    ``item_index`` 가 제품 범위를 벗어나거나 음수·None 이면 공통(``item_index=None``)으로
    정규화한다(주문 상세의 common_measure_photos 규칙과 동일). ``thumb_url`` 은 64px 칸 · V2 점수 매기기(48px
    캔버스)용 작은 그림 — 원본이 그림이면 320px 작은 그림 길(SPEC 2026-11-19, 흰 바탕 · 회전 반영 · 30일 캐시),
    아니면 지금처럼 ``thumbnail_key`` 우선(없으면 ``storage_key``)의 ``/api/files/view/`` 경로다. 눌러 넣기는
    ``key`` 로 원본을 복사한다(``import-attachment``). 실측 원본은 읽기만 하며 변경하지 않는다.
    """
    order_id = getattr(order, 'id', None)
    if not order_id:
        return []
    product_count = len(build_product_items_for_order(db, order))
    photos = []
    for att in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(list(_MEASURE_PHOTO_CATEGORIES)),
    ).order_by(OrderAttachment.created_at.desc()).all():
        raw_index = getattr(att, 'item_index', None)
        try:
            item_index = int(raw_index) if raw_index is not None else None
        except (TypeError, ValueError):
            item_index = None
        if item_index is not None and not (0 <= item_index < product_count):
            item_index = None
        thumb_source = att.thumbnail_key or att.storage_key
        photos.append({
            'key': att.storage_key,
            'filename': att.filename,
            'item_index': item_index,
            'thumb_url': list_thumb_url(att.storage_key) or f'/api/files/view/{thumb_source}',
        })
    return photos


def _is_number(value) -> bool:
    """bool이 아닌 int/float이면 True."""
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _is_number_in_range(value, low: float, high: float) -> bool:
    """value가 숫자이고 [low, high] 범위에 있으면 True."""
    return _is_number(value) and low <= value <= high


def _validate_text_runs(obj: dict) -> str | None:
    """optional ``runs``(글자 단위 스타일 런) 검증. 없으면 통과(하위호환 단색 텍스트).

    각 런은 ``{t: str, c: '#rrggbb', b: bool}``. 런 개수 ≤ 60, t 길이 합계 ≤ _MAX_TEXT_LEN,
    런 t 를 순서대로 이은 문자열이 플레인 합본 ``text`` 와 정확히 일치해야 한다(SSOT).
    """
    if 'runs' not in obj:
        return None
    runs = obj.get('runs')
    if not isinstance(runs, list) or len(runs) > _MAX_TEXT_RUNS:
        return f'텍스트 스타일 런은 최대 {_MAX_TEXT_RUNS}개까지 허용됩니다.'
    total_len = 0
    joined = []
    for run in runs:
        if not isinstance(run, dict):
            return '텍스트 스타일 런 형식이 올바르지 않습니다.'
        run_text = run.get('t')
        if not isinstance(run_text, str):
            return '텍스트 스타일 런 내용이 올바르지 않습니다.'
        total_len += len(run_text)
        if total_len > _MAX_TEXT_LEN:
            return f'텍스트 내용이 올바르지 않습니다(최대 {_MAX_TEXT_LEN}자).'
        run_color = run.get('c')
        if not isinstance(run_color, str) or not _COLOR_RE.match(run_color):
            return '텍스트 스타일 런 색상 값이 올바르지 않습니다.'
        if not isinstance(run.get('b'), bool):
            return '텍스트 스타일 런 굵기 값이 올바르지 않습니다.'
        joined.append(run_text)
    if ''.join(joined) != obj.get('text'):
        return '텍스트 스타일 런과 본문이 일치하지 않습니다.'
    return None


def _validate_text_object(obj: dict) -> str | None:
    """텍스트 객체 필드 검증. 정상이면 None, 오류면 메시지.

    ``text``(플레인 합본)·``size``·``color``·``bold``·``align`` 는 필수이며,
    optional ``runs`` 가 있으면 글자 단위 스타일을 추가 검증한다(하위호환).
    optional ``autoWidth``(bool)는 자동 폭(hug)/고정 폭(word-wrap) 모드 플래그로,
    있으면 불리언이어야 한다(``w`` 는 auto·fixed 모두 항상 숫자로 저장·검증됨).
    """
    text = obj.get('text')
    if not isinstance(text, str) or len(text) > _MAX_TEXT_LEN:
        return f'텍스트 내용이 올바르지 않습니다(최대 {_MAX_TEXT_LEN}자).'
    if obj.get('size') not in _ALLOWED_TEXT_SIZES:
        return '텍스트 크기 값이 올바르지 않습니다.'
    color = obj.get('color')
    if not isinstance(color, str) or not _COLOR_RE.match(color):
        return '텍스트 색상 값이 올바르지 않습니다.'
    if not isinstance(obj.get('bold'), bool):
        return '텍스트 굵기 값이 올바르지 않습니다.'
    if obj.get('align') not in _ALLOWED_ALIGNS:
        return '텍스트 정렬 값이 올바르지 않습니다.'
    if 'autoWidth' in obj and not isinstance(obj['autoWidth'], bool):
        return '텍스트 자동 폭 값이 올바르지 않습니다.'
    return _validate_text_runs(obj)


def _validate_image_object(obj: dict, order_id: int) -> str | None:
    """이미지 객체 필드 검증(경로 격리·base64 인라인 차단 포함)."""
    if not _is_number_in_range(obj.get('h'), 1, 3000):
        return '이미지 높이가 범위를 벗어났습니다.'
    key = obj.get('key')
    if not isinstance(key, str) or not key:
        return '이미지 참조 키가 올바르지 않습니다.'
    if key.startswith('data:'):
        return '이미지는 base64 인라인이 아닌 업로드 참조여야 합니다.'
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return '이미지 참조 키 경로가 올바르지 않습니다.'
    for dim_key in ('natural_w', 'natural_h'):
        if dim_key in obj and not _is_number(obj.get(dim_key)):
            return '이미지 원본 치수 값이 올바르지 않습니다.'
    if 'part' in obj:
        return _validate_part(obj['part'])
    return None


def _validate_part(part) -> str | None:
    """optional ``part``(그림 종류 이름표) 검증 — 닫힌 목록 label·출처(ai/user)·확신 0~1·판 번호·자동 배치 자리."""
    if not isinstance(part, dict) or not set(part) <= _PART_FIELDS:
        return '그림 종류 형식이 올바르지 않습니다.'
    if part.get('label') not in _PART_LABELS:
        return '그림 종류 값이 올바르지 않습니다.'
    if part.get('src') not in _PART_SOURCES:
        return '그림 종류 출처 값이 올바르지 않습니다.'
    if 'ai' in part and part['ai'] not in _PART_LABELS:
        return '그림 종류 AI 짐작 값이 올바르지 않습니다.'
    if 'conf' in part and not _is_number_in_range(part['conf'], 0, 1):
        return '그림 종류 확신 값이 올바르지 않습니다.'
    if 'head' in part and not (isinstance(part['head'], str) and _PART_HEAD_RE.match(part['head'])):
        return '그림 종류 판 번호가 올바르지 않습니다.'
    if 'arr' in part and not _is_part_arr(part['arr']):
        return '그림 종류 자동 배치 자리 값이 올바르지 않습니다.'
    return None


def _is_part_arr(arr) -> bool:
    """``part.arr`` = [x, y, w, h] 숫자 4개 — x·y −2000~5000, w·h 1~5000."""
    if not isinstance(arr, list) or len(arr) != 4:
        return False
    x, y, w, h = arr
    return (
        _is_number_in_range(x, *_PART_ARR_XY)
        and _is_number_in_range(y, *_PART_ARR_XY)
        and _is_number_in_range(w, *_PART_ARR_WH)
        and _is_number_in_range(h, *_PART_ARR_WH)
    )


def _validate_calc_inputs(inputs) -> str | None:
    """``calc.in`` — 닫힌 선택값·숫자 범위·모듈 목록(최대 24개)."""
    allowed = set(_CALC_CHOICES) | set(_CALC_NUMBERS) | {'mods'}
    if not isinstance(inputs, dict) or not set(inputs) <= allowed:
        return '자재표 계산 입력 형식이 올바르지 않습니다.'
    for key, choices in _CALC_CHOICES.items():
        if key in inputs and inputs[key] not in choices:
            return '자재표 계산 선택 값이 올바르지 않습니다.'
    for key, (low, high) in _CALC_NUMBERS.items():
        if key in inputs and not _is_number_in_range(inputs[key], low, high):
            return '자재표 계산 숫자가 범위를 벗어났습니다.'
    mods = inputs.get('mods', [])
    if not isinstance(mods, list) or len(mods) > _MAX_CALC_MODS:
        return f'자재표 계산 모듈은 최대 {_MAX_CALC_MODS}개까지 허용됩니다.'
    for mod in mods:
        if not isinstance(mod, dict) or not set(mod) <= set(_CALC_MOD_NUMBERS):
            return '자재표 계산 모듈 형식이 올바르지 않습니다.'
        for key, (low, high) in _CALC_MOD_NUMBERS.items():
            if key in mod and not _is_number_in_range(mod[key], low, high):
                return '자재표 계산 모듈 숫자가 범위를 벗어났습니다.'
    return None


def _validate_review(review) -> str | None:
    """검수 메모 기록 ``{off?: [key], seen?: [key]}`` — 목록마다 key 40개 이하 · 겹침 없음(review-memo.js sanitize 와 같다)."""
    if not isinstance(review, dict) or not set(review) <= set(_REVIEW_FIELDS):
        return '검수 메모 기록 형식이 올바르지 않습니다.'
    for name in _REVIEW_FIELDS:
        keys = review.get(name)
        if keys is None:
            continue
        if (
            not isinstance(keys, list)
            or len(keys) > _MAX_REVIEW_KEYS
            or not all(isinstance(k, str) and _REVIEW_KEY_RE.fullmatch(k) for k in keys)
            or len(set(keys)) != len(keys)
        ):
            return '검수 메모 기록 형식이 올바르지 않습니다.'
    return None


def _validate_calc(calc) -> str | None:
    """optional 시트 ``calc``(자재표 계산 칸) 검증 — 닫힌 칸·모드·규칙 판·글자 길이·크기 상한."""
    if not isinstance(calc, dict) or not set(calc) <= _CALC_FIELDS:
        return '자재표 계산 형식이 올바르지 않습니다.'
    if calc.get('mode', 'shadow') not in _CALC_MODES:
        return '자재표 계산 모드 값이 올바르지 않습니다.'
    if 'rules' in calc and not (isinstance(calc['rules'], str) and _CALC_RULES_RE.match(calc['rules'])):
        return '자재표 계산 규칙 판 값이 올바르지 않습니다.'
    if 'out' in calc and not (isinstance(calc['out'], str) and len(calc['out']) <= _MAX_CALC_OUT_LEN):
        return '자재표 계산 결과 글자가 올바르지 않습니다.'
    inputs_error = _validate_calc_inputs(calc.get('in', {}))
    if inputs_error:
        return inputs_error
    if len(json.dumps(calc, ensure_ascii=False).encode('utf-8')) > _MAX_CALC_BYTES:
        return '자재표 계산 데이터가 너무 큽니다.'
    return None


def _validate_rotation(obj: dict) -> str | None:
    """공통 optional ``rotation``(있으면 -360~360 숫자). 없으면 통과."""
    if 'rotation' in obj and not _is_number_in_range(obj.get('rotation'), -360, 360):
        return '객체 회전 값이 올바르지 않습니다.'
    return None


def _validate_stroke(obj: dict) -> str | None:
    """도형 공통 선 속성: ``stroke`` ``#rrggbb`` + ``strokeWidth`` in (1,2,3)."""
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '도형 선 색상 값이 올바르지 않습니다.'
    stroke_width = obj.get('strokeWidth')
    if isinstance(stroke_width, bool) or stroke_width not in _ALLOWED_STROKE_WIDTHS:
        return '도형 선 굵기 값이 올바르지 않습니다.'
    return None


def _validate_shape_object(obj: dict) -> str | None:
    """rect/ellipse 필드 검증(높이 범위 + 선 속성). x/y/w 는 공통에서 검증됨."""
    if not _is_number_in_range(obj.get('h'), 1, 3000):
        return '도형 높이가 범위를 벗어났습니다.'
    return _validate_stroke(obj)


def _validate_line_object(obj: dict) -> str | None:
    """arrow/line 필드 검증. ``points`` 숫자 4개(각 -2000~4000) + 선 속성.

    x/y/w 는 요구하지 않으며, 존재하면 숫자인지만 확인한다.
    """
    points = obj.get('points')
    if not isinstance(points, list) or len(points) != 4:
        return '도형 점 좌표(points)는 숫자 4개여야 합니다.'
    for coord in points:
        if not _is_number_in_range(coord, -2000, 4000):
            return '도형 점 좌표가 범위를 벗어났습니다.'
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not _is_number(obj.get(opt_key)):
            return '도형 좌표 값이 올바르지 않습니다.'
    return _validate_stroke(obj)


def _validate_pen_object(obj: dict) -> str | None:
    """프리핸드 펜 획 검증. ``points`` 짝수 개(4~``_PEN_MAX_POINTS``, 각 -2000~4000) +
    선 색(``#rrggbb``) + 양수 ``strokeWidth``(1~20).

    arrow/line 과 달리 점 개수가 가변(스트로크)이라 별도 상한을 둔다. x/y/w 는 요구하지
    않으며(points 기반), 존재하면 숫자인지만 확인한다. optional ``opacity``(형광펜 반투명)는
    있으면 0<x≤1 숫자여야 하며, 없으면 통과(하위호환 불투명 펜=1).
    """
    points = obj.get('points')
    if not isinstance(points, list):
        return '펜 획 좌표(points) 형식이 올바르지 않습니다.'
    count = len(points)
    if count < 4 or count % 2 != 0:
        return '펜 획 좌표(points)는 짝수 개(최소 4개)여야 합니다.'
    if count > _PEN_MAX_POINTS:
        return f'펜 획 좌표가 너무 많습니다(최대 {_PEN_MAX_POINTS}개).'
    for coord in points:
        if not _is_number_in_range(coord, -2000, 4000):
            return '펜 획 좌표가 범위를 벗어났습니다.'
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '펜 선 색상 값이 올바르지 않습니다.'
    stroke_width = obj.get('strokeWidth')
    if isinstance(stroke_width, bool) or not _is_number_in_range(stroke_width, _PEN_MIN_WIDTH, _PEN_MAX_WIDTH):
        return '펜 선 굵기 값이 올바르지 않습니다.'
    if 'opacity' in obj:
        opacity = obj.get('opacity')
        if not _is_number(opacity) or not (0 < opacity <= 1):
            return '펜 불투명도 값이 올바르지 않습니다.'
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not _is_number(obj.get(opt_key)):
            return '펜 좌표 값이 올바르지 않습니다.'
    return None


def _validate_object(obj, order_id: int) -> str | None:
    """객체 공통 필드(type/rotation)를 검증한 뒤 유형별 검증에 위임한다.

    허용 유형은 7종(text/image/rect/ellipse/arrow/line/pen). text/image/rect/ellipse 는
    공통 x/y/w 범위를 요구하고, arrow/line/pen 은 ``points`` 기반이라 x/y/w 를 요구하지 않는다.
    ``rotation`` 은 모든 유형 공통 optional(-360~360).
    """
    if not isinstance(obj, dict):
        return '객체 형식이 올바르지 않습니다.'
    obj_type = obj.get('type')
    if obj_type not in _ALLOWED_OBJECT_TYPES:
        return '지원하지 않는 객체 유형입니다.'
    rotation_error = _validate_rotation(obj)
    if rotation_error:
        return rotation_error
    # optional 잠금(locked, 모든 유형)·이미지 뒤집기(flipX/flipY) — 있으면 불리언이어야 한다.
    for flag_key in ('locked', 'flipX', 'flipY'):
        if flag_key in obj and not isinstance(obj[flag_key], bool):
            return '객체 잠금/뒤집기 값이 올바르지 않습니다.'
    if obj_type in ('arrow', 'line'):
        return _validate_line_object(obj)
    if obj_type == 'pen':
        return _validate_pen_object(obj)
    if not _is_number_in_range(obj.get('x'), -2000, 4000):
        return '객체 x 좌표가 범위를 벗어났습니다.'
    if not _is_number_in_range(obj.get('y'), -2000, 4000):
        return '객체 y 좌표가 범위를 벗어났습니다.'
    if not _is_number_in_range(obj.get('w'), 1, 3000):
        return '객체 너비가 범위를 벗어났습니다.'
    if obj_type == 'text':
        return _validate_text_object(obj)
    if obj_type == 'image':
        return _validate_image_object(obj, order_id)
    return _validate_shape_object(obj)


def _validate_layout(layout) -> str | None:
    """폼 ``layout``(표 열/행 경계) 구조 검증.

    ``cols``/``rows`` 는 숫자 리스트(각 길이 캡·좌표 범위), ``addr``/``top`` 은 optional 숫자.
    증가순·최소간격은 클라이언트 책임이며 서버는 타입·범위만 확인한다(설계서 I-5).
    ``top`` 은 하단 표 상단선(y) 위치로, 없으면(구 저장분) 통과한다.
    """
    if not isinstance(layout, dict):
        return '폼 layout 형식이 올바르지 않습니다.'
    cols = layout.get('cols')
    if not isinstance(cols, list) or len(cols) > _MAX_LAYOUT_COLS:
        return '폼 layout cols 형식이 올바르지 않습니다.'
    for col in cols:
        if not _is_number_in_range(col, _LAYOUT_X_MIN, _LAYOUT_X_MAX):
            return '폼 layout cols 값이 범위를 벗어났습니다.'
    if 'addr' in layout and not _is_number_in_range(layout.get('addr'), _LAYOUT_X_MIN, _LAYOUT_X_MAX):
        return '폼 layout addr 값이 범위를 벗어났습니다.'
    if 'top' in layout and not _is_number_in_range(layout.get('top'), _LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX):
        return '폼 layout top 값이 범위를 벗어났습니다.'
    rows = layout.get('rows')
    if not isinstance(rows, list) or len(rows) > _MAX_LAYOUT_ROWS:
        return '폼 layout rows 형식이 올바르지 않습니다.'
    for row in rows:
        if not _is_number_in_range(row, _LAYOUT_Y_MIN, _LAYOUT_Y_MAX):
            return '폼 layout rows 값이 범위를 벗어났습니다.'
    return None


def _validate_form(form: dict) -> str | None:
    """폼 값은 문자열(≤500자). 예외: ``checks``=dict[str,bool], ``layout``=경계 dict,
    ``cell_font``=10~28 숫자."""
    for key, value in form.items():
        if key == 'checks':
            if not isinstance(value, dict):
                return '폼 checks 형식이 올바르지 않습니다.'
            for check_value in value.values():
                if not isinstance(check_value, bool):
                    return '폼 checks 값은 참/거짓이어야 합니다.'
            continue
        if key == 'layout':
            layout_error = _validate_layout(value)
            if layout_error:
                return layout_error
            continue
        if key == 'cell_font':
            if not _is_number_in_range(value, _CELL_FONT_MIN, _CELL_FONT_MAX):
                return '폼 글자 크기 값이 올바르지 않습니다.'
            continue
        if not isinstance(value, str):
            return '폼 값 형식이 올바르지 않습니다.'
        if len(value) > _MAX_FORM_VALUE_LEN:
            return f'폼 값은 {_MAX_FORM_VALUE_LEN}자를 넘을 수 없습니다.'
    return None


def _validate_sheet(sheet, order_id: int) -> str | None:
    """개별 시트의 id/name/form/objects 구조를 검증한다.

    제품별 도면 시트 승격 값(optional): ``product_index``(제품 리스트 인덱스,
    0~199)와 ``attachment_id``(도면 탭 첨부 식별자, 양의 정수)를 허용한다. 둘 다
    없거나 ``None`` 이면 통과(구 저장분·비-제품 시트). 자재표 계산 칸(optional ``calc``)은
    :func:`_validate_calc` 가 본다.
    """
    if not isinstance(sheet, dict):
        return '시트 형식이 올바르지 않습니다.'
    if not isinstance(sheet.get('id'), str) or not isinstance(sheet.get('name'), str):
        return '시트 id/이름 형식이 올바르지 않습니다.'
    if len(sheet['name']) > _MAX_SHEET_NAME_LEN:
        return f'시트 이름은 {_MAX_SHEET_NAME_LEN}자를 넘을 수 없습니다.'
    product_index = sheet.get('product_index')
    if product_index is not None and (
        isinstance(product_index, bool)
        or not isinstance(product_index, int)
        or not (0 <= product_index <= _MAX_PRODUCT_INDEX)
    ):
        return '시트 제품 인덱스 값이 올바르지 않습니다.'
    attachment_id = sheet.get('attachment_id')
    if attachment_id is not None and (
        isinstance(attachment_id, bool)
        or not isinstance(attachment_id, int)
        or attachment_id < 0
    ):
        return '시트 첨부 식별자 값이 올바르지 않습니다.'
    if 'calc' in sheet:
        calc_error = _validate_calc(sheet['calc'])
        if calc_error:
            return calc_error
    if 'review' in sheet:
        review_error = _validate_review(sheet['review'])
        if review_error:
            return review_error
    form = sheet.get('form')
    if not isinstance(form, dict):
        return '시트 폼 형식이 올바르지 않습니다.'
    form_error = _validate_form(form)
    if form_error:
        return form_error
    objects = sheet.get('objects')
    if not isinstance(objects, list) or len(objects) > _MAX_OBJECTS_PER_SHEET:
        return f'시트 객체는 최대 {_MAX_OBJECTS_PER_SHEET}개까지 허용됩니다.'
    for obj in objects:
        obj_error = _validate_object(obj, order_id)
        if obj_error:
            return obj_error
    return None


def _count_dup_object_ids(sheets: list) -> int:
    """시트를 앞에서부터 보며 이미 나온 객체 id 를 다시 만난 수(시트 사이·한 시트 안 모두)."""
    seen: set[str] = set()
    dup = 0
    for sheet in sheets:
        for obj in (sheet.get('objects') or []) if isinstance(sheet, dict) else []:
            oid = obj.get('id') if isinstance(obj, dict) else None
            if not isinstance(oid, str) or not oid:
                continue
            if oid in seen:
                dup += 1
            seen.add(oid)
    return dup


def _validate_wizard_state(state, order_id: int) -> str | None:
    """도면 마법사 상태 스키마·크기 캡을 검증한다(설계서 §5). 정상이면 None."""
    if not isinstance(state, dict):
        return '저장 데이터 형식이 올바르지 않습니다.'
    if state.get('v') != 1:
        return '지원하지 않는 저장 버전입니다.'
    sheets = state.get('sheets')
    if not isinstance(sheets, list):
        return '시트 목록 형식이 올바르지 않습니다.'
    if len(sheets) > _MAX_SHEETS:
        return f'시트는 최대 {_MAX_SHEETS}장까지 저장할 수 있습니다.'
    for sheet in sheets:
        sheet_error = _validate_sheet(sheet, order_id)
        if sheet_error:
            return sheet_error
    dup = _count_dup_object_ids(sheets)
    if dup:
        # 1판은 기록만 한다(설계서 2026-10-26 §1.2-3) — 운영에서 2주 동안 0건이면 거절(400)로 바꾸는 PR 을 따로 낸다.
        # 브라우저가 불러올 때·저장 직전에 겹친 id 를 떼므로(sheet-ids.js) 여기 오는 것은 옛 화면이거나 새 버그 길이다.
        logger.warning("DRAWING_WIZARD_DUP_OBJECT_ID order=%s dup=%s", order_id, dup)
    try:
        serialized = json.dumps(state, ensure_ascii=False).encode('utf-8')
    except (TypeError, ValueError):
        return '저장 데이터를 직렬화할 수 없습니다.'
    if len(serialized) > _MAX_STATE_BYTES:
        return '저장 데이터가 너무 큽니다(64KB 초과). 이미지는 반드시 업로드 참조여야 합니다.'
    return None


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard', methods=['GET'])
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


class _WizardStaleError(Exception):
    """PUT 낙관적 잠금 충돌. FOR UPDATE 락 아래에서 감지한다.

    현재 서버 상태의 ``updated_at``/``updated_by_name`` 을 실어 클라이언트가 어떤 저장에
    밀렸는지 409 응답으로 알린다.

    ``reason`` 은 충돌의 종류이며 409 본문의 ``conflict_reason`` 으로 그대로 나간다.

    * ``'stale'`` — 다른 사용자가 먼저 저장했다(``base_updated_at`` 이 서버 최신과 다르다).
      서버 상태는 살아 있으므로 클라이언트는 ``server_updated_at`` 을 채택해 이어갈 수 있다.
    * ``'vanished'`` — 클라이언트가 기대한 서버 상태가 **사라졌다**(``drawing_wizard`` 키
      자체가 없다). 채택할 서버 값이 없어 ``server_updated_*`` 는 None 이고, 클라이언트는
      다시 불러와야 한다.
    """

    def __init__(self, server_updated_at: Optional[str], server_updated_by_name: Optional[str],
                 reason: str = 'stale'):
        super().__init__(f'drawing wizard state is {reason}')
        self.server_updated_at = server_updated_at
        self.server_updated_by_name = server_updated_by_name
        self.reason = reason


def _project_wizard_state(saved: Optional[dict], state: dict) -> dict:
    """클라 페이로드에서 허용 필드만 서버 보존 상태 위에 얹어 정본 wizard 상태를 만든다.

    서버 소유 필드(pending·versions·updated_* 등)는 ``saved`` 에서 그대로 보존하고,
    클라가 보낸 허용 목록(``_CLIENT_OWNED_STATE_KEYS``) 밖 키는 무시한다. 이렇게 해서
    부분 페이로드가 서버 필드를 비우거나(소실) 위조 값을 주입하는 P0-4 를 근본 차단한다.

    :param saved: 서버에 저장된 현재 wizard 상태 dict, 또는 최초 저장이면 ``None``.
    :param state: 검증을 통과한 클라이언트 페이로드(``v``·``sheets`` 등).
    :returns: 저장할 wizard 상태 dict(deepcopy 기반; 호출자가 updated_* 를 덧씌운다).
    """
    projected = copy.deepcopy(saved) if isinstance(saved, dict) else {}
    for key in _CLIENT_OWNED_STATE_KEYS:
        if key in state:
            projected[key] = copy.deepcopy(state[key])
    return projected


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


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard', methods=['PUT'])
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



def _audit_wizard(order, action: str, note: str | None = None, extra: dict | None = None,
                  *, auto_commit: bool = False) -> None:
    """도면 마법사 행위 1건을 구조화 감사로 남긴다(문장은 표시 SSOT 가 만든다).

    :param order: 대상 :class:`~models.Order`.
    :param action: 행위 코드(``DRAWING_WIZARD_SAVED`` 등).
    :param note: 문장 뒤에 붙일 짧은 부연(시트명·파일명).
    :param extra: ``detail`` 에 추가로 담을 구조화 값.
    :param auto_commit: 라우트가 뒤에서 커밋하지 않는 경로(에셋 업로드)만 True.
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=action, note=note, **context),
        session.get('user_id'),
        auto_commit=auto_commit,
        action=action, target_type="order", target_id=int(order.id),
        detail={**(extra or {}), **context},
    )


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/asset', methods=['POST'])
@login_required
def api_post_drawing_wizard_asset(order_id):
    """도면 마법사 이미지 에셋을 업로드하고 참조 key를 반환한다(OrderAttachment 미생성)."""
    try:
        db = get_db()
        order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        file = request.files.get('file')
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in _ALLOWED_ASSET_EXTENSIONS:
            return jsonify({'success': False, 'message': '이미지 파일만 업로드할 수 있습니다.'}), 400

        # content_length는 신뢰 불가 → seek/tell로 실제 크기 확인.
        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > _MAX_ASSET_BYTES:
            return jsonify({'success': False, 'message': '이미지 용량이 너무 큽니다(최대 10MB).'}), 400

        # 여백 트림: 스케치업 렌더 PNG 의 흰 테두리를 잘라 저장한다. 마법사는 이미지를
        # 원본 크기 상자로 놓기 때문에 여백이 그대로 선택·리사이즈 영역이 되어, 여러 장을
        # 놓으면 서로 겹쳐 잡힌다. 판정이 서지 않으면 원본을 그대로 올린다(fail-open).
        # trim=0 = 사람이 [자르기]로 고른 자리 그대로 올린다(image-crop.js) — 여기서 또 자르면 놓인 자리가 어긋난다.
        upload_source = file
        trimmed = None if request.form.get('trim') == '0' else run_cpu(partial(trim_uniform_margins, ext=ext), file.read())
        file.seek(0)
        if trimmed is not None:
            upload_source = io.BytesIO(trimmed.data)

        storage = get_storage()
        result = storage.upload_file(upload_source, file.filename, f"orders/{order_id}/drawing_wizard/assets")
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드에 실패했습니다.'}), 500

        key = result.get('key')
        audit_extra = {"filename": file.filename, "storage_key": key}
        if trimmed is not None:
            audit_extra["trimmed"] = (
                f"{trimmed.original_width}x{trimmed.original_height}"
                f"->{trimmed.width}x{trimmed.height}"
            )
        _audit_wizard(order, "DRAWING_WIZARD_ASSET_ADDED", note=file.filename,
                      extra=audit_extra, auto_commit=True)
        payload = {
            'key': key,
            'view_url': f"/api/files/view/{key}",
            'filename': file.filename,
            'trimmed': trimmed is not None,
        }
        if trimmed is not None:
            payload['width'] = trimmed.width
            payload['height'] = trimmed.height
        return jsonify({'success': True, 'data': payload})
    except Exception as e:
        logger.error("drawing-wizard asset upload failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/import-attachment', methods=['POST'])
@login_required
def api_post_drawing_wizard_import_attachment(order_id):
    """실측 첨부를 마법사 에셋 폴더로 복사하고 참조 key를 반환한다(실측 원본 불변).

    실측 사진 키(``orders/<id>/...`` 접두)는 위저드 이미지 격리(``orders/<id>/drawing_wizard/``)
    규칙에 맞지 않으므로 인라인 참조가 불가능하다. 대신 요청 ``key`` 가 해당 주문의 실측
    첨부(``measurement``/``measure_photo``/``photo``)에 존재하는지 검증한 뒤, 원본 바이트를
    읽어 ``orders/<id>/drawing_wizard/assets/`` 로 새로 업로드한다(파일명 유지). OrderAttachment
    행은 만들지 않으며(위저드 에셋 관행), 실측 원본은 읽기만 하고 변경하지 않는다.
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
        key = data.get('key')
        if not isinstance(key, str) or not key:
            return jsonify({'success': False, 'message': '실측 사진 키가 없습니다.'}), 400

        # 해당 주문의 실측 첨부(3종)에 존재하는 key만 허용(타 주문·비실측 category 차단).
        attachment = db.query(OrderAttachment).filter(
            OrderAttachment.order_id == order_id,
            OrderAttachment.storage_key == key,
            OrderAttachment.category.in_(list(_MEASURE_PHOTO_CATEGORIES)),
        ).first()
        if attachment is None:
            return jsonify({'success': False, 'message': '해당 주문의 실측 사진이 아닙니다.'}), 400

        storage = get_storage()
        raw = storage.read_file_bytes(key)
        if raw is None:
            return jsonify({'success': False, 'message': '실측 사진 원본을 찾을 수 없습니다.'}), 404

        filename = attachment.filename or (key.rsplit('/', 1)[-1] if key else 'measure.png')
        file_obj = FileStorage(stream=io.BytesIO(raw), filename=filename)
        result = storage.upload_file(file_obj, filename, f"orders/{order_id}/drawing_wizard/assets")
        if not result.get('success'):
            return jsonify({'success': False, 'message': '실측 사진 복사에 실패했습니다.'}), 500

        new_key = result.get('key')
        return jsonify({
            'success': True,
            'data': {
                'key': new_key,
                'view_url': f"/api/files/view/{new_key}",
                'filename': filename,
            },
        })
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("import-attachment rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard import-attachment failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/sheet-png', methods=['POST'])
@login_required
def api_post_drawing_wizard_sheet_png(order_id):
    """현재 시트 PNG를 '전달 대기'(``structured_data['drawing_wizard']['pending']``)로 보관한다.

    multipart ``file``(PNG) + form ``sheet_id`` + optional ``sheet_name``·``sig``(그림 지문). PNG는
    ``orders/<id>/drawing_wizard/exports/`` 로 업로드하고, sheet_id 별 pending 항목에
    ``{key, filename, at(KST), sheet_name}`` 을 기록한다. 저장/전달 분리 원칙에 따라
    OrderAttachment(주문 '도면' 탭)은 만들지 않으며(전달은 작업실 일괄 전송이 담당),
    같은 sheet_id 재저장 시 구 R2 파일을 삭제하고 덮어쓴다. ``updated_at`` 을 건드리지
    않으므로 PUT 낙관적 잠금과 충돌하지 않는다(별도 필드).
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

        file = request.files.get('file')
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        if ext != '.png':
            return jsonify({'success': False, 'message': 'PNG 파일만 저장할 수 있습니다.'}), 400

        # content_length는 신뢰 불가 → seek/tell로 실제 크기 확인.
        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > _MAX_ASSET_BYTES:
            return jsonify({'success': False, 'message': '이미지 용량이 너무 큽니다(최대 10MB).'}), 400

        raw_sheet_id = request.form.get('sheet_id') or ''
        sheet_id = re.sub(r'[^A-Za-z0-9_-]', '', str(raw_sheet_id))[:40] or 'sheet'
        sheet_name = str(request.form.get('sheet_name') or sheet_id)[:_MAX_SHEET_NAME_LEN]
        sig = _clean_pending_sig(request.form.get('sig'))
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §3-3): 원래 시트 그림은 대기함에 넣지 않는다.
        blocked = sheet_png_block_reason(order, _load_structured_data(order), sheet_id)
        if blocked:
            return jsonify({'success': False, 'error': 'SHEET_LOCKED', 'message': blocked}), 409

        storage = get_storage()
        result = storage.upload_file(
            file, file.filename, f"orders/{order_id}/drawing_wizard/exports"
        )
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드에 실패했습니다.'}), 500
        key = result.get('key')

        # 업로드(느린 외부 호출)는 잠금 밖에서, 기록은 잠근 최신 행 위에서(2026-09-30 — 예전에는
        # 잠금 없이 읽은 옛 dict 를 되써서 그 사이 커밋된 전달·수정요청을 지웠다).
        order = _lock_active_order(db, order_id)
        if order is None or not _can_save_wizard(current_user, order):
            db.rollback()
            try:
                storage.delete_file(key)
            except Exception as del_err:
                logger.warning("sheet-png orphan upload delete failed (%s): %s", key, del_err)
            if order is None:
                return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        # 전달 대기함(pending)에 기록 — deepcopy(_load_structured_data) + flag_modified.
        sd = _load_structured_data(order)
        wiz = sd.get('drawing_wizard')
        if not isinstance(wiz, dict):
            wiz = {}
            sd['drawing_wizard'] = wiz
        pending = wiz.get('pending')
        if not isinstance(pending, dict):
            pending = {}
            wiz['pending'] = pending

        # 같은 시트 재저장 → 구 R2 파일 삭제 대상 확보(교체). 커밋 후 정리(삭제 실패는 로그만).
        old_entry = pending.get(sheet_id)
        old_key = old_entry.get('key') if isinstance(old_entry, dict) else None

        pending[sheet_id] = {
            'key': key,
            'filename': file.filename,
            'at': now_kst().strftime('%Y-%m-%d %H:%M'),
            'sheet_name': sheet_name,
        }
        if sig:
            pending[sheet_id]['sig'] = sig
        # 옛 대기 파일은 지금 어떤 도면 기록(전달된 현재본·이력·버전)도 안 쓸 때만 지운다(§10-14).
        stale = _deletable_after(db, order_id, sd, [old_key] if old_key and old_key != key else [])
        # 담당 미지정이면 저장한 도면팀 사용자를 담당으로 — 같은 잠금 쓰기(버전 +1 한 번)에 싣는다.
        auto_assigned = maybe_auto_assign_wizard_saver(db, order_id, sd, current_user)
        _write_structured(db, order_id, current_user.id, DRAWING_WIZARD_SHEET_PNG_POLICY_ID,
                          {'sheet_id': sheet_id, 'key': key}, sd)
        _audit_wizard(order, "DRAWING_WIZARD_SHEET_SAVED", note=sheet_name,
                      extra={"sheet_name": sheet_name, "storage_key": key})
        _audit_auto_assign(order, auto_assigned)
        db.commit()
        _invalidate_after_auto_assign(auto_assigned)

        for stale_key in stale:
            try:
                storage.delete_file(stale_key)
            except Exception as del_err:
                logger.warning("sheet-png pending stale delete failed (%s): %s", stale_key, del_err)

        return jsonify({'success': True, 'data': {'key': key, 'auto_assigned': auto_assigned}})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("sheet-png rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard sheet-png failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


_PENDING_SIG_RE = re.compile(r'^v\d{1,2}:[0-9a-z.]{1,32}$')


def _clean_pending_sig(raw) -> str | None:
    """[저장] 때 브라우저가 보낸 그림 지문(``'v1:' + sheetSig``)을 형식만 보고 받는다.

    다시 연 마법사가 전달본이 '예전 것'인지 정확히 가리는 기준일 뿐이라 틀리면 거절하지 않고 버린다
    (설계서 ``docs/plans/2026-10-26-drawing-wizard-sheet-integrity-spec.md`` §2.2).
    """
    s = str(raw or '').strip()
    return s if _PENDING_SIG_RE.match(s) else None


def _pending_list(sd: dict) -> list[dict]:
    """``sd['drawing_wizard']['pending']`` (dict) → 목록 [{sheet_id, key, filename, at, sheet_name, sig?}].

    key 가 비어있거나 항목이 dict 가 아니면 건너뛴다(방어). 삽입 순서를 그대로 유지한다.
    ``sig`` 는 [저장] 때 그림 지문이 있을 때만 싣는다(형식이 틀린 옛 값은 뺀다).
    """
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    pending = dw.get('pending') if isinstance(dw, dict) else None
    out = []
    if isinstance(pending, dict):
        for sheet_id, entry in pending.items():
            if not isinstance(entry, dict):
                continue
            key = (entry.get('key') or '').strip()
            if not key:
                continue
            out.append({
                'sheet_id': sheet_id,
                'key': key,
                'filename': entry.get('filename') or key.rsplit('/', 1)[-1],
                'at': entry.get('at') or '',
                'sheet_name': entry.get('sheet_name') or sheet_id,
            })
            sig = _clean_pending_sig(entry.get('sig'))
            if sig:
                out[-1]['sig'] = sig
    return out


def _alive_pending_list(sd: dict) -> list[dict]:
    """``_pending_list`` 에서 지금 마법사에 남아 있는 시트의 것만 남긴다.

    탭 ×로 지운 시트의 대기 그림이 ``pending`` 에 남아 작업실 전달에 다시 실렸다(운영 6102, 2026-12-08).
    ``sheets`` 가 목록이 아니면(옛 자료) 거르지 않고 그대로 돌려준다.
    """
    items = _pending_list(sd)
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    sheets = dw.get('sheets') if isinstance(dw, dict) else None
    if not isinstance(sheets, list):
        return items
    alive = {sh.get('id') for sh in sheets if isinstance(sh, dict)}
    return [p for p in items if p['sheet_id'] in alive]


def _append_sheet_version(storage, order_id: int, sheet: dict, sheet_id: str,
                          sheet_name: str, versions: list, current_user,
                          stale_keys: list | None = None) -> int | None:
    """검증된 시트 1장을 버전 스냅샷 파일로 업로드하고 ``versions`` 포인터 리스트에 append한다.

    ``versions`` 를 in-place 로 갱신하며(30개 초과분은 오래된 것부터 포인터 제거), 새 버전
    번호를 반환한다. 업로드 실패 시 ``versions`` 를 건드리지 않고 ``None`` 을 반환한다.
    제거한 포인터의 R2 파일은 ``stale_keys`` 가 주어지면 거기에 모아 호출자가 **커밋 뒤**
    지우게 하고(트랜잭션이 롤백되면 포인터는 남는데 파일만 사라지는 일을 막는다), 없으면
    바로 지운다(삭제 실패는 로그만).
    """
    next_v = max([p.get('v', 0) for p in versions if isinstance(p, dict)], default=0) + 1
    payload = json.dumps(sheet, ensure_ascii=False).encode('utf-8')
    filename = f"v{next_v}_{sheet_id}.json"
    file_obj = FileStorage(stream=io.BytesIO(payload), filename=filename)
    result = storage.upload_file(file_obj, filename, _versions_prefix(order_id).rstrip('/'))
    if not result.get('success'):
        return None
    versions.append({
        'v': next_v,
        'sheet_id': sheet_id,
        'sheet_name': sheet_name,
        'key': result.get('key'),
        'at': now_kst().strftime('%Y-%m-%d %H:%M'),
        'by_name': current_user.name if current_user else '',
    })
    while len(versions) > _MAX_VERSIONS:
        stale = versions.pop(0)
        stale_key = stale.get('key') if isinstance(stale, dict) else None
        if not stale_key:
            continue
        if stale_keys is not None:
            stale_keys.append(stale_key)
        else:
            delete_stale_version_files([stale_key], storage)
    return next_v


def delete_stale_version_files(keys, storage=None) -> None:
    """버전 포인터에서 빠진 스냅샷 파일을 R2 에서 지운다(실패는 로그만 — 고아 파일일 뿐)."""
    if not keys:
        return
    storage = storage or get_storage()
    for stale_key in keys:
        try:
            storage.delete_file(stale_key)
        except Exception as del_err:
            logger.warning("version-snapshot stale delete failed (%s): %s", stale_key, del_err)


def stage_pending_snapshot(sd: dict, order_id, current_user, sheet_ids=None,
                           stale_keys: list | None = None) -> int:
    """대기(pending) 시트를 버전 스냅샷으로 올리고 pending 에서 빼는 변경을 ``sd`` 에 담는다(공용).

    도면 전달(``perform_drawing_transfer`` 의 ``prepare_structured``)이 행 잠금을 쥔 채,
    구조화 쓰기 **직전에** 부른다. ``sd`` 는 전달이 잠근 최신 행에서 deepcopy 한 dict 이고,
    전달의 REV-00 엔진 쓰기가 이것을 재대입·``flag_modified`` 하므로 스냅샷과 전달이 한
    트랜잭션·버전 +1 한 번이다. 예전에는 전달 커밋(잠금 해제) 뒤 잠금 없이 다시 읽고 R2 에
    올린 다음 통째로 되써서, 그 사이 커밋된 남의 쓰기(수정요청·폼 저장)를 지웠다(리뷰 P2).
    여기서는 커밋하지 않는다. 30개를 넘겨 빠진 옛 스냅샷 파일 key 는 ``stale_keys`` 에 모아
    호출자가 커밋 뒤 :func:`delete_stale_version_files` 로 지운다.

    :param sheet_ids: ``None`` 이면 전체 pending 을 스냅샷+초기화(작업실 일괄 transfer-pending
        동작 그대로). 리스트면 해당 ``sheet_id`` 들만 스냅샷하고 pending 에서 제거(부분 전달).
    :returns: 스냅샷 대상 대기 시트 수(int).
    """
    dw = sd.get('drawing_wizard')
    if not isinstance(dw, dict):
        dw = {}

    sheets_by_id = {}
    for s in (dw.get('sheets') or []):
        if isinstance(s, dict) and isinstance(s.get('id'), str):
            sheets_by_id[s['id']] = s
    versions = dw.get('versions')
    if not isinstance(versions, list):
        versions = []

    # 스냅샷 대상 = pending 유효 목록(_pending_list) 중 sheet_ids 필터.
    pending_items = _pending_list(sd)
    if sheet_ids is not None:
        wanted = {str(sid) for sid in sheet_ids}
        pending_items = [p for p in pending_items if p['sheet_id'] in wanted]

    storage = get_storage()
    for item in pending_items:
        sheet = sheets_by_id.get(item['sheet_id'])
        if isinstance(sheet, dict):
            _append_sheet_version(
                storage, order_id, sheet, item['sheet_id'], item['sheet_name'],
                versions, current_user, stale_keys=stale_keys,
            )
    dw['versions'] = versions

    # pending 비움: None=전체 초기화, 리스트=해당 sheet_id 만 제거.
    if sheet_ids is None:
        dw['pending'] = {}
    else:
        pending_map = dw.get('pending')
        if isinstance(pending_map, dict):
            for sid in sheet_ids:
                pending_map.pop(str(sid), None)
                pending_map.pop(sid, None)
            dw['pending'] = pending_map
        else:
            dw['pending'] = {}

    sd['drawing_wizard'] = dw
    return len(pending_items)


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/pending', methods=['GET'])
@login_required
def api_get_drawing_wizard_pending(order_id):
    """전달 대기 도면 목록 [{sheet_id, key, filename, at, sheet_name}] 을 반환한다(로그인 필요)."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
    sd = _load_structured_data(order)
    return jsonify({'success': True, 'data': {'pending': _pending_list(sd), 'current': _current_sigs(sd)}})


def _current_sigs(sd: dict) -> list[dict]:
    """지금 전달본의 시트별 그림 지문 [{sheet_id, sig}] — 지문이 없는 옛 전달본은 ``sig`` 가 ``None``.

    저장 창(save-send.js)이 [저장] + 발송 때 전달본과 달라진 다른 시트를 다시 그려 함께 보낸다
    (설계서 ``docs/specs/2026-11-06-wizard-send-stale-sheets_SPEC.md`` §2.2). 시트 id 가 없는 항목은 뺀다.
    """
    out = []
    for f in (sd.get('drawing_current_files') or []) if isinstance(sd, dict) else []:
        if not isinstance(f, dict):
            continue
        sid = clean_sheet_id(f.get('sheet_id'))
        if sid:
            out.append({'sheet_id': sid, 'sig': clean_sheet_sig(f.get('sig')) or None})
    return out


def _enqueue_pending_export_delete(db, order_id: int, entry: dict, owner_user_id: int | None):
    """JSON pending export PNG 을 child row 로 브리지해 DELETE_PENDING + STORAGE_DELETE(한 tx).

    WIZ-01-COMPLETION 이 JSON→child 전면 rewire 를 이연했으므로 pending 은 여전히
    ``structured_data['drawing_wizard']['pending']`` JSON 이 canonical 이다. 삭제 경로에서
    그 JSON 엔트리의 **server-derived object_key**(``entry['key']``)를 :func:`record_pending`
    으로 child row 에 materialize(있으면 재사용)하고 ``DELETE_PENDING`` 으로 마크한 뒤,
    ``WIZARD_PENDING`` ``STORAGE_DELETE`` outbox(``wizard_pending_id`` 실 FK)를 같은 tx 로
    enqueue 한다. **동기 R2 삭제는 하지 않는다** — worker 의 공용 handler 가 R2 삭제 + child
    ``DELETED`` 전이를 소유한다. object_key 는 client 가 아닌 서버 JSON 에서만 오며,
    ``record_pending`` 이 ``orders/<id>/drawing_wizard/exports/`` 접두를 강제한다(traversal·타
    주문·실측 key 거부). 이미 삭제 요청/완료된 child 는 재-enqueue 없이 idempotent 처리한다.

    Args:
        db: 활성 세션(호출자가 commit 소유).
        order_id: 대상 주문 id.
        entry: JSON pending 엔트리(``{key, filename, at, sheet_name}``).
        owner_user_id: 삭제 요청자 id(child audit; None 허용).

    Returns:
        ``(deleted_key, pending_id)`` — 유효 export 가 아니거나(빈 key) server-derived key
        검증 실패면 ``(None, None)``.
    """
    object_key = (entry.get('key') or '').strip()
    if not object_key:
        return None, None
    try:
        existing = db.query(DrawingWizardPending).filter_by(object_key=object_key).one_or_none()
        if existing is not None and existing.state in ('DELETE_PENDING', 'DELETED'):
            return object_key, existing.id  # 이미 삭제 진행/완료 — idempotent
        child = existing or record_pending(
            db, order_id=order_id, object_key=object_key, owner_user_id=owner_user_id)
        mark_delete_pending(db, child, expected_row_version=child.row_version)
        enqueue_side_effect(
            db, source_domain='WIZARD_PENDING', source_id=child.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': object_key, 'order_id': order_id},
            dedupe_key=f'wizdel:{child.id}',
        )
        return object_key, child.id
    except DrawingWizardPendingError as key_err:
        # server-derived key 계약 위반(비정상/tamper JSON) — 동기 삭제 없이 로그만, JSON 엔트리는
        # 호출자가 제거한다(orphan R2 는 outbox 로 안전히 스케줄할 수 없으므로 삭제 예약 skip).
        logger.warning("pending export key rejected (not server-derived): %s (%s)",
                       object_key, key_err)
        return None, None


def _enqueue_attachment_delete(db, order_id: int, att: OrderAttachment, sheet: dict,
                               owner_user_id: int | None) -> None:
    """연결 도면탭 첨부의 R2 blob 삭제를 ``ORDER_EVENT`` STORAGE_DELETE outbox 로 예약한다.

    OrderAttachment DB 행은 command tx 에서 삭제하고(내부 write), R2 blob 은 worker 가 삭제한다
    (동기 외부 삭제 금지 — blueprint_projection 과 동일 규약). 감사 ``OrderEvent`` 를 만들어
    one-of FK 매트릭스를 만족시키고 삭제 이력을 남기되, ``mutation_version`` 은 건드리지
    않는다(wizard 낙관적 잠금·REV-00 소비처 무회귀). 시트에서 ``attachment_id`` 를 떼어낸다.

    Args:
        db: 활성 세션(호출자가 commit 소유).
        order_id: 대상 주문 id.
        att: 삭제할 도면탭 OrderAttachment.
        sheet: ``attachment_id`` 를 떼어낼 wizard 시트 dict.
        owner_user_id: 삭제 요청자 id(event 소유자; None 허용).
    """
    att_key = (att.storage_key or '').strip()
    if att_key:
        event = OrderEvent(
            order_id=order_id,
            event_type='DRAWING_PENDING_ATTACHMENT_DELETED',
            payload={'object_key': att_key, 'sheet_id': sheet.get('id')},
            created_by_user_id=owner_user_id,
        )
        db.add(event)
        db.flush()
        enqueue_side_effect(
            db, source_domain='ORDER_EVENT', source_id=event.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': att_key, 'order_id': order_id},
            dedupe_key=f'wizdel_att:{order_id}:{att_key}',
        )
    db.delete(att)
    sheet.pop('attachment_id', None)


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/pending/<sheet_id>', methods=['DELETE'])
@login_required
def api_delete_drawing_wizard_pending(order_id: int, sheet_id: str):
    """전달 대기(pending) 저장 도면 1건을 삭제 예약한다(child DELETE_PENDING + STORAGE_DELETE outbox).

    ``sd['drawing_wizard']['pending'][sheet_id]`` JSON 엔트리를 제거하고, 그 export PNG
    (server-derived ``entry['key']``)를 ``drawing_wizard_pending`` child row 로 브리지해
    ``DELETE_PENDING`` 마크 + ``WIZARD_PENDING`` ``STORAGE_DELETE`` outbox 를 **한 tx** 로
    예약한다(실 R2 삭제·child ``DELETED`` 전이는 worker 의 공용 handler 소관 — **요청 tx 에서
    동기 외부 삭제는 하지 않는다**). 해당 시트에 도면 탭 첨부(``attachment_id``)가 연결돼
    있으면 그 ``OrderAttachment`` 행은 tx 에서 삭제하고 R2 blob 은 ``ORDER_EVENT``
    STORAGE_DELETE outbox 로 예약한다. **시트의 ``objects``(편집 중 캔버스)는 절대 건드리지
    않는다**(저장 도면만 취소·편집 상태 보존). ``structured_data`` 는 ``copy.deepcopy`` +
    ``flag_modified`` 로 갱신한다. object_key 는 client 를 신뢰하지 않고 서버 JSON·exports 접두
    검증에서만 유도한다.

    :param order_id: ERP 주문 id.
    :param sheet_id: 삭제할 pending 시트 식별자.
    :returns: Flask ``(response, status)`` 튜플. 성공 시
        ``{success, data:{sheet_id, deleted_key, pending_id}}``.
    """
    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(2026-09-30) — 판정·deepcopy 는 잠근 최신 행 위에서.
        order = _lock_active_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        sd = copy.deepcopy(order.structured_data or {})
        dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
        pending = dw.get('pending') if isinstance(dw, dict) else None
        entry = pending.get(sheet_id) if isinstance(pending, dict) else None
        if not isinstance(entry, dict):
            return jsonify({'success': False, 'message': '삭제할 저장 도면이 없습니다.'}), 404

        owner_user_id = current_user.id if current_user else None

        # 1) export PNG → child DELETE_PENDING + WIZARD_PENDING STORAGE_DELETE outbox(한 tx).
        deleted_key, pending_id = _enqueue_pending_export_delete(
            db, order_id, entry, owner_user_id)

        # 2) 연결 도면탭 첨부 정리 — DB 행은 tx 에서 삭제, R2 blob 은 ORDER_EVENT outbox 로 예약.
        sheet = None
        for s in (dw.get('sheets') or []):
            if isinstance(s, dict) and s.get('id') == sheet_id:
                sheet = s
                break
        if isinstance(sheet, dict):
            attachment_id = sheet.get('attachment_id')
            if isinstance(attachment_id, int) and not isinstance(attachment_id, bool) and attachment_id > 0:
                att = db.query(OrderAttachment).filter(
                    OrderAttachment.id == attachment_id,
                    OrderAttachment.order_id == order_id,
                ).first()
                if att is not None:
                    _enqueue_attachment_delete(db, order_id, att, sheet, owner_user_id)

        # 3) pending JSON 엔트리 제거 — sheet.objects(편집 캔버스)는 보존한다.
        pending.pop(sheet_id, None)

        sd['drawing_wizard'] = dw
        _write_structured(db, order_id, current_user.id, DRAWING_WIZARD_PENDING_DELETE_POLICY_ID,
                          {'sheet_id': str(sheet_id)}, sd)
        _audit_wizard(order, "DRAWING_WIZARD_PENDING_DELETED", note=str(sheet_id),
                      extra={"sheet_id": str(sheet_id), "deleted_key": deleted_key})
        db.commit()

        return jsonify({'success': True, 'data': {
            'sheet_id': sheet_id, 'deleted_key': deleted_key, 'pending_id': pending_id}})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("pending delete rollback failed: %s", rb_err, exc_info=True)
        logger.exception("drawing-wizard pending delete failed: %s", e)
        return jsonify({
            'success': False,
            'error': 'internal_error',
            'message': f'오류 발생: {str(e)}',
        }), 500


def transfer_pending_as(db, order, current_user, note: str):
    """시공이 끝난 주문의 [저장] 창 보내기 → AS 도면 보내기(``as_drawing.run_as_transfer``).

    transfer-pending(작업실 일괄)과 transfer-drawing(마법사 [저장] 창 '도면 발송')이 같이 쓴다.

    응답 모양은 지금 transfer-pending 과 같다(``{success, data:{count, message}}``) — 화면을 고치지 않는다.
    """
    db.rollback()  # 첫 조회 행 잠금을 풀고 AS 전달 mutation 이 다시 잠근다
    if current_as_round(_load_structured_data(order)) is None:
        return jsonify({'success': False, 'error': 'NO_OPEN_ROUND',
                        'message': '시공이 끝난 주문이에요. 실행판에서 [AS 도면 시작]을 먼저 눌러 주세요.'}), 400
    result, err = run_as_transfer(order.id, current_user, note)
    if err:
        body, status = err
        payload = body.get_json(silent=True) or {}
        return jsonify({'success': False, 'error': payload.get('code') or 'AS_TRANSFER_FAILED',
                        'message': payload.get('error') or 'AS 도면을 보내지 못했어요.'}), status
    count = int(result.get('sent') or 0)
    return jsonify({'success': True, 'data': {
        'count': count, 'as_drawing': True,
        'message': f'AS 도면 {count}장을 보냈어요. 영업 담당과 AS 담당이 확인해요.',
    }})


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/transfer-pending', methods=['POST'])
@login_required
def api_post_drawing_wizard_transfer_pending(order_id):
    """전달 대기 도면을 담당자에게 전달한다(transfer-drawing 과 동일 효과 + 스냅샷 + pending 비움).

    body ``{note, mode}`` (mode in APPEND/REPLACE_ALL, 미지정이면 보낸 시트의 옛 판만 교체 — ``pending_send_mode``). pending 각 항목을
    ``files=[{key, filename}]`` 로 조립해 공용 전달 처리(``perform_drawing_transfer``)를
    호출한다(알림·drawing_current_files·status·히스토리 SSOT 재사용). 전달 성공 후 각 대기
    시트 상태를 버전 스냅샷으로 저장하고 pending 을 비운다. 응답 ``{success, data:{count, message}}``.
    """
    from foms.api.drawing.erp_orders_drawing import perform_drawing_transfer

    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(2a-1②) — 활성 ERP 주문 판정(_load_order)은 잠근 최신 행 위에서.
        order = lock_order_row(db, order_id)
        if order is not None:
            order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        data = request.get_json(silent=True) or {}
        note = data.get('note') or ''
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §4.3): 시공이 끝난 주문에서
        # [저장] 창의 보내기는 AS 도면 보내기다 — 원래 최종 도면으로 가지 않는다(화면은 그대로).
        if is_as_drawing_stage(order):
            return transfer_pending_as(db, order, current_user, note)
        mode = (data.get('mode') or '').upper()
        if mode not in ('APPEND', 'REPLACE_ALL'):
            mode = ''

        sd_now = _load_structured_data(order)
        mode = pending_send_mode(mode, effective_drawing_status(sd_now, default='PENDING'))
        pending_items = _alive_pending_list(sd_now)
        if not pending_items:
            return jsonify({'success': False, 'message': '전달할 대기 도면이 없습니다.'}), 400
        # 그림 없는 빈 시트는 서버가 한 번 더 뺀다(설계서 2026-12-16-blank-drawing-sheets). 시트를 못 찾으면 빼지 않는다.
        blank = blank_sheet_ids(sd_now, [p['sheet_id'] for p in pending_items])
        if blank:
            pending_items = [p for p in pending_items if p['sheet_id'] not in blank]
            if not pending_items:
                db.rollback()   # 처음 조회에서 잡은 행 잠금을 푼다
                return jsonify({'success': False, 'message': NO_SHEET_TO_SEND_MESSAGE}), 400

        files = [{'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or ''}
                 for p in pending_items]
        # 빈 시트를 뺐으면 보낸 시트만 스냅샷 · 대기함에서 뺀다(빈 시트의 대기 그림은 그대로 남는다). 안 뺐으면 예전처럼 전부.
        snapshot_ids = [p['sheet_id'] for p in pending_items] if blank else None
        # 대기 시트 전체의 버전 스냅샷 + pending 비움을 전달 쓰기에 실어 한 트랜잭션으로(리뷰 P2).
        stale_keys: list = []
        payload, status = perform_drawing_transfer(
            db, order, order_id, current_user, session.get('user_id'),
            note=note, mode=mode, files=files,
            prepare_structured=lambda sd: stage_pending_snapshot(
                sd, order_id, current_user, sheet_ids=snapshot_ids, stale_keys=stale_keys),
            # 생산·시공 단계 보내기 전 확인(설계서 2026-11-25 §2-3) — 물어본 도면 열쇠 목록 · 시공 대기 표지
            ack_worked=data.get('ack_worked'), ack_order_made=bool(data.get('ack_order_made')),
            sheet_factories=data.get('sheet_factories'),   # 바로 반영 창에서 함께 고른 공장(사장님 12-22)
        )
        if not payload.get('success'):
            return jsonify(payload), status
        delete_stale_version_files(stale_keys)  # 커밋 뒤에만

        count = len(files)
        return jsonify({
            'success': True,
            'data': {'count': count, 'message': payload.get('message') or f'{count}장 전달됨',
                     'changed': payload.get('changed')},
        })
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("transfer-pending rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard transfer-pending failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/version-snapshot', methods=['POST'])
@login_required
def api_post_drawing_wizard_version_snapshot(order_id):
    """전달된 시트 상태를 버전 스냅샷으로 R2에 저장하고 포인터를 sd에 append한다.

    도면 전달(runBatchTransfer) 성공 직후 각 시트에 대해 호출된다. 스냅샷 본문(시트 1장
    JSON)은 ``orders/<id>/drawing_wizard/versions/v<n>_<sheet_id>.json`` 으로 업로드하고,
    ``sd['drawing_wizard']['versions']`` 에는 경량 포인터만 append한다(structured_data 비대
    방지). 30개를 초과하면 가장 오래된 포인터와 R2 파일을 함께 제거한다. ``state.sheets``·
    ``updated_at`` 는 건드리지 않고 ``versions`` 필드만 갱신하므로 PUT 낙관적 잠금과
    충돌하지 않는다(설계 §1).
    """
    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(2026-09-30) — 버전 번호·30개 가지치기를 잠근 최신 목록 위에서 계산한다.
        order = _lock_active_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        data = request.get_json(silent=True) or {}
        sheet = data.get('sheet')
        if not isinstance(sheet, dict):
            return jsonify({'success': False, 'message': '시트 데이터가 없습니다.'}), 400

        sheet_error = _validate_sheet(sheet, order_id)
        if sheet_error:
            return jsonify({'success': False, 'message': sheet_error}), 400

        raw_sheet_id = data.get('sheet_id') if isinstance(data.get('sheet_id'), str) else sheet.get('id')
        sheet_id = re.sub(r'[^A-Za-z0-9_-]', '', str(raw_sheet_id or ''))[:40] or 'sheet'
        sheet_name = str(data.get('sheet_name') or sheet.get('name') or '도면')[:_MAX_SHEET_NAME_LEN]

        sd = _load_structured_data(order)
        dw = sd.get('drawing_wizard')
        if not isinstance(dw, dict):
            dw = {}
        versions = dw.get('versions')
        if not isinstance(versions, list):
            versions = []

        storage = get_storage()
        stale_keys: list = []
        next_v = _append_sheet_version(
            storage, order_id, sheet, sheet_id, sheet_name, versions, current_user,
            stale_keys=stale_keys,
        )
        if next_v is None:
            db.rollback()
            return jsonify({'success': False, 'message': '버전 저장에 실패했습니다.'}), 500

        dw['versions'] = versions
        sd['drawing_wizard'] = dw
        stale = _deletable_after(db, order_id, sd, stale_keys)
        _write_structured(db, order_id, current_user.id, DRAWING_WIZARD_SNAPSHOT_POLICY_ID,
                          {'sheet_id': sheet_id, 'v': next_v}, sd)
        _audit_wizard(order, "DRAWING_WIZARD_SNAPSHOT_SAVED", note=f"v{next_v}",
                      extra={"version": next_v})
        db.commit()
        delete_stale_version_files(stale, storage)  # 커밋 뒤에만

        return jsonify({'success': True, 'data': {'v': next_v}})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("version-snapshot rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard version-snapshot failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/versions', methods=['GET'])
@login_required
def api_get_drawing_wizard_versions(order_id):
    """저장된 버전 스냅샷 포인터 목록을 반환한다(로그인 필요, 열람 전용도 조회 가능)."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
    sd = _load_structured_data(order)
    dw = sd.get('drawing_wizard')
    versions = dw.get('versions') if isinstance(dw, dict) else None
    if not isinstance(versions, list):
        versions = []
    return jsonify({'success': True, 'data': {'versions': versions}})


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/version-content', methods=['GET'])
@login_required
def api_get_drawing_wizard_version_content(order_id):
    """버전 스냅샷 파일(시트 1장 JSON)의 내용을 반환한다(접두사·경로 격리 검증).

    ``key`` 는 해당 주문의 버전 접두사(``orders/<id>/drawing_wizard/versions/``)만 허용해
    경로 traversal·타 주문 참조를 차단한다. 저장 권한은 요구하지 않는다(GET 조회 정책).
    """
    key = request.args.get('key') or ''
    if not key:
        return jsonify({'success': False, 'message': '버전 키가 없습니다.'}), 400
    if '..' in key or key.startswith('/'):
        return jsonify({'success': False, 'message': '비정상적인 경로입니다.'}), 400
    if not key.startswith(_versions_prefix(order_id)):
        return jsonify({'success': False, 'message': '버전 키 경로가 올바르지 않습니다.'}), 400

    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

    storage = get_storage()
    raw = storage.read_file_bytes(key)
    if raw is None:
        return jsonify({'success': False, 'message': '버전 파일을 찾을 수 없습니다.'}), 404
    try:
        sheet = json.loads(raw.decode('utf-8'))
    except (ValueError, TypeError, UnicodeDecodeError):
        return jsonify({'success': False, 'message': '버전 파일을 해석할 수 없습니다.'}), 500
    return jsonify({'success': True, 'data': {'sheet': sheet}})


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/asset-raw', methods=['GET'])
@login_required
def api_get_drawing_wizard_asset_raw(order_id):
    """도면 마법사 에셋 원본 바이트를 same-origin으로 스트리밍한다(내보내기 canvas 오염 방지).

    운영(R2)에서 ``/api/files/view/<key>`` 는 presigned URL로 redirect되어 cross-origin이
    되므로 html2canvas 캡처 시 이미지가 누락된다. 본 엔드포인트는 앱이 바이트를 직접
    반환해 same-origin을 보장한다. key는 해당 주문의 drawing_wizard 접두사만 허용해
    경로 traversal·타 주문 참조를 차단한다. 열람 전용 사용자도 이미지를 봐야 하므로
    저장 권한(``_can_save_wizard``)은 요구하지 않는다(GET 조회와 동일 정책).
    """
    key = request.args.get('key') or ''
    if not key:
        return jsonify({'success': False, 'message': '이미지 참조 키가 없습니다.'}), 400
    if '..' in key or key.startswith('/'):
        return jsonify({'success': False, 'message': '비정상적인 경로입니다.'}), 400
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return jsonify({'success': False, 'message': '이미지 참조 키 경로가 올바르지 않습니다.'}), 400

    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

    storage = get_storage()
    data = storage.read_file_bytes(key)
    if data is None:
        return jsonify({'success': False, 'message': '파일을 찾을 수 없습니다.'}), 404

    ext = os.path.splitext(key)[1].lower()
    mimetype = _ASSET_RAW_MIMETYPES.get(ext, 'application/octet-stream')
    response = Response(data, mimetype=mimetype)
    response.headers['Cache-Control'] = 'private, max-age=3600'
    return response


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


@erp_orders_drawing_wizard_bp.route('/drawing-wizard/presets', methods=['GET'])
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


@erp_orders_drawing_wizard_bp.route('/drawing-wizard/presets', methods=['POST'])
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


@erp_orders_drawing_wizard_bp.route('/drawing-wizard/bom-rules', methods=['GET'])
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


@erp_orders_drawing_wizard_bp.route('/drawing-wizard/bom-rules', methods=['POST'])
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


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/part-memory', methods=['POST'])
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
        result = part_memory.save_items(db, order_id, getattr(current_user, 'id', None), rows)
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


@erp_orders_drawing_wizard_bp.route('/<int:order_id>/drawing-wizard/part-memory/match', methods=['POST'])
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
