"""ERP 템플릿 필터: 출고/실측/생산 대시보드용."""

import re

from foms.core.area import uses_new
from foms.services.erp_mobile_order_display import resolve_queue_card_schedule
from foms.services.files.list_thumb import list_thumb_url, mid_thumb_url
from foms.services.orders.as_cancel_policy import as_cancel_allowed
from foms.services.orders.as_no_visit_policy import as_close_no_visit_allowed, as_no_visit_closed
from foms.services.orders.item_construction_view import order_item_done_view
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.manager_names import manager_label_filter
from foms.services.orders.partner_push_marks import (
    partner_channel_push_marks,
    partner_measure_pending_mark,
    partner_requested_construction_mark,
)
# 실측 시간 자유 텍스트 판정 경계·정규식 SSOT (동선 정렬 파서와 같은 규약을 써야
# 오전/오후 판정이 갈리지 않는다). 재노출은 기존 import 경로 호환용.
from foms.services.production.factory_chip import factory_chips, factory_item_chips, factory_line_chips, factory_order_chips
from foms.services.shipment.packing_entry import packing_prod_entry
from foms.services.shipment.packing_factory import packing_glance
from foms.services.measurement_time import (
    measurement_glance_time_key,
)

__all__ = [
    "split_count_filter",
    "split_list_filter",
    "strip_product_w_filter",
    "spec_w300_filter",
    "format_phone_filter",
    "format_phone_no_prefix",
    "spec_w300_value",
    "item_spec_w300_display",
    "item_spec_w300_value",
    "schedule_datetime_display",
    "payment_confirmed_bool",
    "coerce_deposit_amount",
    "lahom_deposit_gold",
    "LAHOM_STANDARD_DEPOSIT_AMOUNTS",
    "queue_card_schedule_filter",
    "meas_daypart",
    "register_erp_template_filters",
]


def split_count_filter(s, sep=','):
    """문자열을 sep로 나눈 비어있지 않은 항목 개수 (출고 대시보드 제품 수 fallback용)"""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.split_count_filter(s, sep)
    if not s:
        return 0
    return max(1, len([x for x in str(s).split(sep) if str(x).strip()]))


def split_list_filter(s, sep=','):
    """문자열을 sep로 나눈 리스트 (공백 제거, 출고 대시보드 제품 가로 스태킹용)"""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.split_list_filter(s, sep)
    if not s:
        return []
    return [x.strip() for x in str(s).split(sep) if x.strip()]


def strip_product_w_filter(value):
    """제품 표시에서 뒤에 붙는 숫자(W) 및 넓이 추종 숫자 제거.
    예: '제품명 120W' -> '제품명', '몰딩여닫이 3600 3600' -> '몰딩여닫이 3600'
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.strip_product_w_filter(value)
    if value is None or (isinstance(value, str) and not value.strip()):
        return value
    s = str(value).strip()

    def process_part(p: str) -> str:
        p = re.sub(r'\s*\d+W\s*$', '', p).strip()
        p = re.sub(r'\s+(\d+)\s+\1\s*$', r' \1', p)
        return p.strip()

    parts = [process_part(p) for p in s.split(',')]
    result = ', '.join(p for p in parts if p)
    return result if result else s


def eval_spec_width_mm(value) -> float:
    """복합 규격 W(가로)를 총 폭(mm) 숫자로 평가한다.

    출고탭·향후 시공비 계산의 W 기준값 SSOT. 현장 복합 규격 표기를 폭넓게 흡수:
      - '5700(2402+1864+1638)'  -> 5700   (괄호 앞 명시 총합 우선, 괄호 안 세부치수 무시)
      - '2352+2100+2860'        -> 7312   (명시 총합이 없으면 최상위 가산항 합산)
      - '5700,4512,2300'        -> 12512  (콤마도 '+'와 동일하게 가산 구분자로 인식)
      - '9000'                  -> 9000   (단일 값)
      - '1000(700,750)'         -> 1000   (괄호 안 무시)
      - '3600x600' / '3600*600' -> 3600   (W 외 차원 무시, 첫 토큰)
      - '' / '상담' / None       -> 0.0

    Args:
        value: spec_width 원문 문자열(또는 None).

    Returns:
        총 폭(mm) float. 파싱 불가 시 0.0.
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.eval_spec_width_mm(value)
    if value is None or value == '':
        return 0.0
    s = str(value).strip()
    if not s:
        return 0.0
    # 괄호 안 세부치수(모듈 분할/깊이 보조값)는 총합 계산에서 제외한다(괄호 안 콤마도 함께 제거).
    s = re.sub(r'\([^)]*\)', '', s)
    total = 0.0
    matched = False
    # 최상위 '+' 또는 ',' 가산항을 합산. 각 항은 첫 숫자 토큰(W)을 써서 'x'/'*' 차원 표기를 흡수.
    for term in re.split(r'[+,]', s):
        m = re.search(r'[\d.]+', term)
        if not m:
            continue
        try:
            total += float(m.group())
            matched = True
        except ValueError:
            continue
    return total if matched else 0.0


