"""끊긴 동안 기기에 남았다가 늦게 온 초안 저장이, 이미 없어진 초안을 되살리지 않는지 본다."""

from __future__ import annotations

import copy
import datetime
import json

import pytest
from sqlalchemy import delete
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.order_draft_service import format_updated_at
from models import OrderDraft, User
from tests.support import order_new_paths

URL = "/api/erp/order-draft"
LATE = {"X-Foms-Late": "1"}


@pytest.fixture
def staff(client, app, monkeypatch: pytest.MonkeyPatch):
    """마법사를 쓸 수 있는 직원으로 로그인한 화면."""
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "true")
    with app.app_context():
        db_session.add(User(username="late_save", password=generate_password_hash("pw"),
                            role="ADMIN", team="CS", name="시험직원가"))
        db_session.commit()
    client.post("/login", data={"username": "late_save", "password": "pw"})
    return client


def _put(client, key: str, notes: str, headers: dict[str, str]):
    payload = {"schema_version": 1, "step": 1,
               "data": {"customer_name": "시험손님가", "schedule": {"notes": notes}}}
    return client.put(URL, data=json.dumps({"draft_key": key, "step": 1, "payload": payload}),
                      content_type="application/json", headers=headers)


def _row(key: str) -> OrderDraft:
    db_session.expire_all()
    return db_session.query(OrderDraft).filter_by(draft_key=key).one()


def _age_and_write(key: str, notes: str) -> None:
    """그사이 다른 저장이 들어간 것처럼, 내용을 바꾸고 저장 시각을 한 시간 뒤로 민다."""
    row = _row(key)
    payload = copy.deepcopy(row.payload)
    payload["data"]["schedule"]["notes"] = notes
    row.payload = payload
    row.updated_at = row.updated_at + datetime.timedelta(hours=1)
    db_session.commit()


def _notes(key: str) -> list[str]:
    db_session.expire_all()
    rows = db_session.query(OrderDraft).filter_by(draft_key=key).all()
    return [row.payload["data"]["schedule"]["notes"] for row in rows]


def test_late_save_does_not_bring_back_a_gone_draft(staff) -> None:
    saved = _put(staff, "new.late-1", "하나", {}).get_json()["updated_at"]
    assert staff.delete(f"{URL}?key=new.late-1").status_code == 200
    resp = _put(staff, "new.late-1", "둘", {**LATE, "X-If-Match": saved})
    assert (resp.status_code, resp.get_json()) == (410, {"success": False, "error": "DRAFT_GONE"})
    assert _notes("new.late-1") == []


def test_late_save_of_someone_elses_draft_is_not_taken(staff, app) -> None:
    """누가 적었는지 모르는 사본이 다른 직원 로그인으로 오면, 받지도 않고 주인의 글을 보여 주지도 않는다."""
    saved = _put(staff, "new.late-7", "주인의 글", {}).get_json()["updated_at"]
    db_session.add(User(username="late_save_2", password=generate_password_hash("pw"),
                        role="ADMIN", team="CS", name="시험직원나"))
    db_session.commit()
    other = app.test_client()
    other.post("/login", data={"username": "late_save_2", "password": "pw"})
    resp = _put(other, "new.late-7", "남의 글", {**LATE, "X-If-Match": saved})
    assert (resp.status_code, resp.get_json()) == (410, {"success": False, "error": "DRAFT_GONE"})
    assert _notes("new.late-7") == ["주인의 글"]


def test_ordinary_save_still_makes_the_draft_again(staff) -> None:
    saved = _put(staff, "new.late-2", "하나", {}).get_json()["updated_at"]
    staff.delete(f"{URL}?key=new.late-2")
    assert _put(staff, "new.late-2", "둘", {"X-If-Match": saved}).status_code == 200
    assert _notes("new.late-2") == ["둘"]


