"""생산 자재 목록 관리 화면 — ``GET /erp/production/materials`` (설계서 2026-12-17-production-materials §6 · §11 D).

공장 태블릿 "+ 자재 추가" 에서 고르는 자재 목록(1 · 2공장 공용)을 미리 만들어 두는 곳이다. 시안 탭 ④.
데이터는 화면이 API(``foms/api/production/materials.py``)로 읽고 쓴다 — 이 라우트는 겉틀 · 권한 · 스위치만 맡는다.

* 스위치 ``FOMS_PRODUCTION_MATERIALS`` 가 꺼져 있으면 404(화면 · API 가 같이 없는 것처럼).
* 보는 사람 = 생산 첫 화면을 볼 수 있는 사람(:func:`can_view_production_home`, 협력사 · 프리랜서 제외).
* 고치는 사람 = 관리자 + 생산팀(:func:`can_write_production`). 나머지는 보기만 — 입력 · 단추를 그리지 않는다.

``/erp/production/materials/stats`` 는 자재 통계(§7, 시안 탭 ③) — 보기만 한다.

``blueprint.py`` 의 Blueprint(``erp_production_page``)에 라우트만 더한다 — ``foms/web/production/__init__.py`` 가 import.
"""

from __future__ import annotations

from flask import abort, g, render_template

from foms.services.production import materials
from foms.services.production.home_access import can_view_production_home
from foms.services.production.materials_stats import presets
from foms.services.production.write_access import can_write_production
from foms.web.auth import login_required
from foms.web.production.blueprint import bind_production_lang, erp_production_page_bp


@erp_production_page_bp.route('/production/materials')
@login_required
def erp_production_materials():
    """자재 목록 관리 — 새 자재 넣기 · 목록 표(순서 · 종류 · 단위 · 모델 번호 · 늘 보이기 · 쓰기) · 공장에서 직접 적은 자재."""
    if not materials.enabled():
        abort(404)
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    bind_production_lang(user)
    return render_template(
        'production/materials.html',
        can_edit=bool(can_write_production(user)),
        categories=list(materials.CATEGORIES),
        units=list(materials.UNITS),
    )


@erp_production_page_bp.route('/production/materials/stats')
@login_required
def erp_production_materials_stats():
    """자재 통계(설계서 §7, 시안 탭 ③) — 보기만. 숫자는 화면이 ``GET /api/production/materials/stats`` 로 읽는다."""
    if not materials.enabled():
        abort(404)
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    bind_production_lang(user)
    return render_template('production/materials_stats.html', presets=presets())
