"""생산 첫 화면의 주문 줄을 만들고, 찾기 묶음 · 바뀐 것 · 내 공정 탭과 탭 숫자로 나눈다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, not_, or_

from foms.areas.production_base.service.as_row import as_row_fields
from foms.areas.production_base.service.change_more import attach_change_lines
from foms.areas.production_base.service.date_panes import date_fields
from foms.areas.production_base.service.drawing_arrival import LATE as DEADLINE_LATE
from foms.areas.production_base.service.drawing_arrival import (
    arrival_line,
    attach_drawing_arrival,
)
from foms.areas.production_base.service.home_day import (
    _day_count,
    _parse_date,
    production_home_day,
    production_home_day_plain,
)
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_tabs import (
    localize_rows,
    localize_step_queues,
)
from foms.areas.production_base.service.part_card_state import order_block
from foms.areas.production_base.service.production_change_alerts import (
    collect_production_change_alerts,
)
from foms.areas.production_base.service.production_dashboard_display import (
    build_production_home_enriched_rows,
)
from foms.areas.production_base.service.production_read_model import (
    PRODUCTION_BASE_STAGE_CODES,
    PRODUCTION_KANBAN_MAX_ROWS,
    apply_production_dashboard_sort,
    build_production_orders_query,
    fetch_production_current_run_starts,
)
from foms.areas.production_base.service.separate_rows import split_separate
from foms.areas.production_base.service.ship_dates import (
    PAST_DAYS,
    PRE_MEASURE_STAGES,
    SHIP_LOAD,
    live_condition,
    loading_day,
    pre_measure_condition,
    row_due,
    ship_fields,
)
from foms.areas.production_base.service.steps import (
    PRODUCTION_FINISHED_STAGE,
    PRODUCTION_WORK_STEP_DEFS,
)
from foms.services.construction.as_visit_drawings import office_as_drawings
from foms.services.datetime_kst import get_today_kst
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.schedule_row_kind import is_as_status
from models import Order

#: 첫 화면에 싣는 단계 — 도면 · 컨펌 · 생산 · 시공. 실측 단계 주문은 따로 골라 '실측 전' 줄로만 보여 준다.
PRODUCTION_HOME_STAGE_CODES: tuple[str, ...] = ('도면', 'DRAWING') + PRODUCTION_BASE_STAGE_CODES

#: 첫 화면 공정 칸(key, 라벨) — 끝나야 다음으로 넘어가는 공정만 둔다. 보기만 하는 엣지와 옛 주문에 남은 도장(``paint``)은
#: 여기 없어서 칸 · '지금 여기' · 'OO 작업 중' · 늦음 판정에 나오지 않는다.
PRODUCTION_HOME_STEP_DEFS: tuple[tuple[str, str], ...] = PRODUCTION_WORK_STEP_DEFS
_DRAWING_STAGES = ('DRAWING', '도면')
_CONFIRM_STAGES = ('CONFIRM', '고객컨펌')
_PRODUCTION_STAGES = ('PRODUCTION', '생산')
_CONSTRUCTION_STAGES = ('CONSTRUCTION', '시공')
_KST = datetime.timezone(datetime.timedelta(hours=9))


def format_step_at_kst(value: Any) -> str:
    """공정 체크 · 불량 기록 시각(ISO 글)을 한국 시각 '11/21 09:12' 꼴로 바꾼다. 시간대가 없으면 UTC 로 보고, 못 읽으면 빈 글."""
    text = str(value or '').strip()
    if not text:
        return ''
    try:
        parsed = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return ''
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    local = parsed.astimezone(_KST)
    return f"{local.month}/{local.day} {local.hour:02d}:{local.minute:02d}"


def production_home_steps(sd: dict[str, Any], *, mark_now: bool) -> list[dict[str, Any]]:
    """공정 칸 목록 ``[{key, label, done, now, by, at_label}]``. ``mark_now`` 면 아직 안 끝난 첫 칸을 '지금 여기'로 표시한다.

    ``by`` 와 ``at_label`` 은 끝낸 사람과 시각이다. 끝나지 않았거나 기록이 없는 칸은 빈 글이다.
    """
    prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    raw = prod.get('steps') if isinstance(prod.get('steps'), list) else []
    by_key: dict[str, dict[str, Any]] = {}
    for item in raw:
        if isinstance(item, dict) and item.get('key'):
            by_key[str(item['key'])] = item
    steps: list[dict[str, Any]] = []
    now_taken = False
    for key, label in PRODUCTION_HOME_STEP_DEFS:
        src = by_key.get(key) or {}
        done = bool(src.get('done'))
        now = bool(mark_now and not done and not now_taken)
        if now:
            now_taken = True
        by = str(src.get('by_name') or '').strip() if done else ''
        at_label = format_step_at_kst(src.get('at')) if done else ''
        steps.append({'key': key, 'label': label, 'done': done, 'now': now, 'by': by, 'at_label': at_label})
    return steps


def production_home_stage(
    raw_stage: str | None, has_run: bool, steps: list[dict[str, Any]], hold_active: bool
) -> tuple[str, str, str]:
    """(큰 글자, 작은 글자, 보기 키). 보기 키는 탭을 거르는 ``wait`` · ``prod`` · ``done`` 가운데 하나다.

    보류는 생산 단계에서만 '보류'로 보이고, 도면 · 컨펌 · 시공 단계에서는 보류여도 그 단계 이름이 나온다.
    """
    if hold_active and raw_stage in _PRODUCTION_STAGES:
        return '보류', '생산', 'prod'
    if raw_stage in _DRAWING_STAGES:
        return '도면 기다림', '도면팀', 'wait'
    if raw_stage in _CONFIRM_STAGES:
        return '컨펌 기다림', '영업', 'wait'
    if raw_stage in _PRODUCTION_STAGES:
        if not has_run:
            return '제작 대기', '생산', 'prod'
        for step in steps:
            if not step['done']:
                return f"{step['label']} 작업 중", '생산', 'prod'
        return PRODUCTION_FINISHED_STAGE, '생산', 'prod'
    if raw_stage in _CONSTRUCTION_STAGES:
        return '제작 완료', '시공 대기', 'done'
    return (raw_stage or '-'), '', 'wait'


def _load_mark(mark: dict[str, Any], load: datetime.date, build: Any, today: datetime.date) -> dict[str, Any]:
    """상차 예정일이 적힌 지방 주문의 상차일 표. 공장에서 나가는 날이 기준이라 남은 날을 시공일이 아니라 상차일로 센다.

    ``sub`` 는 남은 날 글, ``state`` 는 표 색('today' · 'past' · ''), ``build_md`` 는 시공일 글이다. 시공일이 없으면 빈 글이고,
    상차일이 오늘이거나 지났을 때만 시공일에도 '내일 11/30 (월)'처럼 오늘 · 내일을 붙인다. 행의 날짜 칸과 늦음 판정은 바꾸지 않는다.
    """
    word = _day_count(load, today)
    state = 'today' if word == '오늘' else ('past' if word.endswith('지남') else '')
    md = production_home_day(build, today)['label'] if state and build else production_home_day_plain(build, today)
    return {**mark, 'sub': word, 'state': state, 'build_md': md}


def _newest_first(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """바뀐 것을 최근 순으로 세운다. 시각(``at``)이 없으면 맨 뒤, 같으면 원래 순서다."""
    return sorted(items, key=lambda a: a.get('at') or datetime.datetime.min, reverse=True)


def _by_parts(row: dict[str, Any]) -> list[dict[str, str]]:
    """줄에 적을 발주사 · 영업 담당 조각. 빈 쪽은 빼고, 둘 다 없으면 빈 목록이다.

    화면이 머리말과 이름, 발주사와 담당을 다른 모양으로 그리도록 나눠서 준다. ``k`` 는 색을 고르는 값(o 발주사 · m 담당)이다.
    """
    orderer = str(row.get('orderer_name') or '').strip()
    manager = str(row.get('manager_name') or '').strip()
    parts = []
    if orderer:
        parts.append({'k': 'o', 'label': '발주', 'name': orderer})
    if manager and manager != '-':
        parts.append({'k': 'm', 'label': '영업', 'name': manager})
    return parts


#: 출고일이 이 날수보다 더 지난 주문은 맨 아래 '지난 출고일' 한 묶음으로 모은다. 오래된 주문이 오늘 · 이번 주 일을 밀어내지 않게 한다.
PRODUCTION_HOME_PAST_DAYS = PAST_DAYS
PAST_GROUP_KEY = 'past'

#: 출고일이 없는 묶음 이름. 줄에 적는 '시공일 없음'은 시공일이 없다는 다른 뜻이다.
NO_SHIP_LABEL = '출고일 없음'


def _group_sort_key(row: dict[str, Any]) -> tuple[int, str]:
    """찾기 묶음 순서 — 출고일(``day_key``) 빠른 순, 출고일이 없으면 맨 뒤."""
    day = _parse_date(row.get('day_key'))
    return (0, day.isoformat()) if day else (1, '')


def _day_group(day: datetime.date | None, key: Any, today: datetime.date, lang: str) -> dict[str, Any]:
    """출고일 하나의 빈 묶음. 오늘과 내일은 펼쳐 둔다."""
    head, shown = production_home_day(day, today), production_home_day(day, today, lang)  # 펼칠지는 한글 글로 가린다
    return {
        'key': key, 'label': shown['label'] if day is not None else t(NO_SHIP_LABEL, lang), 'sub': shown['sub'],
        'is_today': head['is_today'], 'is_open': head['is_today'] or head['label'].startswith('내일'), 'rows': [], 'changed': 0,
    }


def _past_group(rows: list[dict[str, Any]], hidden: int, lang: str) -> dict[str, Any]:
    """맨 아래 '지난 출고일' 묶음. 최근 것부터 놓는다."""
    rows = sorted(rows, key=lambda r: r['day_key'], reverse=True)
    for row in rows:
        row['day_key'] = PAST_GROUP_KEY  # 카드의 data-day 가 묶음 키와 같아야 화면에서 제대로 걸러진다
    return {
        'key': PAST_GROUP_KEY, 'label': t('지난 출고일 ({n}일 넘음)', lang, n=PRODUCTION_HOME_PAST_DAYS),
        'sub': t('더 오래된 {n}건은 안 보여요', lang, n=hidden) if hidden else '',
        'is_today': False, 'is_open': False, 'rows': rows, 'changed': sum(1 for r in rows if r.get('has_changes')),
    }


def production_home_groups(
    rows: list[dict[str, Any]], today: datetime.date | None = None, *, past_hidden: int = 0, lang: str = KO
) -> list[dict[str, Any]]:
    """찾기 탭의 출고일 묶음. 오늘 · 내일을 펼쳐 두고, 둘 다 없으면 첫 묶음을 펼친다.

    ``PRODUCTION_HOME_PAST_DAYS`` 보다 더 지난 주문은 맨 아래 '지난 출고일' 묶음에 최근 것부터 모은다. ``past_hidden`` 은 너무 많아
    읽지 않은 지난 주문 수로, 그 묶음 머리에 적는다. 묶음 안은 기다림 → 생산 → 제작 완료 순이고, 머리의 도면 글은 ``arrival`` 이다.
    """
    today = today or get_today_kst()
    if lang == EN:  # 영어 사본을 만들어 쓰고 원래 행은 그대로 둔다
        rows = localize_rows(rows, today)
    cutoff = today - datetime.timedelta(days=PRODUCTION_HOME_PAST_DAYS)
    groups: list[dict[str, Any]] = []
    past: list[dict[str, Any]] = []
    for row in sorted(rows, key=_group_sort_key):
        day = _parse_date(row.get('day_key'))
        if day is not None and day < cutoff:
            past.append(row)
            continue
        if not groups or groups[-1]['key'] != row['day_key']:
            groups.append(_day_group(day, row['day_key'], today, lang))
        groups[-1]['rows'].append(row)
        groups[-1]['changed'] += bool(row.get('has_changes'))
    if groups and not any(g['is_open'] for g in groups):
        groups[0]['is_open'] = True
    if past or past_hidden:
        groups.append(_past_group(past, past_hidden, lang))
    for group in groups:
        group['rows'].sort(key=lambda r: _VIEW_ORDER.get(r.get('home_view'), 1))  # 같은 칸 안의 순서는 바뀌지 않는다
        group['count'] = len(group['rows'])
        group['arrival'] = arrival_line(group['rows'], today, lang)
    return groups


#: 묶음 안 순서 — 도면 · 컨펌 기다림 → 생산 → 제작 완료. 날짜 탭과 같은 순서다.
_VIEW_ORDER = {'wait': 0, 'prod': 1, 'done': 2}


def row_day_cells(row: dict[str, Any]) -> dict[str, Any]:
    """줄의 시공일 글과 출고 표. '바뀐 것' 장과 공정 탭의 옆 판이 함께 쓴다."""
    return {
        'day_label': row.get('day_label') or '',
        'day_sub': row.get('day_sub') or '',
        'day_is_today': bool(row.get('day_is_today')),
        'ship_mark': row.get('ship_mark'),
    }


def production_home_inbox(rows: list[dict[str, Any]], tombstones: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """'바뀐 것' 탭의 목록. 아직 확인하지 않은 변경은 주문마다 한 장으로 묶고(행 순서 그대로), 취소된 주문은 그 뒤에 둔다."""
    items: list[dict[str, Any]] = []
    for row in rows:
        alerts = row.get('home_alerts') or []
        if not alerts:
            continue
        items.append({
            'kind': 'change',
            'id': row['id'],
            'customer_name': row.get('customer_name') or '-',
            'product_label': row.get('v3_product_label') or '',
            'stage': row.get('stage_none') or row.get('home_stage') or '',  # 담당이 없으면 날짜 탭 줄처럼 '재단 미정'
            **row_day_cells(row),
            'alerts': alerts,
        })
    for tomb in tombstones or []:
        items.append({
            'kind': 'cancelled',
            'id': tomb.get('id'),
            'customer_name': tomb.get('customer_name') or '-',
            'product_label': tomb.get('product_label') or '',
            'stage': '주문 취소',
            'day_label': f"취소 {tomb.get('deleted_md')}" if tomb.get('deleted_md') else '취소됨',
            'alerts': [{'kind': 'cancelled', 'label': '주문 취소', 'detail': '만들던 것은 멈춰 주세요'}],
        })
    return items


def production_home_queue_key(row: dict[str, Any]) -> str | None:
    """이 주문이 '내 공정' 탭에서 놓일 공정 키(없으면 None). 줄과 탭 숫자가 함께 써야 둘이 어긋나지 않는다.

    '지금 여기' 공정을 따르고, 보류 주문은 제작을 시작하지 않았어도 아직 안 끝난 첫 공정에 둔다.
    """
    if row.get('home_view') != 'prod':
        return None
    steps = row.get('home_steps') or []
    current = next((s for s in steps if s.get('now')), None)
    if current is None and row.get('hold_active'):
        current = next((s for s in steps if not s.get('done')), None)
    return current['key'] if current is not None else None


def _due_sort_key(row: dict[str, Any]) -> tuple[int, str, int]:
    """공정 줄과 '곧 올 것'의 순서 — 출고일(``row_due``) 빠른 순, 같은 날은 주문 번호 순, 출고일이 없으면 맨 뒤."""
    day = row_due(row)
    return (0, day.isoformat(), int(row.get('id') or 0)) if day else (1, '', int(row.get('id') or 0))


def production_home_step_queues(rows: list[dict[str, Any]], today: datetime.date | None = None, lang: str = KO) -> dict[str, Any]:
    """'내 공정' 탭의 공정별 줄. 줄마다 바로 앞 공정에 있는 주문을 '곧 올 것'으로 붙인다(첫 공정은 제작 대기 주문).

    보류나 도면 수정 중인 주문도 줄에 남는다. ``revise_block`` 은 도면 카드와 같은 :func:`order_block` 값이라 쓰기 API 가 막는 것과 맞는다.
    제작 대기와 검수 완료 주문은 수만 센다. ``deadline_missed`` 는 도면 마감이 지났는데 도면이 안 내려온 주문 수이고,
    출고일이 이미 지났거나 없는 주문은 빼고 센다.
    """
    queues = [{'key': key, 'label': label, 'rows': []} for key, label in PRODUCTION_HOME_STEP_DEFS]
    by_key = {q['key']: q for q in queues}
    waiting_rows: list[dict[str, Any]] = []
    finished = 0
    for row in rows:
        key = production_home_queue_key(row)
        if key is not None:
            row['revise_block'] = None if row.get('hold_active') else order_block(row)
            by_key[key]['rows'].append(row)
        elif row.get('home_view') == 'prod' and row.get('home_stage') == '제작 대기':
            waiting_rows.append(row)
        elif row.get('home_view') == 'prod' and row.get('home_stage') == PRODUCTION_FINISHED_STAGE:
            finished += 1
    waiting_rows.sort(key=_due_sort_key)
    today = today or get_today_kst()
    missed = sum(1 for r in rows if r.get('home_view') == 'wait' and r.get('dw_state') == DEADLINE_LATE
                 and (row_due(r) or datetime.date.min) >= today)
    prev: dict[str, Any] | None = None
    for q in queues:
        q['rows'].sort(key=_due_sort_key)
        q['count'] = len(q['rows'])
        # 보류나 도면 수정으로 멈춘 주문은 다음 공정으로 오지 않으니 '곧 올 것'에서 뺀다
        q['incoming'] = waiting_rows if prev is None else [r for r in prev['rows']
                                                           if not r.get('hold_active') and not r.get('revise_block')]
        q['incoming_label'] = '제작 대기' if prev is None else f"{prev['label']} 중"
        prev = q
    out = {'queues': queues, 'waiting': len(waiting_rows), 'finished': finished, 'deadline_missed': missed}
    if lang == EN:  # 그릴 줄만 영어 사본으로 바꾸고 원래 행은 그대로 둔다
        localize_step_queues(out, today)
    return out


def production_home_counts(rows: list[dict[str, Any]], tombstone_count: int = 0) -> dict[str, int]:
    """탭 숫자 — 전체 · 생산 중(제작 대기부터 검수 완료까지, 보류 포함) · 내 공정 · 바뀐 것(변경이 있는 주문 + 취소된 주문)."""
    return {
        'all': len(rows),
        'prod': sum(1 for r in rows if r.get('home_view') == 'prod'),
        'making': sum(1 for r in rows if production_home_queue_key(r) is not None),
        'changed': sum(1 for r in rows if r.get('has_changes')) + tombstone_count,
    }


def build_production_home_rows(
    db: Any, user: Any, *, partner_org: str = '', today: datetime.date | None = None
) -> list[dict[str, Any]]:
    """:func:`build_production_home` 에서 행만 돌려준다."""
    return build_production_home(db, user, partner_org=partner_org, today=today)[0]


def _read_home_orders(
    db: Any, user: Any, partner_org: str, today: datetime.date
) -> tuple[list[Any], list[Any], dict[str, int]]:
    """첫 화면에 실을 주문, 실측 단계 주문, 통계를 읽는다.

    출고일이 ``PRODUCTION_HOME_PAST_DAYS`` 안이거나 앞날 · 미정일 수 있는 주문은 다 읽고, 더 지난 주문은 최근 것부터
    ``PRODUCTION_KANBAN_MAX_ROWS`` 의 남는 자리만 채운다. 한데 묶어 자르면 옛 주문이 많을 때 최근 · 앞날 주문이 빠진다.
    """
    cutoff = (today - datetime.timedelta(days=PRODUCTION_HOME_PAST_DAYS)).isoformat()
    base = build_production_orders_query(  # 프리랜서는 내 주문만 보고, 통계도 그만큼만 센다
        db, user, '', '', production_home_mine_only(user), partner_org,
        stage_codes=PRODUCTION_HOME_STAGE_CODES + PRE_MEASURE_STAGES,  # 실측 단계도 같은 쿼리로 읽고 아래에서 가른다
    )
    pre, live = Order.erp_stage_code.in_(PRE_MEASURE_STAGES), live_condition(cutoff)
    picked = apply_production_dashboard_sort(base.filter(or_(and_(not_(pre), live), pre_measure_condition(today))), '', '').all()
    orders = [o for o in picked if o.erp_stage_code not in PRE_MEASURE_STAGES]
    past_q = base.filter(not_(pre), not_(live))
    past_total = past_q.order_by(None).count()
    live_count = len(orders)
    room = max(0, PRODUCTION_KANBAN_MAX_ROWS - live_count)
    if room and past_total:
        orders += (
            past_q.order_by(None)
            .order_by(Order.erp_construction_date.desc(), Order.created_at.desc())
            .limit(room)
            .all()
        )
    stats = {'past_hidden': max(0, past_total - min(room, past_total)), 'total': live_count + past_total}
    return orders, [o for o in picked if o.erp_stage_code in PRE_MEASURE_STAGES], stats


def _fill_ship(row: dict[str, Any], order: Any, today: datetime.date) -> None:
    """시공일과 출고 칸을 단다. 상차하는 지방 주문은 남은 날을 상차일로 센다."""
    row['construction_date'] = order.erp_construction_date
    row.update(ship_fields(order, today))
    load = loading_day(order.shipping_scheduled_date) if (row['ship_mark'] or {}).get('k') == SHIP_LOAD else None
    if load is not None:
        row['ship_mark'] = _load_mark(row['ship_mark'], load, row['build_day'], today)


def _fill_stage(row: dict[str, Any], sd: dict[str, Any], run_starts: dict[int, Any], today: datetime.date) -> None:
    """공정 칸과 단계 글, 날짜 글을 단다."""
    raw_stage = row.get('raw_stage')
    has_run = row['id'] in run_starts
    steps = production_home_steps(sd, mark_now=raw_stage in _PRODUCTION_STAGES and has_run)
    big, sub, view = production_home_stage(raw_stage, has_run, steps, bool(row.get('hold_active')))
    day = production_home_day(row['build_day'], today)  # 줄에 적는 날은 출고일이 아니라 진짜 시공일이다
    row.update({
        'home_steps': steps,
        # 회차 시작 시각(UTC, 시간대 표시 없음). 재단의 앞 공정 글에 쓴다
        'run_started_at': run_starts.get(row['id']),
        'home_has_run': has_run,  # 제작을 시작했는지. 보류 줄의 늦음 자리와 외주 시공 거르기에 쓴다
        'home_stage': big,
        'home_stage_sub': sub,
        'home_view': view,
        'home_soon': view == 'wait',
        'day_key': row['ship_due'].isoformat() if row['ship_due'] else 'none',  # 찾기 묶음을 가르는 출고일
        'day_label': day['label'],
        'day_sub': day['sub'],
        'day_is_today': day['is_today'],
    })


def _fill_changes(row: dict[str, Any], change: dict[str, Any]) -> None:
    """바뀐 것을 단다. 줄과 '바뀐 것' 장이 같은 첫 줄을 쓰도록 가장 최근 변경을 앞에 둔다."""
    alerts = _newest_first(change.get('alerts') or [])
    # 확인할 것이 남지 않고 본인이 확인한 적이 있으면, 확인한 변경을 '바뀐 것' 탭 아래에 흐리게 보여 준다
    acked_at = change.get('acked_at')
    done = _newest_first(change.get('history') or []) if not alerts and acked_at is not None else []
    row.update(has_changes=bool(alerts), home_alerts=alerts, home_done=done, home_acked_at=acked_at if done else None)
    attach_change_lines(row, alerts)  # 바뀐 것 한 줄 글과 [그 외 n건]에 숨은 줄


def _search_text(row: dict[str, Any]) -> str:
    """찾기 칸이 훑는 글. 취소한 품목은 품목 글에 없지만 이름으로 찾을 수 있게 넣는다."""
    parts = (
        row.get('customer_name'), f"#{row['id']}", row.get('v3_product_label'),
        *(row.get('item_cancel_names') or ()), row.get('address'), row.get('phone'), row['home_stage'],
    )
    return ' '.join(str(part) for part in parts if part).lower()


def build_production_home(
    db: Any, user: Any, *, partner_org: str = '', today: datetime.date | None = None, pre_orders: list[Any] | None = None,
    outsource_rows: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """첫 화면의 행과 통계 ``{'past_hidden', 'total'}``. ``total`` 은 읽지 않은 지난 주문까지 센 수다.

    실측 단계 주문은 ``pre_orders`` 에, 시작 전인 외주 시공 주문은 ``outsource_rows`` 에 담고 행에서는 뺀다.
    """
    today = today or get_today_kst()
    orders, pre, stats = _read_home_orders(db, user, partner_org, today)
    if pre_orders is not None:  # 실측 단계 주문은 행과 탭 숫자에 넣지 않는다
        pre_orders.extend(pre)
    run_starts = fetch_production_current_run_starts(db, orders)
    rows = build_production_home_enriched_rows(orders, set(run_starts))
    alerts_by_id = collect_production_change_alerts(db, orders, user.id if user else None, with_ack_time=True)
    # 출고일 묶음 · 도면 마감 · 늦음 판정이 모두 출고 칸(ship_fields)을 쓴다. AS 도면은 AS 주문이 있을 때만 읽는다
    by_id, office_as = {o.id: o for o in orders}, office_as_drawings(db, [o.id for o in orders if is_as_status(o)])

    for row in rows:
        order = by_id[row['id']]
        sd = row.get('structured_data') or {}
        _fill_ship(row, order, today)
        _fill_stage(row, sd, run_starts, today)
        # 바뀐 것은 생산팀이 만들 주문만 센다. 도면 · 컨펌 단계의 잦은 도면 재전달까지 세면 정작 볼 변경이 묻힌다
        _fill_changes(row, (alerts_by_id.get(row['id']) or {}) if row['home_view'] == 'prod' else {})
        row['by_parts'] = _by_parts(row)
        drawing_count = len(resolve_final_drawing_files(sd))
        row['drawing_label'] = f"도면 {drawing_count}장" if drawing_count else '도면 없음'
        row.update(as_row_fields(order, sd, office_as.get(order.id)))  # AS 주문이면 'AS' 표시와 AS 도면 장수 · 내용
        row.update(date_fields(sd, row['ship_kind']))  # 날짜를 나눈 주문이면 날마다 만들 제품 묶음
        row['search_text'] = _search_text(row)
    kept = split_separate(rows, by_id, outsource_rows)  # 제작을 시작하지 않은 외주 시공 주문을 뺀다
    stats['total'] -= len(rows) - len(kept)  # 뺀 만큼 전체 수도 줄인다. past_hidden 은 그대로다
    # 도면을 기다리는 행에 도면 마감 · 막힌 까닭 · 담당을 단다
    attach_drawing_arrival(kept, today)
    return kept, stats
