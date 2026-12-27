"""시공팀: 이력 탭 없음 · 완료 탭은 본인 건만(2026-12-12 사장님 지시).

"시공팀은 이력 탭을 없애. 시공과 관련없어." · "완료탭도 본인 건 외 노출 안되게"
"""

from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, User

from tests.support import search_paths

ROOT = Path(__file__).resolve().parents[2]


def _installer(username: str = "own_only_installer") -> User:
    user = User(username=username, password=generate_password_hash("pw"), role="STAFF",
                team="CONSTRUCTION", name="고동일")
    db_session.add(user)
    db_session.commit()
    return user


def _completed(worker: str, customer: str) -> int:
    order = Order(
        received_date="2026-12-01", customer_name=customer, phone="02-0000-0000", address="서울",
        product="붙박이", status="COMPLETED", is_erp_order=True,
        structured_data={
            "parties": {"customer": {"name": customer, "phone": "02-0000-0000"}, "manager": {"name": "정명근"}},
            "shipment": {"construction_workers": [{"name": worker}]},
        },
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _login(client, username: str) -> None:
    client.post("/login", data={"username": username, "password": "pw"}, follow_redirects=True)


def test_completion_api_only_own(client, app) -> None:
    with app.app_context():
        _installer()
        mine = _completed("고동일", "내고객")
        other = _completed("다른기사", "남고객")
        _login(client, "own_only_installer")
        ids = {row["id"] for row in client.get("/api/orders/completion").get_json()["orders"]}
        assert mine in ids and other not in ids
        # 검색 · 바로가기로도 남의 건이 안 나온다
        hits = client.get("/api/orders/completion?q=남고객").get_json()["orders"]
        assert hits == []
        focus = client.get(f"/api/orders/completion?focus_order={other}").get_json()["orders"]
        assert focus == []


def test_completion_tablet_sheet_blocks_others_order(client, app) -> None:
    with app.app_context():
        _installer("own_only_sheet")
        mine = _completed("고동일", "내고객")
        other = _completed("다른기사", "남고객")
        _login(client, "own_only_sheet")
        assert client.get(f"/erp/completion/tablet-sheet/{mine}").status_code == 200
        assert client.get(f"/erp/completion/tablet-sheet/{other}").status_code == 404


def test_completion_export_only_own(client, app) -> None:
    with app.app_context():
        _installer("own_only_export")
        _completed("고동일", "내고객")
        _completed("다른기사", "남고객")
        _login(client, "own_only_export")
        body = client.get("/erp/completion/export.csv").get_data(as_text=True)
        assert "내고객" in body and "남고객" not in body


def test_history_screen_closed_for_installer(client, app) -> None:
    with app.app_context():
        _installer("own_only_history")
        _login(client, "own_only_history")
        resp = client.get("/erp/history/", follow_redirects=False)
        assert resp.status_code == 302
        assert "/erp/construction" in resp.headers["Location"]


def test_history_tab_gone_from_installer_menus(app) -> None:
    shell = (ROOT / "templates/partials/shared/erp_mobile_shell.html").read_text(encoding="utf-8")
    # 폰 셸은 팀 이름으로 거르지 않고 보이는 메뉴 함수(menu_choice)가 정한다 — 시공팀이 고를 수 없는 줄(이력 포함)은 거기서 막힌다.
    assert "{% set _primary_ids = ['shipment', 'construction', 'as', 'completion'] %}" in shell
    assert "foms_visible_menu_ids()" in shell
    from unittest.mock import patch

    from foms.services.common.menu_choice import allowed_menu_ids
    from tests.support.frame_paths import menu_code

    team_user = User(id=900001, username="own_only_history_gone", role="STAFF", team="CONSTRUCTION", is_active=True)
    with app.app_context(), patch.object(menu_code(), "account_sees_as_tab", return_value=True):
        assert "history" not in allowed_menu_ids(team_user)
    ctx = (ROOT / "foms/services/context_processors.py").read_text(encoding="utf-8")
    block = ctx.split("def inject_menu", 1)[1].split("def inject_foms_flags", 1)[0]
    assert "erp_history.history_dashboard" not in block


def test_search_fragment_has_no_history_link_for_installer(client, app) -> None:
    """시공팀 통합 검색은 미리보기 목록에서 끝난다 — '전체 결과 보기'가 없다(2026-12-12 사장님 결정)."""
    with app.app_context():
        _installer("own_only_search")
        _completed("고동일", "검색고객")
        _login(client, "own_only_search")
        body = client.get("/api/foms/search/fragment?q=검색고객").get_data(as_text=True)
        assert "data-search-history-fallback" not in body
        assert "전체 결과 보기" not in body
        # 대조군: 다른 팀은 그대로 '전체 결과 보기'가 있다
        db_session.add(User(username="own_only_search_cs", password=generate_password_hash("pw"), role="STAFF",
                            team="CS", name="상담원"))
        db_session.commit()
        client.get("/logout")
        client.post("/logout")
        _login(client, "own_only_search_cs")
        body = client.get("/api/foms/search/fragment?q=검색고객").get_data(as_text=True)
        assert "data-search-history-fallback" in body


def test_search_overlay_and_js_stop_at_preview_for_installer() -> None:
    overlay = (ROOT / f"templates/{search_paths.OVERLAY_TEMPLATE}").read_text(encoding="utf-8")
    assert 'data-search-no-history="1"' in overlay
    js = (ROOT / f"static/{search_paths.OVERLAY_SCRIPT}").read_text(encoding="utf-8")
    head = js.split("function navigateToHistorySearch", 1)[1].split("historyNavigationStarted = true", 1)[0]
    assert "data-search-no-history" in head and "return;" in head
