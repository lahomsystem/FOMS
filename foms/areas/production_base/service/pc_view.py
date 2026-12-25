"""생산 화면을 PC 꼴로 보일지, 단추를 그릴지 정하고 PC 줄의 칸 값을 만든다."""

from __future__ import annotations

import datetime
import time
from typing import Any

from foms.areas.production_base.service.change_more import attach_change_lines
from foms.areas.production_base.service.home_step_panel import (
    _prev_line,
    _run_start_text,
)
from foms.areas.production_base.service.late_rule import late_of
from foms.areas.production_base.service.part_access import (
    VIEW_NONE,
    part_view_mode,
    steps_lock,
)
from foms.areas.production_base.service.part_card_state import _hold_reason
from foms.areas.production_base.service.part_holders import attach_part_holders
from foms.areas.production_base.service.production_home_read_model import (
    production_home_queue_key,
    production_home_stage,
    production_home_steps,
)
from foms.areas.production_base.service.ship_dates import build_day, row_due, wish_text
from foms.areas.production_base.service.write_access import (
    can_ack_production_change,
    can_write_production,
)
from foms.services.feature_flags import pointer_hint
from foms.areas.production_base.schemas.request_dates import all_construction_dates

#: [고치기]를 켠 시각(epoch 초)을 담는 쿠키. 화면이 서버 시각을 받아 적는다. 경로는 /erp/production 이고 브라우저를 닫으면 사라진다.
EDIT_COOKIE = 'foms_prod_edit'
EDIT_COOKIE_PATH = '/erp/production'

#: 켠 뒤 이만큼 지나면 꺼진 것으로 본다. 켠 채 잊고 보다가 잘못 누르는 것을 막는다.
EDIT_TTL_SECONDS = 2 * 60 * 60

#: 켠 시각이 서버 시각보다 이만큼까지 앞서도 받는다. 서버끼리의 시계 차와 초 반올림 때문이다.
EDIT_CLOCK_SKEW_SECONDS = 60
_WEEKDAY_KO = '월화수목금토일'


def _pointer(request: Any) -> str:
    """``foms_ptr`` 쿠키의 값 'fine' · 'coarse' · ''(모름)."""
    return pointer_hint(request)


def edit_cookie_fresh(request: Any, now_epoch: float | None = None) -> bool:
    """[고치기] 쿠키가 있고 켠 지 :data:`EDIT_TTL_SECONDS` 안인지. 누가 켰는지는 :func:`production_screen_flags` 가 본다."""
    cookies = getattr(request, 'cookies', None) or {}
    raw = str(cookies.get(EDIT_COOKIE) or '').strip()
    if not raw.isdigit():
        return False
    age = (time.time() if now_epoch is None else now_epoch) - int(raw)
    return -EDIT_CLOCK_SKEW_SECONDS <= age < EDIT_TTL_SECONDS


def production_screen_flags(user: Any, request: Any, now_epoch: float | None = None) -> dict[str, Any]:
    """생산 첫 화면과 작업 시트에서 무엇을 보이고 누르게 할지 한 번에 정한다. ``now_epoch`` 은 시험에서 넣는 지금 시각이다.

    Returns:
        * ``pc_view``: 마우스 기기라 PC 꼴로 보인다.
        * ``can_act``: 쓰기 단추를 그린다. ``can_ack``: [확인했어요]를 그린다(생산 화면을 보는 사람 모두).
        * ``edit_on`` · ``edit_toggle`` · ``edit_now``: [고치기]가 켜졌는지, 단추를 그릴지, 쿠키에 적을 서버 시각.
        * ``write_omitted``: 쓰기 팀인데 기기를 몰라 단추를 뺐다. 터치 기기는 ``foms-wide-surface-recover.js`` 가 쿠키를 심고 다시 받는다.
        * ``can_check_steps`` · ``steps_lock_note``: 공정 칸과 보류를 누를 수 있는지(반장 · 관리자), 못 누르면 보일 안내.
        * ``parts_read``: 도면 카드 읽기 API 를 부를 수 있는지. 못 부르면 [바뀐 기록 보기]를 그리지 않는다.
    """
    now = time.time() if now_epoch is None else now_epoch
    pointer = _pointer(request)
    pc = pointer == 'fine'
    writer = can_write_production(user)
    edit_on = bool(writer and pc and edit_cookie_fresh(request, now))
    can_act = bool(writer and (pointer == 'coarse' or edit_on))
    lock = steps_lock(user) if can_act else None
    return {
        'pc_view': pc,
        'can_act': can_act,
        'can_check_steps': bool(can_act and lock is None),
        'steps_lock_note': lock.message if lock else '',
        'can_ack': can_ack_production_change(user),
        'parts_read': part_view_mode(user) != VIEW_NONE,
        'edit_on': edit_on,
        'edit_toggle': bool(writer and pc),
        'edit_now': int(now),
        'write_omitted': bool(writer and pointer == '' and not edit_on),
    }


