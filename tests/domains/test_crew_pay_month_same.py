"""한 달 시공비 · 마감 · 넘기는 돈이 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

import copy
from types import SimpleNamespace

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import (
    InstallerPayStatement, Order,
    User,
)
from tests.domains._installer_pay_support import D, M
from tests.support.crew_pay_paths import patch_target
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._crew_pay_money_support import (
    TODAY,
    answer,
    gaps,
    new,
    old,
    plain,
    step,
    twice,
    user,
)
from tests.domains._crew_pay_plant_support import (
    _w,
    check_all,
    item,
    order,
    plant_month,
    save_settings,
    see,
    sheet_text,
)



def test_month_same(quiet, monkeypatch):
    """한 달 전체 · 거르기마다 · 확인 필요 묶음."""
    def story(service):
        ids = plant_month(service)
        out = {"입력": ids.acts, "달": see(service, with_basis=True), "묶음": answer(
            service("month_view").month_issues, db_session, M, today=TODAY)}
        for kw in ({"worker": "김하나"}, {"worker": "없는분"}, {"day": D}, {"worker": "이이", "day": "2026-12-05"},
                   {"status": "all"}, {"status": "done"}, {"status": "notdone"}, {"status": "모름"}):
            out[str(kw)] = see(service, **kw)
        out["빈 달"] = see(service, "2026-07")
        out["한 해"] = answer(service("year_view").year_view, db_session, 2026, today=TODAY)
        return out

    said = twice(monkeypatch, story)["답"]
    month = said["달"]
    names = {p["worker"]: p for p in month["people"]}
    assert {"김일", "이이", "박삼"} <= set(names)
    assert all(p["total"] > 0 for name, p in names.items() if name in ("김일", "이이", "박삼"))
    text = repr(month)
    for part in ("remake_open", "33333", "77777", "'fill_overridden': True", "12345", "'freight': 2001", "50000",
                 "'fault_own': True", "'salaried': True", "'absent': True", "8888", "'regional': True"):
        assert part in text, part
    assert len([a for a in said["입력"] if isinstance(a, dict) and "오류" in a]) >= 14
    assert said[str({"status": "모름"})]["오류"] == "ValueError"
    assert len(said[str({"worker": "김하나"})]["people"]) == 1
    assert said[str({"status": "done"})]["people"] != said[str({"status": "notdone"})]["people"]


def widen(order_id: int, width: str) -> None:
    row = db_session.get(Order, order_id)
    sd = copy.deepcopy(row.structured_data)
    sd["items"][0]["spec_width"] = width
    row.structured_data = sd
    flag_modified(row, "structured_data")
    db_session.commit()


JAN, FEB = "2027-01", "2027-02"


def test_closing_and_carry_same(quiet, monkeypatch):
    """확인 끝 → 마감 → 지급 → 뒤늦은 고침 → 다음 달 조정 · 가불 · 모자란 돈 넘김 → 마감 풀기 · 엑셀."""
    def story(service):
        me = user()
        crew = user("김일", "STAFF", "CONSTRUCTION")
        save_settings(service, workers=[{"name": "김일", "aliases": ["김하나"], "tax_type": "WITHHOLD_3_3", "user_id": crew},
                                        {"name": "이이", "aliases": [], "tax_type": "VAT_10"},
                                        {"name": "박삼", "aliases": [], "tax_type": "NONE"}])
        closing, put = service("closing"), service("entries").create_entry
        def do(name, *args, **kw):
            return step(getattr(closing, name), db_session, *args, actor_user_id=me, **kw)

        dec = [order(f"손님{n}", item(width=w), workers=(who,)) for n, (who, w) in enumerate(
            (("김일", "3000"), ("김일", "1050"), ("이이", "2130"), ("박삼", "300")))]
        held = order("이름없음", workers=(), day="2026-12-22")
        jan = [order(f"새해{who}", item(width="900"), workers=(who,), day="2027-01-06") for who in ("김일", "이이", "박삼")]
        out = {}
        for n, body in enumerate(({"month": "2026-13"}, {"month": M}, {"month": M, "worker_key": "김일"}, None,
                                  {"month": M, "worker_key": "없는분", "checked": True},
                                  {"month": M, "worker_key": "김일", "checked": True, "fingerprint": "낡은 것"},
                                  {"month": M, "worker_key": "김일", "checked": False})):
            out[f"확인 {n}"] = do("set_check", body, today=TODAY)
        out["막힌 미리보기"] = answer(closing.closing_preview, db_session, M, today=TODAY)
        out["막힌 마감"] = do("close_month", M, today=TODAY)
        db_session.query(Order).filter(Order.id == held).delete()
        db_session.commit()
        out["확인"] = check_all(service, M)
        out["끄기"] = do("set_check", {"month": M, "worker_key": "이이", "checked": False}, today=TODAY)
        out["덜 확인한 마감"] = do("close_month", M, today=TODAY)
        check_all(service, M)
        out["아직 안 지난 달"] = do("close_month", FEB, today=TODAY)
        out["빈 달"] = do("close_month", "2026-06", today=TODAY)
        out["미리보기"] = answer(closing.closing_preview, db_session, M, today=TODAY)
        out["마감"] = do("close_month", M, today=TODAY)
        out["또 마감"] = do("close_month", M, today=TODAY)
        out["마감 뒤 확인"] = do("set_check", {"month": M, "worker_key": "이이", "checked": False}, today=TODAY)
        out["마감 뒤 입력"] = step(put, db_session, {"kind": "EXTRA", "work_date": D, "worker_name": "김일", "amount": 1},
                              actor_user_id=me)
        out["마감한 달"] = [see(service), see(service, worker="김하나"), see(service, day=D), see(service, status="done")]
        out["엑셀"] = sheet_text(service("export").build_export(see(service)))
        rows = {r.worker_key: int(r.id) for r in db_session.query(InstallerPayStatement).filter_by(month=M)}
        out["지급"] = [do("mark_paid", rows["김일"]), do("mark_paid", rows["김일"]), do("mark_paid", 9_999),
                     do("undo_paid", rows["김일"], reason=""), do("undo_paid", rows["김일"], reason="잘못 누름"),
                     do("undo_paid", rows["김일"], reason="또"), do("mark_paid", rows["김일"]), do("mark_paid", rows["박삼"])]
        widen(dec[0], "1200")     # 드린 달이 뒤늦게 줄었다 → 다음 달에서 뺀다
        widen(dec[2], "3000")     # 아직 안 드린 달이 늘었다 → 알림
        widen(dec[3], "2400")     # 드린 달이 늘었다 → 다음 달에 더한다
        out["다음 달"] = see(service, JAN, with_basis=True)
        out["가불"] = [step(lambda p=p: plain(put(db_session, p, actor_user_id=me)[0].amount)) for p in (
            {"kind": "ADVANCE", "work_date": "2027-01-10", "worker_name": "박삼", "amount": 900_000},
            {"kind": "ADVANCE", "work_date": "2027-01-11", "worker_name": "이이", "amount": 1_000},
            {"kind": "ADVANCE", "work_date": D, "worker_name": "이이", "amount": 1_000})]
        out["가불 넣은 달"] = see(service, JAN)
        out["1월 엑셀"] = sheet_text(service("export").build_export(see(service, JAN)))
        out["1월 확인"] = check_all(service, JAN)
        out["1월 마감"] = do("close_month", JAN, today=TODAY)
        out["2월"] = see(service, FEB)
        out["못 푸는 달"] = do("reopen_month", M, reason="다시")
        out["까닭 없음"] = do("reopen_month", JAN, reason=" ")
        out["풀기"] = do("reopen_month", JAN, reason="다시 셈")
        out["또 풀기"] = do("reopen_month", JAN, reason="다시 셈")
        out["푼 뒤"] = see(service, JAN)
        widen(jan[0], "300")
        out["한 해"] = answer(service("year_view").year_view, db_session, 2027, today=TODAY)
        out["이름"] = [service("export").export_file_names(M), service("export").export_file_names(M, "김일")]
        return out

    said = twice(monkeypatch, story)
    out = said["답"]
    assert out["마감"].get("오류") is None and out["1월 마감"].get("오류") is None and out["풀기"].get("오류") is None
    moved = {p["worker"]: p for p in out["다음 달"]["people"]}
    assert moved["김일"]["adjustment"] < 0 < moved["박삼"]["adjustment"] and moved["이이"]["adjustment"] == 0
    assert out["다음 달"]["closing"]["notices"]
    assert out["못 푸는 달"]["번호"] == 409
    left = {p["worker"]: p["advance_carry_in"] for p in out["2월"]["people"]}
    assert 0 < left["박삼"] < 900_000, "못 뺀 가불이 다음 달로 넘어가지 않았다"
    frozen = {(r["month"], r["worker_key"]): r for r in said["저장"]["installer_pay_statements"]}
    assert frozen[(M, "김일")]["net"] == frozen[(M, "김일")]["gross"] - frozen[(M, "김일")]["tax_income"] - frozen[
        (M, "김일")]["tax_local"] > 0
    assert frozen[(M, "이이")]["vat"] > 0 and frozen[(M, "이이")]["status"] == "CLOSED"


def test_as_only_people_left_out_same(quiet, monkeypatch):
    """AS 만 하는 기사님은 한 달 셈 · 확인 필요에서 빠진다(계정이 붙은 이름 · 꺼진 계정까지)."""
    def story(service):
        user()
        ids = [user("정당번", "STAFF", "CONSTRUCTION", as_installer=True), user("김일", "STAFF", "CONSTRUCTION"),
               user("이이", "STAFF", "CONSTRUCTION", as_installer=True), user("박삼", "STAFF", "CONSTRUCTION")]
        order("한집", item(), workers=("정당번", "김일"))
        order("두집", item(), item("이름모를것"), workers=("이이", "박삼"), day="2026-12-04")
        out = []
        for crew in ([], [_w("박삼", user_id=ids[2]), _w("이이", user_id=ids[3])]):
            save_settings(service, **({"workers": crew} if crew else {}))
            out += [see(service), see(service, worker="정당번")]
        db_session.get(User, ids[0]).is_active = False
        db_session.commit()
        return [*out, see(service)]

    said = twice(monkeypatch, story)["답"]
    names = [[p["worker"] for p in one["people"]] for one in said]
    assert "정당번" not in names[0] and "김일" in names[0] and "박삼" in names[0] and names[2] != names[0], names


def test_remembered_month_same(quiet, monkeypatch):
    """기억해 둔 달 — 5분 안에는 앞 답, 지나거나 지우거나 설정이 바뀌면 다시 센다. 마감한 달은 기억하지 않는다."""
    def story(service):
        user()
        save_settings(service)
        order("한집", item())
        cache, clock = service("live_cache"), [100.0]
        monkeypatch.setattr(*patch_target("live_clock"), lambda: clock[0])
        cache.drop()
        out = [cache.month(db_session, M)["people"]]
        out[0].clear()   # 받아 간 쪽이 고쳐도 기억은 그대로다
        order("두집", item(), day="2026-12-04")
        out.append(cache.month(db_session, M))
        for change in (lambda: clock.__setitem__(0, 401.0), lambda: order("세집", item(), day="2026-12-05"), cache.drop,
                       lambda: order("네집", item(), day="2026-12-07"), cache.drop,
                       lambda: save_settings(service, pay_day=3), lambda: check_all(service, M),
                       lambda: step(service("closing").close_month, db_session, M, actor_user_id=1)):
            change()
            out.append(cache.month(db_session, M))
        cache.drop()
        return out

    totals = [one["people"][0]["total"] for one in twice(monkeypatch, story)["답"][1:]]
    assert totals[0] < totals[1] == totals[2] < totals[3] == totals[4] < totals[5], totals


def test_negative_month_carries_same(quiet, monkeypatch):
    """조정이 번 돈보다 커서 합계가 0원 밑인 달 — 모자란 돈이 다음 달로 넘어간다. 오래전에 안 드린 달은 알림."""
    def story(service):
        me = user()
        save_settings(service)
        closing = service("closing")
        big = order("큰집", item(width="9000"), day="2026-12-03")
        order("작은집", item(width="300"), day="2027-01-06")
        order("옛집", item(), day="2026-08-06", workers=("이이",))
        out = []
        for month in ("2026-08", M):
            check_all(service, month)
            out.append(step(closing.close_month, db_session, month, actor_user_id=me, today=TODAY))
        row = db_session.query(InstallerPayStatement).filter_by(month=M).one()
        out.append(step(closing.mark_paid, db_session, int(row.id), actor_user_id=me))
        widen(big, "300")
        out.append(see(service, JAN))
        check_all(service, JAN)
        out.append(step(closing.close_month, db_session, JAN, actor_user_id=me, today=TODAY))
        order("이월", item(), day="2027-02-03")
        out += [see(service, FEB), sheet_text(service("export").build_export(see(service, JAN)))]
        return out

    said = twice(monkeypatch, story)["답"]
    assert "NEGATIVE_TOTAL" in repr(said[3]) and said[3]["people"][0]["total"] < 0
    assert said[5]["people"][0]["adjustments"], "모자란 돈이 다음 달로 넘어오지 않았다"
    assert "2026-08" in repr(said[5]["closing"]["notices"])


def test_adjustment_rules_same():
    """앞 달 사본과 지금 셈을 견주는 규칙 — 줄마다 차액 · 모르는 금액 · 이미 넘어간 조정 · 돈 드림 앞뒤 · 모자란 돈."""
    def day(at=D, **kw):
        return {"day": at, "lines": [], "as_lines": [], "manuals": [], "fill": 0, "freight": 0, "extras_total": 0, **kw}

    def line(amount, ref="idx:0", **kw):
        return {"order_id": 1, "item_ref": ref, "item_name": f"장 {ref}", "amount": amount, **kw}

    def stmt(month, status="PAID", *days, name="김일", gross=0, basis=True, adjustments=()):
        basis = {"basis": {"pay": {}, "shipment": {}}} if basis else {}
        return SimpleNamespace(month=month, status=status, worker_name=name, gross=gross,
                               lines={"days": list(days), "adjustments": list(adjustments), **basis})

    before = day(lines=[line(10_001), line(20_003, "idx:1"), line(7, "idx:2")], fill=500, freight=40, extras_total=-3,
                 as_lines=[{"order_id": 2, "worker": "김일", "amount": 3_333}, {"order_id": 3, "worker": "김일", "amount": 9, "absent": True}],
                 manuals=[{"order_id": 4, "item_name": "직접", "work": 100, "freight": 11}])
    after = day(lines=[line(10_002), line(10_002), line(None, "idx:1"), line(7, "idx:2", checks=["거리"]), line(30_000, "idx:3")],
                fill=501, extras_total=-3, as_lines=[{"order_id": 2, "worker": "김일", "checks": ["금액"]}, {"order_id": 5, "worker": "", "amount": 5},
                                                     {"order_id": 6, "worker": "김일", "amount": 6}],
                manuals=[{"order_id": 4, "item_name": "직접", "work": 90, "freight": 12}, {"order_id": None, "work": 5}])
    held = day("2026-12-04", fill_held=True, freight_held=True, fill=700)
    moved = {"source_month": M, "kind": "item", "day": D, "order_id": 1, "item_ref": "idx:0", "amount": 4_000}
    carried = {"source_month": M, "kind": "carry", "amount": -900}
    now = [{"worker": "김일", "days": [after, held]}, {"worker": "새분", "days": [day(lines=[line(77)])]}]
    months = [
        {M: [stmt(M, "PAID", before)]}, {M: [stmt(M, "CLOSED", before)]}, {M: [stmt(M, "OPEN", before)]}, {}, {M: [stmt(M, "PAID", before, basis=False)]},
        {M: [stmt(M, "CLOSED", before), stmt(M, "PAID", name="이이")]}, {M: [SimpleNamespace(month=M, status="PAID", worker_name="김일", gross=0, lines=None)]},
        {M: [stmt(M, "PAID", before)], JAN: [stmt(JAN, "PAID", adjustments=[moved, moved, carried, {**moved, "source_month": "2026-11"}])]},
        {M: [stmt(M, "CLOSED", before)], JAN: [stmt(JAN, "CLOSED", adjustments=[moved])]}, {M: [stmt(M, "CLOSED", before)], JAN: [stmt(JAN, "OPEN", adjustments=[moved])]},
        {M: [stmt(M, "PAID", before, gross=-900)]}, {M: [stmt(M, "PAID", before, gross=-900)], JAN: [stmt(JAN, "PAID", adjustments=[carried])]},
        {M: [stmt(M, "OPEN", before, gross=-900)], JAN: [stmt(JAN, "PAID", gross=-1)]}]
    said = []
    for home in (old, new):
        adjust = home("adjust")
        out = [answer(adjust.amount_keys, one) for one in (None, {}, {"days": [before]}, {"days": [after, held, after]})]
        out.append([adjust.shift_month(M, n) for n in (-12, -1, 0, 1, 13)])
        for rows in months:
            has = all(isinstance(row.lines, dict) and "basis" in row.lines for row in rows.get(M, []))
            for target in (JAN, FEB):
                out.append(answer(
                    adjust.month_adjustments, target, statements_by_month=rows, canon_key=lambda n: "".join(n.split()),
                    recompute=lambda source, has=has: (now if source == M else []) if has else None,
                    latest_rows=[stmt("2026-05", "PAID", gross=-55, name="박삼"), stmt("2026-05", "PAID", gross=55, name="최사")],
                    old_unpaid=[stmt("2026-06", "CLOSED", name="최사"), stmt("2026-05", "CLOSED", name="최사")]))
        said.append(out)
    assert not gaps(*said)[:8]
    assert "오류" not in repr(said[0]), said[0]
    text = repr(said[0])
    assert all(word in text for word in ("마감을 풀고", "돈을 드린 것으로", "금액을 몰라", "남아 있지 않아", "석 달이", "-900"))
