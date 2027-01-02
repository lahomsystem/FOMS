"""앞문에서 먼저 막히거나 드물게만 닿는 갈래를 함수를 바로 불러 옛 코드와 견준다."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from flask import g, session

import foms.api.installer_pay.inquiries_api as old_inquiries
import foms.areas.crew_pay.routes.inquiries as new_inquiries
import foms.areas.crew_pay.routes.my_page as new_page
import foms.web.installer_pay as old_web
from db import db_session
from foms.areas.crew_pay.service import closing as new_closing
from foms.services.installer_pay import closing as old_closing
from models import InstallerPayStatement, User
from tests.domains._crew_pay_money_support import answer, new, partner_user, step, twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import check_all, item, order, save_settings
from tests.domains._installer_pay_support import M


@pytest.mark.parametrize("screen", ["문의", "화면"])
def test_partner_account_inside_the_view(app, quiet, monkeypatch, screen):  # noqa: F811
    def story(service):
        account = partner_user("이영희")
        inquiries = new_inquiries if service is new else old_inquiries
        page = new_page if service is new else old_web
        with app.test_request_context("/?month=" + M):
            session["user_id"] = account
            g.current_user = db_session.get(User, account)
            if screen == "화면":
                return answer(page.my_installer_pay)["오류"]
            response, status = inquiries.api_my_inquiries()
            return [status, response.get_json()["error"]]

    said = twice(monkeypatch, story, sent=quiet)["답"]
    assert said == "Forbidden" if screen == "화면" else said[0] == 403


def test_measuring_without_an_origin(app, quiet, monkeypatch):  # noqa: F811
    def story(service):
        houses = [SimpleNamespace(id=7), SimpleNamespace(id=3)]
        return answer(service("branch_measure").measure_branch_now, db_session, houses, {}, None)

    assert twice(monkeypatch, story, sent=quiet)["답"]["later"] == [3, 7]


def test_close_when_the_checked_row_is_gone(app, quiet, monkeypatch):  # noqa: F811
    def story(service):
        closing, name = (new_closing, "statement_rows") if service is new else (old_closing, "_rows")
        boss = user()
        save_settings(service)
        order("홍길동", item())
        check_all(service, M)
        real = getattr(closing, name)

        def gone(db, month, *, lock=False):
            if lock:
                db.query(InstallerPayStatement).delete()
                db.flush()
                return []
            return real(db, month, lock=lock)

        with monkeypatch.context() as patch:
            patch.setattr(closing, name, gone)
            return step(closing.close_month, db_session, M, actor_user_id=boss)

    assert twice(monkeypatch, story, sent=quiet)["답"]["people"] == 1
