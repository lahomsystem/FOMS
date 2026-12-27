"""기사님 폰 화면 · 문의 · 설정이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import copy
from datetime import datetime
from types import SimpleNamespace


from db import db_session
from models import (
    InstallerPayInquiry, InstallerPayStatement, SystemSetting, User,
)
from tests.domains._installer_pay_support import CONFIG, D, M
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._crew_pay_money_support import (
    TODAY,
    answer,
    config,
    gaps,
    new,
    old,
    partner_user,
    step,
    twice,
    user,
)
from tests.domains._crew_pay_plant_support import (
    FULL_DAYS,
    _w,
    person,
    save_settings,
)



ADVANCED = {"advances": [{"date": "2027-01-08", "amount": 50_000, "memo": "비밀 메모"}, {"date": "언제", "amount": 1},
                         {"amount": 0}, "이상한 값"], "advance_carry_in": 7_000, "advance_carry_out": 3_000,
            "pay_after_advance": 245_432}
ONE_FLOOR = {"days": [FULL_DAYS[1], FULL_DAYS[2]]}
PEOPLE = {
    "3.3%": person(), "부가세": person(tax_type="VAT_10", **ADVANCED), "세금 없음": person(tax_type="NONE", pay=None),
    "모르는 세금": person(tax_type="모름", tax=None), "가불": person(**ADVANCED, checked=True), "낡은 확인": person(
        checked=True, check_stale=True, **{**ADVANCED, "pay_after_advance": None}),
    "0원": person(total=0, pay=0, tax={}), "빼기": person(total=-5_000, pay=-5_000), "한 가지 채움": person(**ONE_FLOOR),
    "빈 달": person(days=[], units_filled=None, adjustments=None, construction=0, freight=0, extras=0, adjustment=0),
    "이름 열쇠": person(worker_key="다른 열쇠", worker="김하나"), "남": person(worker_key="이이", worker="이이")}


def live(one: dict) -> dict:
    """마감 전 셈에는 이상한 날이 섞이지 않는다(굳은 사본만 걸러 읽는다)."""
    return {**copy.deepcopy(one), "days": [copy.deepcopy(d) for d in one.get("days") or [] if isinstance(d, dict)]}


def phone(service, user_id, month, *, name="김일", ask=None, today=TODAY, **kw):
    """폰 화면이 부르는 차례 그대로 화면 자료 한 벌을 만든다."""
    view = service("phone_view")
    keys = view.linked_keys(db_session, name)
    row = view.my_statement(db_session, user_id, month, keys)
    closed = row is not None or service("statements").is_month_closed(db_session, month)
    return answer(view.build, db_session, user_id=user_id, keys=keys, month=month, this_month=today.strftime("%Y-%m"),
                  months=view.my_months(db_session, user_id, keys), row=row, month_closed=closed, ask=ask, today=today,
                  link=lambda m: f"/달/{m}", **kw)


def asked(user_id, month="2027-01", at=datetime(2027, 2, 9, 5, 2), **kw) -> int:
    row = InstallerPayInquiry(**{"month": month, "worker_key": "김일", "user_id": user_id, "line_ref": {}, "reason": "OTHER",
                                 "message": "확인해 주세요", "status": "OPEN", "created_at": at, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def statement(user_id, month="2027-01", name="김일", lines=None, **kw) -> int:
    row = InstallerPayStatement(**{"month": month, "worker_key": name, "worker_name": name, "user_id": user_id, "status": "CLOSED",
                                   "closed_at": datetime(2027, 1, 31, 16), "gross": 312_753, "tax_income": 9_382,
                                   "tax_local": 938, "vat": 0, "net": 302_433, "tax_type": "WITHHOLD_3_3",
                                   "lines": person() if lines is None else lines, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def test_phone_live_month_same(quiet, monkeypatch):
    """마감 전 달의 폰 화면 — 줄 종류 · 세금 · 가불 · 문의 · 공개 수준마다."""
    def story(service):
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        crew = [{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": me},
                {"name": "이이", "aliases": [], "tax_type": "NONE", "user_id": other}]
        ref = {"day": "2027-01-05", "kind": "item", "order_id": 1, "item_name": "붙박이장"}
        asks = [asked(me, line_ref=ref), asked(me, line_ref=ref, status="DONE", answer="고쳤습니다", at=datetime(2027, 2, 10, 0, 30),
                                              answered_at=datetime(2027, 2, 10, 1)),
                asked(me, reason="MISSING_DAY"), asked(me, line_ref={**ref, "order_id": ""}), asked(other, line_ref=ref),
                asked(me, line_ref={"day": "2027-01-28", "kind": "item"}, reason="UNITS")]
        out = {}
        for level, extra in (("all", {"office_phone": "02-000-0000", "pay_day": 10}), ("basic", {}), ("off", {}), ("daily", {})):
            save_settings(service, workers=crew, phone_level=level, **extra)
            for label, one in (*PEOPLE.items(), ("다시", PEOPLE["3.3%"])):   # 끝에 남는 것은 줄이 있는 사람
                for home in (old, new):
                    monkeypatch.setattr(home("live_cache"), "month",
                                        lambda _db, _m, p=one: {"people": [live(p), {"worker": "이이", "worker_key": "이이"}]})
                out[level, label] = phone(service, me, "2027-01")
            for number in (*asks, 999, "글자", ""):
                out[level, "문의", number] = phone(service, me, "2027-01", ask=str(number))
        out["이번 달"] = phone(service, me, "2027-02")
        out["남의 눈"] = phone(service, other, "2027-01", name="이이")
        out["안 붙음"] = [phone(service, me, "2027-01", name=None), phone(service, me, "2027-01", unlinked=True)]
        out["막음"] = answer(service("phone_view").hidden_view)
        out["옛 이름"] = sorted(service("phone_view").linked_keys(db_session, "김일"))
        return out

    said = twice(monkeypatch, story)["답"]
    full = repr(said["all", "3.3%"])
    for word in ("÷ 2명", "재시공이라 절반", "2집이", "한 집 5자가 안 돼서", "하루 4.5자가 안 돼서", "모자란 만큼",
                 "문 닫힘", "재시공 · 붙박이장, 하프장", "직접 넣은 것", "가장 먼 곳 61km", "소득세 3%", "확인 중"):
        assert word in full, word
    assert said["all", "3.3%"]["state"] == "live" and said["all", "남"]["state"] == "empty"
    assert said["all", "가불"]["hero"]["badge"]["kind"] == "check" and said["all", "낡은 확인"]["hero"]["badge"]["kind"] == "wait"
    assert "비밀 메모" not in repr(said) and "소득세" not in repr(said["basic", "3.3%"])
    assert said["all", "문의", 5]["focus_ask"] is None and said["all", "문의", 1]["days"][0]["key"] == "2027-01-05"
    assert said["안 붙음"][1]["state"] == "unlinked"


def test_phone_closed_month_same(quiet, monkeypatch):
    """마감한 달의 폰 화면과 옛 명세서 글 — 굳은 값 그대로 · 지난 달 목록 · 이름을 바꾼 기사님."""
    def story(service):
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        save_settings(service, phone_level="all", workers=[{"name": "김일", "aliases": ["김하나"], "tax_type": "NONE", "user_id": me}])
        paid = {"status": "PAID", "paid_at": datetime(2027, 2, 5, 16)}
        statement(me)
        statement(me, "2026-12", "김하나", **paid, tax_type="VAT_10", vat=31_275, lines=person(**ADVANCED))
        statement(me, "2026-11", tax_type="NONE", lines=person(**ONE_FLOOR), closed_at=None)
        statement(me, "2026-10", tax_type="모름", gross=0, net=0, lines="이상한 값")
        statement(me, "2026-09", gross=-5_000, net=-5_000, lines={"days": ["이상한 값", {"lines": []}, FULL_DAYS[5]]}, **paid)
        statement(me, "2026-08", status="PAID", lines={})
        statement(me, "2026-07")
        statement(me, "2026-06", "다른분")
        statement(me, "2026-05", status="OPEN")
        statement(other, "2026-04", "이이")
        months = [f"2026-{m:02d}" for m in range(3, 13)] + ["2027-01", "2027-02"]
        out = {m: [phone(service, me, m), phone(service, me, m, name=None), phone(service, other, m, name="이이")] for m in months}
        out["달들"] = [answer(service("phone_view").my_months, db_session, u, k) for u in (me, other) for k in (
            None, frozenset({"김일"}))]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said["2027-01"][0]["state"] == "closed" and said["2026-12"][0]["hero"]["badge"]["kind"] == "paid"
    assert said["2026-06"][0]["state"] == "empty" and said["2026-04"][0]["state"] == "empty"
    assert len(said["달들"][0]) == 6


SETTINGS_CASES = {
    "목록 아님": {"workers": "김일"}, "칸 없음": {"workers": None}, "줄이 글": {"workers": ["김일"]}, "이름 없음": {"workers": [_w(" ")]},
    "긴 이름": {"workers": [_w("가" * 200)]}, "별명이 글": {"workers": [_w(aliases="하나")]},
    "별명 거르기": {"workers": [_w(aliases=["김일", "하나", " 하나 ", "", None])]},
    "긴 별명": {"workers": [_w(aliases=["나" * 200])]},
    "다른 분과 같은 별명": {"workers": [_w(), _w("이이", aliases=["김일"])]},
    "뒤에 온 같은 이름": {"workers": [_w(aliases=["이이"]), _w("이이")]}, "두 번": {"workers": [_w(), _w("김 일")]},
    "세금 소문자": {"workers": [_w(tax_type="vat_10")]}, "세금 빈칸": {"workers": [_w(tax_type=None)]},
    "세금 모름": {"workers": [_w(tax_type="모름")]}, "계정 글자": {"workers": [_w(user_id="글자")]},
    "계정 숫자 글": {"workers": [_w(user_id="2")]}, "계정 빈칸": {"workers": [_w(user_id="")]}, "계정 참": {"workers": [_w(user_id=True)]},
    "없는 계정": {"workers": [_w(user_id=999)]}, "계정 두 번": {"workers": [_w(user_id=2), _w("이이", user_id=2)]},
    "시공팀 아님": {"workers": [_w(user_id=3)]}, "전부터 붙은 계정": {"workers": [_w("전부터", user_id=3)]},
    "꺼진 계정": {"workers": [_w(user_id=4)]}, "협력사 계정": {"workers": [_w(user_id=5)]},
    "본사 글": {"origin": "글"}, "본사 틀림": {"origin": {"lat": "x", "lng": 1, "address": "가"}},
    "본사 비움": {"origin": None}, "지급일": {"pay_day": 40}, "전화": {"office_phone": "글자"}, "수준": {"phone_level": "모름"}}
#: 단가표 판 하나를 바꿔 넣는 것들.
VERSION_CASES = [
    {"effective_date": "2026-13-01"}, {"min_day_units": "4.5"}, {"min_day_units": 0}, {"min_day_units": True}, {"min_day_units": "글"},
    {"min_day_units": ""}, {"min_day_units": 21}, {"min_day_units": 1.3}, {"rates": "글"}, {"rates": None}, {"rates": {"장": "1,000"}},
    {"rates": {"장": 1.5}}, {"rates": {"장": 2.0}}, {"rates": {"장": -1}}, {"rates": {"장": True}}, {"rates": {"장": [1]}},
    {"rates": {"장": 10**12}}, {"rates": {"장": 1, " 장 ": 2}}, {"extras": "글"}, {"extras": None}, {"extras": ["글"]},
    {"extras": [{"key": "a", "label": "가", "free_amount": True}, {"key": "a", "label": "나", "unit_price": 1}]},
    {"extras": [{"key": "a", "label": "가", "unit_price": 1, "unit": "나" * 99}]}, {"as_items": "글"}, {"as_items": None}, {"as_items": [5]},
    {"as_items": [{"key": "a", "label": "가", "amount": 1}, {"key": "a", "label": "나", "amount": 1}]}, {"freight": "글"},
    {"freight": {"free_km": "글"}}, {"freight": {"base": -5}}, {"freight": None}, {}]
RULE_CASES = {
    "판이 글": {"price_versions": "글"}, "판 줄이 글": {"price_versions": ["글"]}, "판 없음": {"price_versions": None},
    "같은 날 판": {"price_versions": [CONFIG["price_versions"][0]] * 2}, "규칙이 글": {"category_rules": "글"},
    "규칙 줄이 글": {"category_rules": ["글"]}, "규칙 두 번": {"category_rules": [{"contains": "장", "category": "가"}] * 2},
    "규칙 빈칸": {"category_rules": [{"contains": "-", "category": "가"}]}, "높이가 글": {"height_rules": "글"},
    "높이 줄이 글": {"height_rules": ["글"]}, **{f"높이 {n}": {"height_rules": rows} for n, rows in enumerate((
        [{"from": "가", "to": "나", "max_height": "900"}], [{"from": "가", "to": "나", "max_height": 0}],
        [{"from": "가", "to": "가", "max_height": 9}], [{"from": "가", "to": "나", "max_height": 9}] * 2))}}
REGION_CASES = [None, "글", ["글"], [{"region": ""}], [{"region": "가짜도", "amount": 1_000}, {"region": "가짜도", "amount": 2_000}],
                [{"region": f"가짜{n}", "amount": n} for n in range(60)], [{"region": "가짜시", "amount": "1,500"}],
                [{"region": "가짜시", "amount": -1}], [{"region": "가짜시", "amount": "글"}], [{"name": "가짜시", "amount": 5}]]


def test_settings_same(quiet, monkeypatch):
    """설정 저장 — 기사님 줄 · 지방 운임 줄 · 거절 글 · 낡은 창."""
    def story(service):
        user()
        user("시공", "STAFF", "CONSTRUCTION")
        user("영업", "STAFF", "SALES")
        gone = user("꺼짐", "STAFF", "CONSTRUCTION")
        db_session.get(User, gone).is_active = False
        db_session.commit()
        partner_user()
        settings = service("settings")
        db_session.add(SystemSetting(setting_key="installer_pay_settings", setting_value={"version": 3, "workers": [
            _w("전부터", user_id=3)]}))
        db_session.commit()
        out = {"처음": answer(settings.load_settings, db_session)}
        base = config()
        cases = {**SETTINGS_CASES, **{f"지방 {n}": {"workers": [_w(freight_regions=rows)]} for n, rows in enumerate(REGION_CASES)},
                 **RULE_CASES, **{f"판 {n}": {"price_versions": [{**base["price_versions"][0], **over}]}
                                  for n, over in enumerate(VERSION_CASES)}}
        version = settings.load_settings(db_session)[0]
        for label, over in cases.items():
            body = {**base, **over}
            out[label] = [answer(settings.normalize_settings, db_session, copy.deepcopy(body)),
                          step(settings.save_settings, db_session, body, base_version=version, actor_user_id=1)]
            if not (isinstance(out[label][1], dict) and "오류" in out[label][1]):
                version = settings.load_settings(db_session)[0]
        for old_version in (0, 1, None, "글", True):
            out["낡은 창", str(old_version)] = step(settings.save_settings, db_session, base, base_version=old_version, actor_user_id=1)
        for body in (None, "글", {}):
            out["본문", str(body)] = step(settings.save_settings, db_session, body, base_version=version, actor_user_id=1)
        out["끝"] = answer(settings.load_settings, db_session)
        return out

    said = twice(monkeypatch, story)["답"]
    good = [k for k, v in said.items() if isinstance(v, list) and "오류" not in repr(v[1])]
    bad = [k for k, v in said.items() if isinstance(v, list) and "오류" in repr(v[1])]
    assert len(good) > 8 and len(bad) > 12, (good, bad)


# ── 문의 ─────────────────────────────────────────────────────────────────────


REFS = (None, "글", {}, {"day": 5}, {"day": "2027-1-5"}, {"day": "2026-12-05"}, {"day": "", "kind": ""}, {"day": "2027-01-05"},
        {"kind": "모름"}, {"kind": "item"}, {"order_id": True}, {"order_id": [1]}, {"order_id": "7", "amount": 1.9}, {"order_id": "글"},
        {"amount": ""}, {"amount": "1,000"}, {"item_ref": " " + "가" * 200, "item_name": "나" * 200}, {"item_ref": "", "item_name": 5},
        {"day": "2027-01-05", "kind": "item", "order_id": 3, "item_ref": "idx:0", "item_name": "장", "amount": 5, "몰래": "x"})


def test_inquiries_same(quiet, monkeypatch):
    """문의 받기 · 거르기 · 답하기 · 목록과 알림."""
    from foms.services.notifications import installer_pay_inquiry_notice as old_notice

    def story(service):
        desk = user()
        user("회계둘", "STAFF", "ACCOUNTING")
        me, other = user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION")
        loose = user("안붙음", "STAFF", "CONSTRUCTION")
        crew = [_w(user_id=me), _w("이이", user_id=other)]
        save_settings(service, workers=crew, phone_level="all")
        api = service("inquiries")
        out = {"거르기": [answer(api.clean_line_ref, raw, "2027-01") for raw in REFS]}
        def make(who, **kw):
            return step(lambda: api.inquiry_view(api.create_inquiry(db_session, **{
                "user": db_session.get(User, who), "month": "2027-01", "line_ref": REFS[-1], "reason": "UNITS",
                "message": " 자수요 ", **kw})))
        out["만들기"] = [make(me), make(me, reason="MISSING_DAY", line_ref={}, message=""), make(other), make(loose), make(me, month="2027-1"),
                      make(me, reason="없음"), make(me, message="가" * 501), make(me, line_ref=None), make(me, line_ref=REFS[7])]
        def reply(number, text):
            return step(lambda: api.inquiry_view(api.answer_inquiry(
                db_session, inquiry_id=number, actor=db_session.get(User, desk), answer=text), for_accounting=True))
        out["답"] = [reply(1, " "), reply(1, "가" * 1001), reply(99, "답"), reply(1, " 고쳤습니다 "), reply(1, "또")]
        out["목록"] = [answer(api.list_mine, db_session, user_id=u, month=m) for u in (me, other, loose) for m in ("2027-01", M)]
        out["달"] = [answer(api.list_month, db_session, month="2027-01", worker=w) for w in (None, "김일", "없는분")]
        out["이름"] = [answer(api.linked_worker_name, db_session, u) for u in (me, loose)]
        notice = old_notice if service is old else service("inquiry_notice")
        rows = db_session.query(InstallerPayInquiry).order_by(InstallerPayInquiry.id).all()
        out["알림"] = [notice.notify_inquiry_created(db_session, r) for r in rows]
        out["답 알림"] = [
            notice.notify_inquiry_answered(db_session, rows[0]), notice.notify_inquiry_answered(db_session, rows[0], desk),
            notice.notify_inquiry_created(db_session, rows[0], other),
            notice.notify_inquiry_answered(db_session, SimpleNamespace(id=1, user_id=None)),
            notice.notify_inquiry_created(db_session, SimpleNamespace(id=1)), notice.notify_inquiry_answered(
                db_session, SimpleNamespace(id=1, user_id=me)),
            notice.notify_inquiry_created(db_session, SimpleNamespace(id=5, user_id=None, worker_key="떠난분", line_ref={}, reason="없음",
                                                                      message="", month="2027-01"))]
        save_settings(service, workers=crew, phone_level="off")
        out["막은 뒤"] = notice.notify_inquiry_answered(db_session, rows[0], desk)
        db_session.query(User).filter(User.id.in_([desk, 2])).update({"is_active": False})
        db_session.commit()
        out["받을 사람 없음"] = notice.notify_inquiry_created(db_session, rows[0])
        return out

    seen = twice(monkeypatch, story, sent=quiet)
    said = seen["답"]
    assert said["알림"][0] > 0 and said["답 알림"][0] > 0 and said["막은 뒤"] == 0 and said["받을 사람 없음"] == 0
    assert seen["밖으로"] and seen["저장"]["notifications"]
    assert said["답"][3]["status"] == "DONE" and said["답"][4]["번호"] == 409


# ── 작은 셈 ──────────────────────────────────────────────────────────────────


def test_small_rules_same():
    """규격 읽기 · 시공자가 바뀌었나 · 기억한 거리 쓰기 · 하루 최소 자수 · 모르는 지급 방식."""
    prior = {"before": ["김일"]}
    items = [None, {}, {"spec_height": "2,300"}, {"spec_height": True}, {"spec_width": 1200.4}, {"spec_width": "글"}] + [
        {f"spec_{side}": 5, "spec_rows": rows} for side in ("height", "width") for rows in (
            "글", [], ["글"], [{f"spec_{side}": "2300"}, {side[0]: 2400}], [{f"spec_{side}": ""}, {side[0]: "1710 + 4060"}],
            [{side[0]: 900}, {side[0]: "900"}], [{f"spec_{side}": -3}], [{f"spec_{side}": float("inf")}])]
    changes = [None, {}, {"as_lifecycle": "글"}, {"as_lifecycle": {"cycles": "글"}}] + [
        {"items": [{"uid": "u1", "product_name": "장"}],
         "shipment": {"construction_workers": now, "item_workers": {"u1": ["김일"]}}, "as_lifecycle": {"cycles": cycles}}
        for now in (["김일"], [" 김일 "], ["이이"], []) for cycles in (
            ["글", {}, {"pre_register": {}}], [{"pre_register": {"construction_workers": {"before": []}}}],
            [{"pre_register": {"construction_workers": prior}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {}}}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {"u1": ["김일"]}}}}],
            [{"pre_register": {"construction_workers": prior, "item_workers": {"before": {"u1": ["박삼"]}}}}])]
    said = []
    for home in (old, new):
        read, days = home("order_input"), home("days")
        said.append([
            [answer(read.item_height_mm, one) for one in items], [answer(read.item_width_mm, one) for one in items],
            [answer(read.as_workers_changed, one) for one in changes],
            [answer(days.usable_distance_m, current_hash=a, stored_hash=b, geocode_status=c, remembered_m=d)
             for a, b, c, d in (("가", "가", "success", 5), ("가", "나", "success", 5), ("", "", "success", 5),
                                ("가", "가", "pending", 5), ("가", "가", None, 5), ("가", "가", "success", None))],
            [answer(days.day_min_units, {"price_versions": [{"effective_date": "2026-01-01", "min_day_units": v}]}, D)
             for v in (None, "", True, "4.5", 4.5, 0, -1, "글", "1/0")], answer(days.day_min_units, None, D),
            answer(days.tax_breakdown, 1_000, "모름"),
            [answer(days.tax_breakdown, gross, tax) for gross in (0, -5, 9, 333, 3_334, 12_345, 100_009, 7_777_777)
             for tax in ("WITHHOLD_3_3", "VAT_10", "NONE")]])
    assert not gaps(*said)[:8]
    assert set(said[0][2]) == {True, False} and "오류" in repr(said[0][6]), said[0][2]
