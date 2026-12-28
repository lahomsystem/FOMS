"""설치 시공비 — 일 마감(사장님 12-27 "더블체크 완료 되야 당일 마감 · 일 마감 후 시공자들에게 당일 마감 정산 보이게").

- 그날 품목 줄마다 회계 체크가 두 분씩 있고 확인 필요가 없어야 마감한다. 아니면 409 와 까닭. 강제 마감은 된다(12-28).
- 마감한 날은 줄 입력 · 체크를 고칠 수 없다(가불만 된다). 풀면 다시 고칠 수 있다.
- 기사님 폰의 처음 값은 '일 마감한 날만' — 마감하기 전에는 금액이 하나도 없고, 마감하면 그날만 보이고, 풀면 사라진다.
- 마감한 뒤 주문이 바뀌면 회계 화면이 알려 주고, 폰은 마감한 때 금액 그대로다.

저장소가 공개라 단가 · 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, SecurityLog, SystemSetting, User
from tests.domains.test_auth_finance import _make_user
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처
    DAY,
    DENIED,
    MONTH,
    RATE,
    URL,
    _check_all,
    _client,
    _close,
    _extra,
    _order,
    fakes,
    settings_payload,
)
from tests.support.client_helpers import client_logged_in_by_id
from foms.services.installer_pay import home_card, live_cache
from foms.services.installer_pay.phone_daily import MSG_NO_DAY
from foms.services.installer_pay.settings import SETTINGS_KEY
from foms.web.installer_pay import reset_linked_cache_for_tests

OTHER = f"{MONTH}-07"
PAY, OTHER_PAY = f"{RATE * 10:,}", f"{RATE * 20:,}"   # 폭 3000 = 10자, 6000 = 20자
PAGE = "/erp/my-installer-pay"


@pytest.fixture(autouse=True)
def _fresh():
    live_cache.drop()
    reset_linked_cache_for_tests()
    yield
    live_cache.drop()
    reset_linked_cache_for_tests()


@pytest.fixture
def ctx(app, fakes):  # noqa: F811
    """회계팀 · 폰 설정을 손대지 않은 시공비 설정 · 가가의 이틀(5일 10자 · 7일 20자)."""
    crew = int(_make_user("STAFF", "CONSTRUCTION").id)
    value = settings_payload(user_id=crew)
    value.pop("phone_level")
    db_session.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value=value, version=1))
    orders = [_order("손님하나"), _order("손님둘", day=OTHER, width="6000")]
    desk, user = _client(app, "STAFF", "ACCOUNTING")
    return SimpleNamespace(app=app, desk=desk, user=user, crew=crew, phone=client_logged_in_by_id(app, crew), orders=orders,
                           today=fakes)


def _view(client, day=DAY, **params):
    resp = client.get(f"{URL}/month", query_string={"month": MONTH, **({"day": day} if day else {}), **params})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _tick_all(client, day=DAY) -> list[int]:
    """두 사람이 그날 줄을 모두 체크한다."""
    second, _user = _client(client.application, "STAFF", "ACCOUNTING")
    _tick_once(client, day)
    return _tick_once(second, day)


def _tick_once(client, day=DAY) -> list[int]:
    ids = []
    for p in _view(client, day)["people"]:
        for d in p["days"]:
            for ln in d["lines"]:
                if ln["tick"] and (ln["tick"]["done"] or ln["tick"]["mine"]):
                    continue
                resp = client.post(f"{URL}/ticks", json={
                    "work_date": d["day"], "worker_name": p["worker"], "order_id": ln["order_id"], "item_ref": ln["item_ref"],
                    "snapshot": {"item_name": ln["item_name"], "units": ln["units"], "amount": ln["amount"]}})
                assert resp.status_code == 201, resp.get_json()
                ids.append(resp.get_json()["data"]["tick"]["id"])
    return ids


def _close_day(client, day=DAY):
    return client.post(f"{URL}/day-closings", json={"day": day})


def _force(client, day=DAY):
    return client.post(f"{URL}/day-closings", json={"day": day, "force": True})


def _reopen_day(client, day=DAY):
    return client.post(f"{URL}/day-closings/{day}/reopen", json={})


def _phone_html(ctx) -> str:
    resp = ctx.phone.get(f"{PAGE}?month={MONTH}")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def _home(ctx):
    return home_card.home_pay_card(db_session, db_session.get(User, ctx.crew))


def _widen(order_id: int, width: str) -> None:
    order = db_session.get(Order, order_id)
    data = copy.deepcopy(order.structured_data)
    data["items"][0]["spec_width"] = width
    order.structured_data = data
    flag_modified(order, "structured_data")
    db_session.commit()


def test_체크가_모두_끝나야_일_마감한다(ctx) -> None:
    before = _view(ctx.desk)["day_close"]
    assert (before["lines"], before["ticked"], before["can_close"]) == (1, 0, False)
    denied = _close_day(ctx.desk)
    assert denied.status_code == 409 and "체크하지 않은 줄이 1줄" in denied.get_json()["error"]
    assert denied.get_json()["data"]["day_close"]["blocked"]

    _tick_once(ctx.desk)   # 한 사람만 체크해서는 마감하지 못한다
    assert (_view(ctx.desk)["day_close"]["ticked"], _close_day(ctx.desk).status_code) == (0, 409)
    _tick_all(ctx.desk)
    assert _view(ctx.desk)["day_close"]["can_close"] is True
    closed = _close_day(ctx.desk)
    assert closed.status_code == 201, closed.get_json()
    assert closed.get_json()["data"] == {"day": DAY, "people": 1, "lines": 1, "total": RATE * 10}
    data = _view(ctx.desk)
    name = db_session.get(User, ctx.user.id).name
    assert data["day_close"]["closed"] and data["day_close"]["by"] == name and data["day_close"]["changed"] == []
    assert list(_view(ctx.desk, None)["day_closes"]) == [DAY] and _view(ctx.desk, None)["day_close"] is None
    assert _close_day(ctx.desk).status_code == 409
    assert db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_DAY_CLOSED").count() == 1


def test_체크한_뒤_고친_줄은_다시_체크해야_한다(ctx) -> None:
    _tick_all(ctx.desk)
    _widen(ctx.orders[0], "3600")
    assert _view(ctx.desk)["day_close"]["ticked"] == 0
    assert _close_day(ctx.desk).status_code == 409


def test_남은_것이_있어도_강제로_마감하면_폰에_보이고_기록에_남는다(ctx) -> None:
    status = _view(ctx.desk)["day_close"]
    assert (status["can_close"], status["can_force"]) == (False, True)
    done = _force(ctx.desk)
    assert done.status_code == 201, done.get_json()
    assert "체크하지 않은 줄이 1줄" in done.get_json()["data"]["forced"][0]
    data = _view(ctx.desk)
    assert data["day_closes"][DAY]["forced"] is True and data["day_close"]["can_force"] is False
    assert PAY in _phone_html(ctx)
    log = db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_DAY_CLOSED").one()
    assert "강제 마감" in log.message and "1줄" in log.message
    assert _extra(ctx.desk).status_code == 409   # 강제로 마감한 날도 풀기 전에는 고치지 못한다
    assert _reopen_day(ctx.desk).status_code == 200
    _tick_all(ctx.desk)
    assert "forced" not in _force(ctx.desk).get_json()["data"]   # 다 확인했으면 보통 마감이다
    assert _view(ctx.desk)["day_closes"][DAY]["forced"] is False


@pytest.mark.parametrize("day", [f"{MONTH}-20", "2031-04-30"])
def test_내역이_없거나_오지_않은_날은_강제로도_마감하지_못한다(ctx, day) -> None:
    assert _force(ctx.desk, day).status_code == 409


@pytest.mark.parametrize("value", [1, "true", None])
def test_강제는_참이라고_보내야_한다(ctx, value) -> None:
    assert ctx.desk.post(f"{URL}/day-closings", json={"day": DAY, "force": value}).status_code == 409


@pytest.mark.parametrize(("day", "status", "word"), [
    (f"{MONTH}-20", 409, "시공 내역이 없습니다"), ("2031-04-30", 409, "아직 오지 않은 날"), ("3월 5일", 400, "날을"), (None, 400, "날을")])
def test_마감할_수_없는_날(ctx, day, status, word) -> None:
    resp = _close_day(ctx.desk, day)
    assert resp.status_code == status and word in resp.get_json()["error"]


def test_확인_필요가_남은_날은_마감하지_못한다(ctx) -> None:
    order = db_session.get(Order, ctx.orders[0])
    data = copy.deepcopy(order.structured_data)
    data["items"].append({"product_name": "알 수 없는 물건", "spec_width": "3000"})
    order.structured_data = data
    flag_modified(order, "structured_data")
    db_session.commit()
    _tick_all(ctx.desk)
    denied = _close_day(ctx.desk)
    assert denied.status_code == 409 and "확인 필요가" in denied.get_json()["error"]


def test_거른_화면에는_그날_상태를_붙이지_않는다(ctx) -> None:
    assert _view(ctx.desk, worker="가가")["day_close"] is None
    assert _view(ctx.desk, status="done")["day_close"] is None


def test_마감한_날은_고칠_수_없고_풀면_고칠_수_있다(ctx) -> None:
    ticks = _tick_all(ctx.desk)
    assert _close_day(ctx.desk).status_code == 201
    entry = {"work_date": DAY, "worker_name": "가가", "order_id": ctx.orders[0], "item_name": "직접 넣은 것", "units": "1", "work_amount": 1000}
    for resp in (_extra(ctx.desk), ctx.desk.post(f"{URL}/ticks/{ticks[0]}/void", json={}),
                 ctx.desk.post(f"{URL}/manual-lines", json=entry)):
        assert resp.status_code == 409 and "일 마감한 날" in resp.get_json()["error"], resp.get_json()
    assert _extra(ctx.desk, day=OTHER).status_code == 201   # 다른 날은 그대로 고친다
    advance = ctx.desk.post(f"{URL}/entries", json={"kind": "ADVANCE", "work_date": DAY, "worker_name": "가가", "amount": 1000})
    assert advance.status_code == 201, advance.get_json()   # 가불은 일 마감과 상관없다

    assert _reopen_day(ctx.desk).status_code == 200
    assert _view(ctx.desk)["day_closes"] == {}
    assert _extra(ctx.desk).status_code == 409   # 마감을 풀어도 확인 완료한 줄은 잠겨 있다
    assert ctx.desk.post(f"{URL}/ticks/{ticks[0]}/void", json={}).status_code == 200
    assert _extra(ctx.desk).status_code == 201
    assert _reopen_day(ctx.desk).status_code == 409
    assert db_session.query(SecurityLog).filter_by(action="INSTALLER_PAY_DAY_REOPENED").count() == 1


def test_이미_넣은_추가_금액도_마감한_날이면_빼지_못한다(ctx) -> None:
    entry = _extra(ctx.desk).get_json()["data"]["entry"]["id"]
    _tick_all(ctx.desk)
    assert _close_day(ctx.desk).status_code == 201
    assert ctx.desk.post(f"{URL}/entries/{entry}/void", json={"reason": "잘못 넣음"}).status_code == 409


def test_기사님_폰에는_일_마감한_날만_보인다(ctx) -> None:
    html = _phone_html(ctx)
    assert MSG_NO_DAY in html and PAY not in html and OTHER_PAY not in html and _home(ctx) is None

    _tick_all(ctx.desk)
    _close_day(ctx.desk)
    html = _phone_html(ctx)
    assert PAY in html and "일 마감 1일" in html and OTHER_PAY not in html
    ctx.today["value"] = date(2031, 3, 9)
    assert _home(ctx)["net"] == PAY and _home(ctx)["label"] == "3/5 시공비"
    ask = {"month": MONTH, "line_ref": {"day": OTHER, "kind": "item", "order_id": ctx.orders[1], "item_name": "붙박이장"},
           "reason": "UNITS", "message": "확인 부탁"}
    assert ctx.phone.post(f"{URL}/my/inquiries", json=ask).status_code == 400   # 안 보이는 날은 물을 수 없다

    _reopen_day(ctx.desk)
    assert PAY not in _phone_html(ctx) and _home(ctx) is None


def test_남의_마감한_날은_보이지_않는다(ctx) -> None:
    _order("셋", workers=("나나",), width="9000")
    _tick_all(ctx.desk)
    assert _close_day(ctx.desk).status_code == 201
    html = _phone_html(ctx)
    assert PAY in html and f"{RATE * 30:,}" not in html and "나나" not in html


def test_마감한_뒤_주문이_바뀌면_회계에_알리고_폰은_그대로다(ctx) -> None:
    _tick_all(ctx.desk)
    _close_day(ctx.desk)
    _widen(ctx.orders[0], "3600")
    assert _view(ctx.desk)["day_close"]["changed"] == ["가가"]
    assert PAY in _phone_html(ctx) and f"{RATE * 12:,}" not in _phone_html(ctx)


def test_굳힌_내역에_손님_이름과_주소가_없다(ctx) -> None:
    _tick_all(ctx.desk)
    _close_day(ctx.desk)
    kept = db_session.query(SystemSetting).filter(SystemSetting.setting_key.like("installer_pay_day_%")).all()
    assert len(kept) == 2
    for row in kept:
        assert not [word for word in ("손님하나", "서울", "010-", "unit_price") if word in str(row.setting_value)]


def test_달을_마감하면_일_마감도_건드릴_수_없다(ctx) -> None:
    _tick_all(ctx.desk)
    _close_day(ctx.desk)
    _check_all(ctx.desk)
    assert _close(ctx.desk).status_code == 201
    assert _reopen_day(ctx.desk).status_code == 409 and _close_day(ctx.desk, OTHER).status_code == 409


@pytest.mark.parametrize(("role", "team"), DENIED)
def test_회계팀이_아니면_일_마감을_못_한다(ctx, role, team) -> None:
    client, _user = _client(ctx.app, role, team)
    assert _close_day(client).status_code == 403 and _force(client).status_code == 403 and _reopen_day(client).status_code == 403
