"""AUTH-01: §2.1 권한 enforcement 계약 테스트 (red→green).

정책 가드는 ``AUTH_POLICY_ENABLED`` config(미지정 시 ``not TESTING``)로 켜진다. 기존 테스트는
``TESTING=True`` + 미지정이라 가드 OFF 로 통과하고(회귀 0), 이 파일만 ``policy_on`` 픽스처로
명시 활성화한 뒤 원복한다(cross-test 오염 방지 — write-guard 테스트 패턴 준용).

검증 대상:

* VIEWER hard deny — settlement/finance/order/drawing/packing/WDC master mutation 403(P0-3),
  ancillary allowlist 9종만 통과.
* production start/complete team-wide — PRODUCTION 팀 허용(P0-9 역전 수정), 무권한 팀 403.
* drawing/construction — ASSIGNMENT-00 user-ID row 기반(배정자만; JSONB 이름 미사용),
  MEASURE→SALES 정규화.
* ``/api``·``/erp/api`` 권한 실패 = 403 JSON(redirect 0 — P1-13/P1-18).
* static gate — 모든 state-changing route 가 policy_id 로 분류(미분류=red).
* 정상 role(CS/SALES/PRODUCTION/DRAWING assigned/MANAGER/ADMIN) 업무 흐름 유지(회귀 0).

가드는 handler 실행 **전** 차단이므로 거부 응답에는 ``X-Auth-Policy: denied`` 헤더가 붙는다.
이 헤더로 "정책이 막았는지"를 business 응답(4xx/5xx)과 구분한다.
"""

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAssignment, User
from tests.support.quest_seed import confirm_quest_completed
from foms.services.orders.order_mutation_policy import (
    ANCILLARY_ALLOWLIST,
    POLICY_REGISTRY,
    load_policy_manifest,
)
from tests.support.confirm_seed import drawing_for_stage
from tests.support.production_steps_seed import mark_order_inspected

_MUTATION_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


# --------------------------------------------------------------------------
# 픽스처 / 헬퍼
# --------------------------------------------------------------------------
@pytest.fixture
def policy_on(app):
    """이 테스트 동안만 정책 가드를 강제 활성화하고 원복한다."""
    sentinel = object()
    prev = app.config.get("AUTH_POLICY_ENABLED", sentinel)
    app.config["AUTH_POLICY_ENABLED"] = True
    yield
    if prev is sentinel:
        app.config.pop("AUTH_POLICY_ENABLED", None)
    else:
        app.config["AUTH_POLICY_ENABLED"] = prev


def _make_user(username, *, role="STAFF", team=None):
    user = User(
        username=username,
        password=generate_password_hash("pw"),
        role=role,
        team=team,
        name=f"{username}-name",
        is_active=True,
        production_lead=True if team == "PRODUCTION" and role != "ADMIN" else None,  # 생산팀 = 반장(제작 시작 · 완료 · 취소 · 보류 API 는 반장 · 관리자만 — 2026-11-29 답 54)
    )
    db_session.add(user)
    db_session.commit()
    return user


def _creds(user):
    """세션 로그인용 primitive (uid, username, role) — 요청 후 detach 대비 즉시 캡처."""
    return (user.id, user.username, user.role)


def _login(client, user_or_creds):
    """user 객체 또는 :func:`_creds` 튜플로 세션 로그인."""
    if isinstance(user_or_creds, tuple):
        uid, username, role = user_or_creds
    else:
        uid, username, role = _creds(user_or_creds)
    with client.session_transaction() as sess:
        sess["user_id"] = uid
        sess["username"] = username
        sess["role"] = role


