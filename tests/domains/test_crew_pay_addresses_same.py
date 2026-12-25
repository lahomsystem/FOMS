"""시공비 주소의 답과 저장된 줄이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import re
import sys
from datetime import date, datetime

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import db_session
from models import (
    InstallationWorker, InstallerPayEntry, InstallerPayStatement, User,
)
from tests.domains._installer_pay_support import CONFIG, D, M
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._crew_pay_money_support import (
    answer,
    boom,
    forget,
    freeze,
    new,
    old,
    partner_user,
    plain,
    step,
    twice,
    user,
)
from tests.domains._crew_pay_plant_support import (
    SNAP,
    _w,
    broken_commit,
    check_all,
    item,
    order,
    plant_month,
    save_settings,
    see,
    web,
)



#: 줄 입력에서 거절하는 값. 앞의 넷은 받는다.
ENTRY = {"work_date": D, "worker_name": "김일", "kind": "EXTRA", "extra_key": "etc", "amount": 7}
FIX = {"work_date": D, "worker_name": "이이", "kind": "OVERRIDE", "override_target": "ITEM", "order_id": 1, "item_ref": "idx:0", "reason": "협의",
       "amount": "12,345", "auto_amount": 5, "snapshot": SNAP}
ENTRY_BODIES = [
    {**FIX, "override_mode": "RATE_UNITS", "override_units": "2.345", "override_rate": 1_001}, {**ENTRY, "amount": "1,000"}, {**FIX, "work_date": "2026-12-04"},
    {**ENTRY, "kind": "AS_VISIT", "order_id": 2, "as_item_key": "x", "amount": ""}, *({**ENTRY, "amount": v} for v in (None, True, "", "글", "1.5", "inf", -1, 10**12)),
    *({**ENTRY, "work_date": v} for v in (None, "2026-13-01", "12-03", 5)), *({**ENTRY, "worker_name": v} for v in ("", "가" * 200)),
    *({**ENTRY, "kind": v} for v in (None, "없음")), *({**FIX, k: v} for k, v in (
        ("reason", ""), ("reason", "가" * 600), ("override_target", "x"), ("override_mode", "x"), ("order_id", ""), ("order_id", "글"), ("order_id", True), ("order_id", 999),
        ("item_ref", ""), ("item_ref", "가" * 300), ("snapshot", None), ("snapshot", {"item_name": "장"}), ("snapshot", {"item_name": "장", "item_units": "글"}))),
    {**FIX, "override_target": "FREIGHT", "override_mode": "RATE_UNITS"}, {**FIX, "override_target": "FREIGHT", "work_date": "2026-12-05"},
    *({**FIX, "override_mode": "RATE_UNITS", "override_units": u, "override_rate": m} for u, m in ((None, 1), (True, 1), ("글", 1), (-1, 1), (10**9, 1), (1, None))),
    *({**FIX, "kind": "DISMISS", "issue_kind": k, "reason": why} for k, why in (("NO_WORKER", "까닭"), ("x", "까닭"), ("NO_WORKER", ""))),
    *({**ENTRY, "kind": "AS_VISIT", **kw} for kw in ({"order_id": None}, {"order_id": 1, "absent": True}, {"order_id": 1, "slot_worker": "", "amount": 9}, {"order_id": 1, "amount": None})),
    *({**FIX, "kind": "WORKER", "workers": w, "cleared": c} for w, c in (
        ([], False), ("글", False), (["김일", "김일", "이이"], False), (list("가나다라마바사"), False), (["김일"], True), ([], True), (["모르는분"], False))),
    *({**FIX, "kind": "CATEGORY", "category": c} for c in ("", "없는 분류", "몸통", None)),
    *({**ENTRY, "kind": "ADVANCE", "work_date": at} for at in (D, "2027-02-20", "2027-03-20"))]


def test_line_entries_by_address_same(app, quiet, monkeypatch):
    """줄 넣기 · 체크 · 바꿔 넣기 · 지우기가 받는 값과 거절하는 값, 겹쳤을 때와 끊겼을 때."""
    def story(service):
        freeze(monkeypatch)
        user()
        save_settings(service)
        order("한집", item(), item("하프장", "1500"), workers=("김일", "이이"))
        order("두집", item(), day="2026-12-04")
        ask = web(app, 1)
        out = {"넣기": [ask("/entries", b) for b in ENTRY_BODIES], "달": ask(f"/month?month={M}")}
        first = {"work_date": D, "worker_name": "김일", "order_id": 1, "item_ref": "idx:0", "snapshot": {"item_name": "붙박이장", "units": "5", "amount": "글"}}
        made = ask("/ticks", first)
        number = made[1]["data"]["tick"]["id"] if made[0] == 201 else 0
        out["체크"] = [made, *(ask("/ticks", {**first, **kw}) for kw in (
            {"replaces": "글"}, {"replaces": True}, {"replaces": 999}, {"replaces": 1}, {"item_ref": "idx:1", "replaces": number}, {"replaces": number, "snapshot": "글"},
            {"replaces": number}, {"worker_name": ""}, {"order_id": "글"}, {"order_id": 999}, {"work_date": "x"}, {"item_ref": "idx:1"})), ask("/ticks", [1])]
        out["체크 풀기"] = [ask(f"/ticks/{n}/void", {}) for n in (number, number + 1, number + 1, 1, 999)]
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["겹침"] = [ask(p, b) for p, b in (("/entries", ENTRY), ("/ticks", first), ("/manual-lines", {
                "work_date": D, "worker_name": "김일", "item_name": "직접", "work_amount": 9, "units": 1}), ("/ticks/999/void", {}))]
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [ask(f"/ticks/{number + 2}/void", {}), ask("/manual-lines/999/void", {})]
        with monkeypatch.context() as broken:
            for home in (old, new):
                for where in ("month_view", "year_view"):
                    broken.setattr(home(where), "load_settings", boom(SQLAlchemyError("끊김")))
            out["읽다 끊김"] = [ask(p) for p in ("/month?month=2026-11", "/issues?month=2026-11", "/year?year=2025", "/export?month=2026-11",
                                            "/closings/preview?month=2026-11")]
        return out

    said = twice(monkeypatch, story)["답"]
    codes = [one[0] for one in said["넣기"]]
    assert codes[:3] == [201] * 3 and {400, 404} <= set(codes) and codes.count(400) > 25, codes
    assert [one[0] for one in said["체크"]][:7] == [201, 400, 400, 404, 404, 409, 201], said["체크"]


def test_closing_addresses_same(app, quiet, monkeypatch):
    """확인 끝 · 마감 · 돈 드림 · 되돌리기 · 마감 풀기 주소의 답과 남긴 기록."""
    def story(service):
        freeze(monkeypatch)
        user()
        clerk = user("회계둘", "STAFF", "ACCOUNTING")
        save_settings(service)
        order("한집", item(), workers=("김일", "이이"))
        boss, staff = web(app, 1), web(app, clerk)
        people = {p["worker"]: p for p in boss(f"/month?month={M}")[1]["data"]["people"]}
        def mark(name, **kw):
            return {"month": M, "worker_key": people[name]["worker_key"], "checked": True, "fingerprint": people[name]["fingerprint"], **kw}
        out = {"표시": [staff("/checks", b, "PUT") for b in (
            mark("김일"), mark("김일", checked=False), mark("김일"), mark("이이", fingerprint="낡은것"), mark("이이", worker_key="없는분"), {}, [1])]}
        out["마감"] = [staff("/closings/preview?month=" + M), staff("/closings", {"month": M}), staff("/checks", mark("이이"), "PUT"), staff("/closings", {"month": M}),
                     staff("/closings", {"month": M}), staff("/closings", {}), staff("/checks", mark("이이"), "PUT")]
        rows = [r.id for r in db_session.query(InstallerPayStatement).order_by(InstallerPayStatement.id)]
        out["돈 드림"] = [staff(f"/statements/{n}/paid", {}) for n in (rows[0], rows[0], 999)]
        out["되돌림"] = [who(f"/statements/{rows[0]}/paid/undo", b) for who, b in ((staff, {"reason": "잘못"}), (boss, {}), (boss, {"reason": "잘못"}), (boss, {"reason": "또"}))]
        staff(f"/statements/{rows[0]}/paid", {})
        out["못 풂"] = boss(f"/closings/{M}/reopen", {"reason": "고침"})
        boss(f"/statements/{rows[0]}/paid/undo", {"reason": "잘못"})
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [boss(f"/closings/{M}/reopen", {"reason": "고침"}), boss(f"/statements/{rows[1]}/paid", {})]
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["겹침"] = boss(f"/statements/{rows[1]}/paid", {})
        out["풀기"] = [who(f"/closings/{at}/reopen", b) for who, at, b in (
            (staff, M, {"reason": "고침"}), (boss, M, {}), (boss, M, {"reason": "고침"}), (boss, M, {"reason": "또"}), (boss, "x", {"reason": "고침"}))]
        out["뒤"] = boss(f"/month?month={M}")
        return out

    said = twice(monkeypatch, story)["답"]
    codes = {k: [one[0] for one in v] for k, v in said.items() if isinstance(v, list)}
    assert codes["마감"][3] == 201 and codes["마감"][1] == 409 and codes["돈 드림"] == [200, 409, 404], codes
    assert codes["되돌림"][:3] == [403, 400, 200] and codes["풀기"][:3] == [403, 400, 200] and said["못 풂"][0] == 409, codes


def test_together_and_void_same(quiet, monkeypatch):
    """같이 시공한 분 함께 고치기 · 바꿔 넣기 · 무효 · 거리 직접 적기."""
    def story(service):
        me = user()
        save_settings(service)
        both = order("둘이", item(), item("하프장", "1500"), workers=("김일", "이이"))
        order("무상", item(), day=D)
        body = {"kind": "OVERRIDE", "override_target": "ITEM", "override_mode": "AMOUNT", "work_date": D, "worker_name": "김일",
                "order_id": both, "item_ref": "idx:0", "snapshot": SNAP, "reason": "협의", "amount": 30_001,
                "auto_amount": 50_005}
        def group(payload):
            return step(lambda: [[service("entries").entry_dict(x) if x is not None else None for x in pair] for pair in
                                 service("co_install").create_entries(db_session, payload, actor_user_id=me)])

        out = [group(p) for p in (
            {**body, "together": "FIRST"}, {**body, "together": "FIRST"}, {**body, "together": "ALL", "amount": 20_002},
            {**body, "together": "ONE", "item_ref": "idx:1", "snapshot": {"item_name": "하프장", "item_units": "5"}},
            {**body, "together": "모름"}, {**body, "together": "ALL", "worker_name": "박삼"}, body, None)]
        entries = service("entries")
        void = [int(r.id) for r in db_session.query(InstallerPayEntry).filter(InstallerPayEntry.voided_at.is_(None))]
        for number, reason in ((void[0], ""), (void[0], "잘못"), (void[0], "또"), (9_999, "없음")):
            out.append(step(lambda n=number, r=reason: entries.entry_dict(
                entries.void_entry(db_session, n, reason=r, actor_user_id=me))))
        extra = {"kind": "EXTRA", "work_date": D, "worker_name": "김일", "amount": 5}
        out.append(step(lambda: entries.create_entry(db_session, extra, actor_user_id=me)[0].id))
        last = int(db_session.query(InstallerPayEntry).order_by(InstallerPayEntry.id.desc()).first().id)
        for swap in (last, last, 9_999, "글자"):
            out.append(step(lambda r=swap: plain([x.amount for x in entries.create_entry(
                db_session, {**extra, "amount": 7, "replaces": r}, actor_user_id=me)])))
        out.append(see(service))
        return out

    said = twice(monkeypatch, story)["답"]
    assert len(said[0]) == 2, "같이 시공한 분 줄이 함께 고쳐지지 않았다"
    assert "20002" in repr(said[-1])


#: 회계 쪽 읽기 주소와, 거절되는 물음.
READS = ("/month?month=2026-12", "/month?month=2026-12&worker=김일", "/month?month=2026-12&day=2026-12-03", "/month", "/month?month=2026-13",
         "/month?month=2026-12&status=done", "/month?month=2026-12&status=notdone", "/month?month=2026-12&status=x", "/month?day=2026-12-03",
         "/month?day=12-03", "/issues?month=2026-12", "/issues", "/issues?month=x", "/year?year=2026", "/year", "/year?year=26",
         "/closings/preview?month=2026-12", "/closings/preview?month=x", "/export?month=2026-12", "/export?month=2026-12&worker=김일",
         "/export?month=2026-12&worker=없는분", "/export?month=x", "/settings", "/inquiries?month=2026-12", "/inquiries?month=x", "/inquiries",
         "/manual-lines/order/1", "/manual-lines/order/999")


def test_accounting_addresses_same(app, quiet, monkeypatch):
    """회계가 부르는 읽기 주소의 답과, 줄 하나를 넣고 지우는 주소의 답 · 남긴 기록."""
    def story(service):
        ids = plant_month(service)
        for n, name in enumerate(("김일", "이이", "김하나", "빈번호")):
            db_session.add(InstallationWorker(
                external_worker_id=f"w{n}", display_name=name, phone="" if name == "빈번호" else f"010-0000-000{n}",
                is_active=name != "이이"))
        db_session.commit()
        ask = web(app, 1)
        out = {path: ask(path) for path in READS}
        out["운임 미리"] = [ask("/settings/freight-preview", body) for body in (
            {}, {"km": "글"}, {"km": -1}, {"km": 10_001}, {"km": "84.5"}, {"km": 84.4, "rule": None}, {"km": 5, "rule": "글"},
            {"km": 85, "rule": CONFIG.get("freight") or {}}, {"km": 85, "rule": {"base": "글"}}, {"km": 85, "rule": {"base": -1}}, [1])]
        entry = {"work_date": D, "worker_name": "김일", "kind": "EXTRA", "extra_key": "etc", "amount": 1_234}
        out["입력"] = [ask("/entries", b) for b in (entry, {}, [1], {**entry, "amount": "글"}, {**entry, "replaces": 1})]
        out["입력 지움"] = [ask(f"/entries/{n}/void", b) for n, b in ((2, {"reason": "잘못 넣음"}), (2, {"reason": "또"}), (3, {}), (999, {"reason": "없음"}))]
        manual = {"work_date": D, "worker_name": "김일", "item_name": "직접 넣은 것", "work_amount": 9_999, "units": "1.25",
                  "freight_amount": 501, "order_id": ids.two}
        out["직접"] = [ask("/manual-lines", b) for b in (manual, {}, {**manual, "work_amount": -1}, {**manual, "work_amount": "글"}, manual)]
        made = out["직접"][0][1]["data"]["line"]["id"]
        out["직접 고침"] = [ask("/manual-lines", {**manual, "work_amount": 8_888, "replaces": n}) for n in (made, made, 999)]
        out["직접 지움"] = [ask(f"/manual-lines/{n}/void", {}) for n in (made + 1, made + 1, 999)]
        tick = {"work_date": D, "worker_name": "김일", "order_id": ids.two, "item_ref": "idx:0", "kind": "item"}
        out["체크"] = [ask("/ticks", b) for b in (tick, {}, {**tick, "item_ref": "idx:9"}, tick)]
        out["체크 든 달"] = ask("/month?month=2026-12")
        out["체크 풀기"] = [ask(f"/ticks/{n}/void", {}) for n in range(made, made + 6)]
        with broken_commit(SQLAlchemyError("끊김")):
            out["끊김"] = [ask(p, b) for p, b in (
                ("/entries", {**entry, "amount": 4_321}), ("/manual-lines", {**manual, "units": 3}), ("/ticks", tick),
                (f"/entries/{out['입력'][0][1]['data']['entry']['id']}/void", {"reason": "잘못"}))]
        out["표시"] = [ask("/checks", b, "PUT") for b in ({}, {"month": M, "worker": "김일", "checked": True},
                                                       {"month": M, "worker": "없는분", "checked": True})]
        out["마감"] = [ask("/closings", {"month": M}), ask("/closings", {"month": "x"})]
        return out

    said = twice(monkeypatch, story)["답"]
    assert said[READS[0]][1]["data"]["people"] and said[READS[18]][0] == 200 and "김일" in repr(said[READS[18]][3])
    assert said["입력"][0][0] == 201 and said["직접"][0][0] == 201 and said["직접 고침"][0][0] == 201 and said["직접 지움"][0][0] == 200
    assert said["체크"][0][0] == 201, said["체크"]
    assert [one[0] for one in said["끊김"]] == [500] * 4


def same_assets(answered):
    """화면이 싣는 스크립트와 꾸밈의 이름을 옛것으로 맞춘다. 나머지는 글자 그대로 견준다."""
    code, text = answered
    if isinstance(text, str):
        for new_name, old_name in (("dist/crew-pay-my.js", "js/installer_pay/my-statement.js"),
                                   ("dist/crew-pay-my.css", "css/contexts/installer_pay/my-statement.css")):
            text = re.sub(rf"/static/(?:{re.escape(new_name)}|{re.escape(old_name)})(?:\?v=\w+)?", f"/static/{old_name}", text)
    return code, text


def test_my_addresses_same(app, quiet, monkeypatch):
    """기사님이 부르는 주소 — 내 시공비 화면 · 문의 · 시공 홈 칸, 회계의 답과 알림."""
    notices = "foms.services.notifications.installer_pay_inquiry_notice"

    def story(service):
        freeze(monkeypatch)
        plant_month(service)
        me, other, loose, boss = (user("김일", "STAFF", "CONSTRUCTION"), user("이이", "STAFF", "CONSTRUCTION"),
                                  user("안붙음", "STAFF", "CONSTRUCTION"), partner_user())
        waiting = user("에이", "STAFF", "CONSTRUCTION", as_installer=True)
        crew = [{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": me}, _w("이이", user_id=other),
                _w("최에이", user_id=waiting)]
        save_settings(service, workers=crew, phone_level="all", pay_day=10)
        freeze(monkeypatch, date(2026, 12, 20), datetime(2026, 12, 20, 1, 2, 3))
        mine, nobody = web(app, me), web(app)
        out = {"화면": [same_assets(web(app, who)(f"/my-installer-pay{q}", base="/erp")) for who in (me, other, loose, boss) for q in (
            "", "?month=2026-12", "?month=2026-11&ask=1", "?month=x", "?month=2027-05")]}
        line = {"day": D, "kind": "item", "order_id": 1, "item_name": "붙박이장", "item_ref": "idx:0"}
        send = {"month": M, "line_ref": line, "reason": "UNITS", "message": "자수요"}
        whole = {"month": M, "line_ref": {}, "reason": "MISSING_DAY", "message": "하루가 비었어요"}
        out["문의"] = [mine("/my/inquiries", b) for b in (send, whole, {}, {**send, "month": "x"}, {**send, "reason": "없음"})]
        out["남의 문의"] = [web(app, who)("/my/inquiries", send) for who in (other, loose, boss)] + [nobody("/my/inquiries", send)]
        out["내 문의"] = [web(app, who)(f"/my/inquiries{q}") for who in (me, other, loose, boss) for q in ("?month=2026-12", "", "?month=x")]
        out["줄 확인"] = [answer(service("inquiry_lines").assert_my_line, db_session, user_id=u, name=n, month=m, ref=r)
                        for u, n in ((me, "김일"), (other, "이이")) for m in (M, "2027-01") for r in (line, {}, {**line, "item_name": "없는 것"})]
        with broken_commit(SQLAlchemyError("끊김")):
            out["문의 끊김"] = mine("/my/inquiries", {**send, "line_ref": {**line, "item_name": "하프장", "item_ref": "idx:1"}})
        desk = web(app, 1)
        out["회계"] = [desk(f"/inquiries?month={M}{q}") for q in ("", "&worker=김일")]
        out["답"] = [desk(f"/inquiries/{n}", b, "PUT") for n, b in ((1, {}), (1, {"answer": "고쳤습니다"}), (1, {"answer": "또"}), (99, {"answer": "답"}))]
        with broken_commit(SQLAlchemyError("끊김")):
            out["답 끊김"] = desk("/inquiries/2", {"answer": "답"}, "PUT")
        with monkeypatch.context() as broken:
            broken.setattr(f"{notices}.notify_inquiry_answered", boom(RuntimeError("알림 끊김")))
            broken.setattr("foms.areas.crew_pay.routes.inquiries.notify_inquiry_answered", boom(RuntimeError("알림 끊김")))
            out["알림이 깨져도"] = desk("/inquiries/2", {"answer": "답"}, "PUT")
        with monkeypatch.context() as broken:
            broken.setitem(sys.modules, notices, None)
            broken.setattr("foms.areas.crew_pay.routes.inquiries.notify_inquiry_created", boom(ImportError("알림 모듈 없음")))
            out["알림 모듈 없이"] = mine("/my/inquiries", {**whole, "month": "2026-11"})
        out["홈 칸"] = {who: answer(service("home_card").home_pay_card, db_session, db_session.get(User, who) if who else None)
                      for who in (me, other, loose, boss, waiting, 0)}
        check_all(service, M)
        step(service("closing").close_month, db_session, M, actor_user_id=1)
        forget()
        out["마감 뒤"] = [same_assets(web(app, who)("/my-installer-pay", base="/erp")) for who in (me, other)]
        out["마감 뒤 홈"] = [answer(service("home_card").home_pay_card, db_session, db_session.get(User, who)) for who in (me, other)]
        out["마감 뒤 문의"] = [mine("/my/inquiries", {**send, "line_ref": {**line, "item_name": "하프장", "item_ref": "idx:1"}}),
                            answer(service("inquiry_lines").assert_my_line, db_session, user_id=loose, name="없는분", month=M, ref=line)]
        save_settings(service, workers=crew, phone_level="hidden")
        out["막은 뒤"] = [same_assets(mine("/my-installer-pay", base="/erp")), mine("/my/inquiries"), mine("/my/inquiries", send),
                       answer(service("home_card").home_pay_card, db_session, db_session.get(User, me)),
                       answer(service("home_card").linked_worker_name, db_session, me)]
        with monkeypatch.context() as broken:
            for home in (old, new):
                broken.setattr(home("phone_view"), "settings_value", boom(RuntimeError("끊김")))
            out["홈이 깨짐"] = answer(service("home_card").home_pay_card, db_session, db_session.get(User, other))
        return out

    seen = twice(monkeypatch, story, sent=quiet)
    said = seen["답"]
    assert [one[0] for one in said["화면"][::5]] == [200, 200, 200, 302] and "받으실 돈" in said["화면"][0][1]
    assert [one[0] for one in said["문의"]] == [201, 201, 400, 400, 400] and said["알림이 깨져도"][0] == 200
    assert {one[0] for one in said["남의 문의"][1:]} == {401, 403} and seen["밖으로"]
    assert list(said["홈 칸"].values())[0]["net"] != "0" and said["홈이 깨짐"] is None


def test_line_refusals_by_address_same(app, quiet, monkeypatch):
    """내 줄이 아닌 줄 · 이미 문의한 줄은 주소에서도 400 과 까닭으로 거절한다.

    새 주소가 새 구역의 ``inquiry_lines`` 를 부르게 고치면 이 시험이 통과하니, 그때 위의 표시를 지운다.
    """
    def story(service):
        plant_month(service)
        me = user("김일", "STAFF", "CONSTRUCTION")
        save_settings(service, workers=[_w(user_id=me)], phone_level="all")
        ask = web(app, me)
        line = {"day": D, "kind": "item", "order_id": 1, "item_name": "붙박이장"}
        whole = {"month": M, "line_ref": {}, "reason": "MISSING_DAY", "message": "하루가 비었어요"}
        return [ask("/my/inquiries", b) for b in ({**whole, "line_ref": line}, {**whole, "line_ref": line}, whole, whole,
                                                 {**whole, "line_ref": {**line, "order_id": 2}})]

    said = twice(monkeypatch, story)["답"]
    assert [one[0] for one in said] == [201, 400, 201, 400, 400]
