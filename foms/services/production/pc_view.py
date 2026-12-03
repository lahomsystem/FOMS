"""PC(마우스) 생산 화면 — 보기 전용 · [고치기] · 시공일 칸 · 누가 · 언제 · 늦음.

설계서 ``docs/specs/2026-11-21-production-pc-viewer_SPEC.md`` §4(기기) · §5(권한) · §6(꼴) · §7([고치기]) · §8(늦음).

- :func:`production_screen_flags` — 한 요청의 화면 판정(PC 꼴인가 · 쓰기 단추를 그리나 · [확인했어요] · [고치기]).
  쓰기를 그린다 = ``can_write_production(user) and (foms_ptr == 'coarse' or 고치기 켬)``. 쿠키가 없는 첫 요청은 안 그린다(§4).
  [확인했어요]는 쓰기가 아니라 개인 확인 기록이라 기기 · 쓰기 팀과 상관없이 ``can_ack_production_change``(보는 사람 모두, §13 결정 5).
- :func:`attach_pc_rows` — PC 줄이 쓰는 값(시공일 칸 · 공정 칸 마우스 글 · 늦음 표)을 이미 읽은 행에 단다(쿼리 0).
  PC 응답에서만 부른다 — 태블릿 · 폰 출력은 그대로다.
- :func:`pc_row_view` — 도면 목록 창(2026-11-24)에서 체크한 뒤 그 줄의 공정 칸 · 상태 칸을 같은 함수로 다시 만든다(쿼리 0).
"""

from __future__ import annotations

import datetime
import time
from typing import Any

from foms.services.feature_flags import pointer_hint
from foms.services.production.change_more import attach_change_lines
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.production.home_step_panel import _hold_reason, _prev_line, _run_start_text
from foms.services.production.late_rule import production_late_view
from foms.services.production.part_access import VIEW_NONE, part_view_mode, steps_lock
from foms.services.production.part_holders import attach_part_holders
from foms.services.production.ship_dates import build_day, row_due, wish_text
from foms.services.production.write_access import can_ack_production_change, can_write_production
from foms.services.production_home_read_model import (
    production_home_queue_key,
    production_home_stage,
    production_home_steps,
)

#: [고치기] 쿠키 — 값 = 켠 시각(epoch 초, 서버 시각 기준으로 JS 가 심는다). Path=/erp/production · 세션 쿠키 · SameSite=Lax.
EDIT_COOKIE = 'foms_prod_edit'
EDIT_COOKIE_PATH = '/erp/production'
#: 켠 뒤 이 시간이 지나면 서버가 끈 것으로 본다(§7 — 켠 채 잊어 보기만 하려던 날 잘못 누르지 않게).
EDIT_TTL_SECONDS = 2 * 60 * 60
#: 켠 시각이 서버 시각보다 이만큼까지 앞서도 받는다(서버 여러 대의 시계 차 · JS 가 센 초 반올림, 2026-11-22). 더 먼 앞날 값은 거절.
EDIT_CLOCK_SKEW_SECONDS = 60
_WEEKDAY_KO = '월화수목금토일'


def _pointer(request: Any) -> str:
    """``foms_ptr`` 쿠키 → 'fine' · 'coarse' · ''(모름 — 뜻은 :func:`foms.services.feature_flags.pointer_hint` 한 곳)."""
    return pointer_hint(request)


def edit_cookie_fresh(request: Any, now_epoch: float | None = None) -> bool:
    """[고치기] 쿠키가 있고 켠 지 2시간 안이면 True(누가 켰는지는 보지 않는다 — :func:`production_screen_flags` 몫).

    켠 시각이 서버 시각보다 :data:`EDIT_CLOCK_SKEW_SECONDS` 까지 앞선 값(시계 차)은 받고, 그보다 먼 앞날 값은 거절한다.
    """
    cookies = getattr(request, 'cookies', None) or {}
    raw = str(cookies.get(EDIT_COOKIE) or '').strip()
    if not raw.isdigit():
        return False
    age = (time.time() if now_epoch is None else now_epoch) - int(raw)
    return -EDIT_CLOCK_SKEW_SECONDS <= age < EDIT_TTL_SECONDS


