"""생산팀 첫 화면(전체 주문 한 줄) 읽기 모델 — 설계서 §12 (2026-11-09, D10·D12).

도면 기다리는 주문부터 시공 단계까지 **시공일 순 한 줄**. 칸반(:mod:`production_read_model`)과
같은 쿼리 빌더를 쓰되 단계 목록만 도면까지 넓힌다. 금액은 어디에도 싣지 않는다(D7).

- 큰 글자(지금 단계)는 :func:`production_home_stage` — "도면 기다림 / 컨펌 기다림 / 제작 대기 /
  <공정> 중 / 검수 완료 / 제작 완료 / 보류"(검수 완료 = :data:`~foms.services.production.steps.PRODUCTION_FINISHED_STAGE`).
- 날짜 머리줄은 :func:`production_home_day` — "오늘 11/9 (월)", "11/12 (목) · D-3", "시공일 없음".
- 공정 4칸은 ``structured_data['production']['steps']`` 그대로(API 가 처음 접근 때 만들기 전이면
  4칸 모두 미완으로 그린다). 정의는 ``foms/api/production/orders.py`` 의 ``_PRODUCTION_STEP_DEFS``
  와 같아야 한다(``tests/domains/test_production_home.py`` 가 고정).
"""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, not_, or_

from models import Order
from foms.services.datetime_kst import get_today_kst
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.production.change_more import attach_change_lines
from foms.services.production.drawing_arrival import LATE as DEADLINE_LATE
from foms.services.production.drawing_arrival import arrival_line, attach_drawing_arrival
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.lang import EN, KO, t
from foms.services.production.part_card_state import order_block
from foms.services.production.separate_rows import split_separate
from foms.services.production.ship_dates import (
    PAST_DAYS, PRE_MEASURE_STAGES, SHIP_LOAD, live_condition, loading_day, pre_measure_condition, row_due, ship_fields,
)
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from foms.services.production_change_alerts import collect_production_change_alerts
from foms.services.production_dashboard_display import build_production_home_enriched_rows
from foms.services.production_read_model import (
    PRODUCTION_BASE_STAGE_CODES,
    PRODUCTION_KANBAN_MAX_ROWS,
    apply_production_dashboard_sort,
    build_production_orders_query,
    fetch_production_current_run_starts,
)

#: 첫 화면에 싣는 단계 — 도면 + 칸반 단계(고객컨펌·생산·시공). 접수·실측은 생산과 무관해 뺀다.
PRODUCTION_HOME_STAGE_CODES: tuple[str, ...] = ('도면', 'DRAWING') + PRODUCTION_BASE_STAGE_CODES

#: 공정 4단계(key, 라벨). API ``_PRODUCTION_STEP_DEFS`` 와 같은 순서·값. 도장은 우리 공장에 없어 뺐다(D15, 11-09).
#: 옛 주문에 남은 ``paint`` 항목은 여기 없으니 자연히 걸러진다.
PRODUCTION_HOME_STEP_DEFS: tuple[tuple[str, str], ...] = (
    ("cut", "재단"),
    ("edge", "엣지"),
    ("assemble", "조립"),
    ("inspect", "검수"),
)

_WEEKDAY_KO = '월화수목금토일'
_DRAWING_STAGES = ('DRAWING', '도면')
_CONFIRM_STAGES = ('CONFIRM', '고객컨펌')
_PRODUCTION_STAGES = ('PRODUCTION', '생산')
_CONSTRUCTION_STAGES = ('CONSTRUCTION', '시공')


_KST = datetime.timezone(datetime.timedelta(hours=9))


