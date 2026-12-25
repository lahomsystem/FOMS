"""지도 화면의 주소."""

from flask import render_template

from foms.core.auth import login_required
from foms.services.common.geocode_config import KAKAO_JS_API_KEY


@login_required
def map_view():
    """지도 보기 페이지.

    EPT-B5: standalone full document — this route does not call
    ``apply_erp_shell_fragment_headers``; shell tab fetch / FRAGMENT_READY does not
    target ``/map_view``.
    """
    # 카카오 지도 클라이언트 렌더용 JS 키(SSOT: geocode_config) — 템플릿 data 속성 주입.
    return render_template('measurement/map_view.html', kakao_js_key=KAKAO_JS_API_KEY)


NEW_VIEWS = {"erp_map.map_view": map_view}
