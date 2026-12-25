"""영업 수수료 새 코드 — 프리랜서는 자기 것만 보고, 회계가 아닌 사람은 회계 자료를 못 본다.

프리랜서 둘에게 손님 이름도 금액도 겹치지 않는 주문을 주고, 한 사람의 화면 · 줄 · 마감 · 주문 내용에 다른 사람 것이 섞이지 않는지
본다. 화면만 보면 안쪽에서 거르는 조건이 빠져도 놓칠 수 있어서, 한 사람만 따로 셈하는 안쪽 함수도 직접 부른다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.areas.commission.queries.closings import recent_closings
from models import OrderFreelancerLink, SalesCommissionClosing, SalesCommissionInput, SecurityLog, User
from tests.domains._commission_money_support import FL, MONTH, OTHER, change, close, cut, cuts, freelancer, new, sale, still
from tests.domains.test_commission_addresses_same import API, body_of
from tests.domains._crew_pay_money_support import partner_user, user
from tests.domains._crew_pay_plant_support import web
from tests.domains.test_crew_pay_only_mine import as_linked_staff

__all__ = ["still"]
#: 사람마다 (손님 이름, 화면에 나오는 자기 출고가). 서로의 글이 상대 화면에 나오면 샌 것이다.
MINE = {"가": ("가나고객", "다라고객", "마바고객", "2,111,111"), "나": ("사아고객", "자차고객", "카타고객", "3,222,222")}


@pytest.fixture
def pair(app, still, monkeypatch):
    """프리랜서 둘. 저마다 2월 시공 · 3월 시공 · 시공 전(3월 실측) 주문이 하나씩, 이름 붙은 차감이 하나씩 있다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "commission")
    who = {"회계": user("회계", "STAFF", "ACCOUNTING"), "가": freelancer(FL), "나": freelancer(OTHER)}
    who["주문"] = {}
    for key, name, price in (("가", FL, 2_111_111), ("나", OTHER, 3_222_222)):
        first, second, third, _won = MINE[key]
        ids = [sale(first, manager=name, price=price, cost=100_000, sd=cuts(cut(who["가"], -11_000, "a", reason="가의 차감"),
                                                                        cut(who["나"], -22_000, "b", reason="나의 차감"))),
               sale(second, manager=name, built="2030-03-10", price=price, cost=100_000),
               sale(third, manager=name, stage="PRODUCTION", built="2030-04-20", measured="2030-03-02", price=price, cost=100_000)]
        for oid in ids:
            if not db_session.query(OrderFreelancerLink).filter_by(order_id=oid, user_id=who[key]).first():
                db_session.add(OrderFreelancerLink(order_id=oid, user_id=who[key], relation="MANAGER"))
        db_session.commit()
        who["주문"][key] = ids
    return who


def look(app, who, query="") -> str:
    code, text = body_of(web(app, who)(f"/my-commission?{query}", base="/erp"))
    assert code == 200, (code, query)
    return text


def only(key, text) -> None:
    """``key`` 의 것은 하나라도 있고 상대 것은 하나도 없다."""
    other = "나" if key == "가" else "가"
    text = text if isinstance(text, str) else repr(text)
    assert any(word in text for word in MINE[key]), text[:300]
    assert not [word for word in (*MINE[other], f"{other}의 차감") if word in text]


# --------------------------------------------------------------------------
# 내 수수료 화면
# --------------------------------------------------------------------------
@pytest.mark.parametrize("key, other", (("가", "나"), ("나", "가")))
def test_page_shows_only_mine(app, pair, key, other):
    """달 · 기준을 바꾸거나 주소에 남의 번호를 넣어도 내 줄만 나온다. 마감 전과 마감 뒤 모두."""
    me, them = pair[key], pair[other]
    queries = ("", "month=2030-02", "month=2030-03", "month=2030-03&basis=measurement", f"user_id={them}", f"month=2030-02&user_id={them}",
               f"month=2030-03&basis=measurement&user_id={them}")
    for query in queries:
        text = look(app, me, query)
        only(key, text)
        assert "화면을 보고 있어요" not in text and "user_id=" not in text
    assert f"{key}의 차감" in look(app, me, "month=2030-02")
    for uid in (me, them):
        for month in ("2030-02", MONTH):
            assert "오류" not in close(new, uid, month)
    for query in queries:
        only(key, look(app, me, query))
    won = {number: f"{next(c for c in new('closing').list_closings(db_session, number) if c['month'] == '2030-02')['gross']:,}원"
           for number in (me, them)}
    text = look(app, me, "month=2030-02")
    assert won[me] in text and won[them] not in text and "확정" in text


