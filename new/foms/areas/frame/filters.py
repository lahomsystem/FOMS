"""화면 틀(템플릿)에서 쓰는 필터: 수량 · 규격 폭 · 전화번호 · 일정 · 예약금 · 실측 시간."""

import re

from foms.services.erp_mobile_order_display import resolve_queue_card_schedule
from foms.services.files.list_thumb import list_thumb_url, mid_thumb_url
from foms.services.measurement_time import measurement_glance_time_key
from foms.services.orders.as_cancel_policy import as_cancel_allowed
from foms.services.orders.as_no_visit_policy import as_close_no_visit_allowed, as_no_visit_closed
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.item_construction_view import order_item_done_view
from foms.services.orders.manager_names import manager_label_filter
from foms.services.orders.partner_push_marks import (
    partner_channel_push_marks,
    partner_measure_pending_mark,
    partner_requested_construction_mark,
)
from foms.services.production.factory_chip import (
    factory_chips,
    factory_item_chips,
    factory_line_chips,
    factory_order_chips,
)
from foms.services.shipment.packing_entry import packing_prod_entry
from foms.services.shipment.packing_factory import packing_glance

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
    "lahom_deposit_gold",  # noqa: FOMS1 — 템플릿과 다른 코드가 부르는 옛 이름
    "LAHOM_STANDARD_DEPOSIT_AMOUNTS",  # noqa: FOMS1 — 옛 이름
    "queue_card_schedule_filter",
    "meas_daypart",
    "register_erp_template_filters",
]


def split_count_filter(s, sep=','):
    """sep 로 나눈 글에서 빈 것을 뺀 개수. 출고 화면이 제품 수를 따로 못 받았을 때 쓴다."""
    if not s:
        return 0
    return max(1, len([x for x in str(s).split(sep) if str(x).strip()]))


def split_list_filter(s, sep=','):
    """sep 로 나눠 빈칸을 뗀 목록. 출고 화면이 제품을 옆으로 늘어놓을 때 쓴다."""
    if not s:
        return []
    return [x.strip() for x in str(s).split(sep) if x.strip()]


def strip_product_w_filter(value):
    """제품 이름 뒤에 붙은 폭 숫자를 뗀다.
    예: '제품명 120W' -> '제품명', '몰딩여닫이 3600 3600' -> '몰딩여닫이 3600'
    """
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
    """여러 식으로 적은 가로 규격을 총 폭(mm)으로 셈한다.

    - '5700(2402+1864+1638)' 은 5700 (괄호 안은 나눈 치수라 뺀다)
    - '2352+2100+2860' 은 7312, '5700,4512,2300' 은 12512 ('+' 와 ',' 는 모두 더한다)
    - '1000(700,750)' 은 1000
    - '3600x600' 은 3600 (첫 숫자가 폭이다)
    - 빈 값이나 '상담' 처럼 숫자가 없으면 0.0

    Args:
        value: 적힌 가로 규격 글(또는 None).

    Returns:
        총 폭(mm).
    """
    if value is None or value == '':
        return 0.0
    s = str(value).strip()
    if not s:
        return 0.0
    # 괄호 안 콤마까지 함께 지워야 더하기에 끼지 않는다.
    s = re.sub(r'\([^)]*\)', '', s)
    total = 0.0
    matched = False
    # 항마다 첫 숫자만 쓴다. 'x' · '*' 뒤는 폭이 아니다.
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
    """가로 폭을 300 으로 나눈 값(3600 은 12.0). 폭이 없으면 빈 글."""
    n = eval_spec_width_mm(value)
    return round(n / 300, 1) if n else ''


def _format_seoul_02(digits: str) -> str | None:
    """02 번호를 2-3-4(9자리)나 2-4-4(10자리)로 끊는다. 02 번호가 아니면 None.

    지역번호가 두 자리라 3-3-4 로 끊으면 ``02-0000-0000`` 이 ``020-000-0000`` 이 된다.
    """
    if not digits.startswith('02'):
        return None
    if len(digits) == 9:
        return f"{digits[:2]}-{digits[2:5]}-{digits[5:]}"
    if len(digits) == 10:
        return f"{digits[:2]}-{digits[2:6]}-{digits[6:]}"
    return None


