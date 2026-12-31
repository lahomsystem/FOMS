"""전달 창 "어느 제품 도면인가요?" — 제품이 둘 이상인 주문. 시공일이 갈리면 날도 함께(2026-12-24 사장님 "생산 탭에서도 해당 날짜의 도면만 보여야 돼").

되돌리면 실패: 고른 제품이 도면 줄에 남고 생산 날짜 묶음이 그 도면만 보인다 · 새로 올린 파일은 꼭 골라야 한다(아무것도 안 쓰임) ·
최종 올림이 옛 제품을 이어받아도 이번에 고른 것이 이긴다 · 제품이 안 정해진 지금 도면은 거절하지 않고 모든 날짜에 보인다.
음성 대조군 — 제품이 하나인 주문은 묻지 않고 받은 값도 쓰지 않는다. 수정 요청 창 대상 그림은 잘리지 않는다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from db import db_session
from foms.areas.production_base.service import drawing_item_link as new_link
from foms.services.production.date_groups import date_groups, group_files
from foms.services.production.drawing_item_link import item_link_view
from models import Order
from tests.support.drawing_detail_paths import ITEM_LINK_SCRIPT, ITEM_LINK_SOURCE, ITEM_LINK_STYLE, detail_body_text
from tests.support.drawing_fix_transfer_seed import login, make_order, manual_key, quiet, sd_of, send, team  # noqa: F401

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
ROOT = Path(__file__).resolve().parents[2]
U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


def _extra(*days: str) -> dict:
    items = [{"uid": u, "product_name": n, "spec_width": "1200", "quantity": 1, "construction_date": d}
             for u, n, d in zip((U1, U2, U3), ("붙박이장", "신발장", "화장대"), days)]
    return {"items": items, "schedule": {"construction": {"date": ", ".join(sorted(set(days)))}}}


SPLIT = _extra("2026-12-28", "2026-12-28", "2026-12-30")


def _confirm_order(team, extra=None, n: int = 2) -> int:
    return make_order(n, stage="CONFIRM", assignees=[team.drawer.id], manual=range(n), extra=extra or SPLIT)


def _new(oid: int, name: str) -> dict:
    return {"key": manual_key(oid, name), "filename": f"{name}.pdf"}


def _uids(oid: int) -> dict[str, list]:
    return {f["filename"]: f.get("item_uids") for f in sd_of(oid)["drawing_current_files"]}


def _shown(oid: int) -> dict[str, list[str]]:
    """생산 날짜 묶음마다 보이는 도면 이름."""
    sd = sd_of(oid)
    return {g.day: [f["filename"] for f in group_files({"date_group": g}, sd["drawing_current_files"])]
            for g in date_groups(sd)}


def test_picked_items_split_drawings_by_day(client, team, quiet):
    oid = _confirm_order(team)
    login(client, team.drawer)
    res = send(client, "drawing", oid, manual=[_new(oid, "a"), _new(oid, "b"), _new(oid, "c")], mode="REPLACE_ALL",
               item_links={manual_key(oid, "a"): [U1, U2], manual_key(oid, "b"): [U3], manual_key(oid, "c"): [U2, U3]})
    assert res.status_code == 200, res.get_json()
    assert _uids(oid) == {"a.pdf": [U1, U2], "b.pdf": [U3], "c.pdf": [U2, U3]}
    assert _shown(oid) == {"2026-12-28": ["a.pdf", "c.pdf"], "2026-12-30": ["b.pdf", "c.pdf"]}


def test_new_file_without_item_is_refused_and_nothing_is_written(client, team, quiet):
    oid = _confirm_order(team)
    before = sd_of(oid)
    login(client, team.drawer)
    for links in ({}, {manual_key(oid, "a"): []}):
        res = send(client, "drawing", oid, manual=[_new(oid, "a")], item_links=links)
        assert res.status_code == 400 and res.get_json()["data"]["code"] == "PICK_ITEM", res.get_json()
    res = send(client, "drawing", oid, manual=[_new(oid, "a")], item_links={manual_key(oid, "a"): ["없는-제품"]})
    assert res.status_code == 400 and res.get_json()["data"]["code"] == "ITEM_CHANGED"
    assert sd_of(oid) == before


def test_kept_drawing_gets_item_and_unpicked_one_is_allowed(client, team, quiet):
    oid = _confirm_order(team)
    login(client, team.drawer)
    res = send(client, "drawing", oid, manual=[_new(oid, "a")],
               item_links={manual_key(oid, "a"): [U3], manual_key(oid, "up0"): [U1]})
    assert res.status_code == 200, res.get_json()
    assert _uids(oid) == {"up0.pdf": [U1], "up1.pdf": None, "a.pdf": [U3]}
    # 안 고른 지금 도면은 모든 날짜에 보인다
    assert _shown(oid) == {"2026-12-28": ["up0.pdf", "up1.pdf"], "2026-12-30": ["up1.pdf", "a.pdf"]}


def test_pick_beats_identity_carried_from_replaced_drawing(client, team, quiet):
    oid = _confirm_order(team)
    login(client, team.drawer)
    assert send(client, "drawing", oid, manual=[_new(oid, "a"), _new(oid, "b")], mode="REPLACE_ALL",
                item_links={manual_key(oid, "a"): [U1], manual_key(oid, "b"): [U2]}).status_code == 200
    res = send(client, "drawing", oid, manual=[_new(oid, "c")], mode="REPLACE", replace_target_keys=[manual_key(oid, "a")],
               item_links={manual_key(oid, "c"): [U3]})
    assert res.status_code == 200, res.get_json()
    uids = _uids(oid)
    assert uids["c.pdf"] == [U3] and uids["b.pdf"] == [U2] and "a.pdf" not in uids


def test_production_stage_pick_is_saved(client, team, quiet):
    oid = make_order(2, assignees=[team.drawer.id], manual=[0, 1], extra=SPLIT)
    login(client, team.drawer)
    new = {**_new(oid, "a"), "replace_of": manual_key(oid, "up0")}
    res = send(client, "drawing", oid, manual=[new], item_links={manual_key(oid, "a"): [U3], manual_key(oid, "up1"): [U1]})
    assert res.status_code == 200, res.get_json()
    assert _uids(oid)["a.pdf"] == [U3] and _uids(oid)["up1.pdf"] == [U1]


@pytest.mark.parametrize("case", ["one_day", "switch_off"])
def test_unsplit_order_is_asked_without_days(client, team, quiet, monkeypatch, case):
    """제품이 둘 이상이면 시공일이 안 갈려도 묻는다. 날은 비우고, 지금 도면의 제품을 고치는 칸은 갈린 주문에만 있다."""
    if case == "switch_off":
        monkeypatch.setenv(FLAG, "0")
    oid = _confirm_order(team, _extra("2026-12-28", "2026-12-28", "2026-12-28") if case == "one_day" else SPLIT)
    view = item_link_view(db_session.get(Order, oid), sd_of(oid))
    assert view["split"] is False
    assert view["items"] == [{"ref": U1, "name": "붙박이장", "day": ""}, {"ref": U2, "name": "신발장", "day": ""},
                             {"ref": U3, "name": "화장대", "day": ""}]
    login(client, team.drawer)
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    assert '"item_link": {' in html and U3 in html
    assert ITEM_LINK_SCRIPT not in html and "data-dip-current" not in html
    assert ITEM_LINK_STYLE in html  # 수정 요청 창 대상 그림 전체 보이기는 모든 주문
    res = send(client, "drawing", oid, manual=[_new(oid, "a")], item_links={manual_key(oid, "a"): [U1]})
    assert res.status_code == 200 and _uids(oid)["a.pdf"] == [U1]


def test_order_with_one_product_is_not_asked(client, team, quiet):
    """음성 대조군 — 받은 고름은 쓰지 않고 서버가 하나뿐인 그 제품을 적는다."""
    oid = _confirm_order(team, _extra("2026-12-28"))
    assert item_link_view(db_session.get(Order, oid), sd_of(oid)) is None
    login(client, team.drawer)
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    assert '"item_link": null' in html and ITEM_LINK_SCRIPT not in html and "data-dip-current" not in html
    res = send(client, "drawing", oid, manual=[_new(oid, "a")], item_links={manual_key(oid, "a"): ["없는-제품"]})
    assert res.status_code == 200 and _uids(oid)["a.pdf"] == [U1]


def test_split_order_screen_carries_items_and_days(client, team, quiet):
    oid = _confirm_order(team)
    view = item_link_view(db_session.get(Order, oid), sd_of(oid))
    assert view == {"items": [{"ref": U1, "name": "붙박이장", "day": "12/28(월)"}, {"ref": U2, "name": "신발장", "day": "12/28(월)"},
                              {"ref": U3, "name": "화장대", "day": "12/30(수)"}],
                    "files": {manual_key(oid, "up0"): [], manual_key(oid, "up1"): []}, "sheets": {}, "split": True}
    login(client, team.drawer)
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    assert ITEM_LINK_SCRIPT in html and "data-dip-current" in html and U3 in html


@pytest.mark.parametrize("case", ["split", "one_day", "switch_off", "shipping_day", "no_date", "canceled", "one_product", "empty"])
def test_new_code_shows_the_same_items_and_drawings(client, team, quiet, monkeypatch, case):
    """새 코드도 제품이 둘 이상인 주문에는 같은 제품 · 날짜 · 이어진 도면을, 그 밖에는 None 을 준다."""
    days = {"one_day": ("2026-12-28",) * 3, "no_date": ("2026-12-28", "", "2026-12-30")}.get(case, ("2026-12-28", "2026-12-28", "2026-12-30"))
    oid = _confirm_order(team, _extra(*days))
    if case == "switch_off":
        monkeypatch.setenv(FLAG, "0")
    order, sd = db_session.get(Order, oid), sd_of(oid)
    sd["drawing_current_files"][0]["item_uids"] = [U3, "없는-제품", U1]
    sd["drawing_current_files"] += [None, {"key": " "}]
    if case == "shipping_day":
        order.is_regional, order.shipping_scheduled_date = True, "2026-12-27"
    for item in {"canceled": sd["items"][2:], "one_product": sd["items"][1:]}.get(case, []):
        item["cancel"] = {"at": "2026-12-20T00:00:00"}
    if case == "empty":
        sd = {}
    old, new = item_link_view(order, sd), new_link.item_link_view(order, sd)
    assert new == old
    if case in ("one_product", "empty"):
        assert old is None
        return
    assert old["split"] is (case in ("split", "no_date"))
    assert all(bool(item["day"]) is old["split"] for item in old["items"])
    assert old["files"][manual_key(oid, "up0")] == ([U1] if case == "canceled" else [U3, U1])


def test_revision_target_picture_is_not_cropped():
    """수정 요청 창 대상 그림(사장님 12-24 "여기가 지금도 도면이 완전히 보이질 않아")."""
    html = detail_body_text()
    start = html.index('id="dw-revision-target-cards"')
    cards = html[start:html.index('class="btn btn-sm btn-outline-secondary"', start)]
    assert cards.count("drawing-target-preview") == 1
    assert "style=" not in cards
    css = (ROOT / ITEM_LINK_SOURCE).read_text(encoding="utf-8")
    rule = css[css.index("#dw-revision-target-cards .drawing-target-preview img"):]
    assert "object-fit: contain" in rule[:rule.index("}")]
