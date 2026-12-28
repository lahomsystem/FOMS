"""PC 생산 첫 화면 품목 칸의 제품별 공장 칩(사장님 2026-12-07 "PC에선 1공장 2공장 구분이 안 되는데 제품마다 표시").

되돌리면 실패: 섞인 주문에서 제품 → 공장 연결 · 한 제품이 두 공장 장에 걸릴 때 칩 둘 · 한 공장뿐 주문은 연결 없이도 모든 제품에 칩 ·
연결 없는 제품은 칩 없음 · 도면 없는 줄은 칸 없음 · 2공장 그림이 꺼진 화면(2공장 장 없음)은 바이트 그대로.
"""
from __future__ import annotations

import re

import pytest

from foms.services.production.factory_item_chips import attach_item_factory_chips, item_factory_chips
from tests.support.production_factory_seed import PC, TABLET, factory_user, mixed_order, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login

UID_A, UID_B, UID_C = ("a" * 36, "b" * 36, "c" * 36)
F1 = '<em class="foms-fac foms-fac--1">1공장</em>'
F2 = '<em class="foms-fac foms-fac--2">2공장</em>'


def _sd(files: list[dict], f2: tuple[str, ...] = ()) -> dict:
    items = [{"uid": UID_A, "product_name": "슬라이딩"}, {"uid": UID_B, "product_name": "붙박이"},
             {"uid": UID_C, "product_name": "아일랜드"}]
    sd = {"items": items, "drawing_current_files": files}
    if f2:
        sd["drawing_factory"] = {"sheets": {s: 2 for s in f2}, "files": {}}
    return sd


def _file(n: int, uids: tuple[str, ...]) -> dict:
    return {"key": f"k/{n}.png", "filename": f"{n}.png", "sheet_id": f"sheet-{n}", "item_uids": list(uids)}


def test_mixed_order_links_each_product_and_double_chip_for_split_product():
    sd = _sd([_file(0, (UID_A,)), _file(1, (UID_B,)), _file(2, (UID_B,))], f2=("sheet-2",))
    assert item_factory_chips(sd) == [{"name": "슬라이딩", "labels": ["1공장"]},
                                      {"name": "붙박이", "labels": ["1공장", "2공장"]},
                                      {"name": "아일랜드", "labels": []}]  # 연결 없는 제품은 칩 없음


def test_only_second_factory_order_marks_every_product_even_without_link():
    sd = _sd([_file(0, ()), _file(1, ())], f2=("sheet-0", "sheet-1"))
    assert [i["labels"] for i in item_factory_chips(sd)] == [["2공장"]] * 3


def test_only_first_factory_order_marks_every_product_first_factory():
    sd = _sd([_file(0, (UID_A,))])
    assert [i["labels"] for i in item_factory_chips(sd)] == [["1공장"]] * 3


def test_no_confirmed_drawing_or_cancelled_or_unnamed_items():
    assert item_factory_chips(_sd([])) is None
    sd = _sd([_file(0, ())])
    sd["items"][1]["cancel"] = {"at": "2026-12-01T00:00:00+00:00"}
    sd["items"][2]["product_name"] = ""
    names = [i["name"] for i in item_factory_chips(sd) or []]
    assert names in (["슬라이딩"], ["슬라이딩", "붙박이"])  # 취소 표시 모양은 is_item_cancelled 몫 — 이름 없는 품목은 반드시 빠진다
    assert "아일랜드" not in names


def test_attach_only_prod_and_done_rows():
    sd = _sd([_file(0, ())])
    rows = [{"home_view": v, "structured_data": sd} for v in ("prod", "done", "wait")]
    attach_item_factory_chips(rows)
    assert ["fac_items" in r for r in rows] == [True, True, False]


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _pr(html: str, oid: int) -> str:
    row = html.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<span class="fpc-steps', 1)[0]
    return re.sub(r"</?span[^>]*>", "", row.split('<span class="fpc-pr', 1)[1].split(">", 1)[1])


def test_pc_home_shows_chips_per_product_and_tablet_is_unchanged(client, cohort):
    files = [_file(0, (UID_A,)), _file(1, (UID_B,)), _file(2, (UID_B,))]
    for n, f in enumerate(files):
        f["sheet_id"] = f"pcchip-s{n}"
    seed = mixed_order(3, f2=(2,), extra={"items": _sd([])["items"], "drawing_current_files": files})
    plain = mixed_order(3, f2=(), extra={"items": _sd([])["items"]})
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, PC)
    html = client.get(HOME).get_data(as_text=True)
    text = _pr(html, seed.id)
    assert text.count(F1) == 2 and text.count(F2) == 1 and "슬라이딩 " + F1 in text and "붙박이 " + F1 + " " + F2 in text
    assert text.rstrip().endswith("아일랜드")  # 연결 없는 제품은 칩 없음
    only1 = _pr(html, plain.id)  # 켜진 화면의 한 공장 주문: 모든 제품에 [1공장]
    assert only1.count(F1) == 3 and F2 not in only1
    # 칩 줄은 줄 수 제한 없이 다 보인다(칩 뒤 크기 · 색상 글이 잘리던 것 — 2026-12-07 · 12-08)
    assert f'data-foms-home-dayrow="{seed.id}"' in html and '<span class="fpc-pr is-fac">' in html
    set_cookies(client, TABLET)
    tablet = client.get(HOME).get_data(as_text=True)
    assert "fpc-pr" not in tablet


def test_chip_row_is_not_clamped_others_stay_two():
    from pathlib import Path
    css = (Path(__file__).resolve().parents[2] / "static/css/contexts/production/pc.css").read_text(encoding="utf-8")
    assert re.search(r"\.fpc-pr \{[^}]*-webkit-line-clamp: 2;", css)
    assert re.search(r"\.fpc-pr\.is-fac \{ display: block; -webkit-line-clamp: unset; line-clamp: unset;", css)