def spec_w300_filter(value):
    """실제 길이(W)/300 숫자로 표시 (예: 3600 -> 12). 복합규격은 eval_spec_width_mm 기준."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.spec_w300_filter(value)
    n = eval_spec_width_mm(value)
    return round(n / 300, 1) if n else ''


def _format_seoul_02(digits: str) -> str | None:
    """서울 국번 02 번호를 2-3-4(9자리) · 2-4-4(10자리)로 끊는다. 02 번호가 아니면 None.

    국번이 두 자리라 3-3-4 로 끊으면 ``02-0000-0000`` 이 ``020-000-0000`` 이 된다(2026-11-08 점검).
    """
    if not digits.startswith('02'):
        return None
    if len(digits) == 9:
        return f"{digits[:2]}-{digits[2:5]}-{digits[5:]}"
    if len(digits) == 10:
        return f"{digits[:2]}-{digits[2:6]}-{digits[6:]}"
    return None


def format_phone_filter(value):
    """전화번호 포맷 (01012345678 -> 010-1234-5678, 0212345678 -> 02-1234-5678)"""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.format_phone_filter(value)
    if not value:
        return '-'
    digits = re.sub(r'[^0-9]', '', str(value))
    seoul = _format_seoul_02(digits)
    if seoul:
        return seoul
    if len(digits) == 11:
        return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return value


def format_phone_no_prefix(value) -> str:
    """전화번호를 '010-' 접두 없이 표시한다 (도면 마법사 표기용).

    ``format_phone_filter``와 달리 휴대폰 국번(010)을 생략해 국번 뒤 8자리만
    보여준다. 예: ``01092639140`` -> ``9263-9140``.

    Args:
        value: 전화번호 원문(문자열/숫자/None).

    Returns:
        - 11자리이고 '010'으로 시작: ``{국번4}-{번호4}`` (예 '9263-9140')
        - 그 외 11자리: 3-4-4 (``format_phone_filter``와 동일)
        - 서울 02 번호: 2-3-4(9자리) · 2-4-4(10자리)
        - 그 밖의 10자리: 지역번호 유지 3-3-4
        - 빈 값: '' (format_phone_filter의 '-'와 달리 빈 문자열)
        - 그 밖의 길이: 원문 그대로.
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.format_phone_no_prefix(value)
    if not value:
        return ''
    # 번호 여러 개('010-1111-2222 /010-3333-4444')는 각각 포맷해 줄바꿈으로 잇는다.
    parts = [p for p in re.split(r'[/,;\n]+', str(value)) if p.strip()]
    if len(parts) > 1:
        return '\n'.join(format_phone_no_prefix(p.strip()) for p in parts)
    digits = re.sub(r'[^0-9]', '', str(value))
    seoul = _format_seoul_02(digits)
    if seoul:
        return seoul
    if len(digits) == 11:
        if digits.startswith('010'):
            return f"{digits[3:7]}-{digits[7:]}"
        return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return str(value)