def format_phone_filter(value):
    """전화번호에 줄표를 넣는다(01012345678 은 010-1234-5678). 빈 값은 '-'."""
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
    """전화번호를 '010-' 없이 적는다(도면 마법사용).

    Args:
        value: 전화번호(글 · 숫자 · None).

    Returns:
        - 010 으로 시작하는 11자리: 뒤 8자리만(``01000001234`` 는 ``0000-1234``)
        - 그 밖의 11자리: 3-4-4
        - 02 번호: 2-3-4(9자리) · 2-4-4(10자리)
        - 그 밖의 10자리: 3-3-4
        - 빈 값: ''
        - 그 밖의 길이: 받은 그대로
    """
    if not value:
        return ''
    # 번호를 여러 개 적었으면 하나씩 다듬어 줄을 바꿔 잇는다.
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
    """:func:`spec_w300_filter` 와 같되 늘 숫자를 돌려준다(폭이 없으면 0.0)."""
    n = eval_spec_width_mm(value)
    return round(n / 300, 1) if n else 0.0


def _spec_rows_width(spec_rows) -> float:
    """규격 줄마다 적은 가로 폭을 모두 더한다(mm)."""
    total_w = 0.0
    for row in spec_rows:
        if isinstance(row, dict):
            w = row.get('spec_width') or row.get('w') or ''
        else:
            w = ''
        total_w += eval_spec_width_mm(w)
    return total_w


def item_spec_w300_display(item):
    """제품 하나의 가로 폭 합을 300 으로 나눈 값. 화면에 보일 때 쓰며, 폭이 없으면 빈 글."""
    if not item or not isinstance(item, dict):
        return ''
    spec_rows = item.get('spec_rows')
    if spec_rows and isinstance(spec_rows, list):
        total_w = _spec_rows_width(spec_rows)
        if not total_w:
            return ''
        return round(total_w / 300, 1)
    w_raw = item.get('spec_width') or item.get('spec') or ''
    return spec_w300_filter(w_raw) if w_raw else ''


def item_spec_w300_value(item):
    """:func:`item_spec_w300_display` 와 같되 늘 숫자를 돌려준다(출고 물량 더하기용)."""
    if not item or not isinstance(item, dict):
        return 0.0
    spec_rows = item.get('spec_rows')
    if spec_rows and isinstance(spec_rows, list):
        total_w = _spec_rows_width(spec_rows)
        return round(total_w / 300, 1) if total_w else 0.0
    w_raw = item.get('spec_width') or item.get('spec') or ''
    return spec_w300_value(w_raw)


def schedule_datetime_display(date_val, time_val=None):
    """실측 · 시공 일정을 한 줄로 적는다(날짜와, 있으면 시간). 화면 스크립트와 규칙이 같다."""
    d = str(date_val or '').strip()
    t = str(time_val or '').strip() if time_val is not None else ''
    if not d or d == '-':
        return '-'
    return f'{d} {t}'.strip() if t else d


def payment_confirmed_bool(val) -> bool:
    """저장된 입금 확인 값이 정말 참인가.

    템플릿의 ``{% if x %}`` 는 ``"false"`` 라는 글도 참으로 본다. 화면 스크립트와 같은 규칙을 지킨다.
    """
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


# 화면 스크립트의 목록과 같아야 한다.
LAHOM_STANDARD_DEPOSIT_AMOUNTS: frozenset[int] = frozenset(  # noqa: FOMS1 — 옛 이름
    {50000, 100000, 200000, 300000, 400000}
)


def coerce_deposit_amount(value) -> int:
    """예약금 값을 0 이상의 정수로 읽는다. 화면 스크립트의 금액 읽기와 뜻이 같다."""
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


def lahom_deposit_gold(orderer, amount=0) -> bool:  # noqa: FOMS1 — 템플릿 필터의 옛 이름
    """발주사가 이 회사이고 예약금이 정해 둔 금액이 아니면 참. 예약금 옆에 황금 동전을 보인다.

    확인했는지는 보지 않는다. 화면 스크립트와 같은 규칙이다.
    """
    if str(orderer or "").strip() != "라홈":  # noqa: FOMS1 — 발주사 글자로 가리는 옛 규칙
        return False
    n = coerce_deposit_amount(amount)
    if n <= 0:
        return False
    return n not in LAHOM_STANDARD_DEPOSIT_AMOUNTS  # noqa: FOMS1 — 옛 이름


def queue_card_schedule_filter(order) -> dict[str, str | None]:
    """폰 대기 카드에 보일 일정 이름과 값."""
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


_LEADING_AM_RE = re.compile(r'^\s*(?:오전|아침|새벽|am)(?![a-z])', re.IGNORECASE)


