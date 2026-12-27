"""시공팀 폰 현장 도면 — 그날 내가 하는 품목 도면만(사장님 2026-12-14 "도면이 오늘 강민수가 작업하는것만 보이게").

운영 실제 주문 모양(품목 일곱 · 이틀 시공 · 품목마다 사람 나눔)을 이름만 바꿔 옮겼다.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from foms.services.construction import my_drawings
from foms.services.construction.my_drawings import other_people_drawing_views
from tests.support.construction_home_paths import PAGE_DEVICE_SOURCE
from tests.support.construction_work_paths import _mine_only, patch_target

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _no_separate(monkeypatch):
    monkeypatch.setattr(my_drawings, "current_separate_map", lambda: {})


def _u(c):
    """품목 uid — 진짜 uid 처럼 36자(item_uid_of 가 길이를 본다)."""
    return c * 8 + "-0000-4000-8000-000000000000"


def _item(uid, day, name="품목", cancel=False):
    it = {"uid": _u(uid), "product_name": name, "construction_date": day}
    if cancel:
        it["cancel"] = {"at": "2026-12-01"}
    return it


def _file(sheet_id):
    return {"key": f"orders/1/drawings/{sheet_id}.png", "filename": f"도면_{sheet_id}.png", "sheet_id": sheet_id}


def _order(item_workers=None, files=None, items=None, sheets=None):
    items = items if items is not None else [
        _item("a", "2026-12-11"), _item("b", "2026-12-11"), _item("c", "2026-12-11", cancel=True),
        _item("d", "2026-12-14"), _item("e", "2026-12-14"), _item("f", "2026-12-14"), _item("g", "2026-12-14"),
    ]
    sheets = sheets if sheets is not None else [{"id": f"s{i}", "product_index": i} for i in range(7)]
    sd = {
        "items": items,
        "drawing_wizard": {"sheets": sheets},
        "drawing_current_files": files if files is not None else [_file(f"s{i}") for i in (0, 1, 3, 4, 5, 6)],
        "shipment": {
            "construction_workers": ["갑기사", "을기사", "병기사", "협력사(선반)"],
            "item_workers": item_workers if item_workers is not None else {
                _u("a"): ["갑기사", "을기사"], _u("b"): ["갑기사", "을기사"],
                _u("d"): ["병기사"], _u("e"): ["병기사"], _u("f"): ["병기사"], _u("g"): ["협력사(선반)"],
            },
        },
    }
    return SimpleNamespace(structured_data=sd, is_erp_order=True, scheduled_date=None)


def _views(order, keep):
    return {f"/files/{s}" for s in keep}


@pytest.fixture(autouse=True)
def _stable_view(monkeypatch):
    monkeypatch.setattr(my_drawings, "_preview_item_from_file_entry",
                        lambda e: {"view": "/files/" + e["sheet_id"], "thumb": "", "label": ""})


def _user(name):
    return SimpleNamespace(name=name, username=name)


def test_today_shows_only_my_items():
    order = _order()
    hidden = other_people_drawing_views(order, _user("병기사"), "2026-12-14")
    # 오늘 병기사 품목(d · e · f = 시트 3 · 4 · 5)만 남는다 — 11일 품목(0 · 1)과 협력사 품목(6)은 빠진다
    assert hidden == _views(order, ["s0", "s1", "s6"])


def test_other_day_person_sees_their_day():
    order = _order()
    assert other_people_drawing_views(order, _user("갑기사"), "2026-12-11") == _views(order, ["s3", "s4", "s5", "s6"])


def test_unlinked_sheet_stays():
    files = [_file("s3"), _file("s0"), {"key": "orders/1/drawings/up.png", "filename": "올린것.png", "sheet_id": "zz"}]
    order = _order(files=files)
    # 품목과 이어지지 않은 장(zz)은 남는다
    assert other_people_drawing_views(order, _user("병기사"), "2026-12-14") == _views(order, ["s0"])


def test_not_split_order_hides_nothing():
    order = _order(item_workers={}, items=[_item("a", ""), _item("b", "")])
    order.structured_data["shipment"]["construction_workers"] = ["병기사"]
    assert other_people_drawing_views(order, _user("병기사"), "2026-12-14") == set()


def test_no_my_item_hides_nothing():
    # 이름이 안 맞는 계정이면 도면이 0장이 되지 않게 아무것도 빼지 않는다
    assert other_people_drawing_views(_order(), _user("모르는사람"), "2026-12-14") == set()


def test_route_wires_filter_for_construction_team_only():
    src = (ROOT / PAGE_DEVICE_SOURCE).read_text(encoding="utf-8")
    assert 'getattr(user, "team", None) == "CONSTRUCTION"' in src and "other_people_drawing_views(" in src
    assert re.search(r'if it\["view"\] not in _?hidden\b', src) and 'site["day"] = day' in src


# --------------------------------------------------------------------------- #
# 완료 준비 "오늘 끝낸 제품"도 그날 내 품목만(사장님 2026-12-14 "오늘 끝낸 제품도 본인 건만 나오게")
# --------------------------------------------------------------------------- #
def _done_items(app, monkeypatch, user, day="2026-12-14"):
    monkeypatch.setattr(*patch_target("visit_items_db"), lambda: SimpleNamespace(get=lambda _model, _id: user))
    candidates = [{"ref": _u(c), "name": c} for c in "abdefg"]
    with app.test_request_context("/"):
        from flask import session

        session["user_id"] = 1
        return [it["name"] for it in _mine_only(_order(), candidates, day)]


def test_done_items_only_mine_for_construction_team(app, monkeypatch):
    worker = SimpleNamespace(name="병기사", username="병기사", team="CONSTRUCTION")
    assert _done_items(app, monkeypatch, worker) == ["d", "e", "f"]


def test_done_items_untouched_for_other_teams_and_unmatched_names(app, monkeypatch):
    office = SimpleNamespace(name="병기사", username="병기사", team="SHIPMENT")
    assert _done_items(app, monkeypatch, office) == list("abdefg")  # 출고 · 관리자는 전부
    stranger = SimpleNamespace(name="모르는사람", username="x", team="CONSTRUCTION")
    assert _done_items(app, monkeypatch, stranger) == list("abdefg")  # 내 품목 0개면 비우지 않는다


def test_shipment_phone_sheet_drawings_only_mine_for_installer(monkeypatch):
    """출고 탭 폰 세부 창 [도면 n장]도 같은 규칙(사장님 2026-12-14 "도면을 열면 여전히 도면이 다보여").

    대조군: 시공팀이 아닌 사람 · 날짜 없는 요청은 그대로 다 보인다.
    """
    from tests.support import ship_board_paths as phone_sheet

    order = _order()
    order.id = 1
    every = [{"view": f"/files/s{i}", "thumb": "", "label": ""} for i in (0, 1, 3, 4, 5, 6)]
    monkeypatch.setattr(*phone_sheet.patch_target("batch_resolve_queue_attachment_preview_items"),
                        lambda *a, **k: {1: list(every)})
    installer = SimpleNamespace(name="병기사", username="병기사", team="CONSTRUCTION", role="STAFF")
    office = SimpleNamespace(name="병기사", username="병기사", team="SHIPMENT", role="STAFF")
    got = phone_sheet.phone_drawings(None, order, user=installer, day="2026-12-14")
    assert [it["view"] for it in got] == ["/files/s3", "/files/s4", "/files/s5"]
    assert len(phone_sheet.phone_drawings(None, order, user=office, day="2026-12-14")) == 6
    assert len(phone_sheet.phone_drawings(None, order, user=installer, day="")) == 6
