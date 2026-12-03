"""출고 준비 상태 — 설계서 ``docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md`` §3 · §8.1(사장님 답 글자 그대로).

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 출고 화면이 **이미 읽은** 주문 칸(단계 ``erp_stage_code`` · ``structured_data`` ·
지방 · 상차 예정일 · 협력사)만 읽는다. 판정은 생산 화면 것을 그대로 불러 쓴다 — 두 화면이 같은 말을 한다:
도면 마감 · 늦음 · 빠듯 · 막힌 까닭(``production.drawing_arrival``), 기준 출고일(``production.ship_dates`` — 지방은 상차 예정일),
공정 칸 · 지금 단계 글(``production_home_read_model``), 공장마다 제작 완료(``orders.drawing_factory``), 패킹(``shipment.packing_items``).

배지(위에서 처음 맞는 줄, §3 표):

- 없음 — AS 방문 줄 · 외주 시공 줄(별도 시공 판정이 별도이고 우리가 안 만듦, 답 "협력사 것만 만듭니다") · 단계를 모르는 줄.
- 도면 중 — 단계가 생산 앞. 주문접수 · 실측은 까닭 '실측 전'이고 빨강을 안 붙인다(답 8).
- 도면 늦음(빨강) — 도면 · 고객컨펌 단계이고 도면 마감(기준 출고일 앞 2영업일)이 지났다(답 6 · 7 "빨강은 지난 것만").
- 제작 중 — 생산 단계(보류 · 한 공장만 끝남도 그대로, 답 10 · 12).
- 제작 완료 — 시공 단계, 패킹이 다 안 끝남(한 번도 안 연 주문 포함, 답 1).
- 출고 준비 완료 — 시공 단계, 패킹 체크가 다 끝남(답 1).
- 출발 — 출발 보고(한국 날짜)가 그 줄 날짜(답 11 "보고한 날 줄에만") · 시공이 끝난 CS · 완료 단계(답 10).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.drawing_factory import load_split
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.orders.stage_override import STAGE_FORWARD_RANK
from foms.services.production.factory_constants import factory_label
from foms.services.production.part_progress import parts_progress
from foms.services.production.pre_measure import PRE_MEASURE_LABEL
from foms.services.production_home_read_model import production_home_stage, production_home_steps
from foms.services.production.drawing_arrival import (
    LATE,
    NO_DATE_WAIT_HEAD,
    SOON,
    deadline_head,
    deadline_state,
    drawing_blocker,
    drawing_deadline,
    drawing_people,
)
from foms.services.production.ship_dates import due_day, order_ship_dates
from foms.services.shipment.packing_items import packing_state

READY_DRAW = 'draw'
READY_MAKE = 'make'
READY_MADE = 'made'
READY_READY = 'ready'
READY_GO = 'go'
READY_LATE = 'late'
#: 단계 띠 차례(다섯). 늦음은 '도면 중' 자리의 빨강이다.
READY_STEPS: tuple[str, ...] = (READY_DRAW, READY_MAKE, READY_MADE, READY_READY, READY_GO)
#: 배지 글(사장님이 쓰는 말 — 설계서 §3 표 · 목업 글 그대로).
READY_LABELS: dict[str, str] = {
    READY_DRAW: '도면 중',
    READY_MAKE: '제작 중',
    READY_MADE: '제작 완료',
    READY_READY: '출고 준비 완료',
    READY_GO: '출발',
    READY_LATE: '도면 늦음',
}

_DRAWING_RANK = STAGE_FORWARD_RANK['DRAWING']
_PRODUCTION_RANK = STAGE_FORWARD_RANK['PRODUCTION']
_CONSTRUCTION_RANK = STAGE_FORWARD_RANK['CONSTRUCTION']


def _sd(order: Any) -> dict[str, Any]:
    """주문 ``structured_data``(사전이 아니면 빈 사전) — 읽기만."""
    sd = getattr(order, 'structured_data', None)
    return sd if isinstance(sd, dict) else {}


def _as_day(value: Any) -> Optional[datetime.date]:
    """date · 'YYYY-MM-DD…' → date. 비었거나 못 읽으면 None."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    try:
        return datetime.date.fromisoformat(text) if len(text) == 10 else None
    except ValueError:
        return None


def stage_rank(order: Any) -> Optional[int]:
    """주문 단계의 차례(``STAGE_FORWARD_RANK`` — 주문접수 0 … 완료 7). ERP 주문이 아니거나 모르는 단계면 None."""
    if not getattr(order, 'is_erp_order', False):
        return None
    return STAGE_FORWARD_RANK.get(str(getattr(order, 'erp_stage_code', None) or '').strip())


