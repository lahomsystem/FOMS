"""영업 수수료 주소와 화면의 답이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import copy
import itertools
import json
import re

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from db import db_session
from models import (
    SystemSetting, User,
)
from tests.domains._crew_pay_money_support import answer, boom, partner_user, plain, step, user
from tests.domains._crew_pay_plant_support import broken_commit, web
from tests.domains._commission_money_support import still  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._commission_money_support import (
    DRAWINGS,
    FL,
    MONTH,
    SHAPES,
    by_name,
    change,
    close,
    cut,
    freelancer,
    new,
    old,
    plant,
    twice,
)


API = "/api/sales-commission"


def test_closing_refusals_same(app, still, monkeypatch):
    """마감 · 지급 · 취소가 막히는 까닭과 번호. 막힌 뒤에는 저장된 것이 없어야 한다."""
    def story(home):
        seeded = plant("WITHHOLD_3_3")
        fl, shut = seeded["fl"], home("closing")
        bare, off = freelancer("빈가짜"), freelancer("꺼둔가짜", active=False)
        out: dict = {"거절": [close(home, *args) for args in (
            (fl, "2030-3"), (fl, None), (True, MONTH), ("글", MONTH), (None, MONTH), (seeded["boss"], MONTH), (off, MONTH),
            (fl, "2030-05"), (bare, MONTH), (fl, "2029-12"))]}
        out["첫"] = close(home, fl, "2030-02")
        out["다시"] = [close(home, fl, month) for month in ("2030-02", "2030-01")]
        out["미리"] = [answer(shut.preview_closing, db_session, fl, month) for month in ("2030-02", "2030-01", MONTH, "2030-05", "x")]
        out["미리 빈"] = answer(shut.preview_closing, db_session, bare, MONTH)
        out["둘째"] = close(home, fl, MONTH)
        cancel = lambda number, reason: step(shut.cancel_closing, db_session, number, actor_user_id=1, reason=reason)  # noqa: E731
        paid = lambda number: step(lambda: shut.closing_payload(shut.mark_paid(db_session, number, actor_user_id=1)))  # noqa: E731
        out["취소"] = [cancel(1, "옛것"), cancel(2, ""), cancel(2, None), cancel(2, "가" * 501), cancel(99, "없음"), cancel(2, " 잘못 넣음 ")]
        out["지급"] = [paid(1), paid(1), paid(99)]
        out["지급 뒤"] = cancel(1, "늦음")
        out["이상한 물음"] = [paid("글"), answer(shut.closing_for_month, db_session, "글", MONTH), close(home, fl, MONTH, actor="글"), cancel(2, "비움")]
        first_flush = boom(IntegrityError("꾸민", {}, Exception("겹침")))
        event.listen(Session, "before_flush", first_flush)
        try:
            out["겹침"] = close(home, fl, MONTH)
        finally:
            event.remove(Session, "before_flush", first_flush)
        for row in db_session.query(SystemSetting).all():
            row.setting_value = json.loads(json.dumps(row.setting_value).replace("WITHHOLD_3_3", "OTHER"))
        db_session.commit()
        out["세금 빔"] = [close(home, fl, MONTH), answer(shut.preview_closing, db_session, fl, MONTH)]
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [one["번호"] for one in said["거절"]] == [400, 400, 400, 400, 400, 404, 404, 400, 400, 400]
    assert [one["번호"] for one in said["다시"]] == [409, 409]
    assert [one.get("번호") for one in said["취소"]] == [409, 400, 400, 400, 404, None]
    assert [one.get("번호") for one in said["지급"]] == [None, 409, 404] and said["지급 뒤"]["번호"] == 409
    assert said["이상한 물음"][0]["번호"] == 404 and said["이상한 물음"][1] is None
    assert said["겹침"]["번호"] == 409 and "그사이" in said["겹침"]["글"]
    assert said["세금 빔"][0]["번호"] == 400 and "세금 방식" in said["세금 빔"][0]["글"]
    assert [row["status"] for row in seen["표"]["sales_commission_closings"]] == ["PAID"]


# --------------------------------------------------------------------------
# 4. 회계 주소
# --------------------------------------------------------------------------
def reads(uid) -> tuple:
    return ("/freelancers", f"/rows?user_id={uid}", f"/rows?user_id={uid}&month=2030-03&basis=measurement", "/rows", "/rows?user_id=x",
            f"/rows?user_id={uid}&month=2030-13", f"/rows?user_id={uid}&basis=x", "/rows?user_id=1", f"/closings?user_id={uid}",
            "/closings", f"/closings/preview?user_id={uid}", f"/closings/preview?user_id={uid}&month=x", "/closings/preview",
            "/closings/preview?user_id=1", f"/export.csv?user_id={uid}&month=2030-02", f"/export.csv?user_id={uid}&month=2030-03",
            f"/export.csv?user_id={uid}", "/export.csv?month=2030-02")


def test_accounting_addresses_same(app, still, monkeypatch):
    def story(home):
        seeded = plant("WITHHOLD_3_3")
        ask, fl = web(app, seeded["boss"]), seeded["fl"]
        out: dict = {"마감 전": [ask(path, base=API) for path in reads(fl)]}
        out["마감"] = [ask("/closings", body, base=API) for body in (
            [1], {}, {"user_id": fl}, {"user_id": fl, "month": "2030-02"}, {"user_id": fl, "month": "2030-02"}, {"user_id": fl, "month": MONTH})]
        out["마감 뒤"] = [ask(path, base=API) for path in reads(fl)]
        out["취소"] = [ask("/closings/2", body, method="DELETE", base=API) for body in ([1], {}, {"reason": "잘못"}, {"reason": "또"})]
        out["지급"] = [ask(f"/closings/{number}/paid", {}, base=API) for number in (1, 1, 77)]
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out["고장"] = [ask("/closings", {"user_id": fl, "month": MONTH}, base=API),
                         ask(f"/export.csv?user_id={fl}&month=2030-02", base=API)]
        with broken_commit(IntegrityError("꾸민", {}, Exception("겹침"))):
            out["겹침"] = ask("/closings", {"user_id": fl, "month": MONTH}, base=API)
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [code for code, _ in said["마감 전"]] == [200, 200, 200, 400, 400, 400, 400, 404, 200, 400, 200, 400, 400, 404, 404, 404, 400, 400]
    drawn = by_name(said["마감 전"][1][1]["data"])["품목고객"]["drawings"]
    assert [one["filename"] for one in drawn] == ["a.png", "b.pdf"]
    assert [code for code, _ in said["마감"]] == [400, 400, 400, 201, 409, 201]
    assert said["마감 뒤"][14][0] == 200 and "소득세" in said["마감 뒤"][14][1]
    assert [code for code, _ in said["취소"]] == [400, 400, 200, 404] and [code for code, _ in said["지급"]] == [200, 409, 404]
    assert [code for code, _ in said["고장"]] == [500, 500]
    logged = {row["action"] for row in seen["저장"]["security_logs"]}
    assert {"SALES_COMMISSION_CLOSED", "SALES_COMMISSION_PAID", "SALES_COMMISSION_CLOSING_CANCELLED", "SALES_COMMISSION_EXPORT_CSV"} <= logged


#: 저장 주소로 보내는 본문과 그때 나와야 할 번호. 앞에서 저장한 것이 뒤에 남는다.
SAVES = (
    ([1], 400), ("글", 400), ({"install_cost": "1000"}, 400), ({"install_cost": True}, 400), ({"install_cost": 1.5}, 400),
    ({"install_cost": -1}, 400), ({"install_cost": 10 ** 12 + 1}, 400), ({"rate_override_bp": 10_001}, 400),
    ({"rate_override_bp": -1}, 400), ({"rate_override_bp": "4"}, 400), ({"note": 3}, 400), ({"note": "가" * 501}, 400),
    ({"version": True}, 400), ({"version": "0"}, 400), ({"version": -1}, 400), ({"install_cost": 1, "version": 3}, 409),
    ({"install_cost": 1_200_000, "note": " 메모 "}, 200), ({"install_cost": 1}, 409), ({"rate_override_bp": 700, "version": 1}, 200),
    ({"note": None, "version": 2}, 200), ({"install_cost": None, "rate_override_bp": None, "version": 3}, 200), ({"version": 4}, 200),
    ({"install_cost": 0, "rate_override_bp": 10_000, "note": "가" * 500, "version": 5}, 200),
)


def test_cost_saving_same(app, still, monkeypatch):
    """시공비 · 지정 요율 · 메모를 넣는 주소의 답, 저장된 줄, 남긴 기록."""
    def story(home):
        ids = plant()
        ask, ids = web(app, ids["boss"]), ids["ids"]
        def put(key, body):
            return ask(f"/inputs/{ids.get(key, key)}", body, method="PUT", base=API)
        out: dict = {"차례": [put("하우드", body) for body, _code in SAVES]}
        out["대상"] = {str(key): put(key, {"install_cost": 5}) for key in ("초안", "지움", "협력사", "옛 주문", 9_999, "직원", "시작 전", "하우드 전")}
        with broken_commit(IntegrityError("꾸민", {}, Exception("겹침"))):
            out["겹침"] = put("시공일 엉킴", {"install_cost": 5})
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out["고장"] = put("시공일 엉킴", {"install_cost": 5})
        return out

    seen = twice(monkeypatch, story)
    said = seen["답"]
    assert [code for code, _ in said["차례"]] == [code for _body, code in SAVES]
    assert said["차례"][16][1]["data"]["input"] == {"order_id": 9, "install_cost": 1_200_000, "rate_override_bp": None, "note": "메모", "version": 1}
    assert said["차례"][18][1]["data"]["row"]["commission"] == 91_009
    assert said["차례"][17][1]["data"]["current"]["install_cost"] == 1_200_000
    assert [said["대상"][key][0] for key in ("초안", "지움", "협력사", "옛 주문", "9999", "직원", "시작 전")] == [404] * 5 + [200] * 2
    assert said["대상"]["직원"][1]["data"]["row"] is None
    assert (said["겹침"][0], said["고장"][0]) == (409, 500)
    kept = [row for row in seen["표"]["sales_commission_inputs"] if row["order_id"] == 9]
    assert (kept[0]["install_cost"], kept[0]["rate_override_bp"], kept[0]["version"], kept[0]["updated_by_user_id"]) == (0, 10_000, 6, 1)
    assert sum(row["action"] == "SALES_COMMISSION_INPUT_SAVED" for row in seen["저장"]["security_logs"]) == 8


# --------------------------------------------------------------------------
# 5. 내 수수료 화면
# --------------------------------------------------------------------------
def body_of(said) -> tuple:
    """화면에서 바탕 틀을 뺀 본문만. 거절이면 번호만 남긴다."""
    code, html = said
    if code != 200:
        return code, ""
    start = html.index('<div class="foms-mc">')
    depth = 0
    for tag in re.finditer(r"<(/?)div\b", html[start:]):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return code, html[start:start + tag.end()]
    raise AssertionError("본문이 닫히지 않았다")


@pytest.mark.parametrize("tax", ("NONE", "WITHHOLD_3_3", "VAT_10"))
def test_my_page_same(app, still, monkeypatch, tax):
    """본인 · 대신 보는 회계 · 볼 수 없는 사람이 달 · 기준 · 주문을 바꿔 가며 연 화면."""
    def story(home):
        seeded = plant(tax)
        ids, fl = seeded["ids"], seeded["fl"]
        desk = user("영업", "STAFF", "SALES")
        crowd = {"본인": fl, "회계": seeded["boss"], "영업": desk, "협력사": partner_user("가짜", "SALES")}
        asks = {who: web(app, uid) for who, uid in crowd.items()}

        def look(who, query=""):
            return body_of(asks[who](f"/my-commission?{query}", base="/erp"))
        months = ("", "month=2030-01", "month=2030-02", "month=2030-03", "month=2030-04", "month=2030-05", "month=x", "month=2030-02&basis=x",
                  "month=2030-03&basis=measurement", "month=2030-01&basis=measurement", "basis=measurement", *(f"order={ids[key]}" for key in ("라홈", "하우드 전", "시공일 없음", "실측 빈글")),
                  "order=9999", "order=x", f"order={ids['라홈']}&month=2030-04")
        out: dict = {"마감 전": {query: look("본인", query) for query in months}}
        out["회계"] = {query: look("회계", query) for query in (
            "", f"user_id={fl}", f"user_id={fl}&month=2030-03&basis=measurement", "user_id=999", f"user_id={desk}")}
        out["남"] = [look("영업"), look("영업", f"user_id={fl}"), look("협력사"), web(app)("/my-commission", base="/erp")[0]]
        assert "오류" not in close(home, fl, "2030-02")
        change(ids["라홈"], lambda sd: sd["items"].append({"product_name": "나중 품목", "price": 50_000}))
        change(ids["네이버"], deleted_at="2030-04-02")
        out["3월"] = close(home, fl, MONTH)
        step(lambda: home("closing").closing_payload(home("closing").mark_paid(db_session, 1, actor_user_id=1)))
        out["마감 뒤"] = {query: look("본인", query) for query in months}
        out["회계 마감 뒤"] = look("회계", f"user_id={fl}&month=2030-02")
        return out

    said = twice(monkeypatch, story)["답"]
    before, after = said["마감 전"], said["마감 뒤"]
    assert {code for code, _ in [*before.values(), *after.values()]} == {200}
    now = before["month=2030-03"][1]
    for text in ("이번 10일 받을 돈", "출고가 2,500,123 − 시공비 1,000,000 − 차감 100,034", "57,824원", "요율 정하는 중", "시공비 기다림",
                 "가짜 안방장", "배송", "a.png", "출고가가 아직 없어요.", "아직 마감 전이라 바뀔 수 있어요."):
        assert text in now, text
    assert "실측분 — 마감 전 줄은 예상이에요" in before["month=2030-03&basis=measurement"][1]
    assert "2월 시공 완료분" in before[next(key for key in before if key.startswith("order=") and "month" not in key)][1]
    assert ("세금 빼고" in now, "부가세 더해" in now) == {"NONE": (False, False), "WITHHOLD_3_3": (True, False), "VAT_10": (False, True)}[tax]
    assert [code for code, _ in said["회계"].values()] == [404, 200, 200, 404, 404]
    assert FL in said["회계"][next(key for key in said["회계"] if key.startswith("user_id=") and "&" not in key and key != "user_id=999")][1]
    assert [code[0] if isinstance(code, (list, tuple)) else code for code in said["남"]] == [403, 403, 302, 302]
    assert "확정" in after["month=2030-03"][1] and "지급 완료" in after["month=2030-02"][1]
    assert any(line["kind"] == "ADJUST" for line in said["3월"]["lines"]) and "조정" in after["month=2030-03"][1]
    assert "pending" not in after["month=2030-01"][1] and "아직 마감 전" not in after["month=2030-01"][1]
    assert said["회계 마감 뒤"][0] == 200


def test_order_detail_same():
    odd = (*SHAPES, {"items": [{"product_name": " ", "quantity": "2", "price": "1,000", "spec_rows": [{"w": 1, "d": 2, "h": 3}]}, "글"],
                     "payment": {"free_input": "50,000"}}, {"drawing_current_files": [*DRAWINGS, {}, {"key": ""}, {"key": "orders/drawings/c"}]})
    for shape in odd:
        want, got = (answer(home("statement_detail").build_order_detail, copy.deepcopy(shape)) for home in (old, new))
        assert got == want
    for detail, frozen in itertools.product((None, {}, {"shipping_price": None}, {"shipping_price": 5}), (None, 5, 6, "5", "글")):
        want, got = (home("statement_detail").shipping_changed(detail, frozen) for home in (old, new))
        assert got == want
    assert new("statement_detail").shipping_changed({"shipping_price": 5}, 6) is True


# --------------------------------------------------------------------------
# 6. 차감 알림
# --------------------------------------------------------------------------
def test_deduction_notice_same(app, still, monkeypatch):
    """차감이 생기거나 취소될 때 프리랜서에게 남는 알림과 나가려던 푸시."""
    def story(home):
        seeded = plant()
        note, order_id, fl = home("deduction_notify"), seeded["ids"]["라홈"], seeded["fl"]
        quit_ = freelancer("그만둔가짜")
        db_session.get(User, quit_).is_active = False
        db_session.commit()
        tell = lambda entry, voided=False, number=order_id: note.notify_freelancer_deduction(  # noqa: E731
            db_session, number, entry, voided=voided, actor_user_id=seeded["boss"])
        out = [tell(cut(fl)), tell(cut(fl), True), tell(cut(str(fl), "글", reason=None)), tell(cut(fl), number=seeded["ids"]["이름 없음"]),
               tell("글"), tell(cut(fl, department="CS")), tell(cut("글")), tell(cut(None)), tell(cut(seeded["boss"])), tell(cut(999)),
               tell(cut(quit_)), tell(cut(fl), number=9_999)]
        with broken_commit(SQLAlchemyError("꾸민 고장")):
            out.append(tell(cut(fl)))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(note, "enqueue_push_for_notification", boom(RuntimeError("꾸민 고장")))
            out.append(tell(cut(fl)))
        return out

    seen = twice(monkeypatch, story, still)
    assert seen["답"] == [1, 1, 1, 1] + [0] * 9 + [1]
    assert [kind for kind, _number in seen["밖으로"]] == ["푸시"] * 4
    told = [row["message"] for row in seen["저장"]["notifications"]]
    assert told[:2] == ["라홈고객 주문에 차감 100,001원이 생겼어요 — 가짜 재방문", "라홈고객 주문 차감 100,001원이 취소됐어요"]
    assert len(told) == 5 and plain(told[3]).startswith("#")
