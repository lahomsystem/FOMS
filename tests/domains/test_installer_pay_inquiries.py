"""설치 시공비 — 기사님 문의 API(설계서 2026-12-19-installer-pay-phone-dashboard §3.4).

- 기사님은 로그인 계정에서 서버가 찾는다: 요청 몸의 ``worker_key`` 는 무시하고, 계정이 안 붙으면 403.
- 값이 틀리면 400(달 · 이유 · 줄 · 500자), 남의 문의는 내 목록에 안 나온다.
- 회계 · 관리자만 달별 목록과 답하기(그 밖의 팀은 403). 답은 한 번만(둘째는 409).
- 알림은 커밋 뒤에만 부르고, 알림 모듈이 없거나 터져도 문의는 저장된다.
- 정책 가드를 켜면 시공팀 기사님은 보내고, 시공팀이 아닌 팀에 붙은 기사님은 막힌다(보고 사실).

기사님 이름 · 금액은 모두 지어낸 값이다.
"""
from __future__ import annotations

import sys

import pytest

from db import db_session
from tests.support.crew_pay_paths import SETTINGS_KEY, norm_name, patch_target
from models import InstallerPayInquiry, Order, SystemSetting
from tests.domains.test_auth_finance import _make_user
from tests.support.client_helpers import client_logged_in_by_id
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture

MONTH = "2031-03"
URL = "/api/installer-pay"
ME, OTHER = "가짜기사갑", "가짜기사을"
NOTICE_MODULE = "foms.services.notifications.installer_pay_inquiry_notice"
LINE = {"day": "2031-03-05", "kind": "item", "order_id": 7, "item_ref": "uid-1", "item_name": "붙박이장", "amount": 3_000}


def _uid(role: str, team) -> int:
    return int(_make_user(role, team).id)


def _settings(workers: list[tuple[str, int | None]]) -> None:
    row = db_session.query(SystemSetting).filter_by(setting_key=SETTINGS_KEY).first()
    if row is None:
        row = SystemSetting(setting_key=SETTINGS_KEY, description="설치 시공비 설정", version=1)
        db_session.add(row)
    row.setting_value = {"workers": [{"name": n, "aliases": [], "tax_type": "NONE", "user_id": u} for n, u in workers], "phone_level": "all"}
    db_session.commit()


@pytest.fixture(autouse=True)
def _no_line_check(monkeypatch):
    """이 파일은 가짜 줄로 묻는다 — 줄 확인 · 중복 확인은 ``test_installer_pay_inquiry_guard.py`` 가 따로 본다."""
    monkeypatch.setattr(*patch_target("assert_my_line"), lambda *a, **k: None)


@pytest.fixture
def world(app):
    """기사님 둘(둘 다 시공팀 계정이 붙음) · 계정이 안 붙은 시공팀 직원 · 회계 · 영업."""
    me, other = _uid("STAFF", "CONSTRUCTION"), _uid("STAFF", "CONSTRUCTION")
    _settings([(ME, me), (OTHER, other)])
    return {"app": app, "me": me, "other": other, "loose": _uid("STAFF", "CONSTRUCTION"),
            "acct": _uid("STAFF", "ACCOUNTING"), "admin": _uid("ADMIN", None), "sales": _uid("STAFF", "SALES")}


def _c(world, who):
    return client_logged_in_by_id(world["app"], world[who])


def _ask(client, **over):
    body = {"month": MONTH, "line_ref": dict(LINE), "reason": "UNITS", "message": "3자가 아니라 4자입니다"}
    body.update(over)
    return client.post(f"{URL}/my/inquiries", json=body)


def _rows():
    db_session.expire_all()
    return db_session.query(InstallerPayInquiry).order_by(InstallerPayInquiry.id).all()


def _set_notices(monkeypatch, *, created, answered) -> None:
    monkeypatch.setattr(*patch_target("notify_inquiry_created"), created)
    monkeypatch.setattr(*patch_target("notify_inquiry_answered"), answered)