def _make_order(stage_code="RECEIVED", *, quests=None):
    """ERP 주문 1건 생성. ``quests`` 를 주면 structured_data.quests 로 함께 저장한다."""
    sd = {"workflow": {"stage": stage_code}, **drawing_for_stage(stage_code)}
    if quests is not None:
        sd["quests"] = quests
    order = Order(
        received_date="2026-04-07",
        customer_name="권한 대상",
        phone="010-0000-0000",
        address="Seoul",
        product="Wardrobe",
        status=stage_code,
        manager_name="Alice",
        is_erp_order=True,
        structured_data=sd,
        erp_stage_code=stage_code,
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _assign(order_id, domain, user_id, *, source="TEAM_REPLACE"):
    from foms.services.datetime_kst import now_utc_naive

    row = OrderAssignment(
        order_id=order_id, domain=domain, user_id=user_id, source=source,
        active=True, assigned_at=now_utc_naive(), assigned_by_user_id=user_id,
    )
    db_session.add(row)
    db_session.commit()


def _denied(resp):
    """정책 가드가 거부했는가(403 + X-Auth-Policy)."""
    return resp.status_code == 403 and resp.headers.get("X-Auth-Policy") == "denied"


def _gate_passed(resp):
    """정책 가드를 통과했는가(막지 않았으면 business 응답이 무엇이든 True)."""
    return resp.headers.get("X-Auth-Policy") is None


# --------------------------------------------------------------------------
# static gate: 모든 mutation route 가 policy manifest 에 등재·분류되어야 한다
# --------------------------------------------------------------------------
def test_static_gate_every_mutation_route_classified(app):
    """url_map 의 모든 POST/PUT/PATCH/DELETE endpoint 가 policy_id 로 분류(미분류=fail)."""
    manifest = load_policy_manifest()
    routes = manifest.get("routes", {})

    url_map_endpoints = set()
    for rule in app.url_map.iter_rules():
        if (set(rule.methods or ()) & _MUTATION_METHODS) and "." in rule.endpoint:
            url_map_endpoints.add(rule.endpoint)

    manifest_endpoints = set(routes.keys())
    missing = sorted(url_map_endpoints - manifest_endpoints)
    stale = sorted(manifest_endpoints - url_map_endpoints)
    assert not missing, f"policy 미분류 state-changing route(=static fail): {missing}"
    assert not stale, f"manifest 에만 있고 url_map 에 없는 stale route: {stale}"

    for ep, meta in routes.items():
        mode = meta.get("mode")
        assert mode in ("guard", "exempt"), ep
        if mode == "exempt":
            assert meta.get("reason"), f"exempt route 사유 누락: {ep}"
        else:
            pid = meta.get("policy_id")
            assert pid in POLICY_REGISTRY, f"미등록 policy_id({pid}) — {ep}"


def test_ancillary_allowlist_is_exactly_six(app):
    """§2.1 line 155 ancillary allowlist 는 정확히 6종이고 전부 viewer 허용이다(9종 중 채팅 3종은 CHAT-DEL-01 로 지움)."""
    assert len(ANCILLARY_ALLOWLIST) == 6
    for pid in ANCILLARY_ALLOWLIST:
        assert POLICY_REGISTRY[pid].viewer is True


# --------------------------------------------------------------------------
# VIEWER hard deny (P0-3)
# --------------------------------------------------------------------------
def test_viewer_denied_settlement_403_json_no_db_change(client, app, policy_on):
    """VIEWER settlement/issue → 403 JSON(X-Auth-Policy), redirect 0, DB 변화 0 (P0-3)."""
    _login(client, _make_user("viewer1", role="VIEWER"))
    oid = _make_order("COMPLETED")

    resp = client.post(f"/api/orders/{oid}/settlement/issue", json={"issued": True})

    assert _denied(resp), (resp.status_code, resp.headers.get("X-Auth-Policy"))
    assert resp.is_json
    assert resp.get_json()["success"] is False
    assert "Location" not in resp.headers  # redirect 아님

    db_session.expire_all()
    saved = db_session.get(Order, oid)
    assert "settlement" not in (saved.structured_data or {})  # handler 미실행 → DB0


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/api/orders/{oid}/cash-receipt/issue", {}),
    ("POST", "/api/orders/{oid}/payment-confirm", {}),
    ("PUT", "/api/orders/{oid}/structured", {}),
    ("POST", "/api/orders/{oid}/transfer-drawing", {}),
    ("POST", "/api/erp/shipment/packing/{oid}", {}),
    ("POST", "/api/orders/{oid}/call-log", {"result": "connected"}),
])
def test_viewer_denied_across_business_surfaces(client, app, policy_on, method, path, body):
    """VIEWER 는 finance/order/drawing/packing/measurement mutation 전부 403."""
    _login(client, _make_user(f"viewer-{path[-6:]}", role="VIEWER"))
    oid = _make_order()
    resp = client.open(path.format(oid=oid), method=method, json=body)
    assert _denied(resp), (path, resp.status_code)


