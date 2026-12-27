"""모바일 알림 센터 Phase 1A + 1B + 2 — 마크업/배선 계약.

벨은 홈 링크가 아니라 알림 시트를 여는 button 이어야 하고, unread badge span 과
bottom-sheet 패널 타깃이 존재해야 한다. Phase 1B(모두읽음/모두보관/항목보관/read),
Phase 2(긴급 pinned ack + 모바일 긴급 호출 진입점/시트) 계약을 함께 검증한다.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from models import User
from tests.support import alerts_paths

from tests.support.drawing_detail_paths import piece_text

ROOT = Path(__file__).resolve().parents[2]


def _login_admin(client) -> User:
    user = User(
        username="mobile_notif_admin",
        password=generate_password_hash("admin"),
        role="ADMIN",
        team="CS",
        name="Mobile Notif Admin",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user


def test_shell_header_bell_is_notification_button_not_home_link() -> None:
    """벨은 홈 링크(<a href=_home_href>)가 아니라 알림 시트 opener button 이다."""
    header = (
        ROOT / "templates/partials/shared/erp_mobile_shell_header.html"
    ).read_text(encoding="utf-8")
    # 홈 링크로 쓰이던 벨이 제거되어야 한다.
    assert 'href="{{ _home_href }}"' not in header
    assert 'aria-label="ERP 홈"' not in header
    # button + a11y 속성 + 시트 타깃 연결.
    assert "data-foms-notif-open" in header
    assert 'aria-controls="erp-mobile-notification-sheet"' in header
    assert 'aria-expanded="false"' in header
    assert 'aria-label="알림"' in header
    # unread badge span (기본 숨김).
    assert "data-foms-notif-badge" in header
    assert "erp-mobile-shell-header__notify-badge" in header
    # 벨은 button 요소여야 한다: notify 클래스 바로 앞 여는 태그가 <button.
    prefix = header.split('class="erp-mobile-shell-header__notify', 1)[0]
    assert prefix.rstrip().endswith("<button"), "notify bell must be a <button> element"


def test_notification_panel_partial_structure() -> None:
    """알림 시트 partial 은 offcanvas + 리스트/긴급/placeholder 훅을 노출한다."""
    panel = (
        ROOT / "templates/partials/shared/erp_mobile_notification_panel.html"
    ).read_text(encoding="utf-8")
    for token in (
        'id="erp-mobile-notification-sheet"',
        "offcanvas offcanvas-bottom",
        "erp-mobile-notif-sheet",
        "data-foms-notif-sheet",
        "data-foms-notif-urgent",
        "data-foms-notif-list",
        "data-foms-notif-placeholder",
        'data-bs-dismiss="offcanvas"',
        # Phase 1B: 헤더 모두읽음 / 모두보관 액션 훅.
        "data-foms-notif-read-all",
        "data-foms-notif-archive-all",
    ):
        assert token in panel, token
    # Phase 1B: 헤더에 모두읽음 + 모두보관 + 닫기 = 버튼 3개.
    assert panel.count("<button") == 3
    # 액션은 여전히 위임 JS 가 처리 — 인라인 onclick 금지.
    assert "onclick" not in panel
    # 인라인 <script> 금지(perf: replay 체인 amplifier 회피).
    assert "<script" not in panel


def test_app_shell_defers_notification_center_to_layout() -> None:
    """알림 센터는 layout_scripts 승격 — shell 은 중복 include/스크립트 없음."""
    shell = (ROOT / "templates/partials/shared/foms_app_shell.html").read_text(
        encoding="utf-8"
    )
    layout = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(
        encoding="utf-8"
    )
    assert "erp_mobile_notification_panel.html" not in shell
    assert "js/foms/mobile-notification.js" not in shell
    assert "erp_mobile_notification_panel.html" in layout
    assert "js/foms/mobile-notification.js" in layout
    for line in layout.splitlines():
        if "mobile-notification.js" in line:
            assert "defer" in line, line
            break
    else:  # pragma: no cover
        pytest.fail("mobile-notification.js script tag missing in layout_scripts")


def test_layout_nav_bell_opens_shared_notification_sheet() -> None:
    """PC topnav 벨은 단일 센터 훅(data-foms-notif-open)을 쓴다."""
    nav = (ROOT / "templates/partials/shared/layout_nav.html").read_text(
        encoding="utf-8"
    )
    assert "data-foms-notif-open" in nav
    assert 'aria-controls="erp-mobile-notification-sheet"' in nav
    assert "data-foms-notif-badge" in nav
    assert "global-notification-panel" not in nav
    assert "toggleGlobalNotificationPanel()" not in nav


def test_notification_js_is_fragment_replay_safe_and_shares_badge() -> None:
    """모바일 알림 JS: singleton 가드 + 배지 fetch 미중복(공유 pub/sub 구독) + CDN 금지."""
    js = (ROOT / "static/js/foms/mobile-notification.js").read_text(encoding="utf-8")
    # G4: window.__*_BOUND singleton 가드 (fragment 재실행 idempotent).
    assert "window.__FOMS_MOBILE_NOTIF_BOUND" in js
    # 배지는 공유 pub/sub 구독만 — badge endpoint 를 fetch 하지 않는다.
    assert "FOMSNotificationBadge" in js
    assert "fetch('/erp/api/notifications/badge" not in js
    assert 'fetch("/erp/api/notifications/badge' not in js
    # 목록은 기존 GET API 재사용.
    assert "'/erp/api/notifications?limit='" in js
    # Phase 1B/2: 모든 write 는 same-origin write 헤더가 붙는 공용 helper 를 경유한다
    # (직접 window.fetch(..., {method:'POST'}) 로 상태 변경 금지).
    assert "FOMSNotificationWrite" in js
    assert "window.fetch(" not in js
    # 외부 CDN fetch/import 금지.
    assert "fetch('http" not in js
    assert 'fetch("http' not in js
    # fetch 에러 처리 + success 검증.
    assert ".catch(" in js
    assert "data.success" in js


def test_cohort_dashboard_renders_notification_bell_and_sheet(
    client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cohort 모바일 대시보드 HTML 이 알림 button + 시트 + badge 훅을 렌더한다."""
    user = _login_admin(client)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))

    resp = client.get("/erp/dashboard")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'class="erp-mobile-v2-layout"' in html
    for token in (
        "data-foms-notif-open",
        'id="erp-mobile-notification-sheet"',
        "data-foms-notif-badge",
        "data-foms-notif-list",
        alerts_paths.panel_script,
    ):
        assert token in html, token
    # 벨이 홈 링크로 회귀하지 않았는지.
    assert 'aria-label="ERP 홈"' not in html