@pytest.fixture
def notices(monkeypatch):
    """알림 모듈을 가짜로 바꿔 어떤 문의에 몇 번 불렸는지, 그때 이미 커밋돼 있었는지 센다."""
    calls: list[tuple[str, int, str]] = []

    def make(name):
        def fn(db, inquiry, actor_user_id):
            db_session.rollback()  # 커밋 안 된 것이 있었다면 여기서 사라진다
            calls.append((name, int(inquiry.id), inquiry.status))
            return 1
        return fn

    _set_notices(monkeypatch, created=make("created"), answered=make("answered"))
    return calls


# --------------------------------------------------------------------------- #
# 보내기 — 신원은 계정에서
# --------------------------------------------------------------------------- #
def test_create_uses_account_worker_and_ignores_body_worker_key(world, notices):
    res = _ask(_c(world, "me"), worker_key=norm_name(OTHER), user_id=world["other"])
    assert res.status_code == 201, res.get_json()
    body = res.get_json()
    assert body["success"] is True and body["error"] is None
    inq = body["data"]["inquiry"]
    assert (inq["month"], inq["status"], inq["reason"], inq["answer"], inq["answered_at"]) == (MONTH, "OPEN", "UNITS", None, None)
    assert inq["line_ref"] == LINE and inq["created_at"]
    (row,) = _rows()
    assert row.worker_key == norm_name(ME) and row.user_id == world["me"]  # 몸의 남의 이름은 무시
    assert notices == [("created", row.id, "OPEN")]


def test_unlinked_account_gets_403_and_no_row(world, notices):
    res = _ask(_c(world, "loose"))
    assert res.status_code == 403
    assert res.get_json()["success"] is False and "연결" in res.get_json()["error"]
    assert _rows() == [] and notices == []


def test_unlinked_account_cannot_read_mine(world):
    assert _c(world, "loose").get(f"{URL}/my/inquiries?month={MONTH}").status_code == 403


@pytest.mark.parametrize("over", [
    {"month": "2031-13"}, {"month": None}, {"reason": "NOPE"}, {"reason": None}, {"message": "가" * 501},
    {"line_ref": "x"}, {"line_ref": {"day": "2031-04-01"}}, {"line_ref": {"kind": "weird"}},
    {"line_ref": {"order_id": "abc"}},
])
def test_bad_values_give_400(world, notices, over):
    res = _ask(_c(world, "me"), **over)
    assert res.status_code == 400, res.get_json()
    assert res.get_json()["success"] is False and _rows() == [] and notices == []


def test_message_may_be_empty_and_500_chars_pass(world):
    client = _c(world, "me")
    assert _ask(client, message="").status_code == 201
    assert _ask(client, message="가" * 500).status_code == 201
    assert [bool(r.message) for r in _rows()] == [False, True]


def test_line_ref_keeps_only_known_keys(world):
    res = _ask(_c(world, "me"), line_ref={**LINE, "secret": "x", "customer_name": "비밀손님"})
    assert res.status_code == 201
    assert res.get_json()["data"]["inquiry"]["line_ref"] == LINE


def test_not_logged_in_is_401(app):
    assert _ask(app.test_client()).status_code in (401, 403)


# --------------------------------------------------------------------------- #
# 내 것 읽기
# --------------------------------------------------------------------------- #
def test_my_list_has_only_my_inquiries_for_that_month(world):
    _ask(_c(world, "me"))
    _ask(_c(world, "other"), message="남의 문의")
    _ask(_c(world, "me"), month="2031-02")
    res = _c(world, "me").get(f"{URL}/my/inquiries?month={MONTH}")
    assert res.status_code == 200
    items = res.get_json()["data"]["inquiries"]
    assert [i["message"] for i in items] == ["3자가 아니라 4자입니다"]
    assert "worker_key" not in items[0]
    assert _c(world, "me").get(f"{URL}/my/inquiries?month=bad").status_code == 400


# --------------------------------------------------------------------------- #
# 회계 읽기 · 답하기
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("who", ["me", "loose", "sales"])
def test_only_accounting_reads_month_list(world, who):
    assert _c(world, who).get(f"{URL}/inquiries?month={MONTH}").status_code == 403


