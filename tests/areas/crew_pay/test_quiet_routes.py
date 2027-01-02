"""시공비 주소에서 아직 지나가지 않던 거절과 실패를 옛 코드와 견준다. 길 찾기는 가짜다."""
from __future__ import annotations

import pytest
from flask import g
from sqlalchemy.exc import OperationalError

import foms.api.installer_pay.branch_api as old_branch
import foms.api.installer_pay.inquiries_api as old_inquiries
import foms.api.installer_pay.settings_api as old_settings
import foms.areas.crew_pay.routes.branch as new_branch
import foms.areas.crew_pay.routes.inquiries as new_inquiries
import foms.areas.crew_pay.routes.linked as new_linked
import foms.areas.crew_pay.routes.settings as new_settings
import foms.web.installer_pay as old_web
from db import db_session
from foms.services.installer_pay.entries import EntryError
from models import Order, OrderScheduleDate, User
from tests.domains._crew_pay_money_support import boom, new, partner_user, twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import order, save_settings, web
from tests.domains._installer_pay_support import D, M

WORKER = "홍길동"
DB_DOWN = OperationalError("select", {}, Exception("끊김"))


class Maps:
    """길 찾기 · 주소 찾기 흉내. 주소에 '못' 이 있으면 못 찾고 '끊' 이 있으면 터진다."""

    asked: list = []

    def convert_address_with_reason(self, address):
        Maps.asked.append(address)
        if "끊" in address:
            raise RuntimeError("열쇠 없음")
        if "못" in address:
            return None, None, "fail", ""
        return "37.25", "127.25", "success", "road"

    def calculate_route(self, *_args, **_kw):
        Maps.asked.append("길")
        return {"status": "success", "distance_m": 90_500, "distance_km": 90.5}


@pytest.fixture
def maps(monkeypatch):
    for module in (new_settings, old_settings):
        monkeypatch.setattr(module, "FOMSAddressConverter", Maps)
    Maps.asked = []
    return Maps


def branch(name=WORKER, address="가짜시 거점로 1", **origin) -> dict:
    rule = {"from": M, "origin": {"address": address, **origin}, "free_km": 80, "base": 20_000,
            "step_km": 10, "step_pay": 7_000}
    return {"name": name, "aliases": [], "tax_type": "VAT_10", "branch": {"measure": [rule], "monthly_fee": []}}


def house(name="못잰집", located=True) -> int:
    from foms.services.geocode_helpers import compute_address_hash

    address = "가짜시 실측로 7"
    where = {"lat": 37.9, "lng": 127.9, "geocode_status": "success",
             "address_hash": compute_address_hash(address)} if located else {}
    number = order(name, status="MEASURE", address=address, manager_name=WORKER,
                   sd={"schedule": {"measurement": {"date": D}}, "parties": {"manager": {"name": WORKER}}}, **where)
    db_session.query(OrderScheduleDate).filter_by(order_id=number).delete()
    db_session.add(OrderScheduleDate(order_id=number, kind="measurement", date=D, source="beta_schedule"))
    db_session.get(Order, number).structured_data = {**db_session.get(Order, number).structured_data, "items": []}
    db_session.commit()
    return number


def _planted(service, app, located=True, **origin):
    boss = user()
    save_settings(service, workers=[branch(**origin)])
    house(located=located)
    return web(app, boss)


# ── 지사 거리 바로 재기 ───────────────────────────────────────────────────────
AT = {"lat": 37.5, "lng": 127.0}
BODY = {"month": M, "worker_name": WORKER}


@pytest.mark.parametrize("located", [True, False], ids=["좌표_있음", "좌표_없음"])
def test_measure_distances(app, quiet, maps, monkeypatch, located):  # noqa: F811
    def story(service):
        maps.asked.clear()
        ask, emptied = _planted(service, app, located, **AT), []
        with monkeypatch.context() as patch:
            patch.setattr((new_branch if service is new else old_branch).live_cache, "drop",
                          lambda *months: emptied.append(months))
            first = ask("/branch/distances", BODY)
        return [first, ask("/branch/distances", {**BODY, "month": "2027-01"}),
                ask("/branch/distances", {"month": M}), ask("/branch/distances", {**BODY, "worker_name": "김철수"}),
                web(app, user("영업", "STAFF", "SALES"))("/branch/distances", BODY), list(maps.asked), emptied]

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said[0][0] == 200, said[0]
    assert said[1][0] == 400 and said[4][0] == 403
    assert len(said[-1]) == 1, "잰 거리가 폰 화면에 바로 나오게 기억을 비운다"


