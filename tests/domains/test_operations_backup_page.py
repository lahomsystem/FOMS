"""백업 상황판과 백업 심박: 서명 · 저장하는 값 · 화면에 뜨는 판정을 주소로 확인한다."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog, SystemSetting
from tests.support.operations_people import OUTSIDERS, client_of

PAGE, HEARTBEAT = "/admin/backup-status", "/api/ops/backup-heartbeat"
SECRET = "test-only"
SENT = {"finished_at": "2026-01-10T11:00:00Z", "key": "db/2026/01/a.age", "size_bytes": 5_242_880,
        "sha256": "a" * 64, "toc_entries": 0, "모르는 칸": "버린다"}
REFUSED = {"success": False, "error": "unauthorized"}


@pytest.fixture
def secret(monkeypatch):
    monkeypatch.setenv("FOMS_BACKUP_HEARTBEAT_SECRET", SECRET)


def sign(raw: bytes, key: str = SECRET) -> str:
    return hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()


def send(client, raw: bytes, signature: str | None):
    from foms.services.backup_status import SIGNATURE_HEADER

    headers = {} if signature is None else {SIGNATURE_HEADER: signature}
    return client.post(HEARTBEAT, data=raw, content_type="application/json", headers=headers)


def saved() -> list[dict]:
    from foms.services.backup_status import HEARTBEAT_SETTING_KEY

    db_session.expire_all()
    return [row.setting_value for row in db_session.query(SystemSetting).filter_by(setting_key=HEARTBEAT_SETTING_KEY)]


def logs() -> list[SecurityLog]:
    return db_session.query(SecurityLog).filter_by(action="OPS_BACKUP_HEARTBEAT").all()


def test_signed_heartbeat_is_saved_without_login(client, secret):
    raw = json.dumps(SENT).encode()
    answer = send(client, raw, sign(raw))
    assert answer.status_code == 200
    kept = {key: SENT[key] for key in ("finished_at", "key", "size_bytes", "sha256", "toc_entries")}
    data = answer.get_json()["data"]
    received = datetime.datetime.fromisoformat(data["received_at"])
    assert abs((received - now_utc_naive()).total_seconds()) < 60
    assert answer.get_json() == {"success": True, "data": {**kept, "received_at": data["received_at"]}}
    assert saved() == [data]
    (log,) = logs()
    assert (log.user_id, log.target_type, log.message) == (None, "OPS", "오프사이트 백업 성공 심박 수신: db/2026/01/a.age")
    assert log.detail == {"finished_at": SENT["finished_at"], "size_bytes": 5_242_880, "toc_entries": 0}


def test_only_the_latest_heartbeat_is_kept(client, secret):
    for key in ("first", "second"):
        raw = json.dumps({"key": key}).encode()
        assert send(client, raw, sign(raw)).status_code == 200
    assert [row["key"] for row in saved()] == ["second"]
    assert len(logs()) == 2


@pytest.mark.parametrize("signature", [None, "", "0" * 64, sign(b"other"), sign(json.dumps(SENT).encode(), "wrong")])
def test_every_wrong_signature_gets_the_same_refusal(client, secret, signature):
    answer = send(client, json.dumps(SENT).encode(), signature)
    assert (answer.status_code, answer.get_json()) == (401, REFUSED)
    assert saved() == [] and logs() == []


@pytest.mark.parametrize("value", [None, "", "  "])
def test_without_a_secret_everything_is_refused(client, monkeypatch, value):
    """비밀 값을 정하지 않았으면 빈 비밀 값으로 만든 서명도 거절한다."""
    monkeypatch.delenv("FOMS_BACKUP_HEARTBEAT_SECRET", raising=False)
    if value is not None:
        monkeypatch.setenv("FOMS_BACKUP_HEARTBEAT_SECRET", value)
    raw = json.dumps(SENT).encode()
    for key in ("", SECRET):
        answer = send(client, raw, sign(raw, key))
        assert (answer.status_code, answer.get_json()) == (401, REFUSED)
    assert saved() == []


@pytest.mark.parametrize("raw", [b"", b"[1]", b"broken", b'"text"', b"null"])
def test_signed_but_unreadable_body_is_refused(client, secret, raw):
    answer = send(client, raw, sign(raw))
    assert (answer.status_code, answer.get_json()) == (400, {"success": False, "error": "invalid payload"})
    assert saved() == [] and logs() == []


def store(hours_ago: float, **more) -> None:
    from foms.services.backup_status import HEARTBEAT_SETTING_KEY

    stamp = (now_utc_naive() - datetime.timedelta(hours=hours_ago)).isoformat(timespec="seconds")
    value = {"finished_at": "2026-01-10T11:00:00Z", "key": "db/a.age", "size_bytes": 5_242_880, "sha256": "a" * 64,
             "toc_entries": 0, "received_at": stamp, **more}
    db_session.add(SystemSetting(setting_key=HEARTBEAT_SETTING_KEY, setting_value=value))
    db_session.commit()


def test_board_without_any_backup(auth_client):
    html = auth_client.get(PAGE).get_data(as_text=True)
    assert "<strong>성공 기록 없음</strong>" in html and "alert-danger" in html
    assert "보관 키" not in html and "기준: 마지막 성공이 30시간을 넘으면 빨강." in html


def test_board_after_a_recent_backup(auth_client):
    store(2)
    html = auth_client.get(PAGE).get_data(as_text=True)
    assert "<strong>정상</strong> — 마지막 성공 2.0시간 전." in html and "alert-success" in html
    for shown in ("2026-01-10T11:00:00Z", "db/a.age", "5.0 MB", "a" * 64, "<td>0</td>"):
        assert shown in html


def test_board_after_a_late_backup(auth_client):
    store(40, size_bytes=None, toc_entries=None, sha256=None, key="<b>x</b>")
    html = auth_client.get(PAGE).get_data(as_text=True)
    assert "<strong>백업이 밀렸습니다</strong> — 마지막 성공이 40.0시간 전입니다 (기준 30시간)." in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
    assert " MB" not in html


@pytest.mark.parametrize("role", OUTSIDERS)
def test_only_admins_see_the_board(app, role):
    store(2)
    answer = client_of(app, role).get(PAGE)
    assert answer.status_code == 302 and PAGE not in answer.headers["Location"].split("?")[0]
