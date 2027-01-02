"""수수료 설정 주소에서 저장이 실패할 때의 답과 남는 줄을 옛 코드와 견준다."""
from __future__ import annotations

import pytest
from sqlalchemy.exc import OperationalError

import foms.areas.commission.routes.settings as new_settings  # noqa: F401 - 주소를 미리 읽어 둔다
from tests.domains._crew_pay_money_support import twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import broken_commit, web

API = "/api/admin/sales-freelancers"
DB_DOWN = OperationalError("commit", {}, Exception("끊김"))
RATE = {"effective_month": "2030-01", "lahom_bp": 111, "haud_bp": 222, "personal_bp": 333}
PROFILE = {"match_name": "홍길동", "start_month": "2030-01", "tax_type": "WITHHOLD_3_3", "active": True}


@pytest.mark.parametrize("which", ["save", "rate"])
def test_save_when_commit_fails(app, quiet, monkeypatch, which):
    def story(service):
        boss = user("회계", "ADMIN", None)
        sales = user("홍길동", "STAFF", "SALES")
        ask = web(app, boss)
        first = ask("", {"user_id": sales, **PROFILE, "rate": RATE, "version": 0}, base=API)
        body = ({"user_id": sales, **PROFILE, "match_name": "김철수", "version": 1} if which == "save"
                else {**RATE, "effective_month": "2031-02", "version": 1})
        path = "" if which == "save" else f"/{sales}/rates"
        with broken_commit(DB_DOWN):
            broken = ask(path, body, base=API)
        return [first[0], broken, ask("", base=API)]

    seen = twice(monkeypatch, story, area="commission")
    assert seen["답"][0] == 200
    assert seen["답"][1][0] == 500
    assert seen["답"][2][1]["data"]["version"] == 1
