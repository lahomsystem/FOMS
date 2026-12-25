"""위험한 운영 작업의 승인 화면: 누가 · 무엇을 · 언제 승인할 수 있는지 주소로 확인한다."""
from __future__ import annotations

import datetime
import uuid

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import OpsApprovalRequest, SecurityLog, SecurityPrincipalVersion, User
from tests.support.operations_people import OUTSIDERS, client_of

SCOPE, ARTIFACT, NONCE = "abcdef12" + "3" * 56, "fedcba98" + "4" * 56, "5" * 64


@pytest.fixture
def admin_id(auth_client):
    """로그인한 관리자의 번호. SQLite 에는 없는 권한 버전 줄도 넣는다."""
    user_id = db_session.query(User.id).filter_by(username="testadmin").scalar()
    if not db_session.get(SecurityPrincipalVersion, user_id):
        db_session.add(SecurityPrincipalVersion(user_id=user_id, version=3))
        db_session.commit()
    return user_id


def make_request(state="PENDING", minutes=10, nonce=NONCE, **more) -> str:
    now = now_utc_naive()
    row = OpsApprovalRequest(
        id=str(uuid.uuid4()), operation_type="LOCAL_TEST", scope_sha256=SCOPE, artifact_sha256=ARTIFACT,
        nonce_hash=nonce, expires_at=now + datetime.timedelta(minutes=minutes), state=state,
        operator_identity_hash="0" * 64, created_at=now, **more,
    )
    db_session.add(row)
    db_session.commit()
    return row.id


def stored(approval_id: str) -> OpsApprovalRequest:
    db_session.expire_all()
    return db_session.get(OpsApprovalRequest, approval_id)


def messages() -> list[tuple]:
    rows = db_session.query(SecurityLog).filter(SecurityLog.message.like("ops 승인%"))
    return [(row.user_id, row.message) for row in rows]


def url(approval_id: str) -> str:
    return f"/admin/ops/approvals/{approval_id}"


def test_waiting_request_shows_masked_values_only(auth_client):
    """해시는 앞 여덟 글자만 보이고, 1회용 값은 아예 없다."""
    page = auth_client.get(url(make_request(expected_version=7, expected_generation=0)))
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "<code>abcdef12…</code>" in html and "<code>fedcba98…</code>" in html
    assert SCOPE not in html and ARTIFACT not in html and NONCE not in html and "0" * 64 not in html
    assert "<th>expected version</th><td>7</td>" in html and "<th>expected generation</th><td>0</td>" in html
    assert 'name="current_password"' in html and 'name="csrf_token"' in html


def test_the_request_in_the_address_is_the_one_opened(auth_client, admin_id):
    """요청이 여럿이면 주소에 적힌 요청을 보여 주고 그 요청만 승인한다."""
    ids = [make_request(expected_version=number, nonce=f"{number:064d}") for number in (31, 32, 33)]
    for approval_id, number in zip(ids, (31, 32, 33)):
        html = auth_client.get(url(approval_id)).get_data(as_text=True)
        assert f"<th>expected version</th><td>{number}</td>" in html
    assert auth_client.post(url(ids[1]), data={"current_password": "testpass"}).status_code == 302
    assert [stored(approval_id).state for approval_id in ids] == ["PENDING", "APPROVED", "PENDING"]


def test_empty_values_are_shown_as_a_dash(auth_client):
    approval_id = make_request()
    row = stored(approval_id)
    row.artifact_sha256 = None
    db_session.commit()
    html = auth_client.get(url(approval_id)).get_data(as_text=True)
    assert "<th>artifact hash</th><td><code>-</code></td>" in html
    assert "<th>expected version</th><td>-</td>" in html and "<th>approved at</th><td>-</td>" in html


