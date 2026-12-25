"""시공비 새 코드 — 기사님은 자기 것만 보고, 회계가 아닌 사람은 회계 자료를 못 본다.

기사님 둘에게 겹치지 않는 주문을 주고, 한 분의 화면 · 문의 · 파일에 다른 분의 주문 번호나 돈이 섞이지 않는지 본다.
한 분만 따로 셈하는 안쪽 함수도 같은 준비물로 부른다. 주소만 보면 안쪽에서 거르는 조건이 빠져도 놓칠 수 있다.
"""

from __future__ import annotations

import importlib
import re
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from flask import g, session
from werkzeug.exceptions import HTTPException

from db import db_session
from models import InstallerPayEntry, InstallerPayInquiry, InstallerPayStatement, User
from tests.domains._installer_pay_support import D, M
from tests.domains._crew_pay_money_support import TODAY, answer, freeze, new, partner_user, quiet, step, user
from tests.domains._crew_pay_plant_support import _w, check_all, item, order, save_settings, web

__all__ = ["quiet"]
LEVELS = ("all", "closed")
LINE = {"day": D, "kind": "item", "order_id": 1, "item_name": "붙박이장", "item_ref": "idx:0"}


@pytest.fixture
def crew(app, quiet, monkeypatch):
    """기사님 둘과 붙지 않은 직원 · 협력사. 주문 1번은 김일, 2번과 3번은 이이만의 것이다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "crew_pay")
    freeze(monkeypatch)
    new("live_cache").drop()
    importlib.import_module("foms.services.installer_pay.live_cache").drop()
    user()
    ids = {"김일": user("김일", "STAFF", "CONSTRUCTION"), "이이": user("이이", "STAFF", "CONSTRUCTION"),
           "안붙음": user("안붙음", "STAFF", "CONSTRUCTION"), "협력사": partner_user()}
    save_settings(new, workers=[_w(user_id=ids["김일"]), _w("이이", user_id=ids["이이"])], phone_level="all", pay_day=10)
    order("가나손님", item(), workers=("김일",))
    order("다라손님", item(width="4500"), workers=("이이",))
    order("마바손님", item(width="2400"), day="2026-12-04", workers=("이이",))
    return ids


def seen(text) -> set:
    """글에 나온 주문 번호. 기사님 화면은 줄마다 '주문 N' 을 적는다."""
    return {int(n) for n in re.findall(r"주문 (\d+)", text if isinstance(text, str) else repr(text))}


def close() -> None:
    check_all(new, M)
    said = step(new("closing").close_month, db_session, M, actor_user_id=1)
    assert "오류" not in said, said
    db_session.commit()


def linked(number) -> None:
    """기사님 이름에 붙은 계정을 바꾼다."""
    others = [_w(name, user_id=n) for name, n in number.items()]
    save_settings(new, workers=others, phone_level="all", pay_day=10)


def page(app, who, tail=f"?month={M}") -> str:
    code, text = web(app, who)(f"/my-installer-pay{tail}", base="/erp")
    assert code == 200, code
    return text


def view_of(who: int, name: str, month=M) -> dict:
    """새 안쪽 모듈로 셈한 그분 화면 자료."""
    phone = new("phone_view")
    keys = phone.linked_keys(db_session, name)
    row = phone.my_statement(db_session, who, month, keys)
    closed = row is not None or new("statements").is_month_closed(db_session, month)
    return phone.build(db_session, user_id=who, keys=keys, month=month, this_month=month, months=[], row=row,
                       month_closed=closed, ask=None, today=TODAY, link=lambda _m: "")


@pytest.mark.parametrize("closed", (False, True), ids=("마감 전", "마감 뒤"))
def test_my_page_shows_only_my_lines(app, crew, closed):
    if closed:
        close()
    said = {name: page(app, crew[name]) for name in ("김일", "이이")}
    assert {name: seen(text) for name, text in said.items()} == {"김일": {1}, "이이": {2, 3}}
    inside = {name: view_of(crew[name], name) for name in said}
    assert {name: seen(view) for name, view in inside.items()} == {"김일": {1}, "이이": {2, 3}}
    nets = {name: view["hero"]["net"] for name, view in inside.items()}
    assert nets["김일"] != nets["이이"] and nets["김일"] in said["김일"] and nets["이이"] in said["이이"]
    assert nets["이이"] not in said["김일"] and nets["김일"] not in said["이이"]


@pytest.mark.parametrize("closed", (False, True), ids=("마감 전", "마감 뒤"))
def test_unlinked_and_partner_see_nothing(app, crew, closed):
    """붙지 않은 직원은 빈 화면, 협력사는 화면 자체를 못 연다. 주소에 남의 번호를 적어 보내도 같다."""
    if closed:
        close()
    for name in ("김일", "이이"):
        tail = f"?month={M}&user_id={crew[name]}&worker={name}"
        text = page(app, crew["안붙음"], tail)
        assert not seen(text) and "연결되지 않았습니다" in text, tail
        assert seen(page(app, crew["김일"], tail)) == {1}
        code, text = web(app, crew["협력사"])(f"/my-installer-pay{tail}", base="/erp")
        assert code in (302, 403) and not seen(text)
    code, _text = web(app)("/my-installer-pay", base="/erp")
    assert code in (302, 401)


def test_moved_account_does_not_open_old_statement(app, crew):
    """마감 사본은 그때 붙어 있던 계정이면서 지금도 그 기사님인 사람에게만 보인다.

    아무 기사님에게도 붙지 않게 된 계정(이이)은 그때 자기 것이던 명세를 그대로 본다.
    """
    close()
    linked({"김일": crew["안붙음"], "이이": crew["김일"]})
    texts = {name: page(app, crew[name], f"?month={M}") for name in ("김일", "안붙음", "이이")}
    assert {name: seen(text) for name, text in texts.items()} == {"김일": set(), "안붙음": set(), "이이": {2, 3}}
    phone = new("phone_view")
    find = lambda who, name: phone.my_statement(db_session, crew[who], M, phone.linked_keys(db_session, name))  # noqa: E731
    assert find("안붙음", "김일") is None and find("김일", "이이") is None
    assert find("김일", "김일").worker_name == "김일" and find("이이", None).worker_name == "이이"
    assert phone.my_months(db_session, crew["안붙음"], phone.linked_keys(db_session, "김일")) == []


def test_inquiries_stay_mine(app, crew):
    """문의는 내 줄에만 보내고, 목록에는 내가 보낸 것만 나온다. 남의 문의 번호로 줄을 펼칠 수도 없다."""
    send = lambda who, ref, **kw: web(app, crew.get(who))("/my/inquiries", {  # noqa: E731
        "month": M, "line_ref": ref, "reason": "UNITS", "message": f"{who}의 말", **kw})
    theirs = {**LINE, "order_id": 2}
    assert send("김일", LINE)[0] == 201 and send("이이", theirs)[0] == 201
    for who, ref in (("김일", theirs), ("이이", LINE), ("김일", {**LINE, "order_id": 999}), ("안붙음", LINE), ("협력사", LINE), ("없음", LINE)):
        assert send(who, ref)[0] != 201, who
        assert send(who, ref, user_id=crew["이이"], worker_name="이이")[0] != 201, who
    db_session.rollback()
    assert db_session.query(InstallerPayInquiry).count() == 2
    mine = {who: web(app, crew[who])(f"/my/inquiries?month={M}&user_id=2&worker=이이") for who in crew}
    assert [q["message"] for q in mine["김일"][1]["data"]["inquiries"]] == ["김일의 말"]
    assert [q["message"] for q in mine["이이"][1]["data"]["inquiries"]] == ["이이의 말"]
    assert mine["안붙음"][0] == 403 and mine["협력사"][0] == 403 and web(app)(f"/my/inquiries?month={M}")[0] == 401
    number = db_session.query(InstallerPayInquiry.id).filter_by(user_id=crew["이이"]).scalar()
    assert "이이의 말" not in page(app, crew["김일"], f"?month={M}&ask={number}")
    assert "이이의 말" not in repr(view_of(crew["김일"], "김일")) and "김일의 말" in repr(view_of(crew["김일"], "김일"))


@pytest.mark.parametrize("closed", (False, True), ids=("마감 전", "마감 뒤"))
def test_line_check_refuses_other_peoples_lines(crew, closed):
    """새 안쪽 확인 함수 — 남의 줄 · 없는 줄은 400, 남이 같은 줄에 보낸 문의는 내 문의를 막지 않는다."""
    if closed:
        close()
    check = lambda who, name, ref: answer(new("inquiry_lines").assert_my_line, db_session, user_id=crew[who], name=name,  # noqa: E731
                                          month=M, ref=ref)
    db_session.add(InstallerPayInquiry(month=M, user_id=crew["이이"], worker_key="이이", line_ref=LINE, reason="UNITS", message="", status="OPEN"))
    db_session.commit()
    assert check("김일", "김일", LINE) is None
    for who, name, ref in (("김일", "김일", {**LINE, "order_id": 2}), ("이이", "이이", LINE), ("안붙음", "", LINE)):
        assert check(who, name, ref)["번호"] == 400, who


def test_home_card_is_mine(crew, monkeypatch):
    """시공 홈의 받으실 돈 칸은 붙은 기사님에게만, 자기 돈으로 나온다."""
    freeze(monkeypatch, date(2026, 12, 20), datetime(2026, 12, 20, 1, 2, 3))
    card = lambda who: new("home_card").home_pay_card(db_session, db_session.get(User, crew[who]) if who else None)  # noqa: E731
    first, second = card("김일"), card("이이")
    assert first["net"] != second["net"] and first["net"] == view_of(crew["김일"], "김일")["hero"]["net"]
    assert card("안붙음") is None and card("협력사") is None and card("") is None


#: 회계 자료를 못 보는 사람들.
OUTSIDERS = (("보기", "VIEWER", None), ("보기회계", "VIEWER", "ACCOUNTING"), ("상담", "STAFF", "CS"), ("영업", "STAFF", "SALES"),
             ("영업장", "MANAGER", "SALES"), ("시공", "STAFF", "CONSTRUCTION"), ("팀없음", "MANAGER", None))


def accounting_rules(app) -> list:
    """시공비 구역의 회계 주소 전부. 새 주소가 생기면 저절로 들어온다."""
    rules = [r for r in app.url_map.iter_rules() if r.rule.startswith("/api/installer-pay/") and "/my/" not in r.rule]
    assert len(rules) >= 24, [r.rule for r in rules]
    return rules


def test_accounting_addresses_refuse_others(app, crew):
    """회계 주소는 읽기 · 쓰기 모두 관리자와 회계팀만. 거절하면 아무것도 남지 않는다."""
    people = {name: user(name, role, team) for name, role, team in OUTSIDERS}
    people.update({"협력사": crew["협력사"], "협력사회계": partner_user("협력사회계", "ACCOUNTING"), "김일": crew["김일"]})
    body = {"month": M, "worker_name": "김일", "work_date": D, "kind": "EXTRA", "extra_key": "etc", "amount": 5, "order_id": 1, "km": 3,
            "reason": "까닭", "item_ref": "idx:0", "item_name": "직접", "work_amount": 5, "units": 1, "answer": "답", "order_ids": [1]}
    for name, who in [*people.items(), ("없음", None)]:
        ask = web(app, who)
        for rule in accounting_rules(app):
            path = rule.rule.removeprefix("/api/installer-pay")
            for part, value in (("<int:order_id>", "1"), ("<month>", M)):
                path = path.replace(part, value)
            path = "/".join("1" if part.startswith("<") else part for part in path.split("/"))
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                said = ask(path + (f"?month={M}&worker=김일&year=2026" if method == "GET" else ""), None if method == "GET" else body, method)
                assert said[0] == (403 if who else 401), (name, method, path, said)
                assert "손님" not in repr(said), (name, path)
    assert not db_session.query(InstallerPayEntry).count() and not db_session.query(InstallerPayStatement).count()


def as_linked_staff(app, uid, endpoint, path="/", **parts):
    """협력사에 딸렸는데 역할은 회계 직원인 계정으로 view 를 바로 부른 답 번호. DB 가 이런 계정을 막아 앞문으로는 만들 수 없지만,
    구역의 문지기도 역할과 따로 협력사를 막아야 한다."""
    linked = SimpleNamespace(id=uid, name="딸린직원", username="u", role="STAFF", team="ACCOUNTING", is_active=True, partner_org_id=1)
    with app.test_request_context(path):
        session["user_id"], g.current_user = uid, linked
        try:
            return app.make_response(app.view_functions[endpoint](**parts)).status_code
        except HTTPException as error:
            return error.code


def test_accounting_addresses_refuse_linked_staff(app, crew):
    for rule in accounting_rules(app):
        if rule.endpoint.startswith("remake_api."):
            continue   # 재시공 구역의 주소다. 본문을 먼저 읽어, 빈 본문은 문지기 앞에서 400 이다.
        parts = {name: M if name == "month" else 1 for name in rule.arguments}
        assert as_linked_staff(app, 1, rule.endpoint, **parts) == 403, rule.rule


def test_accounting_people_can_open(app, crew):
    """거절만 하는 주소가 되지 않게 — 관리자와 회계팀은 연다."""
    for who in (1, user("회계둘", "STAFF", "ACCOUNTING"), user("회계장", "MANAGER", "ACCOUNTING")):
        code, said = web(app, who)(f"/month?month={M}")
        assert code == 200 and {p["worker"] for p in said["data"]["people"]} == {"김일", "이이"}
        assert web(app, who)(f"/export?month={M}")[0] == 200
    one = web(app, 1)(f"/export?month={M}&worker=김일")
    assert one[0] == 200 and "김일" in repr(one) and "이이" not in repr(one) and "이이" in repr(web(app, 1)(f"/export?month={M}"))


def test_hidden_phone_shows_nothing(app, crew):
    """설정에서 폰을 막으면 자기 것도 보이지 않는다."""
    save_settings(new, workers=[_w(user_id=crew["김일"])], phone_level="hidden")
    assert not seen(page(app, crew["김일"]))
    assert web(app, crew["김일"])(f"/my/inquiries?month={M}")[0] == 403
