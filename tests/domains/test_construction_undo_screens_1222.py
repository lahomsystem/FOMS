"""시공 탭 처리 취소 단추가 화면마다 보이는지(사장님 2026-12-22 "모든 단계에 되돌아갈수 있는 취소 버튼도 만들어놔").

폰 첫 화면 카드 · 폰 현장 상세 · 옛 폰 목록 · 태블릿 상세 · PC 표에서, 누른 뒤에는 그 처리의 취소 단추가 있고
누르기 전 · 다른 기사님 화면에는 없다. 단추 값(취소 번호)이 그대로 API 에 통하는지도 본다. 이름 · 주소는 지어낸 값이다.
"""
from __future__ import annotations

import copy
import re
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order
from tests.domains.test_construction_phone_home import _order as _cons_order
from tests.domains.test_construction_tablet_first_screen import _login as _wide_login
from tests.domains.test_item_construction_done_api import _seed_evidence, visit_history  # noqa: F401 - 픽스처
from tests.domains.test_packing_factory_screens import SHELL, _login as _phone_login
from tests.support.construction_work_paths import LABELS, patch_target

pytestmark = pytest.mark.usefixtures("visit_history")
URL = "/erp/construction/dashboard"
BUTTON = re.compile(r'<button[^>]*data-cons-undo="(\d+)" data-undo-id="([^"]+)" data-undo-action="(\w+)"[^>]*>(.*?)</button>', re.S)
PHONE_SCREENS = {"home": "", "site": "?focus_order={oid}", "list": "?view=list"}
WIDE_SCREENS = {"tablet": "?focus_order={oid}&date={day}&worker=", "pc": ""}


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr(*patch_target("undo_notify_done"), lambda *a, **k: None)
    monkeypatch.setattr(*patch_target("undo_notify_partner"), lambda *a, **k: None)


def _today() -> str:
    return get_today_kst().isoformat()


def _house() -> int:
    oid = _cons_order("가짜취소집", days=[_today()])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd.setdefault("parties", {})["manager"] = {"name": "김시공"}  # 시공팀은 '내 현장'만 본다
    order.structured_data = sd
    order.manager_name = "김시공"
    flag_modified(order, "structured_data")
    db_session.commit()
    return oid


def _buttons(client, query: str, oid: int, shell: bool = True) -> set[tuple[str, str, str]]:
    resp = client.get(URL + query.format(oid=oid, day=_today()), headers=SHELL if shell else {})
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "가짜취소집" in html, "그 집이 화면에 없다"
    return {(i, action, re.sub(r"<[^>]+>", "", label).strip()) for o, i, action, label in BUTTON.findall(html) if int(o) == oid}


def _post(client, oid: int, path: str, body: dict | None = None) -> None:
    resp = client.post(f"/api/orders/{oid}/construction/{path}", json=body or {})
    assert resp.status_code == 200, resp.get_data(as_text=True)


@pytest.mark.parametrize("name", list(PHONE_SCREENS))
def test_phone_shows_undo_only_after_press(client, monkeypatch, name) -> None:
    query = PHONE_SCREENS[name]
    _phone_login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    oid = _house()
    assert _buttons(client, query, oid) == set()  # 대조군 — 누르기 전
    _post(client, oid, "start")
    found = _buttons(client, query, oid)
    assert [(a, t) for _i, a, t in found] == [("start", "시공 시작 취소")], found
    _post(client, oid, "undo", {"undo_id": next(iter(found))[0]})
    assert _buttons(client, query, oid) == set()


@pytest.mark.parametrize("name", ["home", "site"])
def test_phone_done_house_shows_complete_undo(client, monkeypatch, name) -> None:
    _phone_login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    oid = _house()
    _post(client, oid, "start")
    _seed_evidence(oid)
    _post(client, oid, "complete")
    assert [a for _i, a, _t in _buttons(client, PHONE_SCREENS[name], oid)] == ["complete"]


def test_other_installer_sees_no_undo(client, monkeypatch) -> None:
    _phone_login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    oid = _house()
    _post(client, oid, "start")
    _phone_login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")  # 이름은 같지만 다른 사람
    assert _buttons(client, "", oid) == set()
    _phone_login(client, monkeypatch, role="ADMIN", team="CS")  # 사무실
    assert len(_buttons(client, "", oid)) == 1


def test_failed_house_stays_on_home_until_undone(client, monkeypatch) -> None:
    """[시공 불가]로 다른 날에 옮긴 집은 오늘 카드에서 빠지므로 첫 화면 아래 줄에서 취소한다."""
    _phone_login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    oid = _house()
    _post(client, oid, "start")
    _post(client, oid, "fail", {"reason": "product_defect", "detail": "가짜 파손",
                                "reschedule_date": (get_today_kst() + timedelta(days=5)).isoformat()})
    html = client.get(URL, headers=SHELL).get_data(as_text=True)
    assert f'data-cons-failed="{oid}"' in html and f'<article class="fld-card" data-order-id="{oid}"' not in html
    found = _buttons(client, "", oid)
    assert [a for _i, a, _t in found] == ["fail"]
    _post(client, oid, "undo", {"undo_id": next(iter(found))[0]})
    html = client.get(URL, headers=SHELL).get_data(as_text=True)
    assert "data-cons-failed" not in html and f'data-order-id="{oid}"' in html


@pytest.mark.parametrize("name", list(WIDE_SCREENS))
def test_tablet_and_pc_show_undo(client, monkeypatch, name) -> None:
    query = WIDE_SCREENS[name]
    _wide_login(client, monkeypatch)
    if name == "pc":
        monkeypatch.delenv("ERP_MOBILE_V2_ENABLED", raising=False)
    oid = _house()
    assert _buttons(client, query, oid, name == "tablet") == set()
    _post(client, oid, "start")
    assert [a for _i, a, _t in _buttons(client, query, oid, name == "tablet")] == ["start"]
    _seed_evidence(oid)
    _post(client, oid, "complete")
    assert [a for _i, a, _t in _buttons(client, query, oid, name == "tablet")] == ["complete"]


def test_script_covers_every_action_and_is_loaded(client, monkeypatch) -> None:
    js = Path("static/js/construction/foms-cons-undo.js").read_text(encoding="utf-8")
    for action in LABELS:
        assert re.search(rf"^    {action}: '", js, re.M), action
    _phone_login(client, monkeypatch)
    _house()
    body = client.get(URL, headers=SHELL).get_data(as_text=True)
    # 옛 스크립트이거나, 새 화면이면 그 일을 옮겨 담은 묶음이다.
    assert "js/construction/foms-cons-undo.js" in body or "dist/construction-home.js" in body