def spec_w300_value(value):
    """규격(W)/300 수치 계산 (숫자 반환). 복합규격은 eval_spec_width_mm 기준."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.spec_w300_value(value)
    n = eval_spec_width_mm(value)
    return round(n / 300, 1) if n else 0.0


def item_spec_w300_display(item):
    """항목(item)의 가로 규격 W 합 / 300 표시. spec_rows 있으면 각 W 합산 후 /300."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.item_spec_w300_display(item)
    if not item or not isinstance(item, dict):
        return ''
    spec_rows = item.get('spec_rows')
    if spec_rows and isinstance(spec_rows, list):
        total_w = 0.0
        for row in spec_rows:
            if isinstance(row, dict):
                w = row.get('spec_width') or row.get('w') or ''
            else:
                w = ''
            total_w += eval_spec_width_mm(w)
        if not total_w:
            return ''
        return round(total_w / 300, 1)
    w_raw = item.get('spec_width') or item.get('spec') or ''
    return spec_w300_filter(w_raw) if w_raw else ''


def item_spec_w300_value(item):
    """항목(item)의 W합/300 수치 (출고 단위 합산용)."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.item_spec_w300_value(item)
    if not item or not isinstance(item, dict):
        return 0.0
    spec_rows = item.get('spec_rows')
    if spec_rows and isinstance(spec_rows, list):
        total_w = 0.0
        for row in spec_rows:
            if isinstance(row, dict):
                w = row.get('spec_width') or row.get('w') or ''
            else:
                w = ''
            total_w += eval_spec_width_mm(w)
        return round(total_w / 300, 1) if total_w else 0.0
    w_raw = item.get('spec_width') or item.get('spec') or ''
    return spec_w300_value(w_raw)


def schedule_datetime_display(date_val, time_val=None):
    """실측/시공 일정 한 줄 표시: 날짜 + 선택 시간 (Jinja와 JS formatScheduleDateTimeDisplay 규칙 동일)."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.schedule_datetime_display(date_val, time_val)
    d = str(date_val or '').strip()
    t = str(time_val or '').strip() if time_val is not None else ''
    if not d or d == '-':
        return '-'
    return f'{d} {t}'.strip() if t else d


def payment_confirmed_bool(val) -> bool:
    """structured_data.payment.*_confirmed 값을 엄격히 True만 확인.

    Jinja `{% if x %}`는 비어 있지 않은 문자열을 참으로 취급해 ``"false"``가 오탐될 수 있음.
    프론트 `_erpBoolConfirmed`와 동일한 참/거짓 규칙을 유지할 것.
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.payment_confirmed_bool(val)
    if val is True:
        return True
    if val is False or val is None:
        return False
    if isinstance(val, str):
        s = val.strip().lower()
        return s in ('true', '1', 'yes', 'on')
    if isinstance(val, (int, float)):
        return val == 1
    return False


# 프론트 ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS 와 byte-match SSOT.
LAHOM_STANDARD_DEPOSIT_AMOUNTS: frozenset[int] = frozenset(
    {50000, 100000, 200000, 300000, 400000}
)


def coerce_deposit_amount(value) -> int:
    """예약금 표시용 금액 정규화(프론트 erpCoerceAmount와 동일 취지)."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.coerce_deposit_amount(value)
    if value is None:
        return 0
    if isinstance(value, dict):
        return coerce_deposit_amount(value.get("amount") or value.get("raw") or 0)
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        n = int(round(value))
        return n if n > 0 else 0
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if not digits:
        return 0
    try:
        n = int(digits)
    except ValueError:
        return 0
    return n if n > 0 else 0