def _md(day: datetime.date) -> str:
    """날짜를 'M/D (요일)' 로 적는다."""
    return f"{day.month}/{day.day} ({_WEEKDAY_KO[day.weekday()]})"


def _rel(day: datetime.date, today: datetime.date) -> tuple[str, str]:
    """(D-n 글, 상태 이름). 근무일이 아니라 달력 날로 세어 날짜 띠와 같은 수가 나온다."""
    delta = (day - today).days
    if delta == 0:
        return '오늘', 'today'
    if delta == 1:
        return '내일', 'soon'
    return (f"D-{delta}", 'later') if delta > 0 else (f"{-delta}일 지남", 'past')


def _due_day(row: dict[str, Any], today: datetime.date) -> tuple[datetime.date | None, int]:
    """(칸에 쓸 시공일, 외 n). 시공일이 여럿이면 ``ship_dates.build_day`` 가 고른 날과 나머지 수를 준다.

    시공일은 :func:`all_construction_dates` 로 모두 읽는다. 납작 칸에는 처음 적힌 날 하나만 있다. 날짜를 나눈 줄은 그 날 제품만 담으므로
    외 n 이 0 이다.
    """
    sd = row.get('structured_data') or {}
    day = row['build_day'] if 'build_day' in row else build_day(sd, today)
    if row.get('date_group'):
        return day, 0
    return day, max(0, len(all_construction_dates(sd)) - 1)


def _prev_date(row: dict[str, Any]) -> str:
    """시공일이 바뀐 줄의 옛 날 'M/D'. 날을 더하기만 했으면 빠진 날이 없으므로 빈 글이다."""
    for alert in row.get('home_alerts') or []:
        if alert.get('kind') == 'construction_date':
            old = str(alert.get('from_md') or '').strip()
            kept = str(alert.get('to_md') or '').split(', ')
            return '' if old in ('', '미정') else ', '.join(d for d in old.split(', ') if d not in kept)
    return ''


