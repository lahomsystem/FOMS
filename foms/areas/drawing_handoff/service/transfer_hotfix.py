"""도면 전달의 규칙."""

from datetime import datetime

from foms.areas.drawing_base.service.confirm_cleanup import finalize_drawing_files_on_confirm
from foms.areas.drawing_handoff.service.transfer_plan import changed_detail
from foms.services.error_logging import log_handled_exception
from foms.services.notifications import remake_notice
from foms.services.orders import remake_state

#: 생산·시공 단계 바로 반영 때 고객컨펌 완료 이력에 남기는 표시·메모 — 영업이 누른 확정과 갈라 읽는다.
DRAWING_HOTFIX_AUTO_CONFIRM = 'DRAWING_HOTFIX'
DRAWING_HOTFIX_CONFIRM_NOTE = '생산·시공 단계 — 도면팀 바로 반영(영업 확인 생략)'


def _apply_hotfix_confirm(s_data, *, now_str, user_id, user_name):
    """생산·시공 단계 전달을 바로 최종 도면으로 만든다(영업 고객컨펌 완료 생략, 2026-10-27 결정).

    전달 이력 끝 ``TRANSFER``(hotfix) 뒤에 ``CONFIRM_RECEIPT``(auto_confirm)를 붙이고 도면 상태를
    ``CONFIRMED`` 로 둔다 — 고객컨펌 완료 라우트(``erp_orders_draftsman``)와 같은 흔적이라 생산
    도면 게이트·확정본 목록·옛 도면 빼기가 그대로 읽는다. 단계는 건드리지 않는다.
    ``TRANSFERRED`` 를 거치지 않으므로 [전달 취소] 대상이 아니다.
    """
    final_files, _deleted = finalize_drawing_files_on_confirm(None, 0, s_data)
    history = list(s_data.get('drawing_transfer_history') or [])
    history.append({
        'action': 'CONFIRM_RECEIPT',
        'at': now_str,
        'by_user_id': user_id,
        'by_user_name': user_name,
        'note': DRAWING_HOTFIX_CONFIRM_NOTE,
        'auto_confirm': DRAWING_HOTFIX_AUTO_CONFIRM,
        'files': final_files,
        'files_count': len(final_files),
    })
    s_data['drawing_transfer_history'] = history
    s_data['drawing_status'] = 'CONFIRMED'
    s_data['drawing_confirmed_at'] = datetime.now().isoformat()
    s_data['drawing_confirmed_by'] = user_name


def _hotfix_production_detail(current_user, user_name, *, answered_revision, changed=None, note=''):
    """생산 변경 알림 본문 — 도면팀이 스스로 고친 것과 영업 수정 요청에 답한 것을 가른다.

    뒤에 바뀐 도면 번호 · 메모를 붙인다(설계서 2026-11-25 §6 — "도면 2 바뀜 · 메모: …", 없으면 지금 글 그대로).
    """
    team = (getattr(current_user, 'team', None) or '').strip().upper()
    who = f"{'도면팀 ' if team == 'DRAWING' else ''}{user_name} 님이"
    how = f"영업 수정 요청을 {who} 반영해" if answered_revision else f"{who} 고쳐"
    detail = changed_detail(changed, note)
    return f"{how} 바로 최종 도면이 됐습니다. 새 도면으로 만들어 주세요" + (f". {detail}" if detail else "")


def _notify_remake_to_factory(db, order, actor_user_id):
    """고친 장 전달로 재시공이 공장으로 넘어가면 반장 ERP 알림 한 번(설계서 2026-12-16-remake-one-item §4).

    커밋 뒤에 부른다 — 알림이 실패해도 전달 쓰기는 그대로다(notify 가 예외를 삼키고, 여기서도 한 번 더 막는다).
    """
    try:
        cycle = remake_state.current_cycle(order.structured_data) or {}
        names = [str(i.get('name') or '') for i in (cycle.get('items') or []) if isinstance(i, dict)]
        remake_notice.notify(db, order, remake_notice.TYPE_TO_FACTORY, no=int(cycle.get('no') or 0),
                             items=names, actor_user_id=actor_user_id)
    except Exception:  # noqa: BLE001 - 알림 실패는 도면 전달과 무관
        log_handled_exception("remake to-factory notice after drawing transfer")