def _packing(sd: dict[str, Any]) -> dict[str, Any]:
    """저장된 ``shipment.packing`` 사전(없으면 빈 사전) — 출발 보고 칸만 읽는다."""
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    packing = shipment.get('packing')
    return packing if isinstance(packing, dict) else {}


def _kst_day(raw: str) -> Optional[datetime.date]:
    """보고 시각 글 → 한국 날짜(UTC 글, 시간대 없는 옛 값은 한국 시각 — 시공 태블릿 '출고' 칸과 같은 규칙)."""
    if len(raw) < 10:
        return None
    return _as_day(format_datetime_kst(raw, '%Y-%m-%d', assume_utc_if_naive=False))


def departed_day(sd: Any) -> Optional[datetime.date]:
    """출발 보고 한국 날짜 — ``shipment.packing.departed_at``. 보고가 없으면 None."""
    return _kst_day(str(_packing(sd if isinstance(sd, dict) else {}).get('departed_at') or '').strip())


def ship_due(order: Any, today: datetime.date) -> Optional[datetime.date]:
    """기준 출고일 — 생산 화면 ``ship_fields()['ship_due']`` 와 같은 날(지방은 상차 예정일, 시공일이 여럿이면 내일 이후 가장 가까운 날)."""
    return due_day([day for day, _kind in order_ship_dates(order)], today)


def drawing_late(order: Any, today: datetime.date) -> bool:
    """도면 마감(기준 출고일 앞 2영업일)이 지났나 — 생산 화면 마감 상태 '늦음'과 같은 판정. 출고일이 없으면 False."""
    due = ship_due(order, today)
    return due is not None and deadline_state(drawing_deadline(due), today, all_in=False) == LATE


def _on_row(day: Optional[datetime.date], row_day: Any, row_day_to: Any) -> bool:
    """``day`` 가 그 줄 날짜인가 — 하루 보기는 그날, 기간 보기(``row_day_to``)는 그 기간 안."""
    start = _as_day(row_day)
    if day is None or start is None:
        return False
    end = _as_day(row_day_to)
    return start <= day <= end if end is not None else day == start


def _ready_key(order: Any, rank: int, today: datetime.date, row_day: Any, row_day_to: Any) -> str:
    """배지 열쇠 — 모듈 머리 표의 차례대로(단계 → 도면 늦음 → 출발 보고한 날 → 패킹)."""
    if rank < _PRODUCTION_RANK:
        late = rank >= _DRAWING_RANK and drawing_late(order, today)  # 주문접수 · 실측은 빨강 없음(답 8)
        return READY_LATE if late else READY_DRAW
    if rank == _PRODUCTION_RANK:
        return READY_MAKE
    if rank > _CONSTRUCTION_RANK:
        return READY_GO  # CS · 완료 — 시공이 끝난 주문(답 10)
    sd = _sd(order)
    if _on_row(departed_day(sd), row_day, row_day_to):
        return READY_GO  # 보고한 날 줄에만(답 11)
    return READY_READY if packing_state(sd)['done'] else READY_MADE


def ship_readiness(order: Any, *, day: Any, today: datetime.date, outsourced: bool = False,
                   day_to: Any = None) -> Optional[dict[str, Any]]:
    """줄 하나의 준비 배지 — 목록 · PC 표 · 세부 창 공용(쿼리 0).

    Args:
        order: 출고 줄 주문(이미 읽은 칸 · ``structured_data``). 줄 종류(``schedule_row_kind``)가 붙었으면 그 값으로 AS 줄을 가른다.
        day: 그 줄 날짜(하루 보기의 고른 날, 'YYYY-MM-DD' 또는 date). 기간 보기면 시작일.
        today: KST 오늘(``get_today_kst()``).
        outsourced: 외주 시공 줄인가 — 라우트가 붙인 별도 시공 판정(``r.shipment_separate``)에서 읽는다(:func:`is_outsourced`).
        day_to: 기간 보기 끝일(하루 보기는 None).

    Returns:
        ``{key, step, label, pre}`` — ``key`` = 배지 열쇠(늦음 포함), ``step`` = 단계 띠 자리(늦음은 'draw'),
        ``pre`` = 주문접수 · 실측 단계('실측 전'). 배지가 없는 줄은 None.
    """
    if outsourced or row_is_as(order):
        return None
    rank = stage_rank(order)
    if rank is None:
        return None
    key = _ready_key(order, rank, today, day, day_to)
    return {'key': key, 'step': READY_DRAW if key == READY_LATE else key, 'label': READY_LABELS[key],
            'pre': rank < _DRAWING_RANK}


def is_outsourced(view: Any) -> bool:
    """별도 시공 판정(``SeparateView``)이 외주 시공 줄인가 — 별도 묶음에 서고 우리 공장에서 만들지 않는다(``made_by_us`` 거짓)."""
    return bool(view is not None and getattr(view, 'separate', False) and not getattr(view, 'made_by_us', True))


