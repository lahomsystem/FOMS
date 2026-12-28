"""자재 목록 관리 화면과 자재 통계 화면."""

from __future__ import annotations

from flask import abort, g, render_template

from foms.areas.production_base.service import materials
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.screen_lang import bind_production_lang
from foms.areas.production_base.service.write_access import can_write_production
from foms.areas.production_materials.service.materials_stats import presets
from foms.core.auth import login_required


@login_required
def erp_production_materials():
    """자재 목록 관리 — 새 자재 넣기 · 목록 표(순서 · 종류 · 단위 · 모델 번호 · 늘 보이기 · 쓰기) · 공장에서 직접 적은 자재."""
    if not materials.enabled():
        abort(404)
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    bind_production_lang(g, user)
    return render_template(
        'production_materials/materials.html',
        can_edit=bool(can_write_production(user)),
        categories=list(materials.CATEGORIES),
        units=list(materials.UNITS),
    )


@login_required
def erp_production_materials_stats():
    """자재 통계 — 보기만. 숫자는 화면이 ``GET /api/production/materials/stats`` 로 읽는다."""
    if not materials.enabled():
        abort(404)
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    bind_production_lang(g, user)
    return render_template('production_materials/materials_stats.html', presets=presets())


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_production_page.erp_production_materials": erp_production_materials,
    "erp_production_page.erp_production_materials_stats": erp_production_materials_stats,
}