@pytest.mark.parametrize("state", ["APPROVED", "RESERVED", "CONSUMED", "EXPIRED", "REVOKED"])
def test_finished_request_has_no_form_and_cannot_be_approved(auth_client, admin_id, state):
    approval_id = make_request(state)
    html = auth_client.get(url(approval_id)).get_data(as_text=True)
    assert "더 이상 승인 대기 상태가 아닙니다." in html and "current_password" not in html
    answer = auth_client.post(url(approval_id), data={"current_password": "testpass"})
    assert answer.status_code == 409
    assert f"승인할 수 없습니다: approval is not PENDING (state={state})." in answer.get_data(as_text=True)
    assert (stored(approval_id).state, stored(approval_id).approved_by_user_id, messages()) == (state, None, [])


def test_expired_request_cannot_be_approved(auth_client, admin_id):
    approval_id = make_request(minutes=-1)
    answer = auth_client.post(url(approval_id), data={"current_password": "testpass"})
    assert answer.status_code == 409 and "approval has expired." in answer.get_data(as_text=True)
    assert stored(approval_id).state == "PENDING" and messages() == []


@pytest.mark.parametrize("form", [{}, {"current_password": ""}, {"current_password": "wrong"}])
def test_wrong_password_is_refused_and_logged(auth_client, admin_id, form):
    approval_id = make_request()
    answer = auth_client.post(url(approval_id), data=form)
    assert answer.status_code == 403 and "현재 비밀번호가 일치하지 않습니다." in answer.get_data(as_text=True)
    assert (stored(approval_id).state, stored(approval_id).approved_at) == ("PENDING", None)
    assert messages() == [(admin_id, f"ops 승인 재인증 실패 (approval={approval_id})")]


def test_approver_is_the_signed_in_person(auth_client, admin_id):
    """화면에서 다른 사람 번호를 보내도 승인한 사람은 로그인한 사람이다."""
    other = User(username="other", password=generate_password_hash("pw"), role="ADMIN", name="다른 관리자")
    db_session.add(other)
    db_session.commit()
    approval_id = make_request()
    forged = {"current_password": "testpass", "approver_user_id": other.id, "approved_by_user_id": other.id, "version": 99}
    answer = auth_client.post(url(approval_id), data=forged)
    assert answer.status_code == 302 and answer.headers["Location"].endswith(url(approval_id))
    row = stored(approval_id)
    assert (row.state, row.approved_by_user_id, row.row_version) == ("APPROVED", admin_id, 2)
    assert row.approved_principal_version == db_session.get(SecurityPrincipalVersion, admin_id).version
    assert abs((row.approved_at - now_utc_naive()).total_seconds()) < 60
    assert messages() == [(admin_id, f"ops 승인 완료 (approval={approval_id}, op=LOCAL_TEST)")]
    assert "승인되었습니다." in auth_client.get(url(approval_id)).get_data(as_text=True)
    assert auth_client.post(url(approval_id), data={"current_password": "testpass"}).status_code == 409


@pytest.mark.parametrize("bad", ["abc", "123", "00000000-0000-4000-8000-00000000000", "%27%20or%201", "00000000-0000-4000-8000-000000000001"])
def test_unknown_number_is_not_found(auth_client, bad):
    assert auth_client.get(url(bad)).status_code == 404
    assert auth_client.post(url(bad), data={"current_password": "testpass"}).status_code == 404


def test_number_in_another_spelling_is_the_same_request(auth_client):
    approval_id = make_request()
    assert auth_client.get(url(approval_id.upper().replace("-", ""))).status_code == 200


@pytest.mark.parametrize("role", OUTSIDERS)
@pytest.mark.parametrize("method", ["get", "post"])
def test_only_admins_can_open_or_approve(app, role, method):
    approval_id = make_request()
    answer = getattr(client_of(app, role), method)(url(approval_id), data={"current_password": "pw"})
    if (role, method) == ("PARTNER", "post"):
        # 협력사 계정이 보내는 것은 앱 전체의 문이 먼저 막는다.
        assert answer.status_code == 403
    else:
        assert answer.status_code == 302 and "/admin/ops" not in answer.headers["Location"].split("?")[0]
    assert "abcdef12" not in answer.get_data(as_text=True)
    assert stored(approval_id).state == "PENDING" and messages() == []
