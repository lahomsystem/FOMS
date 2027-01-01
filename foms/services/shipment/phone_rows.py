"""폰 출고 화면 줄 자료 — 하루 출고표 · 검색 결과 · '내 주문' 2주 일정표(설계서 ``docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md`` §4.1 · §5).

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 라우트가 이미 읽은 줄(주문)과 이미 붙인 칸만 읽는다:
그날 품목(``shipment_visible_items``) · 줄 종류(``schedule_row_kind``) · 별도 시공 판정(``shipment_separate``) ·
준비 배지(``ship_ready``). 하루 출고표 묶음 순서는 PC 표 · 태블릿과 같은 ``build_tablet_day_sheet`` 결과를 그대로 편다
(시공자 미정 → 설정 차례 시공자 → 시공자 없는 AS → 맨 끝 별도 시공).

사장님 답(§8.1, 글자 그대로가 규칙의 전부):

- 15 "날짜별로 모두" — 검색 결과는 가까운 날부터 앞의 50건을 날짜 머리로 묶는다(가까운 날 = 오늘 이후 이른 날 먼저,
  그다음 지난날 늦은 날부터 — 지금 폰이 고르던 "가장 가까운 하루"와 같은 차례).
- 17 "끝에는 준비 배지, 종류는 둘째 줄" — 별도 시공 종류 배지는 둘째 줄 앞, 오른쪽 끝은 준비 배지(외주 시공 줄은 없음).
- 2 "2주만 보이기" — '내 주문'은 라우트가 넘긴 기간(지금 날짜 패널 범위, 오늘 ~ 14일 뒤) 안 날만. 더 보기 없음.
- 3 "넣기" — '내 주문'에 AS 방문 줄도 'AS 방문' 딱지로 넣는다(준비 배지 없음).
"""
from __future__ import annotations

import datetime
import itertools
import re
from typing import Any, Iterable, Optional

from foms.areas.split_install.service.view import split_install
from foms.services.erp_template_filters import strip_product_w_filter
from foms.services.order_hold.work import hold_of
from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, row_as_keeps_units, row_as_visit_too, row_is_as
from foms.services.shipment.balance_badge import balance_confirmed
from foms.services.shipment.item_load import item_load_lines, load_places, today_load_plan
from foms.services.shipment.load_text import is_both, load_label
from foms.services.shipment.readiness import READY_LABELS, is_outsourced, ship_readiness
from foms.services.shipment.item_workers import day_item_names, split_outsource, union_names
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.shipment.main_installers import related_names
from foms.services.shipment.separate_install import as_row_view, judge_order, row_names_sd
from foms.services.shipment_dashboard_display import attach_shipment_row_kinds
from foms.services.shipment_dashboard_helpers import (
    extract_dashboard_target_dates,
    visible_items_for_dates,
    visible_spec_units,
)

#: 요약 줄 차례(목업 SUM_ORDER) — 도면 늦음이 맨 앞.
SUMMARY_ORDER: tuple[str, ...] = ('late', 'draw', 'make', 'made', 'ready', 'go')
#: 검색 결과 상한(사장님 답 15 "가까운 날부터 앞의 50건").
SEARCH_LIMIT = 50
_WEEKDAYS = ('월', '화', '수', '목', '금', '토', '일')
_HOUR_RE = re.compile(r'(\d{1,2})\s*(?::|시)\s*(?:(\d{1,2})\s*분?)?')


def time_tone(text: Any) -> str:
    """시공시간 글 → 배지 색 열쇠 — PC 표 판정(shipment-dashboard.js ``shipmentTimeTone``)과 같은 규칙.

    '오후' · 12시 이후 = ``pm``, '오전' · 12시 전 = ``am``, 그 밖(종일 · 빈 값) = ''.
    """
    value = str(text or '')
    if '오후' in value:
        return 'pm'
    if '오전' in value:
        return 'am'
    match = _HOUR_RE.search(value)
    if not match:
        return ''
    hour = int(match.group(1))
    return '' if hour > 23 else ('am' if hour < 12 else 'pm')


