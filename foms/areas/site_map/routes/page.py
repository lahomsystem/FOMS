"""지도 화면의 주소."""

from flask import render_template

from foms.core.auth import login_required
from foms.services.common.geocode_config import KAKAO_JS_API_KEY


@login_required
def map_view():
    """주문 위치 지도 화면. 새 창으로 여는 화면이라 셸의 화면 조각으로는 내주지 않는다."""
    return render_template('site_map/page.html', kakao_js_key=KAKAO_JS_API_KEY)


NEW_VIEWS = {"erp_map.map_view": map_view}