def test_accounting_list_shows_the_name_as_written_in_settings(world):
    """문의에는 소문자로 바꾼 이름이 저장되지만 회계 목록에는 설정에 적힌 이름이 보인다."""
    _settings([("Hong 홍길동", world["me"])])
    _ask(_c(world, "me"))
    row = _c(world, "acct").get(f"{URL}/inquiries?month={MONTH}").get_json()["data"]["inquiries"][0]
    assert (row["worker_key"], row["worker_name"]) == ("hong 홍길동", "Hong 홍길동")


def test_accounting_list_carries_the_customer_name_of_the_asked_order(world):
    """어느 집 것인지 알아보게 문의한 주문의 고객 이름을 붙인다. 기사님 목록에는 붙이지 않는다."""
    order = Order(received_date="2026-12-01", customer_name="한가람", phone="010-0000-0000", address="지어낸 곳 1",
                  product="붙박이장", status="RECEIVED", is_erp_order=True, structured_data={})
    db_session.add(order)
    db_session.commit()
    order_id = int(order.id)
    for ref in ({**LINE, "order_id": order_id}, {**LINE, "order_id": order_id + 999}, {}):
        assert _ask(_c(world, "me"), line_ref=ref).status_code == 201
    rows = _c(world, "acct").get(f"{URL}/inquiries?month={MONTH}").get_json()["data"]["inquiries"]
    assert [r["customer_name"] for r in reversed(rows)] == ["한가람", "", ""]
    mine = _c(world, "me").get(f"{URL}/my/inquiries?month={MONTH}").get_json()["data"]["inquiries"]
    assert all("customer_name" not in r for r in mine)


def test_accounting_list_open_by_worker_and_worker_filter(world):
    _ask(_c(world, "me"))
    _ask(_c(world, "me"), reason="MATE")
    _ask(_c(world, "other"))
    for who in ("acct", "admin"):
        res = _c(world, who).get(f"{URL}/inquiries?month={MONTH}")
        assert res.status_code == 200
        data = res.get_json()["data"]
        assert len(data["inquiries"]) == 3
        assert data["open_by_worker"] == {norm_name(ME): 2, norm_name(OTHER): 1}
        assert {i["worker_name"] for i in data["inquiries"]} == {ME, OTHER}
    mine = _c(world, "acct").get(f"{URL}/inquiries?month={MONTH}&worker={ME}").get_json()["data"]
    assert len(mine["inquiries"]) == 2 and all(i["worker_key"] == norm_name(ME) for i in mine["inquiries"])
    assert mine["open_by_worker"] == {norm_name(ME): 2, norm_name(OTHER): 1}  # 숫자는 거르지 않은 그 달 전체


def test_accounting_list_carries_waiting_inquiries_of_every_month(world):
    """어느 달을 보든 답을 기다리는 문의가 먼저 온 것부터 모두 온다. 답한 것은 빠지고, 답해도 기록은 그 달 목록에 남는다."""
    first = _ask(_c(world, "me"), month="2031-02", line_ref={}).get_json()["data"]["inquiry"]["id"]
    second = _ask(_c(world, "other")).get_json()["data"]["inquiry"]["id"]
    _ask(_c(world, "me"), reason="MATE")

    def read(query=""):
        return _c(world, "acct").get(f"{URL}/inquiries?month={MONTH}{query}").get_json()["data"]

    waiting = read()["waiting"]
    assert [(w["id"], w["month"], w["worker_name"]) for w in waiting][:2] == [(first, "2031-02", ME), (second, MONTH, OTHER)]
    assert len(waiting) == 3 and len(read(f"&worker={OTHER}")["waiting"]) == 3
    for number in (first, second):
        assert _c(world, "acct").put(f"{URL}/inquiries/{number}", json={"answer": "고쳤습니다"}).status_code == 200
    data = read()
    assert [w["reason"] for w in data["waiting"]] == ["MATE"]
    assert second in [i["id"] for i in data["inquiries"]] and data["open_by_worker"] == {norm_name(ME): 1}