def test_only_other_closed_shows_no_closing(app, pair):
    """상대만 마감했을 때 내 화면이 마감한 것으로 보이면 안 된다."""
    assert "오류" not in close(new, pair["나"], "2030-02")
    text = look(app, pair["가"], "month=2030-02")
    only("가", text)
    assert "확정" not in text and "아직 마감 전" in text


def test_other_order_number_tells_nothing(app, pair):
    """남의 주문 번호를 넣으면 없는 번호를 넣은 것과 같은 화면이다. 그 주문이 든 달도 알 수 없다."""
    mine, theirs = pair["주문"]["가"], pair["주문"]["나"]
    blank = look(app, pair["가"], "order=99999")
    for number in theirs:
        assert look(app, pair["가"], f"order={number}") == blank
    assert "2월" in look(app, pair["가"], f"order={mine[0]}") and look(app, pair["가"], f"order={mine[0]}") != blank
    assert look(app, pair["가"], f"order={mine[2]}") != blank


def test_page_refuses_everyone_else(app, pair):
    """프리랜서가 아닌 영업 직원 · 다른 팀 · 협력사 · 꺼 둔 프리랜서는 화면을 못 연다. 회계는 고른 사람 것만 본다."""
    outsiders = [user(name, role, team) for name, role, team in OUTSIDERS] + [freelancer("꺼둔가짜", active=False)]
    builder = outsiders[[name for name, _role, _team in OUTSIDERS].index("시공")]
    for who in outsiders:
        for query in ("", f"user_id={pair['가']}", f"user_id={pair['가']}&month=2030-02"):
            # 시공팀은 이 화면에 오기 전에 시공 화면으로 돌려보낸다.
            want = 302 if who == builder else 403
            assert web(app, who)(f"/my-commission?{query}", base="/erp")[0] == want, (who, query)
    for who in (partner_user("협력영업", "SALES"), partner_user("협력회계", "ACCOUNTING"), None):
        assert web(app, who)(f"/my-commission?user_id={pair['가']}", base="/erp")[0] == 302
    only("가", look(app, pair["회계"], f"user_id={pair['가']}&month=2030-02"))
    only("나", look(app, pair["회계"], f"user_id={pair['나']}&month=2030-02"))
    for query in ("", f"user_id={outsiders[0]}", f"user_id={outsiders[-1]}", "user_id=99999"):
        assert web(app, pair["회계"])(f"/my-commission?{query}", base="/erp")[0] == 404, query


# --------------------------------------------------------------------------
# 한 사람만 셈하는 안쪽 함수
# --------------------------------------------------------------------------
@pytest.mark.parametrize("key, other", (("가", "나"), ("나", "가")))
def test_inner_functions_keep_to_one_person(app, pair, key, other):
    me, them, mine = pair[key], pair[other], pair["주문"][key]
    model, shut = new("read_model"), new("closing")
    for basis, want in (("completion", mine[:2]), ("measurement", mine[2:])):
        said = model.commission_rows(db_session, me, MONTH, basis)
        assert [row["order_id"] for row in said["rows"]] == want and not said["near_misses"]
        only(key, said)
    first = model.commission_rows(db_session, me, MONTH)["rows"][0]
    assert [one["reason"] for one in first["deductions"]] == [f"{key}의 차감"]
    assert first["deduction_total"] == {"가": 11_000, "나": 22_000}[key]
    for uid in (me, them):
        assert "오류" not in close(new, uid, "2030-02")
    change(mine[0], lambda sd: sd["settlement"]["deductions"].append(cut(me, -5_000, "늦음")))
    change(pair["주문"][other][0], lambda sd: sd["settlement"]["deductions"].append(cut(them, -7_000, "늦음")))
    only(key, shut.preview_closing(db_session, me, MONTH))
    only(key, shut.list_closings(db_session, me))
    only(key, shut.closing_for_month(db_session, me, "2030-02"))
    assert shut.closing_for_month(db_session, me, MONTH) is None
    lines, skipped = new("adjust").compute_adjustments(db_session, me)
    assert [line["order_id"] for line in lines] == mine[:1] and not skipped
    assert {row.user_id for row in recent_closings(db_session, me)} == {me}