def test_viewer_denied_wdc_estimate_but_allowed_master(client, app, policy_on):
    """VIEWER 는 WDC estimate save 는 403(CS/SALES 전용)이지만, master(product) 저장은
    통과한다 — 2026-07-31 결정: master 잠금을 채우지 않고 운영 현행(로그인=허용)을 유지."""
    _login(client, _make_user("viewer-wdc", role="VIEWER"))
    assert _gate_passed(client.post("/api/wdcalculator/products", json={"name": "x"}))
    assert _denied(client.post("/api/wdcalculator/save-estimate", json={}))


def test_viewer_calculate_allowed_pure_calc(client, app, policy_on):
    """VIEWER 도 WDC calculate 는 통과(pure calc, DB 무변경 — §2.1 line 154)."""
    _login(client, _make_user("viewer-calc", role="VIEWER"))
    resp = client.post("/api/wdcalculator/calculate", json={})
    assert _gate_passed(resp)


# --------------------------------------------------------------------------
# VIEWER ancillary allowlist 9종 — 통과 (P1-24)
# --------------------------------------------------------------------------
def test_viewer_allowed_ancillary_surfaces(client, app, policy_on):
    """VIEWER 는 자기 notification/subscription/urgent-call ancillary 는 통과(사내 채팅은 CHAT-DEL-01 로 지움)."""
    _login(client, _make_user("viewer-anc", role="VIEWER"))
    oid = _make_order()
    for method, path, body in [
        ("POST", "/erp/api/notifications/1/read", {}),
        ("POST", "/erp/api/notifications/1/ack", {}),
        ("POST", "/erp/api/notifications/push/subscribe", {"endpoint": "x"}),
        ("POST", "/erp/api/urgent-call", {"target_user_id": 1, "order_id": oid}),
    ]:
        resp = client.open(path, method=method, json=body)
        assert _gate_passed(resp), (path, resp.status_code, resp.headers.get("X-Auth-Policy"))


# --------------------------------------------------------------------------
# production team-wide (P0-9 역전 수정)
# --------------------------------------------------------------------------
def test_production_team_can_start_and_complete(client, app, policy_on):
    """PRODUCTION 팀이 제작 시작/완료 가능 — P0-9 권한 역전 수정(200 성공)."""
    _login(client, _make_user("prod-user", role="STAFF", team="PRODUCTION"))

    # 2026-09-20 F2: CONFIRM 호환 경로는 승인 완료 CONFIRM quest 가 있어야 200.
    start_id = _make_order("CONFIRM", quests=[confirm_quest_completed()])
    r1 = client.post(f"/api/orders/{start_id}/production/start", json={})
    assert r1.status_code == 200 and r1.get_json()["success"] is True, r1.get_data(as_text=True)

    done_id = _make_order("PRODUCTION")
    mark_order_inspected(done_id)  # 검수까지 끝(2026-11-21 서버 규칙)
    r2 = client.post(f"/api/orders/{done_id}/production/complete", json={})
    assert r2.status_code == 200 and r2.get_json()["success"] is True, r2.get_data(as_text=True)


def test_production_denied_for_unrelated_team(client, app, policy_on):
    """DRAWING 팀은 production start 403(생산 정책 팀 밖)."""
    _login(client, _make_user("draw-onprod", role="STAFF", team="DRAWING"))
    # quest 시드 없음: 정책 가드(403)가 handler 의 quest 게이트(409)보다 앞이라 여전히 403 이어야 한다.
    oid = _make_order("CONFIRM")
    resp = client.post(f"/api/orders/{oid}/production/start", json={})
    assert _denied(resp), (resp.status_code, resp.headers.get("X-Auth-Policy"))


