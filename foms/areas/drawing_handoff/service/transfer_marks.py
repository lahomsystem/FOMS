"""도면 전달의 규칙."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.drawing_handoff.queries.transfer import add_drawing_attachments
from foms.services.orders.team_labels import team_label


def _transfer_target_info(target_team, target_manager_name, target_role) -> str:
    """도면 전달 완료 안내 글의 "[…]에 알림이 전송되었습니다" 칸 — 알림 줄의 받는 쪽과 같게 적는다.

    CS 팀이면 팀 이름, 이름만 있으면 "영업팀 - 이름", 영업팀 전체에 이름을 더한 알림(직접 등록 프리랜서)이면
    "영업팀 전체 · 이름", 이름이 없으면 "관리자" · "영업팀". 관리자를 더한 알림('양산' 주문)은 뒤에 " · 관리자".

    Args:
        target_team: 알림 줄 ``target_team``.
        target_manager_name: 알림 줄 ``target_manager_name``.
        target_role: 알림 줄 ``target_role``.

    Returns:
        괄호 안에 넣을 글.
    """
    if target_team == 'CS':
        info = team_label(target_team)
    elif target_manager_name:
        info = f"영업팀 전체 · {target_manager_name}" if target_team == 'SALES' else f"영업팀 - {target_manager_name}"
    else:
        info = "관리자" if target_role else "영업팀"
    if target_role and target_manager_name:
        info += " · 관리자"
    return info


#: 발주 PUSH 이력(``channeltalk_push_drawing``)에 남기는 "그 뒤 도면이 바뀜" 시각 필드.
#: 다음 발주 PUSH 가 이력 dict 를 새로 만들므로 다시 보내면 저절로 사라진다.
ORDER_PUSH_STALE_FIELD = 'stale_drawing_at'


def _mark_order_push_stale(s_data, old_files, updated_files, now_str):
    """발주 PUSH 뒤에 현재 도면 목록이 바뀌었으면 PUSH 이력에 바뀐 시각을 남긴다.

    발주 PUSH 는 그때의 도면 첨부를 공장 방에 보낸다. 그 뒤 재전달로 목록이 바뀌어도
    아무 표시가 없어 공장이 옛 도면으로 일했다. 주문 화면의 발주 PUSH
    흔적 칩이 이 필드를 읽어 "도면 바뀜 — 다시 보내기"를 띄운다.
    """
    push = s_data.get('channeltalk_push_drawing')
    if not isinstance(push, dict) or not push.get('pushed'):
        return
    old_keys = [((f or {}).get('key') or '').strip() for f in old_files]
    new_keys = [((f or {}).get('key') or '').strip() for f in updated_files]
    if old_keys == new_keys:
        return
    marked = dict(push)
    marked[ORDER_PUSH_STALE_FIELD] = now_str
    s_data['channeltalk_push_drawing'] = marked


def _register_transfer_drawing_files(
    db: Session, s_data: dict[str, Any], order_id: int, actor_uid: int | None, *, new_files: list[dict[str, Any]],
    old_files: list[Any], updated_files: list[dict[str, Any]], now_str: str,
) -> None:
    """새 도면을 주문의 도면 목록과 첨부에 올린다. 새 파일이 없으면 아무것도 하지 않는다. ``s_data`` 를 그 자리에서 고친다."""
    if not new_files:
        return
    s_data['drawing_current_files'] = updated_files
    _mark_order_push_stale(s_data, old_files, updated_files, now_str)
    add_drawing_attachments(db, order_id, actor_uid, new_files)