def time_sort_key(text: Any) -> float:
    """시공시간 글 → 하루 안 차례 열쇠(시 단위). '오후 2시' = 14, '오전' = 0, '오후' = 12, 시간 없음 = 99."""
    value = str(text or '').strip()
    if not value:
        return 99.0
    pm = '오후' in value
    match = _HOUR_RE.search(value)
    if not match:
        return 12.0 if pm else (0.0 if '오전' in value else 99.0)
    hour = int(match.group(1))
    if pm and hour < 12:
        hour += 12
    return hour + (int(match.group(2)) / 60.0 if match.group(2) else 0.0)


def day_label(day: Any, today: datetime.date) -> dict[str, Any]:
    """날짜 머리 글 — ``{rel, md, wd, off}``(rel = '오늘' · '내일' · '', md = '12/3', wd = '목', off = 주말)."""
    try:
        d = day if isinstance(day, datetime.date) else datetime.date.fromisoformat(str(day)[:10])
    except ValueError:
        return {'rel': '', 'md': str(day or ''), 'wd': '', 'off': False}
    rel = '오늘' if d == today else ('내일' if d == today + datetime.timedelta(days=1) else '')
    return {'rel': rel, 'md': f'{d.month}/{d.day}', 'wd': _WEEKDAYS[d.weekday()], 'off': d.weekday() >= 5}


def _sd(order: Any) -> dict[str, Any]:
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def row_time_text(order: Any) -> str:
    """줄 시공시간 글 — 출고 칸 값, 없으면 주문서 시공 시간."""
    sd = _sd(order)
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    plan = ((sd.get('schedule') or {}).get('construction') or {}) if isinstance(sd.get('schedule'), dict) else {}
    value = shipment.get('construction_time') or (plan.get('time') if isinstance(plan, dict) else '') or ''
    return str(value).strip()


def product_text(items: Optional[list], order: Any) -> str:
    """그날 품목 글 — 첫 품목 이름 + ' 외 n'(태블릿 하루치 출고표와 같은 글), 품목이 없으면 주문 제품 칸."""
    rows = [it for it in (items or []) if isinstance(it, dict)]
    first = strip_product_w_filter(rows[0].get('product_name') or '') if rows else ''
    if first:
        return first + (f' 외 {len(rows) - 1}' if len(rows) > 1 else '')
    return strip_product_w_filter(getattr(order, 'product', None) or '') or '-'


def worker_names(order: Any) -> list[str]:
    """출고 칸 시공자 이름(앞뒤 공백 빼고 빈 값 버림, 적힌 차례) — 시공 줄은 본 시공자 칸, AS 줄은 지금 시공자 칸
    (:func:`~foms.services.shipment.separate_install.row_names_sd` — 줄에 붙은 그날 줄 종류로 가른다)."""
    shipment = row_names_sd(order).get('shipment') or {}
    raw = shipment.get('construction_workers') if isinstance(shipment, dict) else None
    return [str(w).strip() for w in (raw if isinstance(raw, list) else []) if str(w or '').strip()]


def day_worker_names(order: Any, items: Optional[list], sep_map: Optional[dict[str, str]]) -> list[str]:
    """그날 시공자 이름 — 그날 품목의 품목 시공자를 합친 것, 없으면 주문 시공자(세부 창 ``phone_sheet`` 와 같은 규칙).

    이틀 시공 주문에서 그날 오지 않는 사람이 목록 줄에 적히지 않게 한다(사장님 2026-12-11 '목록 줄도 그날 사람만').
    """
    names = union_names(day_item_names(row_names_sd(order), items, sep_map)) if items else []
    return names or worker_names(order)


def row_address(order: Any) -> str:
    """주소 한 줄 — 주문 주소 칸, 없으면 주문서 현장 주소."""
    text = str(getattr(order, 'address', None) or '').strip()
    if text and text != '-':
        return text
    site = _sd(order).get('site') or {}
    return str((site.get('address_full') or site.get('address_main') or '') if isinstance(site, dict) else '').strip()