def format_step_at_kst(value: Any) -> str:
    """공정 체크 · 불량 기록 시각(UTC iso 글) → 'M/D HH:MM'(KST). 못 읽으면 빈 글.

    작업 시트(``production_sheet_view._format_at_kst`` 는 이 함수의 옛 이름)와 첫 화면 공정 칸이 같은 글을 쓴다.

    Args:
        value: ``'2026-11-21T00:12:00+00:00'`` · ``'...Z'`` 같은 iso 글(시간대 없으면 UTC 로 본다).

    Returns:
        ``'11/21 09:12'`` 또는 빈 글.
    """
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
    """공정 4칸 — ``{key, label, done, now, by, at_label}``. ``mark_now`` 면 첫 미완 칸을 '지금 여기'로 표시한다.

    ``by`` · ``at_label`` = 끝낸 사람 · 'M/D HH:MM'(KST) — 같은 행의 저장 칸(``{key, done, at, by_name}``)에서 꺼낸다(쿼리 0).
    끝나지 않은 칸 · 기록 없는 옛 칸은 빈 글. PC 공정 칸 마우스 글(설계서 2026-11-21-production-pc-viewer §6-5)만 읽는다.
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
    """(큰 글자, 작은 글자, 보기 키). 보기 키는 탭 필터용 ``wait | prod | done``.
    보류는 생산 단계(제작 대기~검수)일 때만 — 도면·컨펌·시공 단계 보류는 그 단계 그대로(R1, 11-10)."""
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


def _parse_date(value: Any) -> datetime.date | None:
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def production_home_day(construction_date: Any, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """날짜 머리줄 — ``{key, label, sub, is_today}``. 시공일이 없으면 맨 뒤 '시공일 없음'. 숫자는 두 말이 같고 낱말만 ``lang``(답 256)."""
    day = _parse_date(construction_date)
    if day is None:
        return {'key': 'none', 'label': t('시공일 없음', lang), 'sub': '', 'is_today': False}
    md, delta = f"{day.month}/{day.day} ({t(_WEEKDAY_KO[day.weekday()], lang)})", (day - today).days
    if delta in (0, 1):
        return {'key': day.isoformat(), 'label': f"{_day_count(day, today, lang)} {md}", 'sub': '', 'is_today': delta == 0}
    return {'key': day.isoformat(), 'label': md, 'sub': _day_count(day, today, lang), 'is_today': False}


def _day_count(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """남은 날 글(달력 날) — '오늘' · '내일' · 'D-n' · 'n일 지남'. 시공일 표(:func:`production_home_day`) · 상차일 표가 같이 쓴다."""
    delta = (day - today).days
    if delta in (0, 1):
        return t('오늘' if delta == 0 else '내일', lang)
    return f"D-{delta}" if delta > 0 else t('{n}일 지남', lang, n=-delta)


def production_home_day_plain(day: Any, today: datetime.date, lang: str = KO) -> str:
    """남은 날(오늘 · 내일)을 뺀 시공일 표 글 '11/30 (월)' — 지방 상차 주문의 시공일 표. 날이 없으면 ''."""
    head = production_home_day(day, today, lang)
    return '' if head['key'] == 'none' else head['label'].removeprefix(t('오늘', lang) + ' ').removeprefix(t('내일', lang) + ' ')


def _load_mark(mark: dict[str, Any], load: datetime.date, build: Any, today: datetime.date) -> dict[str, Any]:
    """상차 예정일이 적힌 지방 주문의 상차일 표 — 남은 날을 상차일로 센다(사장님 2026-11-27 "상차일 기준으로 바꾸기" ·
    "지방은 무조건 상차일 기준": 상차일이 시공일보다 늦어 시공일 장에 선 주문도). ``sub`` = 남은 날 글, ``state`` = 표 색
    ('today' · 'past' · ''), ``build_md`` = 남은 날을 뺀 시공일 표 글(시공일이 없으면 '') — 상차일이 지났거나 오늘이면 다른 주문처럼
    '내일 11/30 (월)'(사장님 2026-12-01 답 109 · 2026-12-02 답 201 "상차일 오늘도 '내일' 칩"). 행의 ``day_label`` · ``day_sub`` · 장 · 정렬 ·
    늦음 판정은 그대로(PC 는 이 값을 안 읽는다)."""
    word = _day_count(load, today)
    state = 'today' if word == '오늘' else ('past' if word.endswith('지남') else '')
    md = production_home_day(build, today)['label'] if state and build else production_home_day_plain(build, today)
    return {**mark, 'sub': word, 'state': state, 'build_md': md}


def _newest_first(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """변경 항목을 바뀐 시각(``at``) 늦은 순으로 — 시각이 없으면 맨 뒤, 같으면 원래 순서."""
    return sorted(items, key=lambda a: a.get('at') or datetime.datetime.min, reverse=True)


def _by_parts(row: dict[str, Any]) -> list[dict[str, str]]:
    """만들 것 줄의 발주사 · 영업 담당(사용자 11-11). 빈 쪽은 빼고, 둘 다 없으면 빈 목록(요소를 안 그린다).

    글 한 덩이가 아니라 조각으로 준다 — 화면이 머리말(발주/담당)은 작게, 이름은 굵게, 발주사와 담당은
    다른 색으로 그린다(사용자 11-11 "전부 회색이라 구분이 안 돼"). ``k`` 는 색을 고르는 열쇠(o 발주사 · m 담당)."""
    orderer = str(row.get('orderer_name') or '').strip()
    manager = str(row.get('manager_name') or '').strip()
    parts = []
    if orderer:
        parts.append({'k': 'o', 'label': '발주', 'name': orderer})
    if manager and manager != '-':
        parts.append({'k': 'm', 'label': '영업', 'name': manager})
    return parts


#: 출고일이 이보다 더 지난 주문은 맨 아래 "지난 시공일" 한 묶음으로 모은다(스테이징 실측 11-09: 139일 지난
#: 도면 대기 주문이 첫 줄에 오고 33묶음 중 대부분이 지난 날짜였다 — 작업자에겐 오늘·이번 주가 먼저다).
PRODUCTION_HOME_PAST_DAYS = PAST_DAYS
PAST_GROUP_KEY = 'past'
#: 출고일 없는 묶음 · 장 이름(줄의 시공일 표 '시공일 없음' 은 진짜 시공일이 없다는 뜻이라 그대로 둔다).
NO_SHIP_LABEL = '출고일 없음'


def _group_sort_key(row: dict[str, Any]) -> tuple[int, str]:
    """찾기 묶음 순서 — 판정 기준 출고일(``day_key``) 빠른 순, 출고일 없음 맨 뒤(같은 날은 지금 순서)."""
    day = _parse_date(row.get('day_key'))
    return (0, day.isoformat()) if day else (1, '')


def production_home_groups(
    rows: list[dict[str, Any]], today: datetime.date | None = None, *, past_hidden: int = 0, lang: str = KO
) -> list[dict[str, Any]]:
    """날짜 묶음(모바일 실측 탭처럼 접었다 펴는 단위). 묶음 열쇠 = 행의 ``day_key``(판정 기준 출고일, 사장님 2026-11-25
    "출고 일정 = 제작 일정") — 행을 그 날 순으로 세운 뒤 연속 구간을 자르고, 머리 글은 그 날에서 만든다.
    ``past_hidden`` = 캡에 밀려 안 읽은 지난 주문 수(``build_production_home``) — 지난 묶음 머리줄에 적는다.

    - 출고일이 ``PRODUCTION_HOME_PAST_DAYS`` 보다 더 지난 행은 맨 아래 "지난 출고일" 한 묶음(접힘, 최근 것부터)으로.
      출고일이 없는 행 묶음 이름은 "출고일 없음"(사장님 2026-11-25 "모두 '출고'로").
      일주일 안에 지난 것은 아직 급한 일이라 제자리(맨 위)에 둔다.
    - 처음 펼쳐 두는 묶음 = 오늘·내일. 둘 다 없으면 첫 묶음 하나만 펼친다(화면이 비어 보이지 않게).
    - 묶음마다 ``arrival`` = 머리의 도면 글(띠와 같은 글 · 색), 묶음 안 순서 = 기다림 → 생산 → 제작 완료(같은 칸 안은 지금 순서,
      설계서 2026-11-22-production-drawing-arrival-upgrade §5-6).
    """
    today = today or get_today_kst()
    if lang == EN:  # 영어 계정 — 줄은 영어 사본(원래 행 그대로, 설계서 2026-12-03 §4-3). 늦게 읽어 서로 부르는 고리를 피한다
        from foms.services.production.lang_tabs import localize_rows  # noqa: PLC0415
        rows = localize_rows(rows, today)
    cutoff = today - datetime.timedelta(days=PRODUCTION_HOME_PAST_DAYS)
    groups: list[dict[str, Any]] = []
    past: dict[str, Any] = {
        'key': PAST_GROUP_KEY, 'label': t('지난 출고일 ({n}일 넘음)', lang, n=PRODUCTION_HOME_PAST_DAYS), 'sub': '',
        'is_today': False, 'is_open': False, 'rows': [], 'changed': 0,
    }
    for row in sorted(rows, key=_group_sort_key):
        day = _parse_date(row.get('day_key'))
        if day is not None and day < cutoff:
            past['rows'].append(row)
            if row.get('has_changes'):
                past['changed'] += 1
            continue
        if not groups or groups[-1]['key'] != row['day_key']:
            head, shown = production_home_day(day, today), production_home_day(day, today, lang)  # 펼침 판정은 한글 글로
            label = shown['label'] if day is not None else t(NO_SHIP_LABEL, lang)  # 묶음 이름은 출고일(줄의 '시공일 없음' 표와 다르다)
            groups.append({
                'key': row['day_key'], 'label': label, 'sub': shown['sub'], 'is_today': head['is_today'],
                'is_open': head['is_today'] or head['label'].startswith('내일'), 'rows': [], 'changed': 0,
            })
        groups[-1]['rows'].append(row)
        if row.get('has_changes'):
            groups[-1]['changed'] += 1
    if groups and not any(g['is_open'] for g in groups):
        groups[0]['is_open'] = True
    if past['rows'] or past_hidden:
        past['rows'].sort(key=lambda r: r['day_key'], reverse=True)  # 최근 것부터(같은 날은 지금 순서)
        for row in past['rows']:
            row['day_key'] = PAST_GROUP_KEY  # 카드의 data-day 가 묶음 키와 같아야 거르기가 맞다
        if past_hidden:
            past['sub'] = t('더 오래된 {n}건은 안 보여요', lang, n=past_hidden)
        groups.append(past)
    for group in groups:
        group['rows'].sort(key=lambda r: _VIEW_ORDER.get(r.get('home_view'), 1))  # 안정 정렬 — 같은 칸 안은 지금 순서
        group['count'] = len(group['rows'])
        group['arrival'] = arrival_line(group['rows'], today, lang)
    return groups


#: 찾기 묶음 안 순서 — 안 내려옴(기다림) → 내려옴(생산) → 끝남(제작 완료). 날짜 탭 장과 같은 순서(§5-6).
_VIEW_ORDER = {'wait': 0, 'prod': 1, 'done': 2}


def production_home_inbox(rows: list[dict[str, Any]], tombstones: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """탭 "바뀐 것" 받은함: 미확인 변경(주문마다 한 장, 알림 여러 줄) + 취소된 주문(묘비).

    [확인했어요] 는 기존 change-ack API(사람마다 확인). 순서 = 시공일 순(행 순서 그대로), 묘비는 뒤.
    """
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
            'stage': row.get('stage_none') or row.get('home_stage') or '',  # 담당 없으면 '재단 미정'(날짜 줄과 같은 판정, R4)
            'day_label': row.get('day_label') or '',
            'day_sub': row.get('day_sub') or '',
            'day_is_today': bool(row.get('day_is_today')),
            'ship_mark': row.get('ship_mark'),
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
    """이 주문이 "내 공정" 줄에 서는 공정 키(없으면 None) — 줄과 탭 숫자가 같이 쓰는 한 규칙(R1).
    지금 공정(now) 이 있으면 그 줄, 보류는 run 이 없어도 첫 미완 공정 줄에 '보류'로."""
    if row.get('home_view') != 'prod':
        return None
    steps = row.get('home_steps') or []
    current = next((s for s in steps if s.get('now')), None)
    if current is None and row.get('hold_active'):
        current = next((s for s in steps if not s.get('done')), None)
    return current['key'] if current is not None else None


def _due_sort_key(row: dict[str, Any]) -> tuple[int, str, int]:
    """공정 줄·곧 올 것 순서 = 출고일(판정 기준 날, ``ship_dates.row_due``) 빠른 순(지난 날이 맨 앞) · 출고일 없음 맨 뒤 ·
    같은 날은 주문 번호 순(M2)."""
    day = row_due(row)
    return (0, day.isoformat(), int(row.get('id') or 0)) if day else (1, '', int(row.get('id') or 0))


def production_home_step_queues(rows: list[dict[str, Any]], today: datetime.date | None = None, lang: str = KO) -> dict[str, Any]:
    """탭 "내 공정"(안 3): 공정 4탭, 그 공정이 첫 미완인 제작 중 주문만 줄로. 일의 양은 안 보인다(D11).

    위 안내의 ``deadline_missed`` = 도면 마감이 지났는데 아직 안 내려온 집(기준 출고일 ≥ 오늘만 — 이미 지난 옛 주문은
    안 센다, 설계서 2026-11-22-production-drawing-arrival-upgrade §5-4). 같은 행의 ``dw_state``(쿼리 0).

    줄 아래 "곧 올 것" = 바로 앞 공정에 와 있는 주문(재단은 제작 대기) — 줄이 적어도 화면이 비지 않는다(사용자 11-10).

    보류 중인 주문은 줄에 두되 [끝] 단추 없이 '보류' 글만. 도면 고치는 중인 주문도 같은 자리에 '도면 고치는 중'(사장님 2026-11-25
    "보류처럼 막기" — 줄의 ``revise_block`` = 도면 카드 판과 같은 :func:`order_block` 값, 서버 공정 API 도 켜기를 409 로 막는다).
    제작 대기(run 없음)·검수까지 끝난 주문은 줄에 없고 아래 한 줄 숫자로만(시작·제작 완료는 작업 시트에서).
    """
    queues = [{'key': key, 'label': label, 'rows': []} for key, label in PRODUCTION_HOME_STEP_DEFS]
    by_key = {q['key']: q for q in queues}
    waiting_rows: list[dict[str, Any]] = []
    finished = 0
    for row in rows:
        key = production_home_queue_key(row)
        if key is not None:
            row['revise_block'] = None if row.get('hold_active') else order_block(row)  # 쿼리 0(이미 든 주문 JSON)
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
        # 곧 올 것 = 바로 앞 공정 줄에서 막히지 않은 주문(보류 · 도면 고치는 중은 멈춰 있어 오지 않는다 — 2026-11-25 보류처럼)
        q['incoming'] = waiting_rows if prev is None else [r for r in prev['rows']
                                                           if not r.get('hold_active') and not r.get('revise_block')]
        q['incoming_label'] = '제작 대기' if prev is None else f"{prev['label']} 중"
        prev = q
    out = {'queues': queues, 'waiting': len(waiting_rows), 'finished': finished, 'deadline_missed': missed}
    if lang == EN:  # 영어 계정만 — 그릴 줄을 영어 사본으로(원래 행 그대로, 설계서 2026-12-03 §4-3). 늦게 읽어 서로 부르는 고리를 피한다
        from foms.services.production.lang_tabs import localize_step_queues  # noqa: PLC0415
        localize_step_queues(out, today)
    return out


def production_home_counts(rows: list[dict[str, Any]], tombstone_count: int = 0) -> dict[str, int]:
    """탭 숫자 — 전체 / 생산 중(제작 대기~검수 완료·보류) / 내 공정(공정 줄에 선 주문, R1) / 바뀐 것(받은함 장 수 =
    변경 있는 주문 + 묘비, R2)."""
    return {
        'all': len(rows),
        'prod': sum(1 for r in rows if r.get('home_view') == 'prod'),
        'making': sum(1 for r in rows if production_home_queue_key(r) is not None),
        'changed': sum(1 for r in rows if r.get('has_changes')) + tombstone_count,
    }


def build_production_home_rows(
    db: Any, user: Any, *, partner_org: str = '', today: datetime.date | None = None
) -> list[dict[str, Any]]:
    """``build_production_home`` 의 행만(시험·호환)."""
    return build_production_home(db, user, partner_org=partner_org, today=today)[0]


def build_production_home(
    db: Any, user: Any, *, partner_org: str = '', today: datetime.date | None = None, pre_orders: list[Any] | None = None,
    outsource_rows: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """첫 화면 행 + 통계 ``{'past_hidden', 'total'}``(total = 캡과 무관한 실제 총계). 쿼리 4회 + run(id · 시작 시각) 1회.
    공정을 시작하기 전인 외주 시공 주문은 행 밖 — ``outsource_rows`` 에만(별도 시공 ④, ``production.separate_rows``).

    출고일(:mod:`foms.services.production.ship_dates`)이 ``PRODUCTION_HOME_PAST_DAYS`` 안이거나 앞날·미정일 수 있는 주문은
    **전부** 읽는다(일거리 — :func:`~foms.services.production.ship_dates.live_condition`: 납작 열이 오래됐어도 다른 시공일 ·
    지방 상차 예정일이 그 안이면 읽는다). 나머지(출고일이 모두 더 지난 주문)는 최근 것부터 ``PRODUCTION_KANBAN_MAX_ROWS`` 에
    남는 자리만 채운다 — 운영 실측(2026-11-09)에서 옛 주문이 300건을 넘어 시공일 오름차순 캡이 최근·앞날 주문을 통째로 잘랐다.
    날 칸은 'YYYY-MM-DD' 문자열이라 ISO 문자열 비교가 날짜 비교와 같다(빈 문자열은 미정).
    """
    today = today or get_today_kst()
    cutoff = (today - datetime.timedelta(days=PRODUCTION_HOME_PAST_DAYS)).isoformat()
    base = build_production_orders_query(  # 켜진 프리랜서는 '내 주문만'(연결 표) — 행 · total · past_hidden 이 같이 좁아진다
        db, user, '', '', production_home_mine_only(user), partner_org,
        stage_codes=PRODUCTION_HOME_STAGE_CODES + PRE_MEASURE_STAGES,  # 실측 단계는 그날 장 "실측 전" 줄만(답 61) — 같은 쿼리
    )
    pre, live = Order.erp_stage_code.in_(PRE_MEASURE_STAGES), live_condition(cutoff)
    picked = apply_production_dashboard_sort(base.filter(or_(and_(not_(pre), live), pre_measure_condition(today))), '', '').all()
    orders = [o for o in picked if o.erp_stage_code not in PRE_MEASURE_STAGES]
    past_q = base.filter(not_(pre), not_(live))
    past_total = past_q.order_by(None).count()
    live_count = len(orders)
    room = max(0, PRODUCTION_KANBAN_MAX_ROWS - len(orders))
    if room and past_total:
        orders += (
            past_q.order_by(None)
            .order_by(Order.erp_construction_date.desc(), Order.created_at.desc())
            .limit(room)
            .all()
        )
    stats = {'past_hidden': max(0, past_total - min(room, past_total)), 'total': live_count + past_total}
    if pre_orders is not None:  # 실측 단계 주문은 행 · 탭 숫자 밖 — 부른 쪽 목록에만(pre_measure, 답 61)
        pre_orders.extend(o for o in picked if o.erp_stage_code in PRE_MEASURE_STAGES)
    run_starts = fetch_production_current_run_starts(db, orders)
    run_ids = set(run_starts)
    rows = build_production_home_enriched_rows(orders, run_ids)
    alerts_by_id = collect_production_change_alerts(db, orders, user.id if user else None, with_ack_time=True)
    # 출고 칸(출고일 전부 · 판정 기준 날 · 상차/희망일 표)은 읽은 주문 칸에서(쿼리 0). 장 · 묶음 · 마감 · 늦음 · 줄 차례가 이 값을
    # 같이 쓴다(사장님 2026-11-25 "출고 일정 = 제작 일정"). ``construction_date`` 는 납작 열 그대로(옛 행 꼴 · 시험용).
    by_id = {o.id: o for o in orders}

    for row in rows:
        order = by_id[row['id']]
        row['construction_date'] = order.erp_construction_date
        row.update(ship_fields(order, today))
        load = loading_day(order.shipping_scheduled_date) if (row['ship_mark'] or {}).get('k') == SHIP_LOAD else None
        if load is not None:  # 지방 상차 주문은 남은 날을 상차일로(사장님 2026-11-27 "무조건 상차일 기준")
            row['ship_mark'] = _load_mark(row['ship_mark'], load, row['build_day'], today)
        sd = row.get('structured_data') or {}
        raw_stage = row.get('raw_stage')
        has_run = row['id'] in run_ids
        in_production = raw_stage in _PRODUCTION_STAGES and has_run
        steps = production_home_steps(sd, mark_now=in_production)
        big, sub, view = production_home_stage(raw_stage, has_run, steps, bool(row.get('hold_active')))
        day = production_home_day(row['build_day'], today)  # 줄의 "시공 11/28" 표 = 진짜 시공일(판정 날과 같은 규칙)
        # 바뀐 것(숫자·받은함·빨간 테두리·정렬·찾기 거르기)은 생산팀이 만들 주문만 — 도면·컨펌 기다림과 제작 완료는
        # 알림이 있어도 치지 않는다(사용자 D20 11-10 "만들 주문만": 운영 '바뀐 것 218' 대부분이 도면 단계 재전달이었다).
        change = (alerts_by_id.get(row['id']) or {}) if view == 'prod' else {}
        # 가장 최근 변경이 앞(11-21) — 바뀐 줄 · 받은함 장이 같은 첫 줄을 쓴다.
        alerts = _newest_first(change.get('alerts') or [])
        # 확인한 것(받은함 아래 흐린 장): 미확인이 없고 본인이 확인한 변경 이력이 있는 생산 단계 주문(D20 같은 거르기).
        acked_at = change.get('acked_at')
        done = _newest_first(change.get('history') or []) if not alerts and acked_at is not None else []
        drawing_count = len(resolve_final_drawing_files(sd))
        row['home_steps'] = steps
        # 회차 시작 시각(UTC naive, 없으면 None) — '내 공정' 판의 재단 '앞 공정' 글(home_step_panel)만 읽는다
        row['run_started_at'] = run_starts.get(row['id'])
        row['home_has_run'] = has_run  # 보류 줄의 늦음 자리(제작 대기 · 멈춘 공정) — late_rule 만 읽는다
        row['home_stage'] = big
        row['home_stage_sub'] = sub
        row['home_view'] = view
        row['home_soon'] = view == 'wait'
        row['day_key'] = row['ship_due'].isoformat() if row['ship_due'] else 'none'  # 찾기 묶음 열쇠 = 판정 기준 출고일
        row['day_label'] = day['label']
        row['day_sub'] = day['sub']
        row['day_is_today'] = day['is_today']
        row['has_changes'] = bool(alerts)
        row['home_alerts'] = alerts
        row['home_done'] = done
        row['home_acked_at'] = acked_at if done else None
        attach_change_lines(row, alerts)  # 한 줄 글 · 날짜 줄 앞 글 · [그 외 n건] 뒤 숨은 줄(사장님 2026-12-01, 같은 목록 — 쿼리 0)
        row['by_parts'] = _by_parts(row)
        row['drawing_label'] = f"도면 {drawing_count}장" if drawing_count else '도면 없음'
        row['search_text'] = ' '.join(
            str(part) for part in (
                row.get('customer_name'), f"#{row['id']}", row.get('v3_product_label'),
                *(row.get('item_cancel_names') or ()),  # 확정 뒤 취소한 품목 이름으로도 찾는다(답 204 — 품목 글에서는 빠졌다)
                row.get('address'), row.get('phone'), big,
            ) if part
        ).lower()
    kept = split_separate(rows, by_id, outsource_rows)  # 별도 시공 칸 · 시작 전 외주 시공 주문은 행 밖(§12-10) — 판정 쿼리 0, 설정은 요청 캐시
    stats['total'], rows = stats['total'] - (len(rows) - len(kept)), kept  # '전체 N건'도 뺀 만큼(지난 수 past_hidden 은 SQL 그대로)
    # 기다림 행의 도면 마감 · 막힌 까닭 · 담당(설계서 2026-11-22-production-drawing-arrival-upgrade §8) — 같은 행에서, 쿼리 0
    attach_drawing_arrival(rows, today)
    return rows, stats
