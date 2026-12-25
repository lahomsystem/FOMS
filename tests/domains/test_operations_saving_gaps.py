"""운영 점검: 승인이 정말 저장되는지, 실패하면 버리는지, 읽기만 하는 점검이 끝을 되감는지 옛것과 새것에 똑같이 확인한다."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import itertools
import uuid
from types import SimpleNamespace

import pytest
from flask import g, message_flashed, session
from werkzeug.security import generate_password_hash

import foms.api.ops_drift as old_drift
import foms.api.ops_worker_heartbeat as old_heartbeat
import foms.areas.operations.routes.approvals as new_approvals
import foms.areas.operations.routes.backup as new_backup_views
import foms.areas.operations.routes.checks as new_checks
import foms.services.backup_status as backup_status
import foms.web.admin.backup_status as old_backup_views
import foms.web.admin.ops_approvals as old_approvals
from db import db_session
from foms.areas.operations.service.approvals import masked_detail
from foms.services.datetime_kst import now_utc_naive
from foms.services.security.ops_approval import ApprovalConsumeError
from models import OpsApprovalRequest, SecurityPrincipalVersion, User

BOTH = pytest.mark.parametrize("views", [old_approvals, new_approvals], ids=["옛것", "새것"])


@pytest.fixture
def admin_id(app):
    user = User(username="boss", password=generate_password_hash("pw"), role="ADMIN", name="점검")
    db_session.add(user)
    db_session.commit()
    if not db_session.get(SecurityPrincipalVersion, user.id):
        db_session.add(SecurityPrincipalVersion(user_id=user.id, version=1))
        db_session.commit()
    return user.id


def waiting_request() -> str:
    now = now_utc_naive()
    row = OpsApprovalRequest(
        id=str(uuid.uuid4()), operation_type="LOCAL_TEST", scope_sha256="a" * 64, nonce_hash="b" * 64,
        expires_at=now + datetime.timedelta(minutes=10), state="PENDING", operator_identity_hash="0" * 64,
        created_at=now,
    )
    db_session.add(row)
    db_session.commit()
    return row.id


def read_again(approval_id: str) -> str:
    """요청이 쓰던 세션을 버리고 새 세션으로 저장된 상태를 읽는다."""
    db_session.remove()
    return db_session.get(OpsApprovalRequest, approval_id).state


def post_password(app, views, user_id, approval_id, password="pw"):
    """승인 화면에 비밀번호를 보내고 (상태 코드, 화면, 알림) 을 준다."""
    flashed = []

    def remember(sender, message, category):
        flashed.append((category, message))

    path = f"/admin/ops/approvals/{approval_id}"
    with message_flashed.connected_to(remember, app):
        with app.test_request_context(path, method="POST", data={"current_password": password}):
            g.current_user = db_session.get(User, user_id)
            session["user_id"] = user_id
            answer = app.make_response(views.ops_approval_review(approval_id))
            return answer.status_code, answer.get_data(as_text=True), flashed


@pytest.fixture
def quiet_log(monkeypatch):
    """감사 기록도 저장(commit)을 하므로, 승인 저장이 그 덕을 보지 않게 적기만 한다."""
    for views in (old_approvals, new_approvals):
        monkeypatch.setattr(views, "log_access", lambda *args, **kwargs: None)


@BOTH
def test_approval_is_saved_by_the_view_itself(app, admin_id, quiet_log, views):
    approval_id = waiting_request()
    status, _page, flashed = post_password(app, views, admin_id, approval_id)
    assert (status, flashed) == (302, [("success", "승인되었습니다.")])
    assert read_again(approval_id) == "APPROVED"


@BOTH
def test_wrong_password_is_told_as_an_error(app, admin_id, quiet_log, views):
    approval_id = waiting_request()
    status, _page, flashed = post_password(app, views, admin_id, approval_id, "틀림")
    assert (status, flashed) == (403, [("error", "현재 비밀번호가 일치하지 않습니다.")])
    assert read_again(approval_id) == "PENDING"


def _stop_halfway(db, *, approval_id, **_more):
    """상태를 바꾼 뒤에 승인을 못 하겠다고 멈춘다."""
    db.query(OpsApprovalRequest).filter(OpsApprovalRequest.id == approval_id).one().state = "APPROVED"
    db.flush()
    raise ApprovalConsumeError("중간에 멈춤")


@BOTH
def test_failed_approval_is_thrown_away_before_the_page_is_read_again(app, admin_id, monkeypatch, views):
    monkeypatch.setattr(views, "approve_request", _stop_halfway)
    approval_id = waiting_request()
    status, page, flashed = post_password(app, views, admin_id, approval_id)
    assert (status, flashed) == (409, [("error", "승인할 수 없습니다: 중간에 멈춤")])
    assert 'name="current_password"' in page
    assert read_again(approval_id) == "PENDING"


def test_first_reading_is_shown_when_it_cannot_be_found_again(app, admin_id, monkeypatch):
    """실패한 뒤 다시 찾았는데 없으면 처음 읽은 요청으로 화면을 보여 준다."""
    real, calls = new_approvals.find_approval, itertools.count()
    monkeypatch.setattr(new_approvals, "find_approval", lambda db, i: real(db, i) if next(calls) == 0 else None)
    monkeypatch.setattr(new_approvals, "approve_request", _stop_halfway)
    status, page, _flashed = post_password(app, new_approvals, admin_id, waiting_request())
    assert status == 409 and 'name="current_password"' in page


@pytest.mark.parametrize(("hashed", "shown"), [
    (None, "-"), ("", "-"), ("abcde", "abcde"), ("abcdefgh", "abcdefgh"), ("abcdefghi", "abcdefgh…"),
])
def test_approval_page_values_are_masked_the_same(hashed, shown):
    """여덟 글자까지는 그대로, 아홉 글자부터 가린다. 칸 이름과 값도 옛것과 같다."""
    row = SimpleNamespace(
        id="번호", operation_type="작업", state="PENDING", scope_sha256=hashed, artifact_sha256=hashed,
        expected_version=1, expected_generation=2, expires_at="만료", approved_at="승인",
    )
    expected = {
        "approval_id": "번호", "operation_type": "작업", "state": "PENDING", "scope_sha256_masked": shown,
        "artifact_sha256_masked": shown, "expected_version": 1, "expected_generation": 2,
        "expires_at": "만료", "approved_at": "승인",
    }
    assert masked_detail(row) == old_approvals._masked_detail(row) == expected


def _watched_check(app, monkeypatch, module, view_name, fakes, admin):
    """점검 주소 하나를 부르며 무엇을 어떤 순서로 했는지 적는다. 시계는 2초 걸린 것으로 한다."""
    done = []
    ticks = iter((10.0, 12.0))
    watched = SimpleNamespace(rollback=lambda: done.append("rollback"))
    monkeypatch.setattr(module, "get_db", lambda: watched)
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: next(ticks)))
    for name, answer in fakes.items():
        monkeypatch.setattr(module, name, lambda *args, n=name, a=answer: (done.append(n.lstrip("_")), a)[1])
    with app.test_request_context("/"):
        g.current_user = admin
        session["user_id"] = 1
        response, status = getattr(module, view_name)()
    took = response.get_json()["data"]["elapsed_ms"]
    assert status == 200 and type(took) is int and took == 2000
    return done


@pytest.mark.parametrize(("module", "prefix"), [(old_drift, "_"), (new_checks, "")], ids=["옛것", "새것"])
def test_drift_check_lifts_the_limit_first_and_rolls_back_last(app, monkeypatch, module, prefix):
    fakes = {"relax_statement_timeout": None, f"{prefix}as_axis_summary": {"drift": 1},
             f"{prefix}erp_flat_summary": {"drift": 2}}
    admin = SimpleNamespace(id=1, role="ADMIN", is_active=True)
    monkeypatch.setattr("foms.areas.operations.routes.answers.current_user", lambda: admin)
    done = _watched_check(app, monkeypatch, module, "drift_audit", fakes, admin)
    assert done == ["relax_statement_timeout", "as_axis_summary", "erp_flat_summary", "rollback"]


@pytest.mark.parametrize("module", [old_heartbeat, new_checks], ids=["옛것", "새것"])
def test_heartbeat_check_rolls_back_after_reading(app, monkeypatch, module):
    fakes = {"collect_readiness_observations": {}, "summarize_heartbeats": {}}
    admin = SimpleNamespace(id=1, role="ADMIN", is_active=True)
    monkeypatch.setattr("foms.areas.operations.routes.answers.current_user", lambda: admin)
    done = _watched_check(app, monkeypatch, module, "worker_heartbeats", fakes, admin)
    assert done == ["collect_readiness_observations", "rollback", "summarize_heartbeats"]


@pytest.mark.parametrize("module", [old_backup_views, new_backup_views], ids=["옛것", "새것"])
def test_signed_empty_body_passes_the_signature(app, monkeypatch, module):
    """빈 본문도 서명이 맞으면 서명 거절이 아니라 '모양이 틀림'으로 답한다."""
    monkeypatch.setenv("FOMS_BACKUP_HEARTBEAT_SECRET", "test-only")
    signature = hmac.new(b"test-only", b"", hashlib.sha256).hexdigest()
    with app.test_request_context("/", method="POST", data=b"", headers={backup_status.SIGNATURE_HEADER: signature}):
        answer = app.make_response(module.backup_heartbeat())
        assert (answer.status_code, answer.get_json()["error"]) == (400, "invalid payload")


@pytest.mark.parametrize(("module", "endpoints"), [
    (new_approvals, {"admin.ops_approval_review"}),
    (new_checks, {"ops_drift.drift_audit", "ops_worker_heartbeat.worker_heartbeats"}),
    (new_backup_views, {"admin.backup_status", "ops_ingest.backup_heartbeat"}),
])
def test_new_views_are_listed_under_real_addresses(app, module, endpoints):
    """이름이 한 글자라도 다르면 새 화면으로 바꿔도 옛것이 그대로 돈다."""
    assert set(module.NEW_VIEWS) == endpoints <= set(app.view_functions)