def production_screen_flags(user: Any, request: Any, now_epoch: float | None = None) -> dict[str, Any]:
    """생산 첫 화면 · 작업 시트의 화면 판정 한 곳.

    Args:
        user: 로그인 사용자.
        request: Flask 요청(쿠키 ``foms_ptr`` · ``foms_prod_edit``).
        now_epoch: 시험용 지금 시각(epoch 초). 없으면 서버 시각.

    Returns:
        ``pc_view``(PC 꼴 · 마우스 기기) · ``can_act``(쓰기 단추) · ``can_ack``([확인했어요] — 생산 화면을 보는 사람 모두,
        기기 무관 · PC 보기 전용 포함, §13 결정 5)
        · ``edit_on``([고치기] 켬) · ``edit_toggle``([고치기] 단추를 그림) · ``edit_now``(JS 가 심을 서버 시각)
        · ``write_omitted``(쓰기 팀인데 기기 쿠키가 없거나 이상해 단추를 뺐다 — 화면이 표식을 남기면 터치 기기는
        foms-wide-surface-recover.js 가 쿠키가 심긴 뒤 한 번 다시 받는다, §12)
        · ``can_check_steps``('내 공정' [끝] · PC [고치기] 공정 [끝] — 쓰기 단추를 그리는데 공정 칸 잠금이 없을 때, 2026-11-23
        '승인 때 고친 것' 5: 파트도 반장도 아닌 생산팀은 [끝]이 빠진다 — 쓰기 단추를 그리는 반장 · 관리자. '남은 공정' 판 [보류]도 이 값,
        2026-11-29 답 54 — 보류 API 문과 같은 사람. 불량은 ``can_act`` 그대로)
        · ``steps_lock_note``(그때 판 상태 줄에 둘 한 줄 — 잠금이 없으면 빈 글)
        · ``parts_read``(도면 카드 읽기 API — 표시 · 바뀐 기록 — 를 부를 수 있는 사람, ``part_view_mode != none``. 켜진 프리랜서는
        거짓이라 작업 시트 [바뀐 기록 보기 ›]를 안 그린다, 2026-11-27 옛 생산 보드 없애기 §3-5).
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
    """날 → 'M/D (요일)'."""
    return f"{day.month}/{day.day} ({_WEEKDAY_KO[day.weekday()]})"


def _rel(day: datetime.date, today: datetime.date) -> tuple[str, str]:
    """(D-n 글, 상태 열쇠). 달력 날 — 날짜 띠 · ``production_home_day`` 와 같은 수."""
    delta = (day - today).days
    if delta == 0:
        return '오늘', 'today'
    if delta == 1:
        return '내일', 'soon'
    return (f"D-{delta}", 'later') if delta > 0 else (f"{-delta}일 지남", 'past')


def _due_day(row: dict[str, Any], today: datetime.date) -> tuple[datetime.date | None, int]:
    """(칸에 쓸 진짜 시공일, 외 n). 여러 시공일 주문은 판정 날과 같은 규칙의 날(``ship_dates.build_day`` — 내일 이후 가장
    가까운 날, 없으면 가장 늦은 날) + 나머지 수(§6-3 · 결정 5). 날짜 장마다 다시 센 행은 그 장의 날(행의 ``build_day``).
    시공일 전부 = :func:`all_construction_dates`(띠 · 출고 화면과 같은 출처 — 납작 칸은 그중 처음 적힌 날일 뿐이다)."""
    sd = row.get('structured_data') or {}
    day = row['build_day'] if 'build_day' in row else build_day(sd, today)
    return day, max(0, len(all_construction_dates(sd)) - 1)


def _prev_date(row: dict[str, Any]) -> str:
    """시공일이 바뀐 줄의 옛 날 'M/D'(가장 최근 시공일 변경의 앞 값). 없거나 '미정'이면 빈 글."""
    for alert in row.get('home_alerts') or []:
        if alert.get('kind') == 'construction_date':
            old = str(alert.get('from_md') or '').strip()
            return '' if old in ('', '미정') else old
    return ''


def pc_due(row: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """① 시공일 칸 — ``{md, rel, state, more, prev, day, mark[, wish]}``. 시공일이 없으면 md 가 '시공일 없음'(빈칸 아님).

    md · rel · 외 n = 진짜 시공일(줄 표 "시공 11/28" 과 같은 날). ``day`` = 늦음 색 · 마우스 글의 기준 날 = 행의 기준 출고일
    (``ship_dates.row_due`` — 띠 · 장과 같은 날, 사장님 2026-11-25 "출고 일정 = 제작 일정"). ``mark`` = 상차 예정일 · 희망일로
    놓인 주문의 '상차 12/1'(행의 ``ship_mark``, 없으면 None). 희망일로 놓인 협력사 주문(시공일 미확정)은 md 가 '희망 12/3' · ``wish``
    True · mark None(사장님 2026-12-01 답 113 — 날짜 줄 · 작업 시트 머리 같은 글, 옛 '시공일 없음' + '희망일 12/3' 두 번).
    """
    build, more = _due_day(row, today)
    mark = row.get('ship_mark')
    wish = wish_text(mark) if build is None else ''  # '희망 12/3' 글은 ship_dates 한 곳(답 200 — 늦음 글 · 작업 시트 · 인쇄지와 같은 글)
    if wish:
        return {'md': wish, 'rel': '', 'state': 'none', 'more': 0, 'prev': '', 'day': row_due(row), 'mark': None, 'wish': True}
    if build is None:
        return {'md': '시공일 없음', 'rel': '', 'state': 'none', 'more': 0, 'prev': '', 'day': row_due(row), 'mark': mark}
    rel, state = _rel(build, today)
    return {'md': _md(build), 'rel': rel, 'state': state, 'more': more, 'prev': _prev_date(row), 'day': row_due(row),
            'mark': mark}


def _step_cells(row: dict[str, Any]) -> list[dict[str, Any]]:
    """공정 칸 — 마우스 글(``tip``)과 아주 넓은 화면 칸 안 글(``cell``). 보류 줄의 멈춘 칸은 '보류'."""
    hold = bool(row.get('hold_active'))
    stopped = next((s['key'] for s in row.get('home_steps') or [] if not s.get('done')), None) if hold else None
    cells = []
    for s in row.get('home_steps') or []:
        label = s['label']
        if s.get('done'):
            who = ' · '.join(p for p in (s.get('by'), s.get('at_label')) if p)
            tip = f"{label} 완료 · {who}" if who else f"{label} 완료 · 기록 없음"  # K4 '완료'(옛 '끝')
            short = ' '.join(p for p in (s.get('by'), (s.get('at_label') or '').split(' ')[0]) if p)
            cell = short or '기록 없음'
        elif s['key'] == stopped:
            tip, cell = f"{label} · 보류", '보류'
        elif s.get('now'):
            tip, cell = f"{label} · 지금 여기", '지금 여기'
        else:
            tip, cell = f"{label} · 미정", '미정'  # 사장님 2026-11-27 "'미정'으로 맞추기"(옛 '아직' · '지금 여기(아직)')
        cells.append({**s, 'tip': tip, 'cell': cell, 'stopped': s['key'] == stopped})
    return cells


def _status_sub(row: dict[str, Any], late_line: str) -> str:
    """② 상태 칸 아래 한 줄 — 늦음 · 빠듯 까닭이 먼저, 없으면 보류 자리('재단에서 멈춤')."""
    if late_line:
        return late_line
    if row.get('hold_active'):
        stopped = next((s['label'] for s in row.get('home_steps') or [] if not s.get('done')), None)
        return f"{stopped}에서 멈춤" if stopped and row.get('home_has_run') else '시작 전 멈춤'
    return ''


def _prev_parts(row: dict[str, Any]) -> dict[str, str] | None:
    """'내 공정' PC 줄의 앞 공정 — ``{head: '재단 완료', meta: '김재단 · 11/20 14:05' | '기록 없음'}``."""
    key = production_home_queue_key(row)
    if key is None:
        return None
    line = _prev_line(row.get('structured_data') or {}, key, row.get('run_started_at'))
    head, _, meta = line.partition(' · ')
    return {'head': head, 'meta': meta or '기록 없음'}


def late_of(row: dict[str, Any], today: datetime.date, lang: str = 'ko') -> dict[str, Any]:
    """늦음 표 ``{level, line, tip}`` — 행의 기준 출고일(``row_due``)로(없으면 모두 빈 값). PC 줄 · 태블릿 · 폰 날짜 줄이 같은 값을 쓴다.
    ``lang`` = ``line`` 의 언어(영어 계정 태블릿 날짜 줄 — ``lang_date``, 설계서 2026-12-03 §4-3)."""
    day = row_due(row)
    return production_late_view(row, today, due=day, lang=lang) if day else {'level': None, 'line': '', 'tip': ''}


def attach_late_rows(rows: list[dict[str, Any]], today: datetime.date) -> None:
    """태블릿 · 폰 날짜 줄의 늦음 글(UI 평가 B1, 2026-11-28) — PC 줄과 같은 값 · 같은 글(``pc_late``)만 단다(쿼리 0, 이미 읽은 행).

    PC 응답은 :func:`attach_pc_rows` 가 같은 값을 단다. 단계 칸 아래 작은 글("늦음 — 내일 시공, 아직 재단 단계", home_date_macros.fph_row).
    """
    for row in rows:
        row['pc_late'] = late_of(row, today)


def attach_pc_rows(rows: list[dict[str, Any]], today: datetime.date, *, tag_slot: bool | None = None) -> None:
    """PC 줄 값을 행마다 단다 — ``pc_due`` · ``pc_late`` · ``pc_steps`` · ``pc_status_sub`` · ``pc_status_tip`` · ``pc_prev``.

    이미 읽은 행(``structured_data`` · ``home_steps`` · ``run_started_at``)만 쓴다(쿼리 0). PC 응답에서만 부른다.
    ``tag_slot`` = 이 응답의 PC 줄이 품목 취소 표 '화장대 취소'를 그리는 날짜 탭 줄인지(사장님 2026-12-02 답 218 "PC 날짜 줄") — 주면
    행에 ``pc_tag_slot`` 으로 적고, 안 주면(장 사본 다시 셈) 행에 적힌 값 그대로.
    """
    for row in rows:
        if tag_slot is not None:
            row['pc_tag_slot'] = tag_slot
        due = pc_due(row, today)
        late = late_of(row, today)  # 기준 날 = pc_due 의 day(같은 row_due)
        row['pc_due'] = due
        row['pc_late'] = late
        row['pc_steps'] = _step_cells(row)
        row['pc_status_sub'] = _status_sub(row, late['line'])
        started = _run_start_text(row.get('run_started_at')) if row.get('run_started_at') else ''
        row['pc_status_tip'] = f"제작 시작 {started}" if started else ''
        row['pc_prev'] = _prev_parts(row)
        row['pc_hold_reason'] = _hold_reason(row.get('structured_data') or {}) if row.get('hold_active') else ''
        if row.get('item_cancel_tag') and row.get('home_alerts'):  # 표가 없는 PC 줄(찾기 · 내 공정)은 바뀐 글에 품목 취소 줄을 되살린다(답 204 · 218)
            attach_change_lines(row, row['home_alerts'])


def pc_row_view(order_id: int, sd: dict[str, Any], construction_date: Any, marks: list[Any], run_started_at: Any,
                has_run: bool, today: datetime.date, *, ship: dict[str, Any] | None = None) -> dict[str, Any]:
    """도면 목록 창에서 체크한 뒤 그 줄의 공정 칸 · 상태 칸을 다시 그릴 행 — 첫 화면과 같은 함수로(쿼리 0).

    생산 단계 주문 한 건의 행을 첫 화면(:func:`~foms.services.production_home_read_model.build_production_home`)과 같은
    공정 칸 · 큰 글자 · 칸 아래 이름(:func:`~foms.services.production.part_holders.attach_part_holders`) · PC 값
    (:func:`attach_pc_rows`)으로 만든다. 부르는 쪽이 매크로 ``pc_steps`` · ``pc_status`` 로 그린다(같은 HTML).

    Args:
        order_id: 주문 id.
        sd: 주문 ``structured_data``(읽기만).
        construction_date: 납작 시공일 칸(``erp_construction_date``).
        marks: 그 주문 표시 줄 전부.
        run_started_at: 지금 회차 시작 시각(없으면 None).
        has_run: 지금 회차가 있는지.
        today: KST 오늘.
        ship: 출고 칸(``ship_dates.ship_fields(order, today)``) — 첫 화면 줄과 같은 기준 출고일로 늦음을 센다.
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
    """'바뀐 것' 받은함 장(미확인 · 확인한 것)에 그 주문 행의 ① 시공일 칸 값을 단다(묘비는 행이 없어 안 단다)."""
    if not changes:
        return
    by_id = {row['id']: row for row in rows}
    for item in list(changes.get('inbox') or []) + list(changes.get('done') or []):
        row = by_id.get(item.get('id'))
        if row is not None and item.get('kind') != 'cancelled':
            item['pc_due'] = row.get('pc_due')
            item['pc_late'] = row.get('pc_late')
