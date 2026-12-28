"""도면 상세 화면의 카드: 제품 · 사진 · AS · 공장, 그리고 전달 · 확정 · 고객 보내기 창."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage, sends_only_other_sheets
from foms.areas.drawing_confirm.service.customer_send_view import build_customer_send_view
from foms.areas.drawing_confirm.service.partial_view import build_confirm_result_view, build_ok_scope
from foms.areas.drawing_confirm.service.remove_one import can_remove_drawing_before_confirm
from foms.areas.drawing_detail.queries.detail_page import load_common_measure_photos
from foms.areas.drawing_detail.service.detail_buttons import DetailButtons
from foms.areas.drawing_detail.service.detail_desk import DetailDesk
from foms.areas.drawing_fix.service.factory_view import pending_split_text, workbench_factory_view
from foms.areas.drawing_workbench.service.as_rows import build_as_drawing_detail, build_as_media
from foms.areas.drawing_workbench.service.board import remake_card_view
from foms.areas.drawing_workbench.service.display import build_stray_drawing_files
from foms.areas.drawing_workbench.service.production import fix_progress_view
from foms.services.erp_product_items import build_product_items_for_order
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_item_link import item_link_view


def card_context(desk: DetailDesk) -> dict[str, Any]:
    """제품 · 실측 사진 · 따로 올라온 파일 · AS 도면 · 장마다의 공장 · 공장 진행."""
    db, order, s_data, user = desk.db, desk.order, desk.s_data, desk.user
    product_items = build_product_items_for_order(db, order)
    common_measure_photos = load_common_measure_photos(db, order.id, product_items)
    as_drawing = build_as_drawing_detail(order, s_data, user)
    if as_drawing.get('show'):
        as_drawing['media'] = build_as_media(db, order.id, s_data)
    # 도면팀은 주문 고치기 화면을 못 열어, 도면 칸에 따로 올라온 파일을 여기서 지운다.
    stray_drawing_files = build_stray_drawing_files(db, order, s_data, user)
    # 2공장 장이 없고 고를 수도 없으면 None 이다.
    sheet_factory = workbench_factory_view(
        s_data, order_id=order.id, can_set=bool(user and can_set_sheet_factory(user)), stage=read_main_stage(order))
    return {
        'product_items': product_items,
        'measure_photos': [],  # 템플릿이 아직 읽는 이름이라 빈 채로 넘긴다.
        'common_measure_photos': common_measure_photos,
        'stray_drawing_files': stray_drawing_files,
        'sheet_factory': sheet_factory,
        'sheet_factory_send': pending_split_text(desk.pending, sheet_factory['by_sheet']) if sheet_factory else '',
        'fix_progress': fix_progress_view(db, order, s_data, user),
        'as_drawing': as_drawing,
    }


def send_context(desk: DetailDesk, buttons: DetailButtons) -> dict[str, Any]:
    """재시공 카드와 전달 · 확정 · 도면 빼기 · 고객 보내기 창에 쓰는 값."""
    order, s_data, user = desk.order, desk.s_data, desk.user
    remake = remake_card_view(desk.db, order, s_data, user)
    # 생산 · 시공 단계에서는 보내면 영업 확인 없이 바로 최종 도면이 된다.
    hotfix_stage = is_drawing_hotfix_stage(order)
    return {
        'remake': remake,
        'drawing_hotfix_stage': hotfix_stage,
        # 제품마다 시공일이 다르면 전달 창에서 어느 제품의 도면인지 묻는다.
        'item_link': item_link_view(order, s_data),
        'hotfix_factory_pick': hotfix_stage and can_set_sheet_factory(user),
        # 전달 대기 시트가 지금 최종 도면과 다른 시트면 '추가'를 먼저 골라 둔다.
        # '교체'가 골라져 있으면 다른 제품의 도면이 지워진다.
        'transfer_default_append': bool(
            hotfix_stage and desk.drawing_status in ('CONFIRMED', 'RETURNED')
            and sends_only_other_sheets(desk.drawing_files, desk.pending, s_data)
        ),
        'ok_scope': build_ok_scope(s_data),
        'confirm_result': build_confirm_result_view(s_data),
        'can_cancel_items': evaluate_policy(POLICY_REGISTRY['ITEM_CANCEL'], user).allowed if user else False,
        'can_remove_drawing_file': can_remove_drawing_before_confirm(user, order),
        'customer_send': _customer_send(desk, buttons),
    }


def _customer_send(desk: DetailDesk, buttons: DetailButtons) -> dict[str, Any]:
    """고객 보내기 창. 휴대폰에서 단추가 넘치는지 가리려고 도면 쪽 단추 수를 함께 넘긴다."""
    drawing_buttons = (bool(buttons.can_transfer or buttons.show_transfer_assignee_only_hint), bool(buttons.can_cancel_transfer))
    return build_customer_send_view(
        desk.db, desk.order, desk.s_data, desk.user, drawing_status=desk.drawing_status,
        sales_side=buttons.can_request_revision, can_confirm_receipt=buttons.can_confirm_receipt,
        can_cancel_revision=buttons.can_cancel_revision_request, is_admin=buttons.is_admin,
        is_drawing_participant=buttons.is_drawing_participant,
        drawing_mobile_buttons=sum(drawing_buttons),
    )
