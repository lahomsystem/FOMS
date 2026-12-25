"""도면 전달의 규칙."""

from foms.services.common.table_version_counter import mark_tables_dirty
from foms.services.orders.team_labels import team_label
from foms.services.orders.upload_ticket import _file_type as attachment_file_type
from models import OrderAttachment


def _transfer_target_info(target_team, target_manager_name, target_role) -> str:
    """도면 전달 완료 안내 글의 "[…]에 알림이 전송되었습니다" 칸 — 알림 줄의 받는 쪽과 같게 적는다.

    CS 팀이면 팀 이름, 이름만 있으면 "영업팀 - 이름", 영업팀 전체에 이름을 더한 알림(직접 등록 프리랜서 — 2026-12-02 사장님 답 186)이면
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
    아무 표시가 없어 공장이 옛 도면으로 일했다(2026-10-02 주문 5407). 주문 화면의 발주 PUSH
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


def _register_transfer_drawing_files(db, s_data, order_id, actor_uid, *, new_files, old_files, updated_files, now_str):
    """새 도면 파일을 도면 목록 · 주문 첨부 행에 등록한다(``s_data`` 를 제자리에서 고친다)."""
    if new_files:
        s_data['drawing_current_files'] = updated_files
        _mark_order_push_stale(s_data, old_files, updated_files, now_str)
        new_keys = [((f or {}).get('key') or '').strip() for f in new_files]
        new_keys = [k for k in new_keys if k]
        if new_keys:
            # HB-S1: query-level update() 는 ORM 세션 훅이 못 본다 — 커밋 시점
            # 테이블 버전 카운터 증가 대상으로 직접 등재한다.
            mark_tables_dirty(db, 'order_attachments')
            db.query(OrderAttachment).filter(
                OrderAttachment.order_id == order_id,
                OrderAttachment.storage_key.in_(new_keys)
            ).update(
                {OrderAttachment.category: 'drawing'},
                synchronize_session=False
            )

            # 위 UPDATE 는 **이미 있는 행**의 category 만 바꾼다. 도면 마법사 산출물
            # (``orders/<id>/drawing_wizard/exports/``)은 첨부 행 자체가 없어(저장/전달 분리
            # dc81a5658) 대상 0건으로 조용히 지나갔고, 주문 '도면' 탭(정본 =
            # OrderAttachment category='drawing', foms/api/files/order_routes.py)은 전달·수령확정
            # 뒤에도 영구 공백이었다. 전달은 도면이 그 정본에 등록되는 유일한 시점이므로
            # 여기서 행 없는 key 를 만든다(고객컨펌 완료는 파일을 지우지 않고 이 전달이 계산한
            # drawing_current_files 를 그대로 확정한다 — 2026-09-29).
            existing_keys = {
                row[0] for row in db.query(OrderAttachment.storage_key).filter(
                    OrderAttachment.order_id == order_id,
                    OrderAttachment.storage_key.in_(new_keys),
                ).all()
            }
            for nf in new_files:
                nf_key = ((nf or {}).get('key') or '').strip()
                if not nf_key or nf_key in existing_keys:
                    continue
                nf_name = (((nf or {}).get('filename') or '').strip()
                           or nf_key.rsplit('/', 1)[-1])
                db.add(OrderAttachment(
                    order_id=order_id,
                    filename=nf_name[:255],
                    file_type=attachment_file_type(nf_name),
                    category='drawing',
                    storage_key=nf_key,
                    file_size=0,
                    user_id=actor_uid,
                ))
                existing_keys.add(nf_key)