def _our_units(order: Any, is_as: bool, view: Any) -> float:
    """묶음 자수에 넣을 우리 자수 — AS 0(AS 로 다시 나가는 시공 줄은 셈), 별도 줄 0, 같이 든 주문은 별도 몫을 뺀 자수(하루치 출고표와 같은 셈)."""
    if is_as and not row_as_keeps_units(order):
        return 0.0
    units = float(visible_spec_units(order) or 0.0)
    if view is None:
        return units
    if getattr(view, 'separate', False):
        return 0.0
    return max(units - float(getattr(view, 'separate_units', 0.0) or 0.0), 0.0)


def phone_row(order: Any, *, is_as: bool, as_visit_too: bool, view: Any, ready: Optional[dict],
              items: Optional[list]) -> dict[str, Any]:
    """줄 하나의 화면 자료(쿼리 0).

    Args:
        order: 출고 줄 주문.
        is_as: 그날 AS 방문 줄인가.
        as_visit_too: 시공 줄인데 같은 날 AS 방문도 있는가.
        view: 그날 별도 시공 판정(``SeparateView`` · 없으면 None).
        ready: 준비 배지(:func:`~foms.services.shipment.readiness.ship_readiness` 결과 · 없으면 None).
        items: 그날 품목.

    Returns:
        ``{id, customer, paid, split, time, tone, product, load, address, workers, outsource, is_as, as_visit_too, ready, badges, separate, units}``.
    """
    time = row_time_text(order)
    badges = list(getattr(view, 'badges', ()) or ()) if view is not None else []
    # 시공자 줄 — 우리 시공자만 적고 외주 시공 이름은 끝에 '외주 …'로 따로(사장님 2026-12-11 '따로 표시').
    sep_map = current_separate_map()
    workers, outsource = split_outsource(day_worker_names(order, items, sep_map), sep_map)
    return {
        'id': order.id,
        'customer': str(getattr(order, 'customer_name', None) or '').strip() or '-',
        'paid': balance_confirmed(order),  # '잔금 완료' 배지 — 볼 수 없는 사람은 라우트가 뺀다(phone_view.hide_balance)
        'split': None if is_as else split_install(order, getattr(order, ROW_DAY_ATTR, None)),  # 분할시공의 이번 차수 — 줄에 붙은 그날 기준
        'time': time,
        'tone': time_tone(time),
        'product': product_text(items, order),
        'hold': hold_of(order),  # 막지 않고 알려만 주는 보류
        'load': [] if is_as else load_places(order),  # 상차지 [1] · [2] · [1, 2](제품 없음 · AS 는 [], 쿼리 0)
        'address': row_address(order),
        'workers': workers,
        'outsource': outsource,
        'is_as': is_as,
        'as_visit_too': as_visit_too,
        'ready': None if is_as else ready,
        'badges': badges,
        'separate': bool(view is not None and getattr(view, 'separate', False)),
        'units': _our_units(order, is_as, view),
    }


def _sheet_row(entry: dict[str, Any]) -> dict[str, Any]:
    """하루치 출고표 줄(``build_tablet_day_sheet`` rows 항목) → 화면 줄. 라우트가 줄에 붙인 칸을 읽는다."""
    order = entry['order']
    return phone_row(
        order, is_as=bool(entry.get('is_as')), as_visit_too=bool(entry.get('as_visit_too')),
        view=getattr(order, 'shipment_separate', None), ready=getattr(order, 'ship_ready', None),
        items=getattr(order, 'shipment_visible_items', None),
    )


def _group_kind(group: dict[str, Any]) -> str:
    """묶음 종류 — sep(별도 시공) · as_miss(시공자 없는 AS) · miss(시공자 미정) · worker."""
    if group.get('separate'):
        return 'sep'
    if group.get('as_unassigned'):
        return 'as_miss'
    return 'miss' if group.get('unassigned') else 'worker'