def attach_ship_readiness(rows: list[Any], *, today: datetime.date, target_date: Optional[str] = None,
                          date_from: Optional[str] = None, date_to: Optional[str] = None) -> None:
    """출고 줄마다 ``r.ship_ready`` 를 붙인다(쿼리 0) — ``attach_shipment_separate`` 뒤에 부른다(외주 시공 판정을 읽는다).

    Args:
        rows: 출고 줄 주문(제자리에서 칸을 붙인다).
        today: KST 오늘.
        target_date: 하루 보기의 고른 날.
        date_from: 기간 보기 시작일(``date_to`` 와 같이 줘야 쓴다).
        date_to: 기간 보기 끝일.
    """
    use_range = bool(date_from and date_to) and not target_date
    for r in rows:
        r.ship_ready = ship_readiness(
            r, day=date_from if use_range else target_date, day_to=date_to if use_range else None, today=today,
            outsourced=is_outsourced(getattr(r, 'shipment_separate', None)),
        )


# --------------------------------------------------------------------------- #
# 세부 창 덧붙임(PC 오른쪽 창 '준비' 칸 — 표 읽기는 라우트가 한다)
# --------------------------------------------------------------------------- #
#: 도면 중 '내가 할 일'(그 주문 영업에게만 — 목업 글 그대로). 그 밖 까닭은 '없어요'.
_TODO = {'customer': '고객에게 도면 컨펌을 받아 주세요', 'sales_check': '도면을 확인해 주세요'}
_PROC_WORDS = {'done': '완료', 'doing': '작업 중', 'todo': '미완료'}


def _line(key: str, value: str, mod: str = '') -> dict[str, str]:
    """세부 창 한 줄 ``{k, v, mod}``."""
    return {'k': key, 'v': value, 'mod': mod}


def _step_band(ready: dict[str, Any]) -> list[dict[str, Any]]:
    """단계 띠 다섯 — 지금 단계 앞은 끝남, 지금은 강조(늦음이면 글 '도면 늦음'), 뒤는 아직."""
    cur = READY_STEPS.index(ready['step'])
    band = []
    for n, step in enumerate(READY_STEPS):
        state = 'done' if n < cur else ('now' if n == cur else 'todo')
        label = READY_LABELS[READY_LATE] if (n == cur and ready['key'] == READY_LATE) else READY_LABELS[step]
        band.append({'key': step, 'label': label, 'state': state})
    return band


def _draw_lines(order: Any, sd: dict[str, Any], today: datetime.date, pre: bool, mine: bool) -> list[dict[str, str]]:
    """도면 중 — 까닭(생산 화면 글 · 실측 전) · 마감(생산 화면 글, 지남 빨강 · 빠듯 주황 — 실측 전은 색 없음) · 내가 할 일."""
    blocker = {'key': 'measure', 'label': PRE_MEASURE_LABEL} if pre else drawing_blocker(sd)
    why = blocker['label']
    names = drawing_people(sd, None)['drawing'] if blocker['key'] == 'drawing' else []
    lines = [_line('까닭', why + (' · ' + ', '.join(names) if names else ''))]
    due = ship_due(order, today)
    if due is None:
        lines.append(_line('마감', NO_DATE_WAIT_HEAD['text']))
    else:
        deadline = drawing_deadline(due)
        state = deadline_state(deadline, today, all_in=False)
        mod = '' if pre else {LATE: 'late', SOON: 'soon'}.get(state, '')
        lines.append(_line('마감', deadline_head(deadline, today, state), mod))
    if mine and not pre:
        lines.append(_line('내가 할 일', _TODO.get(blocker['key'], '없어요'), 'todo'))
    return lines


def _make_view(sd: dict[str, Any], marks: list[Any], has_run: bool) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """제작 중 — 지금 단계 글(생산 첫 화면 큰 글자) · 보류 · 공장마다, 공정 넷(작업 중 = 처음 안 끝난 칸, 카드를 쓴 파트는 장 수)."""
    steps = production_home_steps(sd, mark_now=has_run)
    lines = [_line('생산', production_home_stage('PRODUCTION', has_run, steps, False)[0])]
    hold = ((sd.get('production') or {}).get('hold') or {}) if isinstance(sd.get('production'), dict) else {}
    if isinstance(hold, dict) and hold.get('active'):
        reason = hold.get('reason').strip() if isinstance(hold.get('reason'), str) else ''
        lines.append(_line('보류', reason or '보류 중이에요', 'hold'))
    split = load_split(sd)
    if split:  # 2공장 장이 섞인 주문 — "1공장 제작 완료 · 2공장 제작 중"(답 12)
        lines.append(_line('공장', ' · '.join(f"{factory_label(f['factory'])} {'제작 완료' if f['done'] else '제작 중'}"
                                              for f in split['factories'])))
    progress = parts_progress(sd, marks) if marks else {}
    proc = []
    for step in steps:
        state = 'done' if step['done'] else ('doing' if step['now'] else 'todo')
        part = progress.get(step['key']) or {}
        count = f"{part['done_n']}/{part['total_n']}장" if part.get('uses_cards') and not step['done'] and part.get('total_n') else ''
        proc.append({'label': step['label'], 'state': state, 'word': _PROC_WORDS[state], 'count': count})
    return lines, proc


