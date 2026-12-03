"""생산 첫 화면 늦음 · 빠듯 규칙 — 설계서 ``docs/specs/2026-11-21-production-pc-viewer_SPEC.md`` §8 · §13 결정 3.

**일하는 날로 센다**(주말 · 공휴일 뺌, 사장님 2026-11-21). W = 오늘(KST) 다음 날부터 시공일까지의 일하는 날 수 —
달력은 ``foms/services/common/business_calendar.py`` 한 곳만 쓴다(새 달력 금지). 줄에 쓰는 D-n 글은 달력 날 그대로다.
여기서 '시공일' 은 행의 **기준 출고일**(``ship_dates.row_due`` — 지방 상차 예정일 · 협력사 희망일 포함, 사장님 2026-11-25)이다.

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 숫자 표는 :data:`LATE_THRESHOLDS` 한 곳 — 제안값으로 시작한다(결정 3).
기준점 = 옛 '생산 D-2' 배지(``foms/services/erp_display.py`` — 영업일 0~2, 제작 대기 늦음 W ≤ 2 와 맞춤).

도면 · 컨펌 기다림 줄은 표 대신 **도면 마감**(시공일 − 2영업일)에 맞춘다 — 늦음 = 마감 지남, 빠듯 = 마감 오늘 · 다음 영업일
(설계서 ``docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md`` §7, 판정은 ``drawing_arrival`` 한 곳). 띠는 주황 '마감 내일'
인데 PC 줄은 빨강 '늦음' 이던 두 말을 하나로. 시공일이 지난 줄은 자리와 상관없이 늦음(그대로).
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.common.business_calendar import business_days_between
from foms.services.production.drawing_arrival import LATE as DEADLINE_LATE
from foms.services.production.drawing_arrival import SOON as DEADLINE_SOON
from foms.services.production.drawing_arrival import deadline_state, drawing_deadline, soon_word
from foms.services.production.lang import KO, inner, t
from foms.services.production.ship_dates import kind_word, row_due, wish_text
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE

LATE = 'late'
TIGHT = 'tight'

#: 지금 자리 → (빠듯 W 상한, 늦음 W 상한). 표에 없는 자리(제작 완료 · 시공 단계 · 시공일 없음)는 색이 없다.
#: 도면 · 컨펌 기다림(``'wait'``)은 표가 아니라 도면 마감으로 센다(:func:`production_late_level`).
LATE_THRESHOLDS: dict[str, tuple[int, int]] = {
    'ready': (4, 2),  # 제작 대기(회차 없음 · 재단 전)
    'early': (3, 1),  # 재단 중 · 엣지 중
    'final': (2, 0),  # 조립 중 · 검수 중
}
#: 공정 열쇠 → 자리(보류는 멈춘 공정의 자리를 쓴다).
_STEP_SPOT = {'cut': 'early', 'edge': 'early', 'assemble': 'final', 'inspect': 'final'}
_WAIT_STAGES = ('도면 기다림', '컨펌 기다림')
_DONE_STAGE = '제작 완료'
_FINISHED_STAGE = PRODUCTION_FINISHED_STAGE  # 첫 화면 큰 글자 '검수 완료'(steps.py 한 곳)


def _first_undone(row: dict[str, Any]) -> dict[str, Any] | None:
    """첫 미완 공정 칸(없으면 None)."""
    return next((s for s in (row.get('home_steps') or []) if not s.get('done')), None)


def late_spot(row: dict[str, Any], lang: str = KO) -> tuple[str | None, str]:
    """(자리 열쇠 또는 None, '아직 …' 뒤에 붙는 글). 자리가 None 이면 색 표가 없는 자리다.

    Args:
        row: 첫 화면 행(``home_stage`` · ``home_steps`` · ``hold_active`` · ``home_has_run``).
        lang: 글 언어 — 영어는 "on hold at Cutting" 처럼 문장째(설계서 2026-12-03 §4-3). 자리 열쇠는 두 말이 같다.

    Returns:
        ``('ready', '시작 전')`` · ``('early', '엣지 단계')`` · ``(None, '제작 완료 전')`` 같은 쌍. 하는 중인 공정은 이름 뒤에 '단계'
        ("아직 재단 단계" — 사장님 2026-12-02 답 199, 공정 이름만이면 "아직 재단"으로 끊긴 말), 시작 전 · 보류 · 제작 완료 전은 그대로.
    """
    stage = str(row.get('home_stage') or '')
    if stage in _WAIT_STAGES:
        return 'wait', t(stage, lang)
    if stage == '제작 대기':
        return 'ready', t('시작 전', lang)
    if stage == '보류':
        step = _first_undone(row)
        has_run = bool(row.get('home_has_run')) or any(s.get('done') for s in (row.get('home_steps') or []))
        if not has_run:
            return 'ready', t('시작 전 보류', lang)
        if step is None:
            return None, t('제작 완료 전', lang)
        return _STEP_SPOT.get(str(step.get('key')), 'early'), t('{part}에서 보류', lang, part=t(str(step.get('label')), lang))
    if stage.endswith(' 중'):
        step = _first_undone(row)
        if step is not None:
            return _STEP_SPOT.get(str(step.get('key')), 'early'), t('{part} 단계', lang, part=t(str(step.get('label')), lang))
    if stage == _FINISHED_STAGE:
        return None, t('제작 완료 전', lang)
    return None, ''


def _parse_day(value: Any) -> datetime.date | None:
    """date · 'YYYY-MM-DD…' 글 → date. 비었거나 못 읽으면 None."""
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    try:
        return datetime.date.fromisoformat(text) if text else None
    except ValueError:
        return None


def production_late_level(row: dict[str, Any], today: datetime.date, *, due: Any = None) -> str | None:
    """늦음(``'late'``) · 빠듯(``'tight'``) · 없음(None). 쿼리 0.

    기준 출고일이 오늘보다 앞(지남)인데 제작 완료가 아니면 자리와 상관없이 늦음. 기다림은 도면 마감(늦음 = 지남 · 빠듯 = 오늘 ·
    다음 영업일), 그 밖은 W(일하는 날)와 자리 표를 견준다.

    기다림 줄의 기준 날은 ``due`` 가 아니라 행의 기준 출고일(``ship_dates.row_due`` — 띠 · 장 · 찾기 묶음 · 도면 마감과 같은 날,
    설계서 2026-11-22-production-drawing-arrival-upgrade §4-6 "띠 · 장 제목 · 칸 · 알림이 한 날을 써야", 사장님 2026-11-25
    "출고 일정 = 제작 일정").

    Args:
        row: 첫 화면 행. ``home_view`` 가 'done'(제작 완료)이면 늘 None.
        today: KST 오늘(``get_today_kst()``).
        due: 견줄 날. 없으면 행의 기준 출고일(``row_due``). 기다림 줄은 쓰지 않는다.

    Returns:
        ``'late'`` · ``'tight'`` · None.
    """
    spot, where = late_spot(row)
    if spot == 'wait':
        return _wait_level(row, today)
    day = _parse_day(due) if due is not None else row_due(row)
    if day is None or row.get('home_view') == 'done' or row.get('home_stage') == _DONE_STAGE:
        return None
    if day < today:
        return LATE if (spot is not None or where) else None
    if spot is None:
        return None
    tight_max, late_max = LATE_THRESHOLDS[spot]
    work = business_days_between(today, day)
    if work <= late_max:
        return LATE
    return TIGHT if work <= tight_max else None


def _wait_deadline(row: dict[str, Any]) -> datetime.date | None:
    """기다림 줄의 도면 마감 — 행의 기준 출고일(§4-6)에서. 출고일이 없으면 None."""
    day = row_due(row)
    return drawing_deadline(day) if day is not None else None


def _wait_level(row: dict[str, Any], today: datetime.date) -> str | None:
    """기다림 줄 늦음 · 빠듯 = 도면 마감 상태(띠 · 장과 같은 판정 ``deadline_state``)."""
    deadline = _wait_deadline(row)
    if deadline is None:
        return None
    return {DEADLINE_LATE: LATE, DEADLINE_SOON: TIGHT}.get(deadline_state(deadline, today, all_in=False))


#: 마우스 글의 지난 날 이름 — '시공일 3일 지남'(지금 글) · '상차일 3일 지남' · '희망일 3일 지남'.
_DAY_NAME = {'시공': '시공일', '상차': '상차일', '희망일': '희망일'}


def _rel_word(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """남은 날 말(달력 날) — '오늘' · '내일' · 'D-n' · 'n일 지남'. 시공일 글(:func:`_when_text`)과 희망일 글이 같이 쓴다.
    영어는 문장 가운데 낱말이라 첫 글자를 작게("tomorrow" · "3 days ago" — 'D-3' 은 그대로, :func:`~lang.inner`)."""
    delta = (day - today).days
    if delta == 0:
        return inner(t('오늘', lang), lang)
    if delta == 1:
        return inner(t('내일', lang), lang)
    return f"D-{delta}" if delta > 0 else t('{n}일 지남', lang, n=-delta)


def _when_text(day: datetime.date, today: datetime.date, word: str = '시공', lang: str = KO) -> str:
    """까닭 한 줄의 '언제' — 오늘 시공 · 내일 시공 · 시공 D-n · 시공 n일 지남(달력 날). ``word`` = 놓인 날 이름
    (``ship_dates.kind_word`` — 지방 주문은 '상차', 협력사 희망일 주문은 '희망일', 사장님 2026-11-25 "놓인 날의 이름으로").
    영어는 늘 "install tomorrow" · "install D-3" 차례(표 열쇠 '{rel} {word}' · '{word} {rel}' 의 영어 값이 차례를 정한다)."""
    near = (day - today).days in (0, 1)
    slots = {'rel': _rel_word(day, today, lang), 'word': inner(t(word, lang), lang)}
    return t('{rel} {word}' if near else '{word} {rel}', lang, **slots)


def production_late_view(row: dict[str, Any], today: datetime.date, *, due: Any = None, lang: str = KO) -> dict[str, Any]:
    """PC 줄의 늦음 표 — ``{'level', 'line', 'tip'}``. 시공일이 없으면 모두 빈 값.

    ``line`` = 상태 칸 아래 한 줄(``늦음 — 내일 시공, 아직 시작 전`` · ``… 아직 재단 단계``), ``tip`` = 시공일 칸 마우스 글
    (``시공까지 일하는 날 2일`` — 색 기준이 일하는 날임을 적는다, §8). 날 이름은 행이 놓인 날의 종류(``ship_kind`` — '상차' ·
    '희망일' 이면 ``늦음 — 상차 D-2, …`` · ``상차까지 일하는 날 2일``, 사장님 2026-11-25). 희망일로 놓인 협력사 주문의 줄 날은 날짜 줄과
    같은 날 글에 남은 날 말을 넣은 ``늦음 — 희망 내일 12/3, …`` · 지난 날은 날을 앞으로 ``늦음 — 희망 11/29, 3일 지남, …``
    (``ship_dates.wish_text`` — 사장님 2026-12-02 답 200 · 답 219 "'내일' 되살리기" · 답 235 (가) "날을 앞으로", 마우스 글은 그대로).
    도면 · 컨펌 기다림 줄은 도면 마감 대비만
    (``늦음 — 도면 마감 2일 지남`` · ``빠듯 — 도면 마감 내일``) — 막힌 까닭은 ③ 칸 까닭 줄에 한 번만 쓴다
    (사장님 "같은 말은 한 번", 설계서 2026-11-22-production-drawing-arrival-upgrade §7).
    ``lang`` 영어면 ``line`` 을 영어 문장째로("Late — install tomorrow, on hold before start", 설계서 2026-12-03 §4-3). ``tip`` 은 PC
    마우스 글이라 늘 한글이다(PC 는 다음 조각).
    """
    day = _parse_day(due) if due is not None else row_due(row)
    if day is None:
        return {'level': None, 'line': '', 'tip': ''}
    work = business_days_between(today, day) if day >= today else None
    word = kind_word(row.get('ship_kind'))
    tip = f"{word}까지 일하는 날 {work}일" if work is not None else f"{_DAY_NAME[word]} {(today - day).days}일 지남"
    level = production_late_level(row, today, due=day)
    line = ''
    if level is not None:
        spot, where = late_spot(row, lang)
        deadline = _wait_deadline(row) if spot == 'wait' else None
        if deadline is not None:
            line = (t('늦음 — 도면 마감 {n}일 지남', lang, n=(today - deadline).days) if level == LATE
                    else t('빠듯 — 도면 마감 {when}', lang, when=inner(soon_word(deadline, today, lang), lang)))
        else:  # 희망일로 놓인 협력사 주문은 "희망 내일 12/3" · 지난 날은 "희망 11/29, 3일 지남"(날 = 날짜 줄과 같은 글, 답 200 · 남은 날 말 = 시공일 글과 같은 말, 답 219 · 235)
            when = (wish_text(row.get('ship_mark'), _rel_word(day, today, lang), lang, past=day < today)
                    or _when_text(day, today, word, lang))
            line = t('{level} — {when}, 아직 {where}', lang, level=t('늦음' if level == LATE else '빠듯', lang), when=when, where=where)
    return {'level': level, 'line': line, 'tip': tip}


def late_of(row: dict[str, Any], today: datetime.date, lang: str = 'ko') -> dict[str, Any]:
    """늦음 표 ``{level, line, tip}`` — 행의 기준 출고일(``row_due``)로(없으면 모두 빈 값). PC 줄 · 태블릿 · 폰 날짜 줄이 같은 값을 쓴다.
    ``lang`` = ``line`` 의 언어(영어 계정 태블릿 날짜 줄 — ``lang_row``, 설계서 2026-12-03 §4-3). ``pc_view`` 에서 옮겨 왔다(거기서도 같은
    이름 — 영어 줄 사본이 PC 줄 모듈을 거치지 않게)."""
    day = row_due(row)
    return production_late_view(row, today, due=day, lang=lang) if day else {'level': None, 'line': '', 'tip': ''}
