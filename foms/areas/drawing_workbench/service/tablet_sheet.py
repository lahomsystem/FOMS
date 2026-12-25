"""태블릿 옆 창의 규칙."""

from typing import Any

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.fix import unhandled_requests
from foms.areas.drawing_base.service.transfer import (
    is_drawing_hotfix_stage,
    materialize_pending_snapshot,
    materialize_transfer_attachments,
    order_by_wizard_sheets,
    replace_same_sheet_files,
)
from foms.areas.drawing_base.service.turn import _resolve_construction_date_display
from foms.areas.drawing_fix.service.transfer import FACTORY_REQUEST_OPEN, MESSAGES, can_send_drawing
from foms.areas.drawing_handoff.service.transfer_plan import (
    changed_line,
    changed_numbers,
    pending_send_mode,
    plan_transfer_files,
)
from foms.areas.drawing_wizard.service.defaults import build_wizard_defaults
from foms.areas.drawing_wizard.service.pending_versions import _pending_list
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import has_pending_unchecked_drawing_revision_requests
from foms.services.files.list_thumb import list_thumb_url
from foms.services.shipment.orderer_logos import LOGO_KEY_PREFIX
from foms.services.shipment.orderer_logos import load_entries as load_logo_entries
from models import Order


def _logo_label(logo: str, db: Any) -> str:
    """태블릿 시트 자동 채움 칸의 로고 표기 — 협력사 · 등록 발주사는 사람이 읽는 이름으로."""
    if logo.startswith(LOGO_KEY_PREFIX):
        entry = next((e for e in load_logo_entries(db) if LOGO_KEY_PREFIX + e['id'] == logo), None)
        return (entry or {}).get('name') or '-'
    return {'partner': '협력사', 'none': '-'}.get(logo, logo.upper() or '-')


def _to_month_day(normalized_dates: str) -> str:
    """정규화된 'YYYY-MM-DD[, ...]' 문자열을 'M/D[, ...]' 표기로 변환한다(파싱 실패분 제외)."""
    out: list[str] = []
    for raw in (normalized_dates or '').split(','):
        parts = raw.strip().split('-')
        if len(parts) == 3:
            try:
                out.append(f"{int(parts[1])}/{int(parts[2])}")
            except (TypeError, ValueError):
                continue
    return ', '.join(out)


SHEET_TRANSFER_BLOCKED_TEXT = '작업실에서 반영 체크/교체할 도면을 고른 뒤 전달하세요.'


def _sheet_transfer_block_reason(sd: dict) -> str:
    """'시트 전달'(transfer-pending, 교체 대상 없이 APPEND)이 서버에서 400 이 될 상태면 이유를 돌려준다.

    작업실 상세와 같은 판정이다: RETURNED 에서 반영 체크 안 된 수정요청이 남았거나
    (``perform_drawing_transfer`` 반영 체크 게이트), RETURNED 이고 현재본이 2장 이상이면 교체할 도면
    번호가 필요하다(같은 함수의 "교체할 도면 번호" 400). 시트에는 교체 대상을 고르는 칸이 없다.

    Returns:
        막히면 안내 문구, 아니면 빈 문자열.
    """
    drawing_status = ((sd.get('drawing') or {}).get('status') or sd.get('drawing_status') or 'PENDING').upper()
    if drawing_status != 'RETURNED':
        return ''
    current_files = sd.get('drawing_current_files')
    if has_pending_unchecked_drawing_revision_requests(sd) or (
        isinstance(current_files, list) and len(current_files) > 1
    ):
        return SHEET_TRANSFER_BLOCKED_TEXT
    return ''