def lahom_deposit_gold(orderer, amount=0) -> bool:
    """발주사 라홈 + 표준 제외 양의 예약금 → 황금 동전 힌트.

    Jinja: ``{{ orderer_name|lahom_deposit_gold(deposit_val) }}``
    프론트 ``_erpShouldShowLahomDepositGold`` 와 동일 규칙(확정 상태와 무관).
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.lahom_deposit_gold(orderer, amount)
    if str(orderer or "").strip() != "라홈":
        return False
    n = coerce_deposit_amount(amount)
    if n <= 0:
        return False
    return n not in LAHOM_STANDARD_DEPOSIT_AMOUNTS


def queue_card_schedule_filter(order) -> dict[str, str | None]:
    """Jinja filter: mobile v2 queue card schedule label/value (SSOT)."""
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.queue_card_schedule_filter(order)
    if isinstance(order, dict):
        return resolve_queue_card_schedule(
            stage=order.get("stage"),
            stage_code=order.get("stage_code"),
            measurement_date=order.get("measurement_date"),
            construction_date=order.get("construction_date"),
        )
    return resolve_queue_card_schedule(
        stage=getattr(order, "stage", None),
        stage_code=getattr(order, "stage_code", None),
        measurement_date=getattr(order, "measurement_date", None),
        construction_date=getattr(order, "construction_date", None),
    )


# 오전/오후 판정 경계·시각 정규식은 measurement_time(SSOT)에서 import 한다(상단).
# 칩 색은 체크리스트 정렬 키(measurement_glance_time_key)와 같은 "시작 시각"으로 정한다(2026-09-23).
# 예전 판정은 시작에 '시'가 없는 범위("10~2시")에서 끝값을 잡아 오후로 칠해, 정렬(오전 자리)과 어긋났다.


_LEADING_AM_RE = re.compile(r'^\s*(?:오전|아침|새벽|am)(?![a-z])', re.IGNORECASE)


def meas_daypart(value: str | None) -> str | None:
    """실측 시간 원문을 오전/오후/종일로 분류한다(시간 칩 색).

    체크리스트 정렬 키 :func:`measurement_glance_time_key` 와 **같은 시작 시각**으로 판정한다.
    그래야 칩 색과 정렬 자리가 어긋나지 않는다("10~2시" 는 10시 시작 → 오전).

    - '종일'/'all day' 포함 → 'allday'(시각이 함께 적혀도 종일이 우선)
    - 시작 시각이 12:00 전 → 'am', 12:00 이후 → 'pm'(표시 없는 1~6시는 오후, 7~11시 오전, 12시 정오)
    - 시각 없이 '오전'·아침·새벽·AM → 'am', '오후'·낮·저녁·밤·PM → 'pm'
    - 빈값·'-'·'미정'·판정 불가 → None

    Args:
        value: 실측 시간 원문 문자열(또는 None).

    Returns:
        'am' | 'pm' | 'allday' | None(판정 불가).
    """
    if uses_new("frame"):
        from foms.areas.frame import filters
        return filters.meas_daypart(value)
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    lower = s.lower()
    if '종일' in s or 'all day' in lower:
        return 'allday'
    bucket, minutes, _sub = measurement_glance_time_key(s)
    if bucket == 0:
        if minutes >= 12 * 60 and _LEADING_AM_RE.match(s):
            return 'am'  # "오전 12시" — 적은 사람이 오전이라고 했다(정렬 자리는 12:00 그대로)
        return 'am' if minutes < 12 * 60 else 'pm'
    if bucket == 1:
        return 'pm'
    if bucket == 2:
        return 'allday'
    return None


def register_erp_template_filters(bp):
    """Blueprint에 ERP 템플릿 필터 등록 (Blueprint.add_app_template_filter 사용)"""
    bp.add_app_template_filter(payment_confirmed_bool, 'payment_confirmed_bool')
    bp.add_app_template_filter(coerce_deposit_amount, 'coerce_deposit_amount')
    bp.add_app_template_filter(lahom_deposit_gold, 'lahom_deposit_gold')
    bp.add_app_template_filter(split_count_filter, 'split_count')
    bp.add_app_template_filter(split_list_filter, 'split_list')
    bp.add_app_template_filter(strip_product_w_filter, 'strip_product_w')
    bp.add_app_template_filter(spec_w300_filter, 'spec_w300')
    bp.add_app_template_filter(format_phone_filter, 'format_phone')
    bp.add_app_template_filter(item_spec_w300_display, 'item_spec_w300')
    bp.add_app_template_filter(schedule_datetime_display, 'schedule_datetime_display')
    bp.add_app_template_filter(queue_card_schedule_filter, 'queue_card_schedule')
    # MULTI-MGR-01: 담당자 여러 명 표시("김의종, 한용희").
    bp.add_app_template_filter(manager_label_filter, 'manager_label')
    # 협력사 주문 영발·발주 보낸 차례(전역 함수) — context_processors 500줄 래칫 때문에 여기서 등록.
    bp.add_app_template_global(partner_channel_push_marks, 'partner_channel_push_marks')
    bp.add_app_template_global(partner_requested_construction_mark, 'partner_requested_construction_mark')
    bp.add_app_template_global(partner_measure_pending_mark, 'partner_measure_pending_mark')
    bp.add_app_template_filter(meas_daypart, 'meas_daypart')
    # 도면 상태 판정 정본(2a-2) — 강제 변경 창 경고(Q5)가 서버와 같은 답을 쓰게.
    bp.add_app_template_filter(effective_drawing_status, 'effective_drawing_status')
    # [AS 접수 취소] 단추를 그릴지 — API 문지기와 같은 판정(접수 상태 + 관리자 · CS 능력). `order|as_cancel_allowed(current_user)`.
    bp.add_app_template_filter(as_cancel_allowed, 'as_cancel_allowed')
    # [방문 없이 종료] 단추를 그릴지 · 방문 없이 닫힌 건인지 — API 문지기와 같은 판정(as_no_visit_policy).
    bp.add_app_template_filter(as_close_no_visit_allowed, 'as_close_no_visit_allowed')
    bp.add_app_template_filter(as_no_visit_closed, 'as_no_visit_closed')
    # 제품마다 시공 끝(2단계): 주문 화면 제품 줄 "11/05 시공 끝" · [되돌리기] 자료 — 나눠 시공 아니면 None.
    bp.add_app_template_global(order_item_done_view, 'item_construction_done_view')
    # 작은 칸 그림 주소(320px 작은 그림 길) — 템플릿이 key 로 주소를 만드는 칸(도면 작업실 도면 갤러리)이
    # 그림 판정을 흉내 내지 않고 정본(list_thumb.is_list_thumb_source)을 쓰게. 그림이 아니면 None → 원본 유지.
    bp.add_app_template_filter(list_thumb_url, 'list_thumb_url')
    # 중간 크기 칸(화면 160~320px) 640 주소(SPEC 2026-11-20-mid-size-image). 같은 정본 판정 · 그림이 아니면 None.
    bp.add_app_template_filter(mid_thumb_url, 'mid_thumb_url')
    # 출고 패킹 공장마다(설계서 2026-11-23 '승인 때 고친 것' 6) — 카드 글 재료(2공장 장이 없으면 None) · 생산 작업 시트 [패킹] 칸.
    bp.add_app_template_global(packing_glance, 'packing_glance')
    bp.add_app_template_global(packing_prod_entry, 'packing_prod_entry')
    # 공장 칩(사장님 2026-11-24 식별성) — 글 안의 "1공장" · "2공장"을 같은 칩으로(foms-factory-chip.css). 빈 글은 그대로.
    bp.add_app_template_filter(factory_chips, 'factory_chips')
    # 상차 줄 — 공장 몫마다 한 덩이("[1공장] 2장(제작 중)"), 줄이 갈리면 " · " 를 CSS 가 가린다(foms-load-split.css).
    bp.add_app_template_filter(factory_line_chips, 'factory_line_chips')
    # 제품 줄 머리 칩 — 그 제품에 묶인 도면의 공장(출고 화면 시안 2). 도면이 안 묶였거나 2공장 장이 없으면 빈 글.
    bp.add_app_template_filter(factory_item_chips, 'factory_item_chips')
    bp.add_app_template_filter(factory_order_chips, 'factory_order_chips')
