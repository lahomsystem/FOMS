"""도면 마법사 화면의 주소."""

from typing import Any

from flask import flash, g, redirect, render_template, request, url_for

from foms.areas.drawing_as.service.drawing_views import wizard_config_view
from foms.areas.drawing_fix.service.factory_view import wizard_factory_view
from foms.areas.drawing_wizard.service.page import _save_send_config
from foms.areas.drawing_wizard.service.part_memory import load_policy as load_part_memory_policy
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.orders.state_axes import read_main_stage
from models import Order

_WIZARD_UIS = ('v1', 'v2')
_WIZARD_UI_COOKIE = 'dws_ui'


def _wizard_ui() -> str:
    """화면 갈래 — ``?ui=v1|v2`` 가 먼저, 없으면 쿠키 ``dws_ui``(wizard-ui-switch.js 가 기억), 없으면 v1.

    V2(칸 자동 배치 화면)는 같은 도면 데이터를 다른 화면으로 보여 준다(설계서
    ``docs/plans/2026-10-26-drawing-wizard-v2-spec.md``) — 저장·권한은 갈래와 무관하다.
    """
    for raw in (request.args.get('ui'), request.cookies.get(_WIZARD_UI_COOKIE)):
        if raw in _WIZARD_UIS:
            return raw
    return 'v1'


@login_required
def erp_drawing_workbench_wizard(order_id: int) -> Any:
    """도면 마법사 에디터 페이지(데스크톱 전용). 주문 로드→404 리다이렉트→렌더."""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    order = db.query(Order).filter(
        Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)
    ).first()
    if not order:
        flash('주문을 찾을 수 없습니다.', 'warning')
        return redirect(url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard'))

    sd = _ensure_dict(order.structured_data)
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    can_save = bool(
        current_user
        and (current_user.role == 'ADMIN' or is_drawing_workbench_participant(current_user, order))
    )
    wizard_ui = _wizard_ui()
    save_send = _save_send_config(current_user, order)
    # 그림 종류 기억(실시간 학습) 켜고 끄기 — 문턱은 서버가 판정한다(설계서 2026-10-26-drawing-part-memory-spec §3.7).
    memory = load_part_memory_policy(db)
    wizard_config = {'order_id': order.id, 'can_save': can_save, 'ui': wizard_ui,
                     'part_memory': {k: bool(memory[k]) for k in ('store', 'follow', 'spread')},
                     'save_send': save_send,
                     # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §4.3) — 아니면 None.
                     'as_drawing': wizard_config_view(order, sd),
                     # 장의 공장(설계서 2026-11-23 §8-5) — 2공장 시트가 없고 고를 수도 없으면 None(화면 그대로).
                     'factory': wizard_factory_view(sd, can_set=save_send['can_set_factory'], stage=read_main_stage(order))}
    return render_template(
        'drawing/wizard.html',
        order=order,
        customer_name=customer_name,
        can_save=can_save,
        wizard_config=wizard_config,
        wizard_ui=wizard_ui,
    )