def _pack_lines(sd: dict[str, Any], key: str) -> list[dict[str, str]]:
    """제작 완료 · 출고 준비 완료 — 패킹 줄(공장 꼴이면 공장마다 수, 한 번도 안 열었으면 '아직 시작 전이에요')."""
    state = packing_state(sd)
    if key == READY_READY:
        return [_line('패킹', f"{state['text']} 완료")]
    started = state['persisted'] and state['checked'] > 0
    return [_line('패킹', state['text'] if started else f"{state['text']} — 아직 시작 전이에요")]


def _ko_time(raw: str, row_day: Any) -> str:
    """'오전 8시 12분' — 그 줄 날짜와 다른 날이면 앞에 'M/D'. 시각이 없는 값은 날만."""
    day = _kst_day(raw)
    hm = format_datetime_kst(raw, '%H:%M', assume_utc_if_naive=False) if len(raw) >= 16 else None
    head = f"{day.month}/{day.day} " if day is not None and day != _as_day(row_day) else ''
    if not hm:
        return head.strip()
    hour, minute = int(hm[:2]), int(hm[3:5])
    text = f"{'오전' if hour < 12 else '오후'} {hour % 12 or 12}시" + (f" {minute}분" if minute else '')
    return head + text


def _go_lines(order: Any, sd: dict[str, Any], row_day: Any) -> list[dict[str, str]]:
    """출발 — 보고한 사람 · 한국 시각 한 줄. 보고 없이 시공이 끝난 단계(CS · 완료)는 단계 이름 한 줄."""
    packing = _packing(sd)
    raw = str(packing.get('departed_at') or '').strip()
    if len(raw) >= 10:
        when = _ko_time(raw, row_day)
        name = str(packing.get('departed_by_name') or '').strip()
        return [_line('출발', f"{name}님이 {when}에 출발 보고를 했어요" if name else f"{when}에 출발 보고를 했어요")]
    code = str(getattr(order, 'erp_stage_code', '') or '')
    return [_line('단계', f"{STAGE_LABELS.get(code, code)} 단계예요")]


def ready_detail(order: Any, marks: list[Any], has_run: bool, *, today: datetime.date, ready: dict[str, Any],
                 day: Any = None, mine: bool = False) -> dict[str, Any]:
    """세부 창 '준비' 칸 자료(쿼리 0 — 공정 표시 줄 · 생산 회차는 라우트가 제작 중일 때만 읽어 넘긴다).

    Args:
        order: 주문(이미 읽은 칸).
        marks: 공정 표시 줄(``production_part_marks``, 제작 중이 아니면 빈 목록).
        has_run: 생산 회차가 있나(없으면 생산 첫 화면 '제작 대기').
        today: KST 오늘.
        ready: :func:`ship_readiness` 결과(None 이 아닌 것).
        day: 그 줄 날짜(출발 보고 시각 앞에 날을 붙일지 본다).
        mine: 보는 사람이 그 주문 영업인가('내가 할 일' 줄).

    Returns:
        ``{key, label, steps, lines, proc}`` — ``steps`` = 단계 띠 다섯 ``{key, label, state}``, ``lines`` = ``{k, v, mod}``
        (mod: late 빨강 · soon 주황 · todo 내가 할 일), ``proc`` = 공정 넷(제작 중만, 그 밖 빈 목록).
    """
    sd = _sd(order)
    step, proc = ready['step'], []
    if step == READY_DRAW:
        lines = _draw_lines(order, sd, today, bool(ready.get('pre')), mine)
    elif step == READY_MAKE:
        lines, proc = _make_view(sd, marks, has_run)
    elif step in (READY_MADE, READY_READY):
        lines = _pack_lines(sd, step)
    else:
        lines = _go_lines(order, sd, day)
    return {'key': ready['key'], 'label': ready['label'], 'steps': _step_band(ready), 'lines': lines, 'proc': proc}


__all__ = [
    'READY_DRAW', 'READY_GO', 'READY_LABELS', 'READY_LATE', 'READY_MADE', 'READY_MAKE', 'READY_READY', 'READY_STEPS',
    'attach_ship_readiness', 'departed_day', 'drawing_late', 'is_outsourced', 'ready_detail', 'ship_due',
    'ship_readiness', 'stage_rank',
]
