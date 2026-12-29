"""주문이 늦었는지 빠듯한지 판정하고 그 까닭 글을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.drawing_arrival import LATE as DEADLINE_LATE
from foms.areas.production_base.service.drawing_arrival import SOON as DEADLINE_SOON
from foms.areas.production_base.service.drawing_arrival import (
    deadline_state,
    drawing_deadline,
    parse_day,
    soon_word,
)
from foms.areas.production_base.service.lang import KO, inner, t
from foms.areas.production_base.service.ship_dates import kind_word, row_due, wish_text
from foms.areas.production_base.service.steps import PRODUCTION_FINISHED_STAGE
from foms.areas.production_base.schemas.request_dates import business_days_between

LATE = 'late'
TIGHT = 'tight'

#: 지금 자리 → 남은 일하는 날 수의 (빠듯 상한, 늦음 상한). 표에 없는 자리(제작 완료 · 시공 단계 · 시공일 없음)는 색이 없다.
#: 도면 · 컨펌 기다림(``'wait'``)은 이 표가 아니라 도면 마감으로 판정한다(:func:`production_late_level`).
LATE_THRESHOLDS: dict[str, tuple[int, int]] = {
    'ready': (4, 2),  # 제작 대기
    'early': (3, 1),  # 재단 중
    'final': (2, 0),  # 조립 중 · 검수 중
}

#: 공정 → 자리. 보류는 멈춘 공정의 자리를 쓴다.
_STEP_SPOT = {'cut': 'early', 'assemble': 'final', 'inspect': 'final'}  # 엣지는 보기만 하는 공정이라 자리가 되지 않는다
_WAIT_STAGES = ('도면 기다림', '컨펌 기다림')
_DONE_STAGE = '제작 완료'
_FINISHED_STAGE = PRODUCTION_FINISHED_STAGE  # 첫 화면 큰 글 '검수 완료'


def _first_undone(row: dict[str, Any]) -> dict[str, Any] | None:
    """첫 미완 공정 칸(없으면 None)."""
    return next((s for s in (row.get('home_steps') or []) if not s.get('done')), None)


def late_spot(row: dict[str, Any], lang: str = KO) -> tuple[str | None, str]:
    """(자리 열쇠, '아직 …' 뒤에 붙는 글). 예: ``('ready', '시작 전')`` · ``(None, '제작 완료 전')``.

    자리가 None 이면 색이 없다. 하는 중인 공정은 "아직 재단"으로 말이 끊기지 않게 '재단 단계'로 쓴다. 자리 열쇠는 언어와 상관없이 같다.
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


def production_late_level(row: dict[str, Any], today: datetime.date, *, due: Any = None) -> str | None:
    """늦음(``'late'``) · 빠듯(``'tight'``) · 없음(None). 제작 완료 줄은 늘 None 이고, 기준 출고일이 지났으면 자리와 상관없이 늦음이다.

    도면 · 컨펌을 기다리는 줄은 ``due`` 를 쓰지 않고 행의 기준 출고일로 잡은 도면 마감을 본다. 띠 · 날짜 머리 · 알림이 모두 그 날을
    쓰기 때문이다. 나머지는 남은 일하는 날 수를 자리 표와 견준다. ``due`` 가 없으면 행의 기준 출고일이다.
    """
    if (row.get('hold') or {}).get('is_whole'):
        return None  # 주문 전체를 보류하면 늦음 경보를 멈춘다
    spot, where = late_spot(row)
    if spot == 'wait':
        return _wait_level(row, today)
    day = parse_day(due) if due is not None else row_due(row)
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
    """기다리는 줄의 도면 마감. 출고일이 없으면 None."""
    day = row_due(row)
    return drawing_deadline(day) if day is not None else None


def _wait_level(row: dict[str, Any], today: datetime.date) -> str | None:
    """기다리는 줄의 늦음 · 빠듯. 띠와 날짜 머리와 같은 ``deadline_state`` 로 판정한다."""
    deadline = _wait_deadline(row)
    if deadline is None:
        return None
    return {DEADLINE_LATE: LATE, DEADLINE_SOON: TIGHT}.get(deadline_state(deadline, today, all_in=False))


#: 마우스 글에 쓰는 지난 날의 이름.
_DAY_NAME = {'시공': '시공일', '상차': '상차일', '희망일': '희망일'}


def _rel_word(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """남은 날 말 — '오늘' · '내일' · 'D-n' · 'n일 지남'(달력 날). 영어는 문장 가운데에 들어가므로 첫 글자를 소문자로 쓴다."""
    delta = (day - today).days
    if delta == 0:
        return inner(t('오늘', lang), lang)
    if delta == 1:
        return inner(t('내일', lang), lang)
    return f"D-{delta}" if delta > 0 else t('{n}일 지남', lang, n=-delta)


def _when_text(day: datetime.date, today: datetime.date, word: str = '시공', lang: str = KO) -> str:
    """까닭 한 줄의 '언제' — '내일 시공' · '시공 D-3' · '시공 2일 지남'. ``word`` 는 줄이 놓인 날의 이름(시공 · 상차 · 희망일)이다.

    영어의 낱말 차례는 영어 표의 값이 정한다.
    """
    near = (day - today).days in (0, 1)
    slots = {'rel': _rel_word(day, today, lang), 'word': inner(t(word, lang), lang)}
    return t('{rel} {word}' if near else '{word} {rel}', lang, **slots)


def production_late_view(row: dict[str, Any], today: datetime.date, *, due: Any = None, lang: str = KO) -> dict[str, Any]:
    """PC 줄의 늦음 표 ``{'level', 'line', 'tip'}``. 견줄 날이 없으면 모두 빈 값이다.

    ``line`` 은 상태 칸 아래 한 줄("늦음 — 내일 시공, 아직 시작 전"), ``tip`` 은 시공일 칸의 마우스 글("시공까지 일하는 날 2일")이다.
    날 이름은 줄이 놓인 날의 종류를 따른다. 도면 · 컨펌을 기다리는 줄은 도면 마감만 적는다. 막힌 까닭은 다른 칸에 이미 있다.
    ``tip`` 은 언어와 상관없이 한글이다.
    """
    day = parse_day(due) if due is not None else row_due(row)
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
        else:  # 희망일로 놓인 줄은 날짜 줄과 같은 글("희망 내일 12/3" · "희망 11/29, 3일 지남")
            when = (wish_text(row.get('ship_mark'), _rel_word(day, today, lang), lang, past=day < today)
                    or _when_text(day, today, word, lang))
            line = t('{level} — {when}, 아직 {where}', lang, level=t('늦음' if level == LATE else '빠듯', lang), when=when, where=where)
    return {'level': level, 'line': line, 'tip': tip}


def late_of(row: dict[str, Any], today: datetime.date, lang: str = 'ko') -> dict[str, Any]:
    """행의 기준 출고일로 만든 늦음 표. PC · 태블릿 · 폰 날짜 줄이 모두 이 값을 쓴다. ``lang`` 은 ``line`` 의 언어다."""
    day = row_due(row)
    return production_late_view(row, today, due=day, lang=lang) if day else {'level': None, 'line': '', 'tip': ''}