@pytest.mark.parametrize("error", [EntryError("다시 해 주세요.", 409), ValueError("깨진 값"), DB_DOWN],
                         ids=["거절", "깨진_값", "저장_끊김"])
def test_measure_distances_failure(app, quiet, maps, monkeypatch, error):  # noqa: F811
    from foms.areas.crew_pay.service.entries import EntryError as NewEntryError

    def story(service):
        ask = _planted(service, app, **AT)
        module = new_branch if service is new else old_branch
        raised = error
        if module is new_branch and isinstance(error, EntryError):
            raised = NewEntryError(str(error), error.status)
        with monkeypatch.context() as patch:
            patch.setattr(module, "measure_branch_now", boom(raised))
            return ask("/branch/distances", BODY)

    assert twice(monkeypatch, story, sent=quiet)["답"][0] in (409, 500)


# ── 설정 저장 때 좌표 채우기 ──────────────────────────────────────────────────
SHARED = "가짜시 같은로 3"
ORIGINS = {
    "같은_거점": [branch(address=SHARED), branch("김철수", SHARED)],
    "거점_못찾음": [branch(address="가짜시 못찾는곳")],
    "거점_끊김": [branch(address="가짜시 끊긴곳")],
}


@pytest.mark.parametrize("case", ORIGINS)
def test_origin_coordinates(app, quiet, maps, monkeypatch, case):  # noqa: F811
    def story(service):
        maps.asked.clear()
        ask = web(app, user())
        _status, now = ask("/settings")
        body = {**now["data"]["settings"], "origin": {"address": "가짜시 본사 1"}, "workers": ORIGINS[case]}
        saved = ask("/settings", {"settings": body, "base_version": now["data"]["version"]}, "PUT")
        after = ask("/settings")[1]["data"]["settings"]
        return [saved[0], saved[1].get("error"), after.get("workers"), after.get("origin"), list(maps.asked)]

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said[0] == (200 if case == "같은_거점" else 400), said[:2]
    assert len(said[4]) == 2


@pytest.mark.parametrize("settings", ["글자", None, ["목록"]], ids=["글자", "없음", "목록"])
def test_settings_that_are_not_a_mapping(app, quiet, maps, monkeypatch, settings):  # noqa: F811
    def story(service):
        return web(app, user())("/settings", {"settings": settings, "base_version": 0}, "PUT")

    assert twice(monkeypatch, story, sent=quiet)["답"][0] == 400
    assert not maps.asked


# ── 문의 · 내 시공비 화면 ─────────────────────────────────────────────────────


def _linked(service) -> int:
    uid = user(WORKER, "STAFF", "CONSTRUCTION")
    save_settings(service, workers=[{"name": WORKER, "aliases": [], "tax_type": "NONE", "user_id": uid}])
    return uid


def test_partner_account_is_refused(app, quiet, monkeypatch):  # noqa: F811
    def story(service):
        _linked(service)
        ask = web(app, partner_user("이영희"))
        page = ask("/erp/my-installer-pay", base="")
        return [ask("/my/inquiries?month=" + M), ask("/my/inquiries", {"month": M}), page[0], page[1][:200]]

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said[2] in (302, 403)


@pytest.mark.parametrize("target, path, who", [
    ("list_mine", "/my/inquiries?month=" + M, "기사"),
    ("list_month", "/inquiries?month=" + M, "회계"),
    ("list_month", f"/inquiries?month={M}&worker={WORKER}", "회계"),
])
def test_reading_inquiries_fails(app, quiet, monkeypatch, target, path, who):  # noqa: F811
    def story(service):
        uid, boss = _linked(service), user()
        ask = web(app, uid if who == "기사" else boss)
        with monkeypatch.context() as patch:
            for module in (new_inquiries, old_inquiries):
                patch.setattr(module, target, boom(DB_DOWN))
            return [ask(path), ask("/my/inquiries", {"month": M})[0]]

    assert twice(monkeypatch, story, sent=quiet)["답"][0][0] == 500


@pytest.mark.parametrize("who", ["손님", "협력사", "기사", "회계"])
def test_linked_name_for_each_account(app, quiet, monkeypatch, who):  # noqa: F811
    def story(service):
        uid = _linked(service)
        accounts = {"손님": lambda: None, "협력사": lambda: partner_user("이영희"),
                    "기사": lambda: uid, "회계": lambda: user()}
        account = accounts[who]()
        with app.test_request_context("/"):
            g.current_user = db_session.get(User, account) if account else None
            if service is new:
                return new_linked.current_linked_name(db_session)
            return old_web._current_linked_name(fresh=True)

    assert twice(monkeypatch, story, sent=quiet)["답"] == (WORKER if who == "기사" else None)