def test_order_details_only_for_linked_orders(app, pair):
    """주문 내용은 나와 이어진 주문만. 번호를 섞어 물어도 남의 것은 빠진다."""
    every = pair["주문"]["가"] + pair["주문"]["나"]
    details = new("statement_detail").order_details
    for key in ("가", "나"):
        with app.app_context():
            assert set(details(db_session, db_session.get(User, pair[key]), every)) == set(pair["주문"][key])
    with app.app_context():
        assert set(details(db_session, db_session.get(User, pair["회계"]), every)) == set(every)
        assert details(db_session, db_session.get(User, pair["가"]), ["글", None, 0]) == {}
        assert details(db_session, None, every) == {}


# --------------------------------------------------------------------------
# 회계 주소
# --------------------------------------------------------------------------
OUTSIDERS = (("영업", "STAFF", "SALES"), ("영업장", "MANAGER", "SALES"), ("보기", "VIEWER", None), ("보기회계", "VIEWER", "ACCOUNTING"),
             ("상담", "STAFF", "CS"), ("시공", "STAFF", "CONSTRUCTION"), ("팀없음", "MANAGER", None))


def accounting_rules(app) -> list:
    """수수료 구역의 회계 주소 전부. 새 주소가 생기면 저절로 들어온다."""
    rules = [rule for rule in app.url_map.iter_rules() if rule.rule.startswith(API + "/")]
    assert len(rules) >= 8, [rule.rule for rule in rules]
    return rules


def test_accounting_addresses_refuse_others(app, pair):
    """프리랜서 본인도 회계 주소는 못 부른다. 거절하면 저장된 것도 남은 기록도 없다."""
    shut = close(new, pair["가"], "2030-02")
    before = [db_session.query(model).count() for model in (SalesCommissionInput, SalesCommissionClosing)]
    logs = db_session.query(SecurityLog).filter(SecurityLog.action.like("SALES_COMMISSION%")).count()
    people = {name: user(name, role, team) for name, role, team in OUTSIDERS}
    people.update({"본인": pair["가"], "다른 프리랜서": pair["나"], "협력영업": partner_user("협력영업", "SALES"),
                   "협력회계": partner_user("협력회계", "ACCOUNTING"), "없음": None})
    body = {"user_id": pair["가"], "month": MONTH, "install_cost": 1, "version": 1, "reason": "까닭"}
    for name, who in people.items():
        ask = web(app, who)
        for rule in accounting_rules(app):
            path = rule.rule.removeprefix(API).replace("<int:order_id>", str(pair["주문"]["가"][0])).replace("<int:closing_id>", str(shut["id"]))
            assert "<" not in path, path
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                tail = f"?user_id={pair['가']}&month=2030-02" if method == "GET" else ""
                said = ask(path + tail, None if method == "GET" else body, method, API)
                assert said[0] == (403 if who else 401), (name, method, path, said)
                assert "고객" not in repr(said), (name, path)
    db_session.rollback()
    db_session.expire_all()
    assert before == [db_session.query(model).count() for model in (SalesCommissionInput, SalesCommissionClosing)]
    assert db_session.query(SalesCommissionClosing).one().status == "CLOSED"
    assert db_session.get(SalesCommissionInput, pair["주문"]["가"][0]).install_cost == 100_000
    assert logs == db_session.query(SecurityLog).filter(SecurityLog.action.like("SALES_COMMISSION%")).count()


def test_linked_staff_is_refused(app, pair):
    """역할이 회계 직원이어도 협력사에 딸렸으면 화면도 회계 주소도 막는다."""
    for rule in accounting_rules(app):
        assert as_linked_staff(app, pair["회계"], rule.endpoint, **dict.fromkeys(rule.arguments, 1)) == 403, rule.rule
    page = next(rule.endpoint for rule in app.url_map.iter_rules() if rule.rule == "/erp/my-commission")
    assert as_linked_staff(app, pair["회계"], page, f"/?user_id={pair['가']}") == 403


def test_accounting_people_can_open(app, pair):
    """거절만 하는 주소가 되지 않게 — 관리자와 회계팀은 열고, 고른 사람 것만 나온다."""
    for uid in (pair["가"], pair["나"]):
        assert "오류" not in close(new, uid, "2030-02")
    for who in (pair["회계"], user("관리", "ADMIN"), user("회계장", "MANAGER", "ACCOUNTING")):
        ask = web(app, who)
        for key in ("가", "나"):
            for path in ("/rows?month=2030-03&", "/closings?", "/closings/preview?month=2030-03&", "/export.csv?month=2030-02&"):
                code, said = ask(f"{path}user_id={pair[key]}", base=API)
                assert code == 200, (path, said)
                only(key, said)
