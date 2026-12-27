"""영업 택배의 배정 · 전달 · 택배 전환을 주문 문서에 적는다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Dict, NamedTuple, Optional

from foms.areas.as_visits.service.log import append_system_log
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders import sales_delivery_link as sdl

_NO_LINK_TEXT = "배정된 실측 일정이 없습니다."


class _Values(NamedTuple):
    """액션이 문서에 적을 값."""

    ref_order_id: Optional[int]
    ref_date: Optional[str]
    ref_manager: Optional[str]
    ref_current_date: Optional[str]
    user_id: Optional[int]
    user_name: str
    carrier: Optional[str]
    tracking_no: Optional[str]


def _reassign(sd: Dict[str, Any], values: _Values) -> bool:
    """실측 일정을 새로 걸거나 다른 일정으로 바꾼다."""
    sdl.write_link(sd, ref_order_id=values.ref_order_id, ref_date=values.ref_date, ref_manager=values.ref_manager,
                   actor_user_id=values.user_id, actor_name=values.user_name, now=now_utc_naive())
    return False


def _assign(sd: Dict[str, Any], values: _Values) -> bool:
    """실측 일정을 걸고 타임라인에 남긴다."""
    _reassign(sd, values)
    append_system_log(sd, text=f"전달 배정: 실측 주문 #{values.ref_order_id} ({values.ref_date})")
    return False


def _ack(sd: Dict[str, Any], values: _Values) -> bool:
    """바뀐 실측일을 확인했다고 적는다."""
    if not sdl.ack_link(sd, values.ref_current_date):
        raise ValueError(_NO_LINK_TEXT)
    return False


def _unassign(sd: Dict[str, Any], _values: _Values) -> bool:
    """배정을 푼다. 실제로 풀렸을 때만 타임라인에 남긴다."""
    cleared = sdl.clear_link(sd)
    if cleared:
        append_system_log(sd, text="전달 배정 해제")
    return cleared


def _deliver(sd: Dict[str, Any], values: _Values) -> bool:
    """전달을 마쳤다고 적는다. 이미 마친 건이면 타임라인에 또 남기지 않는다."""
    # read_link 는 문서 안의 dict 를 그대로 주므로, 고치기 전에 상태 글자만 떠 둔다.
    before_status = (sdl.read_link(sd) or {}).get("status")
    if not sdl.mark_delivered(sd, at=now_utc_naive(), by=values.user_name):
        raise ValueError(_NO_LINK_TEXT)
    if before_status != sdl.STATUS_DELIVERED:
        append_system_log(sd, text="전달 완료")
    return False


def _undeliver(sd: Dict[str, Any], _values: _Values) -> bool:
    """전달 완료를 되돌린다."""
    if sdl.read_link(sd) is None:
        raise ValueError(_NO_LINK_TEXT)
    sdl.unmark_delivered(sd)
    return False


def _set_manager(sd: Dict[str, Any], values: _Values) -> bool:
    """전달 담당을 바꾼다. 실제로 바뀌었을 때만 타임라인에 남긴다."""
    changed, before = sdl.set_ref_manager(sd, values.ref_manager)
    if changed:
        append_system_log(sd, text=f"전달 담당 변경: {before or '미정'} → {values.ref_manager}")
    return False


def _parcel(sd: Dict[str, Any], values: _Values) -> bool:
    """택배로 바꾸고 배정을 푼다. 송장만 고친 때는 타임라인에 또 남기지 않는다."""
    had_link = sdl.read_link(sd) is not None
    was_parcel = sdl.read_method(sd) == sdl.METHOD_PARCEL
    sdl.set_method(sd, sdl.METHOD_PARCEL,
                   parcel={"carrier": values.carrier, "tracking_no": values.tracking_no},
                   actor_name=values.user_name, now=now_utc_naive())
    if not was_parcel:
        suffix = " ".join(text for text in (values.carrier, values.tracking_no) if text)
        append_system_log(sd, text=f"택배 전환: {suffix}" if suffix else "택배 전환")
    return had_link


def _cancel_parcel(sd: Dict[str, Any], _values: _Values) -> bool:
    """택배를 거두고 영업 전달로 되돌린다."""
    sdl.set_method(sd, sdl.METHOD_SALES)
    return False


#: 액션마다 문서를 고치는 함수. 배정이 풀렸으면 True 를 준다.
_CHANGES: Dict[str, Callable[[Dict[str, Any], _Values], bool]] = {
    "assign": _assign,
    "reassign": _reassign,
    "ack": _ack,
    "unassign": _unassign,
    "deliver": _deliver,
    "undeliver": _undeliver,
    "set_manager": _set_manager,
    "parcel": _parcel,
    "parcel_cancel": _cancel_parcel,
}


def _apply_sales_delivery(
    sd: Dict[str, Any], *, action: str, ref_order_id: Optional[int], ref_date: Optional[str],
    ref_manager: Optional[str], ref_current_date: Optional[str],
    user_id: Optional[int], user_name: str, carrier: Optional[str], tracking_no: Optional[str],
) -> Dict[str, Any]:
    """잠긴 주문 문서에 액션 하나를 적용한다.

    타임라인에는 배정 · 해제 · 전달 완료 · 택배 전환과 실제로 바뀐 담당만 남긴다. 확인이나 되돌리기까지
    남기면 볼 것이 묻힌다.

    Args:
        sd: 잠긴 주문 structured_data 사본.
        action: 9종 액션 중 하나.
        ref_order_id: 기준 실측 주문 id(assign/reassign 만).
        ref_date: 서버가 다시 읽은 실측일.
        ref_manager: 서버가 다시 읽은 담당자(set_manager 는 새 전달 담당).
        ref_current_date: ack 가 굳힐 현재 실측일.
        user_id: 저장하는 직원 번호.
        user_name: 저장하는 직원 이름.
        carrier: 택배사(parcel).
        tracking_no: 송장번호(parcel).

    Returns:
        ``{'link': 갱신된 링크 or None, 'cleared': bool}``.

    Raises:
        ValueError: 잠근 뒤 링크가 사라진 경우(경쟁) → 호출부에서 409.
    """
    values = _Values(ref_order_id, ref_date, ref_manager, ref_current_date, user_id, user_name, carrier, tracking_no)
    cleared = _CHANGES[action](sd, values)
    return {"link": sdl.read_link(sd), "cleared": cleared}