def ready_summary(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """요약 줄 — 건수에 드는 줄(AS · 별도 시공 뺌)의 준비 배지 수, :data:`SUMMARY_ORDER` 차례. ``[{key, label, n}]``."""
    counts: dict[str, int] = {}
    for row in rows:
        ready = row.get('ready')
        if row.get('is_as') or row.get('separate') or not ready:
            continue
        counts[ready['key']] = counts.get(ready['key'], 0) + 1
    return [{'key': key, 'label': READY_LABELS[key], 'n': counts[key]} for key in SUMMARY_ORDER if counts.get(key)]


def day_view(sheet: Optional[dict[str, Any]]) -> dict[str, Any]:
    """하루 출고표 — 하루치 출고표 묶음을 화면 묶음으로 편다(차례 그대로, 쿼리 0).

    Args:
        sheet: ``build_tablet_day_sheet(..., separate=True)`` 결과(라우트가 준비 배지 · 별도 판정을 붙인 줄로 만든 것).

    Returns:
        ``{groups: [{kind, name, color, count, units, rows}], summary, total, only_extra}`` —
        ``only_extra`` = 줄은 있는데 건수에 드는 줄이 없다(AS 방문 · 별도 시공만).
    """
    groups: list[dict[str, Any]] = []
    flat: list[dict[str, Any]] = []
    for group in (sheet or {}).get('groups') or []:
        rows = [_sheet_row(entry) for entry in group.get('rows') or []]
        if not rows:
            continue
        flat.extend(rows)
        groups.append({
            'kind': _group_kind(group), 'name': group.get('key') or '', 'color': group.get('color_index'),
            'count': len(rows), 'units': round(sum(r['units'] for r in rows), 1), 'rows': rows,
        })
    counted = [r for r in flat if not r['is_as'] and not r['separate']]
    return {'groups': groups, 'summary': ready_summary(flat), 'total': len(flat),
            'only_extra': bool(flat) and not counted}


def _search_row(order: Any, day: str, *, today: datetime.date, sep_map: dict[str, str], known: Any) -> dict[str, Any]:
    """검색 결과 (주문, 날짜) 짝 하나 → 그날 줄(그날 품목 · 줄 종류 · 별도 판정 · 준비 배지를 그날 기준으로 다시 정한다)."""
    items = visible_items_for_dates(order, target_date=day)
    order.shipment_visible_items = items
    attach_shipment_row_kinds([order], target_date=day)
    is_as = row_is_as(order)
    view = judge_order(order, day, sep_map, today=today, known=known, items=items, as_row=is_as)
    view = as_row_view(view) if is_as else view
    ready = ship_readiness(order, day=day, today=today, outsourced=is_outsourced(view))
    row = phone_row(order, is_as=is_as, as_visit_too=row_as_visit_too(order), view=view, ready=ready, items=items)
    row['day'] = day
    return row


def search_days(pairs: Iterable[tuple[Any, str]], *, today: datetime.date, sep_map: dict[str, str],
                known: Any) -> list[dict[str, Any]]:
    """검색 결과 — (주문, 날짜) 짝(가까운 날부터)을 날짜 머리로 묶는다. 날 안은 시공시간 → 번호 차례(쿼리 0).

    Args:
        pairs: 검색 쿼리가 고른 짝(:data:`SEARCH_LIMIT` 건까지, 가까운 날부터).
        today: KST 오늘.
        sep_map: 별도 시공 상자 지도.
        known: 설정이 아는 이름.

    Returns:
        ``[{day, label, rows}]`` — 짝이 들어온 날 차례 그대로.
    """
    by_day: dict[str, list[dict[str, Any]]] = {}
    for order, day in pairs:
        by_day.setdefault(str(day), []).append(_search_row(order, str(day), today=today, sep_map=sep_map, known=known))
    out = []
    for day, rows in by_day.items():
        rows.sort(key=lambda r: (time_sort_key(r['time']), r['id']))
        out.append({'day': day, 'label': day_label(day or '시공일 미정', today), 'rows': rows})
    return out


def not_my_day(order: Any, day: str, user: Any, sep_map: Optional[dict[str, str]]) -> bool:
    """주문 시공자로만 '내 주문'에 든 사람이 그날 품목 시공자에 없는가(이틀 시공 주문의 다른 날 — 사장님 2026-12-11).

    담당 · 영업 · 도면으로 묶인 사람은 날과 상관없이 남긴다. 그날 품목 시공자가 없으면(주문 시공자로 되돌아감) 남긴다.
    AS 를 받은 주문은 시공 줄이면 본 시공자, AS 줄이면 지금 시공자 칸으로 본다(설계서 2026-12-15-as-main-installer-and-as-pay §2.3)
    — 그날 줄 종류를 그날 기준으로 다시 붙인 뒤 읽는다.
    """
    me = {str(v or '').strip().lower() for v in (getattr(user, 'name', None), getattr(user, 'username', None))} - {''}
    if not me or not me & {n.lower() for n in related_names(_sd(order))}:
        return False
    if is_order_related_to_user(order, user, scope='sales') or is_order_related_to_user(order, user, scope='drawing'):
        return False
    items = visible_items_for_dates(order, target_date=day)
    attach_shipment_row_kinds([order], target_date=day)
    return not me & {n.lower() for n in day_worker_names(order, items, sep_map)}


def mine_pairs(rows: Iterable[Any], pending: Iterable[tuple[Any, str]], *, date_from: str,
               date_to: str, user: Any = None, sep_map: Optional[dict[str, str]] = None) -> list[tuple[Any, str]]:
    """'내 주문' 2주 일정표의 (주문, 날짜) 짝 — 날짜 차례(쿼리 0).

    짝 = 주문의 시공일 · AS 방문일 가운데 기간 안 날(``extract_dashboard_target_dates`` — 하루 보기가 그날 줄을 고르는 판정
    그대로) + 확정 대기 협력사 희망일(``pending`` — 시공일이 없는 주문이라 일정 줄을 읽지 않는다). 시공일이 여럿인 주문은
    날마다 한 짝, 같은 날 시공 · AS 방문이 겹친 주문은 한 짝.

    Args:
        rows: 라우트가 고른 기간 줄(이미 '내 주문'으로 거른 것 — 여기서 다시 거르지 않는다).
        pending: 그 가운데 시공일 없는 협력사 주문의 (주문, 희망일).
        date_from: 기간 첫날('YYYY-MM-DD').
        date_to: 기간 끝날.
        user: '내 주문'을 보는 사람 — 주면 그날 품목 시공자에 없는 날 짝을 뺀다(:func:`not_my_day`).
        sep_map: 별도 시공 상자 지도.

    Returns:
        ``[(Order, 'YYYY-MM-DD')]`` 날짜 차례(같은 날은 번호 차례 — 날 안 차례는 :func:`search_days` 가 다시 정한다).
    """
    rows = list(rows)
    row_ids = {getattr(o, 'id', None) for o in rows}
    wish = [(o, str(d)[:10]) for o, d in pending if getattr(o, 'id', None) in row_ids]
    wish_ids = {getattr(o, 'id', None) for o, _d in wish}
    seen: set[tuple[Any, str]] = set()
    pairs: list[tuple[Any, str]] = []
    dated = ((o, str(d)[:10]) for o in rows if o.id not in wish_ids for d in extract_dashboard_target_dates(o))
    for order, day in itertools.chain(dated, wish):
        if date_from <= day <= date_to and (order.id, day) not in seen:
            seen.add((order.id, day))
            if user is not None and not_my_day(order, day, user, sep_map):
                continue
            pairs.append((order, day))
    pairs.sort(key=lambda p: (p[1], p[0].id))
    return pairs


def mine_days(rows: Iterable[Any], pending: Iterable[tuple[Any, str]], *, date_from: str, date_to: str,
              today: datetime.date, sep_map: dict[str, str], known: Any, user: Any = None) -> dict[str, Any]:
    """'내 주문' 2주 일정표 — 날짜 머리로 묶은 줄 + 탭 숫자(쿼리 0).

    그날 품목 · 줄 종류 · 별도 판정 · 준비 배지는 날마다 다시 정한다(검색 결과 줄과 같은 :func:`search_days`).
    탭 숫자(목업 '내 주문 n건 · 늦음 n'): 건 = 건수에 드는 줄(AS 방문 · 별도 시공 뺌 — 날짜 칩 숫자와 같은 셈),
    늦음 = 도면 늦음 배지 줄(빨간 띠 수와 같다).

    Args:
        rows: 라우트가 고른 기간 줄('내 주문'으로 이미 거른 것).
        pending: 시공일 없는 협력사 주문의 (주문, 희망일).
        date_from: 기간 첫날.
        date_to: 기간 끝날.
        today: KST 오늘.
        sep_map: 별도 시공 상자 지도.
        known: 설정이 아는 이름.
        user: '내 주문'을 보는 사람(그날 시공자가 아닌 날 짝을 뺀다 — :func:`mine_pairs`).

    Returns:
        ``{days: [{day, label, rows}], count, late, load_plan, load_notices}``.
    """
    pairs = mine_pairs(rows, pending, date_from=date_from, date_to=date_to, user=user, sep_map=sep_map)
    days = search_days(pairs, today=today, sep_map=sep_map, known=known)
    flat = [r for d in days for r in d['rows']]
    return {
        'days': days,
        'count': sum(1 for r in flat if not r['is_as'] and not r['separate']),
        'late': sum(1 for r in flat if (r.get('ready') or {}).get('key') == 'late'),
        **today_load_card(pairs, today),
    }


def _josa_ga(word: str) -> str:
    """'가' · '이' — 끝 글자 받침 여부(한글이 아니면 '가')."""
    last = (word or '')[-1:]
    if '가' <= last <= '힣' and (ord(last) - 0xAC00) % 28:
        return '이'
    return '가'


def load_change_notices(orders: Iterable[Any]) -> list[str]:
    """오늘 주문의 상차지 바뀜 도장(``shipment.load_changed``) → 한 줄 글 목록(쿼리 0). 예: '이○○ 아일랜드가 2공장으로 바뀌었어요'."""
    out: list[str] = []
    for order in orders:
        stamp = (_sd(order).get('shipment') or {}).get('load_changed') if isinstance(_sd(order).get('shipment'), dict) else None
        raw = stamp.get('items') if isinstance(stamp, dict) else None
        if not isinstance(raw, dict) or not raw:
            continue
        names = {ln['ref']: ln['name'] for ln in item_load_lines(order)}
        customer = str(getattr(order, 'customer_name', None) or '').strip() or '-'
        for ref, pair in raw.items():
            if ref in names and isinstance(pair, list) and len(pair) == 2:
                after = load_label(pair[1])
                tail = f"{after}{'로' if is_both(pair[1]) else '으로'} 바뀌었어요"
                out.append(f"{customer} {names[ref]}{_josa_ga(names[ref])} {tail}")
    return out


def today_load_card(pairs: Iterable[tuple[Any, str]], today: datetime.date) -> dict[str, Any]:
    """'내 주문' 맨 위 상차 순서 카드 자료 — 오늘(KST) 줄만, 새 쿼리 없음.

    Returns:
        ``{load_plan: [{place, stops}], load_notices: [글]}`` — 오늘 줄이 없으면 둘 다 빈 목록(카드를 안 낸다).
    """
    day = today.isoformat()
    orders: list[Any] = []
    for order, d in pairs:
        if d != day:
            continue
        # 줄 만들 때 다른 날로 덮였을 수 있어 오늘 기준으로 다시 붙인다.
        order.shipment_visible_items = visible_items_for_dates(order, target_date=day)
        attach_shipment_row_kinds([order], target_date=day)
        orders.append(order)
    return {'load_plan': today_load_plan(orders), 'load_notices': load_change_notices(orders) if orders else []}


__all__ = [
    'SEARCH_LIMIT', 'SUMMARY_ORDER', 'today_load_card', 'day_label', 'day_view', 'mine_days', 'mine_pairs', 'phone_row', 'product_text',
    'load_change_notices', 'not_my_day', 'ready_summary', 'day_worker_names', 'row_address', 'row_time_text', 'search_days', 'time_sort_key', 'time_tone', 'worker_names',
]