# --- Phase 1B: 시트 write 액션 계약 -----------------------------------------


def test_notification_js_wires_read_archive_ack_write_actions() -> None:
    """모바일 알림 JS: read/archive/ack/read-all/archive-all POST 를 helper 로 배선한다."""
    js = (ROOT / "static/js/foms/mobile-notification.js").read_text(encoding="utf-8")
    # 항목 tap → read (미읽음일 때), 항목 보관, 긴급 ack, 헤더 모두읽음/모두보관 엔드포인트.
    assert "/read'" in js
    assert "/archive'" in js
    assert "/ack'" in js
    assert "/notifications/read-all" in js
    assert "/notifications/archive-all" in js
    # 위임 이벤트 훅.
    for hook in (
        "data-foms-notif-ack",
        "data-foms-notif-archive-item",
        "data-foms-notif-read-all",
        "data-foms-notif-archive-all",
        "data-foms-notif-item",
    ):
        assert hook in js, hook
    # 배지 재동기화 + 공용 write helper 경유.
    assert "FOMSNotificationBadge" in js and "refresh" in js
    assert "FOMSNotificationWrite" in js
    # Pinned 긴급 기준이 ack_at 로 갱신됨(is_read 기준 아님).
    assert "ack_at" in js


def test_notification_js_pins_urgent_by_ack_not_read() -> None:
    """긴급 pinned 필터: is_urgent && !ack_at (ack 하면 일반 목록으로 내려간다)."""
    js = (ROOT / "static/js/foms/mobile-notification.js").read_text(encoding="utf-8")
    assert "n.is_urgent && !n.ack_at" in js


