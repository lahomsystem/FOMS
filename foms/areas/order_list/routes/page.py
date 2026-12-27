"""주문 목록 화면의 주소."""

from typing import Any

from flask import Response, current_app, flash, make_response, redirect, render_template, request, session, url_for

from foms.areas.order_list.service.listing import (
    PER_PAGE,
    empty_list_values,
    list_values,
    read_filter,
)
from foms.areas.order_rules.service.status_constants import STATUS
from foms.core.auth import get_request_user, login_required
from foms.core.db import get_db
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.gnav_contract import gnav_orders_layout_parent, wants_gnav_fragment
from foms.services.post_auth_navigation import (
    _is_production_home_user_id,
    production_home_url,
    redirect_to_authenticated_home,
    should_use_erp_mobile_home,
)
from foms.services.request_utils import get_search_query_arg


def _legacy_orders_list_redirect():
    """옛 주소 /orders/ 로 들어온 사람을 첫 화면으로 보낸다. PC 는 주문 목록, 휴대폰은 주문 현황이다."""
    return redirect_to_authenticated_home(request, **request.args)


@login_required
def orders_index_alias():
    """옛 주문 목록 주소. 그 사람의 첫 화면으로 보낸다."""
    return _legacy_orders_list_redirect()


@login_required
def index():
    """주문 목록 화면. 생산팀과 휴대폰은 저마다의 첫 화면으로 보낸다."""
    raw_user_id = session.get('user_id')
    user_id = int(raw_user_id) if raw_user_id is not None else None
    if _is_production_home_user_id(user_id):  # 생산팀은 휴대폰에서도 생산 첫 화면이라 먼저 본다
        return redirect(production_home_url(**request.args))
    if should_use_erp_mobile_home(user_id, request):
        return redirect(url_for('erp_dashboard.erp_dashboard', **request.args))
    try:
        db = get_db()
        wanted = read_filter(request.args, get_search_query_arg('search', 'q'), partner_filter_value(request))
        values = list_values(db, wanted)
        user = get_request_user(session['user_id']) if 'user_id' in session else None
        return _list_page(values, user)
    except UnicodeDecodeError as e:
        print(f"Index 페이지 로딩 중 인코딩 오류: {str(e)}")
        flash('데이터베이스 연결 중 인코딩 문제가 발생했습니다. 관리자에게 문의하세요.', 'error')
        return _list_page(empty_list_values(), None)
    except Exception as e:  # noqa: BLE001 — 무엇이 잘못되든 오류 화면 대신 로그인 화면으로 보낸다
        try:
            current_app.logger.exception("Index 페이지 로딩 실패: %s", e)
        except Exception:  # noqa: BLE001, S110 — 기록을 남기지 못해도 로그인 화면으로는 보낸다
            pass  # failopen: intentional: 바로 아래에서 화면 출력으로도 남기고, 로그인 화면으로 보내는 것이 먼저다
        return _back_to_login(e)


def _list_page(values: dict[str, Any], user: Any) -> Response:
    """목록 화면을 그린다. 메뉴로 넘어올 때는 가운데 부분만 그리고 그렇다고 머리글에 적는다."""
    html = render_template(
        'order_list/index.html',
        **values,
        status_list=STATUS,
        STATUS=STATUS,
        sort_column='id',
        sort_direction='desc',
        per_page=PER_PAGE,
        user=user,
        parent_template=gnav_orders_layout_parent(),
    )
    response = make_response(html)
    if wants_gnav_fragment():
        response.headers['X-FOMS-GNAV-FRAGMENT'] = '1'
    return response


def _back_to_login(error: Exception) -> Any:
    """까닭을 화면 출력에 남기고 로그인 화면으로 보낸다."""
    print(f"Index 페이지 로딩 중 오류: {str(error)}")
    if 'user_id' in session:
        # 로그인이 남아 있으면 첫 화면과 로그인 화면을 끝없이 오간다
        session.clear()
    flash('페이지 로딩 중 오류가 발생했습니다. 다시 로그인해주세요.', 'error')
    return redirect(url_for('auth.login'))