# --------------------------------------------------------------------------
# drawing/construction: ASSIGNMENT-00 user-ID row 기반
# --------------------------------------------------------------------------
def test_drawing_assigned_id_allows_only_assignee(client, app, policy_on):
    """DRAWING 배정된 user 만 통과, 미배정 DRAWING 팀원은 403 (ID-row 기반)."""
    assignee = _make_user("draw-x", role="STAFF", team="DRAWING")
    other = _make_user("draw-y", role="STAFF", team="DRAWING")
    assignee_creds, other_creds = _creds(assignee), _creds(other)
    oid = _make_order("DRAWING")
    _assign(oid, "DRAWING", assignee_creds[0])

    _login(client, other_creds)
    denied = client.post(f"/api/orders/{oid}/transfer-drawing", json={})
    assert _denied(denied), (denied.status_code, denied.headers.get("X-Auth-Policy"))

    _login(client, assignee_creds)
    allowed = client.post(f"/api/orders/{oid}/transfer-drawing", json={})
    assert _gate_passed(allowed), allowed.headers.get("X-Auth-Policy")


def test_drawing_team_fallback_when_no_assignment(client, app, policy_on):
    """배정 row 가 없으면(backfill 미완) DRAWING 팀원은 team 폴백으로 통과 — lock-out 방지."""
    user = _make_user("draw-fallback", role="STAFF", team="DRAWING")
    oid = _make_order("DRAWING")  # 배정 없음
    _login(client, user)
    resp = client.post(f"/api/orders/{oid}/transfer-drawing", json={})
    assert _gate_passed(resp), resp.headers.get("X-Auth-Policy")


def test_construction_assigned_id_allows_only_assignee(client, app, policy_on):
    """CONSTRUCTION 배정된 user 만 construction start 통과, 미배정은 403."""
    assignee = _make_user("con-x", role="STAFF", team="CONSTRUCTION")
    other = _make_user("con-y", role="STAFF", team="CONSTRUCTION")
    assignee_creds, other_creds = _creds(assignee), _creds(other)
    oid = _make_order("CONSTRUCTION")
    _assign(oid, "CONSTRUCTION", assignee_creds[0])

    _login(client, other_creds)
    assert _denied(client.post(f"/api/orders/{oid}/construction/start", json={}))

    _login(client, assignee_creds)
    assert _gate_passed(client.post(f"/api/orders/{oid}/construction/start", json={}))


def test_measure_team_normalized_to_sales(client, app, policy_on):
    """team=MEASURE 는 SALES 로 정규화되어 ERP_EDIT command 통과(§2.1 (a)/(b))."""
    _login(client, _make_user("measure-user", role="STAFF", team="MEASURE"))
    oid = _make_order()
    resp = client.post(f"/api/orders/{oid}/call-log", json={"result": "connected"})
    assert _gate_passed(resp), resp.headers.get("X-Auth-Policy")


# --------------------------------------------------------------------------
# /api·/erp/api 권한 실패 = 403 JSON (redirect 0 — P1-13/P1-18)
# --------------------------------------------------------------------------
def test_erp_api_namespace_denies_with_json_not_redirect(client, app, policy_on):
    """/erp/api 권한 실패는 302 redirect 가 아니라 403 JSON (P1-18 JSON parser 파손 수정)."""
    _login(client, _make_user("viewer-erpapi", role="VIEWER"))
    resp = client.post("/erp/api/notifications/send", json={"message": "x"})
    assert resp.status_code == 403
    assert "Location" not in resp.headers
    assert resp.is_json and resp.get_json()["success"] is False


def test_construction_team_reaches_erp_api_without_redirect(client, app):
    """CONSTRUCTION 팀도 ``/erp/api`` 는 302 없이 도달한다(벨·푸시 무음 회귀 차단).

    ``_erp_construction_team_restrict`` 는 시공팀을 출고/시공 화면에 묶는 **페이지 이동**
    제한인데, 예전에는 ``/erp/`` 전체를 잡아 ``/erp/api/notifications`` 까지 출고 대시보드로
    302 시켰다. fetch 가 HTML 을 받아 ``JSON.parse`` 로 죽고 배지가 0 에 고정되며, 같은
    prefix 인 웹 푸시 구독까지 막혀 알림이 통째로 무음이었다(P1-13/P1-18 불변식 위반).
    """
    _login(client, _make_user("con-bell", role="STAFF", team="CONSTRUCTION"))
    for url in (
        "/erp/api/notifications?limit=5",
        "/erp/api/notifications/badge",
        "/erp/api/notifications/mobile-state",
    ):
        resp = client.get(url)
        assert resp.status_code != 302, f"{url} 이 302 redirect 됐다(시공팀 알림 무음 회귀)"
        assert "Location" not in resp.headers, f"{url} redirect 헤더 잔존"
        assert resp.is_json, f"{url} 응답이 JSON 이 아니다(HTML 문서 = JSON.parse 파손)"


