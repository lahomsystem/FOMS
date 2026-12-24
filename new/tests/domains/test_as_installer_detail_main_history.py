"""기사 폰 AS 상세에 본 시공자 · AS 기사 · 시공자 이력 한 줄이 나온다(설계서 12-22 §5.1, U6).

AS 차수가 없는 주문에는 아무것도 더하지 않는다. 이름은 지어낸 것.
"""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from foms.services.construction.as_installer_detail import _main_and_history
from tests.domains.test_as_installer_phone_page import phone  # noqa: F401  (fixture)
from tests.domains.test_as_installer_verdict_api import _login_installer, _open_as
from tests.domains.test_as_cancel import _reload


def _set_main(oid: int) -> None:
    order = _reload(oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["main_installers"] = ["고동일"]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    from db import db_session
    db_session.commit()


def test_detail_shows_main_as_worker_and_history(client, phone) -> None:  # noqa: F811
    oid = _open_as(client)
    _set_main(oid)
    _login_installer(client)
    html = client.get(f"/erp/as/installer-detail/{oid}").get_data(as_text=True)
    assert "본 시공자" in html and "고동일" in html
    assert "AS 기사" in html and "가짜기사" in html
    assert "최초 고동일 › AS 가짜기사" in html


def test_no_as_cycle_adds_nothing() -> None:
    sd = {"shipment": {"main_installers": ["고동일"], "construction_workers": ["가짜기사"]}}
    assert _main_and_history(sd) == {"main": "", "history": ""}