@pytest.mark.parametrize("headers", [{}, LATE])
def test_save_crossing_a_delete_says_the_draft_is_gone(staff, monkeypatch, headers) -> None:
    """[등록]이나 [삭제]가 초안을 지우는 바로 그때 겹친 저장은 서버 오류가 아니라 '없어졌다'는 답을 받는다."""
    saved = _put(staff, "new.late-8", "하나", {}).get_json()["updated_at"]
    target = order_new_paths.patch_target("apply_draft_fields")
    real = getattr(*target)

    def removed_meanwhile(row, **fields):
        db_session.execute(delete(OrderDraft).where(OrderDraft.draft_key == "new.late-8"),
                           execution_options={"synchronize_session": False})
        real(row, **fields)
        monkeypatch.undo()

    monkeypatch.setattr(*target, removed_meanwhile)
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "true")
    resp = _put(staff, "new.late-8", "둘", {**headers, "X-If-Match": saved})
    assert (resp.status_code, resp.get_json()) == (410, {"success": False, "error": "DRAFT_GONE"})


def test_late_save_still_updates_and_creates(staff) -> None:
    """남아 있는 초안은 고치고, 서버가 한 번도 받지 못한 초안은 새로 만든다."""
    first = _put(staff, "new.late-3", "하나", LATE)
    assert first.status_code == 200
    again = _put(staff, "new.late-3", "둘", {**LATE, "X-If-Match": first.get_json()["updated_at"]})
    assert again.status_code == 200
    assert _notes("new.late-3") == ["둘"]


@pytest.mark.parametrize("headers", [{}, LATE])
def test_same_words_again_are_not_a_conflict(staff, headers) -> None:
    """답을 못 받아 같은 내용을 다시 보내면 충돌이 아니고, 행도 고치지 않는다."""
    old = _put(staff, "new.late-4", "하나", {}).get_json()["updated_at"]
    _age_and_write("new.late-4", "둘")
    now = _row("new.late-4").updated_at
    resp = _put(staff, "new.late-4", "둘", {**headers, "X-If-Match": old})
    body = resp.get_json()
    assert (resp.status_code, body["success"], body["unchanged"]) == (200, True, True)
    assert body["updated_at"] == format_updated_at(now)
    assert _row("new.late-4").updated_at == now
    other = _put(staff, "new.late-4", "셋", {**headers, "X-If-Match": old})
    assert (other.status_code, other.get_json()["error"]) == (409, "CONFLICT")
    assert _notes("new.late-4") == ["둘"]


def test_late_save_without_mark_does_not_cover_a_draft(staff) -> None:
    """첫 저장이 늦게 왔는데 초안이 이미 있으면, 같을 때만 받고 다르면 충돌로 답한다."""
    _put(staff, "new.late-5", "나중 글", {})
    resp = _put(staff, "new.late-5", "처음 글", LATE)
    assert (resp.status_code, resp.get_json()["error"]) == (409, "CONFLICT")
    assert resp.get_json()["current"]["payload"]["data"]["schedule"]["notes"] == "나중 글"
    assert _notes("new.late-5") == ["나중 글"]
    same = _put(staff, "new.late-5", "나중 글", LATE)
    assert (same.status_code, same.get_json()["unchanged"]) == (200, True)


def test_late_first_save_losing_the_race_does_not_cover_the_winner(staff, monkeypatch) -> None:
    """초안이 없는 줄 알고 넣다가 다른 저장에 밀렸을 때도 같은 규칙을 따른다."""
    _put(staff, "new.late-6", "먼저 들어간 글", {})
    target = order_new_paths.patch_target("get_draft")
    real, calls = getattr(*target), []

    def missed_once(*args, **kwargs):
        calls.append(1)
        return None if len(calls) == 1 else real(*args, **kwargs)

    monkeypatch.setattr(*target, missed_once)
    assert _put(staff, "new.late-6", "늦은 글", LATE).status_code == 409
    assert _notes("new.late-6") == ["먼저 들어간 글"]
