"""도면 작업판의 규칙."""

from typing import Any, Mapping

from foms.services.erp_display import _normalize_date_to_yyyymmdd


def _resolve_construction_date_display(order: Any, sd: dict[str, Any]) -> str:
    """Return normalized construction date text for workbench list rows."""
    raw = (((sd.get('schedule') or {}).get('construction') or {}).get('date'))
    if raw:
        if isinstance(raw, str):
            parts = [part.strip() for part in raw.split(',') if part.strip()]
            normalized = [_normalize_date_to_yyyymmdd(part) for part in parts]
            dates = [value for value in normalized if value]
            if dates:
                return ', '.join(dates)
        else:
            single = _normalize_date_to_yyyymmdd(raw)
            if single:
                return single
    fallback = _normalize_date_to_yyyymmdd(getattr(order, 'erp_construction_date', None))
    return fallback or ''


def _history_event_at_raw(event: Mapping[str, Any]) -> str:
    """Return the raw instant-ish timestamp from drawing history."""
    return str(event.get('transferred_at') or event.get('at') or event.get('updated_at') or '').strip()


def _turn_label(status: str, handover: str, has_assignee: bool) -> str:
    """지금 누가 움직일 차례인지 알려 주는 글."""
    if status == 'CONFIRMED':
        return {'waiting': '도면팀 최종 도면 차례', 'ready': '도면팀 생산 넘김 차례'}.get(handover, '완료')
    if status in ('TRANSFERRED', 'RETURNED'):
        return '영업 확인 차례' if status == 'TRANSFERRED' else '도면팀 수정 차례'
    return '도면팀 작업 차례' if has_assignee else '도면 담당 지정 필요'


def _build_drawing_turn(
    drawing_status: str,
    has_assignee: bool,
    can_transfer: bool,
    can_confirm_receipt: bool,
    file_count: int,
    transfer_round: int,
    gated: bool = False,
    handover: str = '',
) -> dict[str, str]:
    """Build order-level turn ribbon copy for the mobile handoff UI.

    ``handover`` = 생산 넘김 배지 값(``handover_badge_fields`` 의 ``'waiting'``/``'ready'``). 영업이 고객컨펌을 마쳐
    CONFIRMED 가 돼도 단계가 아직 고객컨펌이라 도면팀이 최종 도면을 올리고 생산으로 넘길 차례다 — '완료'가 아니다.
    생산으로 넘어간 뒤(배지가 없을 때)에만 '완료'. 도면팀(전달 권한자)이 보면 내 차례(mine) 톤.

    ``gated`` = 반영 체크가 남아 수정본 전달이 막힌 상태(``transfer_gated_by_revision_checklist``).
    그때는 전달 권한이 있어도 지금 누를 수 있는 일이 아니므로 '내 차례' 색을 쓰지 않는다(원장 M14-b).
    라벨은 보는 사람 기준이다 — 전달 권한자에게는 할 일("수정요청 반영 체크 필요"), 그 밖의 사람(영업 등)
    에게는 움직일 주체("도면팀 반영 체크 대기"). 목록 카드와 상세 리본이 이 함수 하나를 함께 쓴다.
    """
    status = (drawing_status or 'PENDING').upper()
    if gated:
        return {
            'label': '수정요청 반영 체크 필요' if can_transfer else '도면팀 반영 체크 대기',
            'sub': (f'도면팀 {transfer_round}차 전달' if transfer_round else '도면 전달 대기') + f' · 도면 {file_count}장',
            'tone': 'other',
        }
    label = _turn_label(status, handover, has_assignee)
    awaiting_handover = status == 'CONFIRMED' and handover in ('waiting', 'ready')
    is_mine = (
        (status == 'TRANSFERRED' and can_confirm_receipt)
        or (status in ('PENDING', 'IN_PROGRESS', 'RETURNED') and can_transfer)
        or (awaiting_handover and can_transfer)
    )
    if status == 'CONFIRMED' and not awaiting_handover:
        tone = 'done'
    else:
        tone = 'mine' if is_mine else 'other'
    round_text = f'도면팀 {transfer_round}차 전달' if transfer_round else '도면 전달 대기'
    return {
        'label': label,
        'sub': f'{round_text} · 도면 {file_count}장',
        'tone': tone,
    }