def pc_due(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """시공일 칸 ``{md, rel, state, more, prev, day, mark[, wish]}``. 시공일이 없으면 md 가 '시공일 없음'이다.

    md 는 진짜 시공일이고, ``day`` 는 늦음을 세는 기준 출고일(``ship_dates.row_due``)이라 둘이 다를 수 있다. ``mark`` 는 상차 예정일로
    놓인 주문의 '상차 12/1'. 시공일 없이 희망일로 놓인 협력사 주문은 md 가 '희망 12/3', ``wish`` 가 True 이고 ``mark`` 는 None 이다.
    """
    build, more = _due_day(row, today)
    mark = row.get('ship_mark')
    wish = wish_text(mark) if build is None else ''  # 희망일 글은 ship_dates 한 곳에서 만든다
    if wish:
        return {'md': wish, 'rel': '', 'state': 'none', 'more': 0, 'prev': '', 'day': row_due(row), 'mark': None, 'wish': True}
    if build is None:
        return {'md': '시공일 없음', 'rel': '', 'state': 'none', 'more': 0, 'prev': '', 'day': row_due(row), 'mark': mark}
    rel, state = _rel(build, today)
    return {'md': _md(build), 'rel': rel, 'state': state, 'more': more, 'prev': _prev_date(row), 'day': row_due(row),
            'mark': mark}


def _step_cells(row: dict[str, Any]) -> list[dict[str, Any]]:
    """공정 칸의 마우스 글(``tip``)과 넓은 화면에서 칸 안에 적을 글(``cell``). 보류 줄에서 멈춘 칸은 '보류'다."""
    hold = bool(row.get('hold_active'))
    stopped = next((s['key'] for s in row.get('home_steps') or [] if not s.get('done')), None) if hold else None
    cells = []
    for s in row.get('home_steps') or []:
        label = s['label']
        if s.get('done'):
            who = ' · '.join(p for p in (s.get('by'), s.get('at_label')) if p)
            tip = f"{label} 완료 · {who}" if who else f"{label} 완료 · 기록 없음"
            short = ' '.join(p for p in (s.get('by'), (s.get('at_label') or '').split(' ')[0]) if p)
            cell = short or '기록 없음'
        elif s['key'] == stopped:
            tip, cell = f"{label} · 보류", '보류'
        elif s.get('now'):
            tip, cell = f"{label} · 지금 여기", '지금 여기'
        else:
            tip, cell = f"{label} · 미정", '미정'
        cells.append({**s, 'tip': tip, 'cell': cell, 'stopped': s['key'] == stopped})
    return cells


def _status_sub(row: dict[str, Any], late_line: str) -> str:
    """상태 칸 아래 한 줄. 늦음 까닭이 먼저고, 없으면 보류로 멈춘 자리다."""
    if late_line:
        return late_line
    if row.get('hold_active'):
        stopped = next((s['label'] for s in row.get('home_steps') or [] if not s.get('done')), None)
        return f"{stopped}에서 멈춤" if stopped and row.get('home_has_run') else '시작 전 멈춤'
    return ''


def _prev_parts(row: dict[str, Any]) -> dict[str, str] | None:
    """'내 공정' PC 줄에 적는 앞 공정 ``{head: '재단 완료', meta: '(이름) · 11/20 14:05' | '기록 없음'}``."""
    key = production_home_queue_key(row)
    if key is None:
        return None
    line = _prev_line(row.get('structured_data') or {}, key, row.get('run_started_at'))
    head, _, meta = line.partition(' · ')
    return {'head': head, 'meta': meta or '기록 없음'}


def attach_late_rows(rows: list[dict[str, Any]], today: datetime.date) -> None:
    """태블릿 · 폰의 날짜 줄에 늦음 글(``pc_late``)만 붙인다. PC 줄과 같은 값이다. DB 는 읽지 않는다."""
    for row in rows:
        row['pc_late'] = late_of(row, today)


def attach_pc_rows(rows: list[dict[str, Any]], today: datetime.date, *, tag_slot: bool | None = None) -> None:
    """PC 줄에 쓸 값(``pc_due`` · ``pc_late`` · ``pc_steps`` · ``pc_status_sub`` · ``pc_status_tip`` · ``pc_prev``)을
    붙인다. DB 는 읽지 않는다.

    ``tag_slot`` 은 품목 취소 표를 그릴 자리가 있는 줄인지다. 안 주면 행에 적힌 ``pc_tag_slot`` 을 그대로 쓴다.
    """
    for row in rows:
        if tag_slot is not None:
            row['pc_tag_slot'] = tag_slot
        due = pc_due(row, today)
        late = late_of(row, today)  # pc_due 의 day 와 같은 기준 날
        row['pc_due'] = due
        row['pc_late'] = late
        row['pc_steps'] = _step_cells(row)
        row['pc_status_sub'] = _status_sub(row, late['line'])
        started = _run_start_text(row.get('run_started_at')) if row.get('run_started_at') else ''
        row['pc_status_tip'] = f"제작 시작 {started}" if started else ''
        row['pc_prev'] = _prev_parts(row)
        row['pc_hold_reason'] = _hold_reason(row.get('structured_data') or {}) if row.get('hold_active') else ''
        if row.get('item_cancel_tag') and row.get('home_alerts'):  # 취소 표를 그릴 자리가 없는 줄은 바뀐 글에 취소 줄을 보인다
            attach_change_lines(row, row['home_alerts'])


def pc_row_view(order_id: int, sd: dict[str, Any], construction_date: Any, marks: list[Any], run_started_at: Any,
                has_run: bool, today: datetime.date, *, ship: dict[str, Any] | None = None) -> dict[str, Any]:
    """도면 목록 창에서 완료한 뒤 그 줄의 공정 칸 · 상태 칸을 다시 그릴 행을 만든다. 첫 화면과 같은 함수를 써서 같은 HTML 이 나온다.

    DB 는 읽지 않는다. ``marks`` 는 그 주문의 표시 줄 전부, ``ship`` 은 ``ship_dates.ship_fields(order, today)`` 다.
    """
    production = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    hold = production.get('hold') if isinstance(production.get('hold'), dict) else {}
    steps = production_home_steps(sd, mark_now=has_run)
    big, sub, view = production_home_stage('PRODUCTION', has_run, steps, bool(hold.get('active')))
    row: dict[str, Any] = {
        'id': order_id, 'structured_data': sd, 'construction_date': construction_date, 'hold_active': bool(hold.get('active')),
        'home_steps': steps, 'home_has_run': has_run, 'run_started_at': run_started_at, 'home_stage': big,
        'home_stage_sub': sub, 'home_view': view, 'home_alerts': [], **(ship or {}),
    }
    attach_part_holders([row], {order_id: list(marks)}, today)
    attach_pc_rows([row], today)
    return row


def attach_pc_inbox(changes: dict[str, Any] | None, rows: list[dict[str, Any]]) -> None:
    """'바뀐 것' 받은함의 항목에 그 주문의 시공일 칸을 붙인다. 지워진 주문은 행이 없어 건너뛴다."""
    if not changes:
        return
    by_id = {row['id']: row for row in rows}
    for item in list(changes.get('inbox') or []) + list(changes.get('done') or []):
        row = by_id.get(item.get('id'))
        if row is not None and item.get('kind') != 'cancelled':
            item['pc_due'] = row.get('pc_due')
            item['pc_late'] = row.get('pc_late')
