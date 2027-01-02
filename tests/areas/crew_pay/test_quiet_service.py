"""시공비 셈 · 저장에서 아직 지나가지 않던 거절을 옛 코드와 견준다."""
from __future__ import annotations

import importlib

import pytest
from sqlalchemy.exc import IntegrityError

from db import db_session
from foms.core.settings import SettingConflictError
from models import InstallerPayEntry, InstallerPayStatement, SystemSetting
from tests.domains._crew_pay_money_support import answer, boom, config, new, old, step, twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import check_all, item, order, save_settings
from tests.domains._installer_pay_support import D, M

WORKER = "홍길동"
MODULE = {old: "foms.services.installer_pay.", new: "foms.areas.crew_pay.service."}


def home(service, name):
    """그 쪽(옛 · 새)의 진짜 모듈. 가짜로 바꿔 둘 때 쓴다."""
    return importlib.import_module(MODULE[service] + name)


def _branch_worker(measure: bool) -> dict:
    rule = {"from": M, "origin": {"address": "가짜시 거점로 1"}, "free_km": 80, "base": 20_000,
            "step_km": 10, "step_pay": 7_000}
    fee = {"from": M, "amount": 100_000, "reason": "정해 둠"}
    return {"name": WORKER, "aliases": [], "tax_type": "VAT_10",
            "branch": {"measure": [rule] if measure else [], "monthly_fee": [fee]}}


def _measure_payload(order_id, mode="km") -> dict:
    return {"work_date": D, "mode": mode, "reason": "협의", "order_id": order_id, "worker_name": WORKER,
            "km": "100", "amount": 30_000}


@pytest.mark.parametrize("measure", [True, False])
@pytest.mark.parametrize("which", ["huge", "missing", "real"])
def test_save_measure_refusals(quiet, monkeypatch, measure, which):
    def story(service):
        boss = user()
        save_settings(service, workers=[_branch_worker(measure)])
        number = {"huge": 3_000_000_000, "missing": 99_999, "real": order("가짜손님", item())}[which]
        save = home(service, "branch_entries")
        said = [step(lambda m=m: save.branch_entry_dict(save.save_measure(
            db_session, _measure_payload(number, m), actor_user_id=boss)[0])) for m in ("km", "amount", "이상")]
        return said

    twice(monkeypatch, story, sent=quiet)


@pytest.mark.parametrize("error", [ValueError("설정 값이 틀렸습니다."), ValueError("broken"),
                                   SettingConflictError("x")])
@pytest.mark.parametrize("scope", ["from_this", "from_next"])
def test_monthly_fee_when_settings_refuse(quiet, monkeypatch, scope, error):
    def story(service):
        boss = user()
        save_settings(service, workers=[_branch_worker(True)])
        entries = home(service, "branch_entries")
        monkeypatch.setattr(entries, "save_settings", boom(error))
        payload = {"month": M, "scope": scope, "amount": 120_000, "reason": "올림", "worker_name": WORKER}
        return step(entries.save_monthly, db_session, payload, actor_user_id=boss)

    twice(monkeypatch, story, sent=quiet)


def test_void_branch_entry_twice(quiet, monkeypatch):
    def story(service):
        boss = user()
        save_settings(service, workers=[_branch_worker(True)])
        entries = home(service, "branch_entries")
        row = entries.save_measure(db_session, _measure_payload(order("가짜손님", item())), actor_user_id=boss)[0]
        db_session.commit()
        number = int(row.id)
        return [step(lambda n=n: entries.branch_entry_dict(entries.void_branch_entry(
            db_session, n, actor_user_id=boss))["kind"]) for n in (number, number, 99_999)]

    said = twice(monkeypatch, story, sent=quiet)
    assert said["답"][1]["번호"] == 409


def test_close_then_reopen_with_later_adjustment(quiet, monkeypatch):
    def story(service):
        save_settings(service)
        order("가짜손님", item())
        closing = service("closing")
        check_all(service, M)
        said = [step(closing.close_month, db_session, M, actor_user_id=1)]
        db_session.add_all(InstallerPayStatement(month=month, worker_key="김일", worker_name="김일", status="CLOSED",
                                                 lines={"adjustments": [{"source_month": M, "amount": 1}]})
                           for month in ("2027-01", "2027-12"))
        db_session.commit()
        said.append(step(closing.reopen_month, db_session, M, reason="다시", actor_user_id=1))
        return said

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said[1]["번호"] == 409 and "1월, 12월" in said[1]["글"]


