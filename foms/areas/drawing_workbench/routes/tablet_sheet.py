"""태블릿 옆 창의 주소."""

from typing import Any

from flask import g, render_template, url_for

from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_base.service.turn import _resolve_construction_date_display
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.areas.drawing_wizard.service.defaults import build_wizard_defaults
from foms.areas.drawing_wizard.service.pending_versions import _pending_list
from foms.areas.drawing_workbench.service.tablet_sheet import (
    _build_version_timeline,
    _hotfix_sheet_view,
    _logo_label,
    _sheet_transfer_block_reason,
    _sheet_transfer_replaced_count,
    _to_month_day,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.files.list_thumb import list_thumb_url
from models import Order


@login_required
def erp_drawing_workbench_tablet_sheet(order_id: int) -> Any:
    """도면 관리 시트 fragment(태블릿 사이드 시트용, HTML). 로그인 필수.

    카드 탭 → 사이드 시트가 이 fragment 를 fetch 로 로드한다. 마법사 상태·자동채움·
    버전 이력을 읽기 전용으로 렌더하고, m-foot 에 '시트 전달'(전달 대기 → transfer-pending)과
    '마법사 열기 ↗'(마법사 전체화면) 액션 링크를 노출한다.
    """
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    order = db.query(Order).filter(
        Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)
    ).first()

    if not order:
        return render_template('drawing/partials/tablet_sheet_body.html', sheet_not_found=True, order_id=order_id)

    sd = _ensure_dict(order.structured_data)
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    construction_md = _to_month_day(_resolve_construction_date_display(order, sd))

    wizard = sd.get('drawing_wizard') if isinstance(sd.get('drawing_wizard'), dict) else {}
    sheets = wizard.get('sheets') if isinstance(wizard.get('sheets'), list) else []
    pending = _pending_list(sd)
    versions = wizard.get('versions') if isinstance(wizard.get('versions'), list) else []
    # 썸네일 스트립: 자동 저장된 시트 PNG. 신규 쿼리 없음(이미 로드된 sd).
    # 120x84 칸 ``<img src>`` = 320px 작은 그림 길(``thumb_url``, SPEC 2026-11-19), 눌러 크게 보기
    # (``data-view-url`` → GlobalImageViewer) = 원본(``view_url``). 둘을 한 값으로 쓰면 뷰어가 320px 를 띄운다.
    sheet_strip = []
    for entry in pending:
        view_url = f"/api/files/view/{entry['key']}"
        sheet_strip.append({
            'sheet_name': entry.get('sheet_name') or '도면',
            'thumb_url': list_thumb_url(entry['key']) or view_url,
            'view_url': view_url,
            'at': entry.get('at') or '',
        })
    sheet_count = len(sheets) or len(sheet_strip)

    defaults = build_wizard_defaults(order, sd, current_user)
    autofill = {
        'construction_date': defaults.get('construction_date') or '-',
        'spec_w300': defaults.get('spec_w300') or '-',
        # PARTNER-03: 협력사 주문은 'PARTNER'/'NONE' 대신 사람이 읽는 말로.
        'logo': _logo_label(defaults.get('logo') or '', db),
    }

    # '시트 전달'(마법사 transfer-pending → perform_drawing_transfer)은 서버 전달 권한과 같은
    # 술어를 쓴다(관리자 · 지정 도면 담당, M14-a 화면 == 서버 — 생산·시공 단계는 도면팀 누구나, 설계서 2026-11-25 §4-1).
    # 담당 아닌 도면팀은 이유 한 줄.
    can_transfer = can_send_drawing(current_user, order)  # 고객컨펌 단계 최종 도면도 도면팀 누구나(12-20)
    # 생산·시공 단계는 메모 꼭 적기 · '바뀐 도면' 줄 · 보내기 전 확인을 거친다(D2 · M) — 막는 까닭도 서버 전달과 같은 판정.
    fix = _hotfix_sheet_view(order, sd) if (can_transfer and is_drawing_hotfix_stage(order)) else None
    show_transfer_assignee_only_hint = bool(
        current_user
        and not can_transfer
        and current_user.role != 'ADMIN'
        and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING'
    )

    return render_template(
        'drawing/partials/tablet_sheet_body.html',
        sheet_not_found=False,
        order_id=order.id,
        customer_name=customer_name,
        construction_md=construction_md,
        sheet_count=sheet_count,
        sheet_strip=sheet_strip,
        autofill=autofill,
        timeline=_build_version_timeline(pending, versions),
        has_pending=bool(pending),
        can_transfer=can_transfer,
        show_transfer_assignee_only_hint=show_transfer_assignee_only_hint,
        transfer_block_reason=fix['reason'] if fix else _sheet_transfer_block_reason(sd),
        fix=fix,
        transfer_replaced_count=_sheet_transfer_replaced_count(sd),
        wizard_url=url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=order.id),
        detail_url=url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id) + '?tab=timeline',
    )