def meas_daypart(value: str | None) -> str | None:
    """실측 시간 글을 오전 · 오후 · 종일로 가른다(시간 칩 색).

    줄을 세우는 :func:`measurement_glance_time_key` 와 같은 시작 시각을 쓴다("10~2시" 는 오전).

    - '종일' · 'all day' 가 있으면 시각이 함께 적혀도 'allday'
    - 시작이 12시 앞이면 'am', 12시부터는 'pm'(표시 없는 1~6시는 오후로 본다)
    - 시각 없이 오전 · 아침 · 새벽 · AM 은 'am', 오후 · 낮 · 저녁 · 밤 · PM 은 'pm'
    - 빈 값 · '-' · '미정' 처럼 가릴 수 없으면 None

    Args:
        value: 실측 시간 글(또는 None).

    Returns:
        'am' | 'pm' | 'allday' | None.
    """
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
            return 'am'  # "오전 12시"는 적은 말을 따른다. 줄 자리는 12:00 그대로다.
        return 'am' if minutes < 12 * 60 else 'pm'
    if bucket == 1:
        return 'pm'
    if bucket == 2:
        return 'allday'
    return None


def register_erp_template_filters(bp):
    """앱을 만들 때 한 번, 화면에서 쓰는 필터와 함수를 등록한다."""
    bp.add_app_template_filter(payment_confirmed_bool, 'payment_confirmed_bool')
    bp.add_app_template_filter(coerce_deposit_amount, 'coerce_deposit_amount')
    bp.add_app_template_filter(lahom_deposit_gold, 'lahom_deposit_gold')  # noqa: FOMS1 — 옛 템플릿이 부르는 필터 이름
    bp.add_app_template_filter(split_count_filter, 'split_count')
    bp.add_app_template_filter(split_list_filter, 'split_list')
    bp.add_app_template_filter(strip_product_w_filter, 'strip_product_w')
    bp.add_app_template_filter(spec_w300_filter, 'spec_w300')
    bp.add_app_template_filter(format_phone_filter, 'format_phone')
    bp.add_app_template_filter(item_spec_w300_display, 'item_spec_w300')
    bp.add_app_template_filter(schedule_datetime_display, 'schedule_datetime_display')
    bp.add_app_template_filter(queue_card_schedule_filter, 'queue_card_schedule')
    # 담당자 여러 명을 "홍길동, 김철수" 꼴로.
    bp.add_app_template_filter(manager_label_filter, 'manager_label')
    # 협력사 주문의 영발 · 발주를 보낸 차례.
    bp.add_app_template_global(partner_channel_push_marks, 'partner_channel_push_marks')
    bp.add_app_template_global(partner_requested_construction_mark, 'partner_requested_construction_mark')
    bp.add_app_template_global(partner_measure_pending_mark, 'partner_measure_pending_mark')
    bp.add_app_template_filter(meas_daypart, 'meas_daypart')
    # 도면을 억지로 바꿀 때 뜨는 경고가 서버와 같은 답을 쓰게.
    bp.add_app_template_filter(effective_drawing_status, 'effective_drawing_status')
    # [AS 접수 취소] 단추를 그릴지. API 가 막는 것과 같은 판정.
    bp.add_app_template_filter(as_cancel_allowed, 'as_cancel_allowed')
    # [방문 없이 종료] 단추를 그릴지와 그렇게 닫힌 건인지. API 와 같은 판정.
    bp.add_app_template_filter(as_close_no_visit_allowed, 'as_close_no_visit_allowed')
    bp.add_app_template_filter(as_no_visit_closed, 'as_no_visit_closed')
    # 주문 화면 제품 줄의 "시공 끝"과 [되돌리기]. 나눠 시공하지 않으면 None.
    bp.add_app_template_global(order_item_done_view, 'item_construction_done_view')
    # 320px 작은 그림 주소. 그림이 아니면 None 이라 화면이 원본을 쓴다.
    bp.add_app_template_filter(list_thumb_url, 'list_thumb_url')
    # 160~320px 칸에 쓰는 640px 그림 주소.
    bp.add_app_template_filter(mid_thumb_url, 'mid_thumb_url')
    # 출고 패킹의 공장별 카드 글과 생산 작업 시트의 [패킹] 칸.
    bp.add_app_template_global(packing_glance, 'packing_glance')
    bp.add_app_template_global(packing_prod_entry, 'packing_prod_entry')
    # 글 안의 "1공장" · "2공장"을 칩으로 바꾼다.
    bp.add_app_template_filter(factory_chips, 'factory_chips')
    # 상차 줄은 공장 몫마다 한 덩이로.
    bp.add_app_template_filter(factory_line_chips, 'factory_line_chips')
    # 제품 줄 머리에 그 제품 도면의 공장.
    bp.add_app_template_filter(factory_item_chips, 'factory_item_chips')
    bp.add_app_template_filter(factory_order_chips, 'factory_order_chips')