# --- Phase 2: 긴급 호출 진입점 + 대상 picker 시트 + ack --------------------------


def test_urgent_call_partial_structure() -> None:
    """긴급 호출 공용 창 partial: 모달 + 주문·팀·사람·사유·보내기 훅, 인라인 script/onclick/style 금지."""
    panel = (ROOT / "templates/partials/shared/urgent_call.html").read_text(encoding="utf-8")
    for token in (
        'id="fomsUrgentCallModal"',
        "modal fade foms-urgent-modal",
        "data-foms-urgent-order-add",
        "data-foms-urgent-order-q",
        'placeholder="이름, 전화, 주소 등 입력"',
        "data-foms-urgent-teams",
        "data-foms-urgent-people",
        "data-foms-urgent-message",
        "data-foms-urgent-send",
        'maxlength="500"',
        'data-bs-dismiss="modal"',
    ):
        assert token in panel, token
    assert "onclick" not in panel
    assert "<script" not in panel
    assert "style=" not in panel


def test_urgent_call_js_is_replay_safe_and_uses_write_helper() -> None:
    """긴급 호출 JS: singleton 가드 + 주문 없는 대상 목록·보내기 + write helper + 통합 검색."""
    js = (ROOT / "static/js/foms/urgent-call.js").read_text(encoding="utf-8")
    assert "window.__FOMS_URGENT_CALL_BOUND" in js
    assert "/erp/api/urgent-targets" in js
    assert "/erp/api/urgent-call" in js
    order_js = (ROOT / "static/js/foms/urgent-call-order.js").read_text(encoding="utf-8")
    assert "/api/foms/search?group=all" in order_js and "window.fomsUrgentOrder" in order_js
    assert "FOMSNotificationWrite" in js
    assert "500" in js
    assert "data-foms-urgent-open" in js
    assert "data-foms-urgent-call" in js
    assert "fetch('http" not in js
    assert 'fetch("http' not in js
    assert ".catch(" in js


def test_layout_scripts_wires_urgent_call_once_with_deferred_script() -> None:
    """긴급 호출 창은 layout_scripts.html 이 로그인 시 1회 include + defer 스크립트(앱 셸이 아니라)."""
    scripts = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(encoding="utf-8")
    assert scripts.count("partials/shared/urgent_call.html") == 1
    line = next(l for l in scripts.splitlines() if "js/foms/urgent-call.js" in l)
    assert "defer" in line
    # 주문 줄 모듈이 창 JS 보다 먼저 실린다(defer 는 문서 순서대로 실행).
    assert 0 <= scripts.index("js/foms/urgent-call-order.js") < scripts.index("js/foms/urgent-call.js")
    shell = (ROOT / "templates/partials/shared/foms_app_shell.html").read_text(encoding="utf-8")
    assert "urgent-call-sheet.js" not in shell
    assert "erp_mobile_urgent_call_panel.html" not in shell


def test_urgent_call_entry_points_header_and_drawing_surfaces() -> None:
    """긴급 호출 진입점: PC·모바일 맨 위 줄 ⚡ + 도면 workbench 모바일 toolbar(주문 문맥).

    대시보드 주문 상세 '동료 호출' 줄은 지웠다 — 맨 위 줄 ⚡ 가 펼쳐 둔 주문을 미리 고른다.
    """
    nav = (ROOT / "templates/partials/shared/layout_nav.html").read_text(encoding="utf-8")
    header = (ROOT / "templates/partials/shared/erp_mobile_shell_header.html").read_text(encoding="utf-8")
    assert "data-foms-urgent-open" in nav
    assert "data-foms-urgent-open" in header and "has-urgent" in header
    order_detail_js = (ROOT / "static/js/orders/dashboard/erp-dashboard-detail-dom.js").read_text(encoding="utf-8")
    assert "mention-target-" not in order_detail_js
    assert "urgent-mention" not in order_detail_js
    drawing = piece_text("workbench_mobile_handoff")
    assert "data-foms-urgent-call" in drawing
    assert 'data-order-id="{{ order.id }}"' in drawing