def test_close_before_and_after_checking(quiet, monkeypatch):
    """확인하기 전에는 마감을 거절하고, 확인한 뒤에는 마감한다."""
    def story(service):
        boss = user()
        save_settings(service)
        order("가짜손님", item())
        closing = service("closing")
        said = [step(closing.close_month, db_session, M, actor_user_id=boss)]
        view = answer(service("month_view").month_view, db_session, M)
        for person in view.get("people", []):
            said.append(step(closing.set_check, db_session, {
                "month": M, "worker_key": person["worker_key"], "checked": True,
                "fingerprint": person["fingerprint"]}, actor_user_id=boss))
        said.append(step(closing.close_month, db_session, M, actor_user_id=boss))
        return said

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said[0]["번호"] == 409


@pytest.mark.parametrize("worker", ["김일", "이이", "없는분"])
def test_freight_group_of_a_day(quiet, monkeypatch, worker):
    def story(service):
        people = [{"worker": "김일", "days": [{"day": D, "freight_auto": 5, "freight_entry_id": None,
                                               "freight_with": [{"worker": "이이"}, {"worker": "박삼"}]}]},
                  {"worker": "이이", "days": [{"day": D, "freight_auto": 7}, {"day": "2026-12-04"}]}]
        return [answer(home(service, "co_freight").freight_group, people, day, worker) for day in (D, "2026-12-09")]

    twice(monkeypatch, story, sent=quiet)


def test_group_of_a_missing_order(quiet, monkeypatch):
    def story(service):
        user()
        save_settings(service)
        settings = service("settings").load_settings(db_session)[1]
        group_of = home(service, "co_install").group_of
        number = order("가짜손님", item(), workers=("김일", "이이"))
        day = service("entries")._work_date(D)
        return [answer(group_of, db_session, {"order_id": n, "work_date": day, "item_ref": "idx:0"}, settings)
                for n in (99_999, number)]

    twice(monkeypatch, story, sent=quiet)


def test_day_close_lost_the_race(quiet, monkeypatch):
    def story(service):
        boss = user()
        save_settings(service)
        order("가짜손님", item())
        closing = home(service, "day_closing")
        monkeypatch.setattr(closing, "write_setting", boom(SettingConflictError("x")))
        return step(closing.close_day, db_session, D, actor_user_id=boss, force=True)

    said = twice(monkeypatch, story, sent=quiet)
    assert said["답"]["번호"] == 409


@pytest.mark.parametrize("phone", ["가", "010-0000-0000", "", None])
def test_phone_settings_with_a_bad_stored_number(quiet, monkeypatch, phone):
    def story(service):
        user()
        save_settings(service)
        row = db_session.query(SystemSetting).one()
        row.setting_value = {**row.setting_value, "office_phone": phone, "phone_level": "이상", "pay_day": "글"}
        db_session.commit()
        return answer(home(service, "phone_view")._phone_settings, db_session)

    twice(monkeypatch, story, sent=quiet)


def test_tax_types_and_region_worker(quiet, monkeypatch):
    def story(service):
        settings = {"workers": ["글", None, {"name": "김일"}, {"name": "이이", "aliases": ["둘", " "], "tax_type": " vat_10 "}]}
        regions = {**config(), "workers": ["글", None, {"name": "김일", "freight_regions": [{"region": "가짜 시", "amount": 5}]}]}
        table = home(service, "freight_region").region_table
        return [answer(home(service, "advances")._tax_types, settings), answer(table, regions, "김일"),
                answer(table, regions, "없음")]

    twice(monkeypatch, story, sent=quiet)


def test_tick_lost_the_race(quiet, monkeypatch):
    def story(service):
        boss = user()
        save_settings(service)
        number = order("가짜손님", item())
        ticks = home(service, "line_ticks")
        tick = {"work_date": D, "worker_name": "김일", "order_id": number, "item_ref": "idx:0",
                "snapshot": {"item_name": "붙박이장", "units": 5, "amount": 1}}
        said = [step(lambda: ticks.create_tick(db_session, None, actor_user_id=boss)),
                step(lambda: ticks.tick_dict(ticks.create_tick(db_session, tick, actor_user_id=boss)[0])["order_id"])]
        with monkeypatch.context() as patch:
            patch.setattr(ticks, "_live_tick", lambda db, values: None)
            patch.setattr(db_session, "flush", boom(IntegrityError("insert", {}, Exception("겹침"))))
            said.append(step(lambda: ticks.create_tick(db_session, tick, actor_user_id=boss)))
        return said + [len(db_session.query(InstallerPayEntry).all())]

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert isinstance(said[1], int) and said[2]["번호"] == 409