def _hotfix_sheet_view(order: Order, sd: dict) -> dict:
    """생산 · 시공 단계 '시트 전달'(transfer-pending — 대기 시트 전부, 방식 없음)을 서버 전달과 같은 함수로 미리 본다.

    막는 까닭(서버 전달과 같은 차례) = [반영 완료] · [요청 반려] 안 된 공장 요청(``FACTORY_REQUEST_OPEN`` 글) → 반영 안 한 영업
    요청(지금 글) → 자리 계산 거절(지금 글). '바뀐 도면' 줄 = ``plan_transfer_files`` → ``changed_numbers`` → ``changed_line``(작업실 · 마법사와 같은 계산).

    Returns:
        ``{reason, changed_line, sheet_ids, mode}`` — ``sheet_ids`` · ``mode`` 는 화면이 보내기 전 확인에 싣는 대기 시트.
    """
    pending = materialize_pending_snapshot(order)
    files = [{'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or ''} for p in pending]
    new_files = order_by_wizard_sheets(materialize_transfer_attachments(order.id, files), sd)
    old_files = list(sd.get('drawing_current_files') or [])
    status = effective_drawing_status(sd, default='PENDING')
    mode = pending_send_mode('', status)
    plan = plan_transfer_files(old_files, new_files, sd, drawing_status=status, hotfix=True, mode=mode, replace_target_keys=[],
                               is_retransfer=False, picks={})
    if unhandled_requests(sd):
        reason = MESSAGES[FACTORY_REQUEST_OPEN]
    elif status == 'RETURNED' and has_pending_unchecked_drawing_revision_requests(sd):
        reason = SHEET_TRANSFER_BLOCKED_TEXT
    else:
        reason = SHEET_TRANSFER_BLOCKED_TEXT if new_files and plan.error else ''
    changed = '' if plan.error else changed_line(changed_numbers(old_files, plan.updated_files, plan.pairs))
    return {'reason': reason, 'changed_line': changed, 'sheet_ids': [p['sheet_id'] for p in pending], 'mode': mode}


def _sheet_transfer_replaced_count(sd: dict) -> int:
    """'시트 전달'로 새 판이 들어와 바뀔 옛 도면 장수(없으면 0) — 시트에 미리 적어 보인다.

    같은 시트의 옛 판만 바뀐다(replace_same_sheet_files). 영업 고객컨펌 전(TRANSFERRED)도 같다
    (``pending_send_mode``, 전에는 전체 교체라 다른 시트 도면이 모두 빠졌다).
    """
    current_files = sd.get('drawing_current_files')
    current_files = current_files if isinstance(current_files, list) else []
    dw = sd.get('drawing_wizard')
    pending = dw.get('pending') if isinstance(dw, dict) else None
    pending_files = [
        {'key': (entry or {}).get('key'), 'sheet_id': sheet_id}
        for sheet_id, entry in (pending.items() if isinstance(pending, dict) else [])
        if isinstance(entry, dict) and entry.get('key')
    ]
    if not pending_files or not current_files:
        return 0
    _base, _rest, replaced = replace_same_sheet_files(current_files, pending_files, sd)
    return len(replaced)


def _build_version_timeline(pending: list[dict], versions: list) -> list[dict]:
    """버전 이력 타임라인을 구성한다: 미전달 자동저장(최신) → 전달 스냅샷(최신 먼저).

    Args:
        pending: ``_pending_list`` 결과(자동 저장된 미전달 시트 PNG 목록).
        versions: ``drawing_wizard['versions']`` 전달할 때 남긴 판의 목록.

    Returns:
        타임라인 항목 dict 리스트 [{kind, label, sheet_name, at, by}].
    """
    timeline: list[dict] = []
    for entry in pending:
        timeline.append({
            'kind': 'autosave',
            'label': '자동 저장 (미전달)',
            'sheet_name': entry.get('sheet_name') or '도면',
            'at': entry.get('at') or '',
            'by': '',
        })
    for ver in reversed(versions if isinstance(versions, list) else []):
        if not isinstance(ver, dict):
            continue
        timeline.append({
            'kind': 'snapshot',
            'label': f"전달 스냅샷 v{ver.get('v') or '?'}",
            'sheet_name': ver.get('sheet_name') or '도면',
            'at': ver.get('at') or '',
            'by': ver.get('by_name') or '',
        })
    return timeline


def sheet_strip_of(pending: list[dict[str, Any]]) -> list[dict[str, str]]:
    """자동 저장된 시트 그림을 옆 창의 작은 그림 줄로 만든다.

    칸에는 320px 작은 그림을, 눌러 크게 볼 때는 원본을 쓴다. 두 주소를 하나로 합치면 크게 볼 때 흐린 그림이 뜬다.
    """
    strip = []
    for entry in pending:
        view_url = f"/api/files/view/{entry['key']}"
        strip.append({
            'sheet_name': entry.get('sheet_name') or '도면',
            'thumb_url': list_thumb_url(entry['key']) or view_url,
            'view_url': view_url,
            'at': entry.get('at') or '',
        })
    return strip


def autofill_of(db: Any, order: Order, sd: dict[str, Any], user: Any) -> dict[str, str]:
    """'자동 채움' 칸의 시공일 · 자수 · 로고."""
    defaults = build_wizard_defaults(order, sd, user)
    return {
        'construction_date': defaults.get('construction_date') or '-',
        'spec_w300': defaults.get('spec_w300') or '-',
        'logo': _logo_label(defaults.get('logo') or '', db),
    }


def transfer_fields(order: Order, sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """'시트 전달' 단추를 보일지, 왜 막혔는지. 서버가 전달할 때 쓰는 권한 · 판정과 같은 함수를 쓴다.

    생산 · 시공 단계는 메모 꼭 적기 · 바뀐 도면 · 보내기 전 확인을 거치므로 ``fix`` 에 그 값을 따로 담는다.
    """
    can_transfer = can_send_drawing(user, order)
    fix = _hotfix_sheet_view(order, sd) if (can_transfer and is_drawing_hotfix_stage(order)) else None
    # 담당이 아닌 도면팀에게는 단추 대신 까닭 한 줄을 보인다.
    assignee_only = bool(
        user
        and not can_transfer
        and user.role != 'ADMIN'
        and (getattr(user, 'team', None) or '').strip() == 'DRAWING'
    )
    return {
        'can_transfer': can_transfer,
        'show_transfer_assignee_only_hint': assignee_only,
        'transfer_block_reason': fix['reason'] if fix else _sheet_transfer_block_reason(sd),
        'fix': fix,
        'transfer_replaced_count': _sheet_transfer_replaced_count(sd),
    }


def tablet_sheet_fields(db: Any, order: Order, user: Any) -> dict[str, Any]:
    """옆 창 템플릿에 넘길 값. 화면 주소 둘은 부르는 쪽이 더한다."""
    sd = _ensure_dict(order.structured_data)
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    construction_md = _to_month_day(_resolve_construction_date_display(order, sd))

    wizard = sd.get('drawing_wizard') if isinstance(sd.get('drawing_wizard'), dict) else {}
    sheets = wizard.get('sheets') if isinstance(wizard.get('sheets'), list) else []
    pending = _pending_list(sd)
    versions = wizard.get('versions') if isinstance(wizard.get('versions'), list) else []
    sheet_strip = sheet_strip_of(pending)
    return {
        'customer_name': customer_name,
        'construction_md': construction_md,
        'sheet_count': len(sheets) or len(sheet_strip),
        'sheet_strip': sheet_strip,
        'autofill': autofill_of(db, order, sd, user),
        'timeline': _build_version_timeline(pending, versions),
        'has_pending': bool(pending),
        **transfer_fields(order, sd, user),
    }