def test_answer_sets_done_and_notifies_after_commit_once(world, notices):
    inq_id = _ask(_c(world, "me")).get_json()["data"]["inquiry"]["id"]
    notices.clear()
    res = _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "4자로 고쳤습니다"})
    assert res.status_code == 200, res.get_json()
    inq = res.get_json()["data"]["inquiry"]
    assert (inq["status"], inq["answer"]) == ("DONE", "4자로 고쳤습니다") and inq["answered_at"]
    (row,) = _rows()
    assert row.status == "DONE" and row.answered_by == world["acct"] and row.answered_at is not None
    assert notices == [("answered", inq_id, "DONE")]
    again = _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "또"})
    assert again.status_code == 409 and notices == [("answered", inq_id, "DONE")]
    listed = _c(world, "admin").get(f"{URL}/inquiries?month={MONTH}").get_json()["data"]["inquiries"][0]
    assert listed["answered_by_name"]
    mine = _c(world, "me").get(f"{URL}/my/inquiries?month={MONTH}").get_json()["data"]["inquiries"][0]
    assert (mine["status"], mine["answer"]) == ("DONE", "4자로 고쳤습니다")


def test_answer_rejects_empty_unknown_and_non_accounting(world):
    inq_id = _ask(_c(world, "me")).get_json()["data"]["inquiry"]["id"]
    assert _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "  "}).status_code == 400
    assert _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "가" * 1001}).status_code == 400
    assert _c(world, "acct").put(f"{URL}/inquiries/99999", json={"answer": "x"}).status_code == 404
    for who in ("me", "sales"):
        assert _c(world, who).put(f"{URL}/inquiries/{inq_id}", json={"answer": "x"}).status_code == 403
    assert _rows()[0].status == "OPEN"


# --------------------------------------------------------------------------- #
# 알림은 저장을 막지 않는다
# --------------------------------------------------------------------------- #
def test_missing_notice_module_still_saves(world, monkeypatch):
    def gone(db, inquiry, actor_user_id):
        raise ImportError("알림 모듈이 없음")

    _set_notices(monkeypatch, created=gone, answered=gone)  # 새 코드는 알림을 미리 import 해 둔다
    monkeypatch.setitem(sys.modules, NOTICE_MODULE, None)  # 옛 코드는 부를 때 import 해서 ImportError
    res = _ask(_c(world, "me"))
    assert res.status_code == 201 and len(_rows()) == 1
    inq_id = res.get_json()["data"]["inquiry"]["id"]
    assert _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "확인"}).status_code == 200


def test_notice_failure_is_swallowed(world, monkeypatch):
    def boom(db, inquiry, actor_user_id):
        raise RuntimeError("알림이 터짐")

    _set_notices(monkeypatch, created=boom, answered=boom)
    res = _ask(_c(world, "me"))
    assert res.status_code == 201
    inq_id = res.get_json()["data"]["inquiry"]["id"]
    assert _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "확인"}).status_code == 200
    assert _rows()[0].status == "DONE"


# --------------------------------------------------------------------------- #
# 정책 가드(CONSTRUCTION_EDIT / INSTALLER_PAY_WRITE)
# --------------------------------------------------------------------------- #
def test_policy_guard_construction_sends_other_team_linked_is_blocked(world, policy_on):  # noqa: F811
    assert _ask(_c(world, "me")).status_code == 201
    prod = _uid("STAFF", "PRODUCTION")
    _settings([(ME, world["me"]), ("가짜생산기사", prod)])
    blocked = _ask(client_logged_in_by_id(world["app"], prod))
    assert blocked.status_code == 403  # 시공팀이 아닌 팀에 붙은 기사님은 가드에 막힌다(보고 사실)
    inq_id = _rows()[0].id
    assert _c(world, "me").put(f"{URL}/inquiries/{inq_id}", json={"answer": "x"}).status_code == 403
    assert _c(world, "acct").put(f"{URL}/inquiries/{inq_id}", json={"answer": "확인"}).status_code == 200