def test_construction_team_page_restriction_still_holds(client, app):
    """API 예외가 **페이지** 제한까지 풀지는 않는다 — /erp/dashboard 는 여전히 302."""
    _login(client, _make_user("con-page", role="STAFF", team="CONSTRUCTION"))
    resp = client.get("/erp/dashboard")
    assert resp.status_code == 302
    assert "/erp/shipment" in resp.headers.get("Location", "")


def test_api_namespace_denies_with_json_not_redirect(client, app, policy_on):
    """/api 권한 실패는 403 JSON (P1-13)."""
    _login(client, _make_user("staff-noestimate", role="STAFF", team="PRODUCTION"))
    # WDC estimate 는 CS/SALES 전용 → 무관 팀(PRODUCTION)은 403 JSON
    resp = client.post("/api/wdcalculator/save-estimate", json={"customer_name": "x", "estimate_data": {}})
    assert resp.status_code == 403
    assert "Location" not in resp.headers
    assert resp.is_json


# --------------------------------------------------------------------------
# 정상 role 회귀 0
# --------------------------------------------------------------------------
def test_normal_roles_pass_gate(client, app, policy_on):
    """CS/SALES/ADMIN/MANAGER 정상 업무는 정책 가드를 통과(회귀 0)."""
    oid = _make_order()

    _login(client, _make_user("cs-fin", role="STAFF", team="CS"))
    assert _gate_passed(client.post(f"/api/orders/{oid}/settlement/issue", json={}))

    _login(client, _make_user("sales-struct", role="STAFF", team="SALES"))
    assert _gate_passed(client.put(f"/api/orders/{oid}/structured", json={}))

    _login(client, _make_user("admin-master", role="ADMIN"))
    assert _gate_passed(client.post("/api/wdcalculator/products", json={"name": "x"}))

    _login(client, _make_user("manager-bulk", role="MANAGER"))
    assert _gate_passed(client.post("/bulk_action", data={"action": "x"}))


def test_wdc_master_allows_any_logged_in_role_denies_unauthenticated(client, app, policy_on):
    """WDC master 는 잠금을 채우지 않는다(2026-07-31 결정) — STAFF/MANAGER/ADMIN 전부 통과,
    미인증만 401(로그인만 요구, 운영 현행 유지)."""
    _login(client, _make_user("staff-master-ok", role="STAFF", team="SALES"))
    assert _gate_passed(client.post("/api/wdcalculator/products", json={"name": "x"}))

    _login(client, _make_user("mgr-master", role="MANAGER"))
    assert _gate_passed(client.post("/api/wdcalculator/products", json={"name": "x"}))

    with client.session_transaction() as sess:
        sess.clear()
    resp = client.post("/api/wdcalculator/products", json={"name": "x"})
    assert resp.status_code == 401 and resp.headers.get("X-Auth-Policy") == "denied"


# --------------------------------------------------------------------------
# 가드 OFF 기본값에서는 무회귀 (기존 테스트 영향 0 증명)
# --------------------------------------------------------------------------
def test_policy_inactive_by_default_under_testing(client, app):
    """AUTH_POLICY_ENABLED 미지정 + TESTING → 가드 OFF, VIEWER 도 정책 차단 없음(회귀 0)."""
    app.config.pop("AUTH_POLICY_ENABLED", None)
    _login(client, _make_user("viewer-off", role="VIEWER"))
    oid = _make_order("COMPLETED")
    resp = client.post(f"/api/orders/{oid}/settlement/issue", json={})
    assert resp.headers.get("X-Auth-Policy") is None  # 가드 미개입
