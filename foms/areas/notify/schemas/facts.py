"""알림 한 줄에 함께 싣는 사실 값을 만들고 읽는다."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import date as _date
from typing import Any

logger = logging.getLogger("foms.services.notifications.facts")

# 생산 쪽 변경 종류
PRODUCTION_CHANGE_KINDS = (
    'drawing_hotfix',
    'drawing_resent',
    'drawing_revision_requested',
    'construction_date',
    'item_cancelled',
    'order_cancelled',
)

# 허용 종류 — 새 종류는 여기에 더한다.
FACT_KINDS = PRODUCTION_CHANGE_KINDS + (
    'drawing_transferred',
    'drawing_transferred_revised',
    'regional_share_ask',
    'regional_share_failed',
    'escalated',
    'urgent_call',
    'order_content_changed',
    'shipment_date_changed',
    'shipment_load_changed',
    'naver_app_expiry',
    'drawing_file_removed',
    'drawing_handoff_due',
    'draft_not_registered',
    'naver_order_claimed',
    'naver_auto_dispatch',
    'installer_pay_inquiry',
)
DATE_FIELDS = ('date_from', 'date_to', 'date')
NAME_FIELDS = ('owner_name', 'actor_name')
COUNT_FIELDS = ('count', 'minutes')
ALLOWED_FIELD_WORDS = ('치수', '색상', '품목', '옵션', '시공일')

# 누를 곳을 짚는 칸 — 초안 열쇠 · 마법사 단계(초안 알림), 네이버 수집 링크 번호(네이버 알림).
POINTER_FIELDS = ('draft_key', 'step', 'link_id')

# 시공비 문의 알림이 누를 곳을 짚는 칸 — 정산 달(YYYY-MM)과 기사님 열쇠.
PAY_POINTER_FIELDS = ('month', 'worker_key')

ALLOWED_KEYS = (
    DATE_FIELDS + NAME_FIELDS + COUNT_FIELDS + POINTER_FIELDS + PAY_POINTER_FIELDS
    + ('sheets', 'fields', 'source_type')
)
MAX_NAME_LEN = 20
MAX_SHEETS = 20
MAX_SOURCE_TYPE_LEN = 40
MAX_DRAFT_KEY_LEN = 64
MAX_STEP = 10
_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_SOURCE_RE = re.compile(r'^[A-Z_]+$')

# 초안 열쇠는 서버가 만드는 ``new.<16자리>`` · ``edit.<번호>`` 꼴 — 주소에 그대로 실어도 되는 글자만 받는다.
_DRAFT_KEY_RE = re.compile(r'^[A-Za-z0-9._-]+$')
_MONTH_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
MAX_WORKER_KEY_LEN = 80


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_date(key: str, value: Any) -> str:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError(f'{key}: YYYY-MM-DD 꼴 날짜만 허용')
    try:
        _date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f'{key}: 없는 날짜') from exc
    return value


def _check_name(key: str, value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{key}: 문자열만 허용')
    return value.strip()[:MAX_NAME_LEN]


def _check_count(key: str, value: Any) -> int:
    if not _is_int(value) or value < 0:
        raise ValueError(f'{key}: 0 이상 정수만 허용')
    return value


def _check_sheets(_key: str, value: Any) -> list:
    if not isinstance(value, (list, tuple)) or len(value) > MAX_SHEETS:
        raise ValueError(f'sheets: 최대 {MAX_SHEETS}개 리스트만 허용')
    if any(not _is_int(v) or v <= 0 for v in value):
        raise ValueError('sheets: 양의 정수만 허용')
    return list(value)


def _check_fields(_key: str, value: Any) -> list:
    if not isinstance(value, (list, tuple)):
        raise ValueError('fields: 리스트만 허용')
    if any(v not in ALLOWED_FIELD_WORDS for v in value):
        raise ValueError(f'fields: {ALLOWED_FIELD_WORDS} 중에서만 허용')
    return list(value)


def _check_draft_key(_key: str, value: Any) -> str:
    if not isinstance(value, str) or len(value) > MAX_DRAFT_KEY_LEN or not _DRAFT_KEY_RE.match(value):
        raise ValueError(f'draft_key: 영문 · 숫자 · 점 · 밑줄 · 붙임표 {MAX_DRAFT_KEY_LEN}자 이내만 허용')
    return value


def _check_step(_key: str, value: Any) -> int:
    if not _is_int(value) or not 1 <= value <= MAX_STEP:
        raise ValueError(f'step: 1~{MAX_STEP} 정수만 허용')
    return value


def _check_link_id(_key: str, value: Any) -> int:
    if not _is_int(value) or value <= 0:
        raise ValueError('link_id: 양의 정수만 허용')
    return value


def _check_month(_key: str, value: Any) -> str:
    if not isinstance(value, str) or not _MONTH_RE.match(value):
        raise ValueError('month: YYYY-MM 꼴만 허용')
    return value


def _check_worker_key(_key: str, value: Any) -> str:
    """기사님 열쇠는 소문자로 맞춘 이름이라 한글도 된다. 주소에는 인코딩해서 실으므로 줄바꿈 · 제어 글자만 막는다."""
    if (not isinstance(value, str) or not value.strip() or len(value) > MAX_WORKER_KEY_LEN
            or not value.isprintable()):
        raise ValueError(f'worker_key: 눈에 보이는 글자 {MAX_WORKER_KEY_LEN}자 이내만 허용')
    return value.strip()


def _check_source_type(_key: str, value: Any) -> str:
    if not isinstance(value, str) or len(value) > MAX_SOURCE_TYPE_LEN or not _SOURCE_RE.match(value):
        raise ValueError(f'source_type: 영대문자·밑줄 {MAX_SOURCE_TYPE_LEN}자 이내만 허용')
    return value


#: 칸마다 값을 살피는 함수. 어긋나면 ValueError 를 낸다.
_CHECKS: dict[str, Callable[[str, Any], Any]] = {
    **dict.fromkeys(DATE_FIELDS, _check_date),
    **dict.fromkeys(NAME_FIELDS, _check_name),
    **dict.fromkeys(COUNT_FIELDS, _check_count),
    'sheets': _check_sheets,
    'fields': _check_fields,
    'draft_key': _check_draft_key,
    'step': _check_step,
    'link_id': _check_link_id,
    'month': _check_month,
    'worker_key': _check_worker_key,
    'source_type': _check_source_type,
}


def make_facts(kind: str, **fields: Any) -> dict:
    """검사를 거친 사실 dict 를 돌려준다. 어긋나면 ValueError. None 값은 뺀다."""
    if kind not in FACT_KINDS:
        raise ValueError(f'모르는 kind: {kind!r}')
    result: dict = {'kind': kind}
    for key, value in fields.items():
        if key not in ALLOWED_KEYS:
            raise ValueError(f'모르는 칸: {key}')
        if value is None:
            continue
        result[key] = _CHECKS[key](key, value)
    return result


def safe_facts(kind: str, **fields: Any) -> dict | None:
    """``make_facts`` 와 같되, 어긋나면 알림을 막지 않도록 ``None`` 을 돌려준다(기록은 남긴다)."""
    try:
        return make_facts(kind, **fields)
    except ValueError:
        logger.warning('[facts] %s 사실 칸을 적지 못함', kind, exc_info=True)
        return None


def read_facts(notification: Any) -> dict:
    """알림의 사실 칸을 dict 로 읽는다. 없거나 dict 가 아니면 빈 dict."""
    value = getattr(notification, 'facts', None)
    return value if isinstance(value, dict) else {}
