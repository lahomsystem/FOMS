"""나눠 시공 주문 — 작업 시트 날짜 단추 · '작업 중' 탭 카드 날 · 시공 줄 안내 글(설계서 2026-12-17-split-date-production §4 · §8-5 · §13).

되돌리면 실패: 6385 꼴(제품 넷은 앞 날 · 둘은 뒷 날) 시트에 [제작 완료] 하나만 보임 · 날짜 단추가 둘이 아님 · 끝난 날에 [완료 취소]가
안 보임 · '작업 중' 탭 카드가 뒷 날 도면도 앞 날 줄로 감 · 시공 줄 안내가 그 날 끝남을 말하지 않음.
음성 대조군 — 나눔이 아닌 주문은 스위치 켬/끔에서 작업 시트 HTML 이 한 글자도 다르지 않고, 옛 [제작 완료] 단추 하나 그대로다.
"""
from __future__ import annotations

import copy
import datetime
import re

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.item_construction_view import SPLIT_PRODUCTION_NOTE, split_production_note
from foms.services.production.date_groups import date_groups, write_date_done
from foms.services.production.part_constants import WORK_PART_KEYS
from models import Order
from tests.support import production_words_complete as complete_words, production_words_work as work_words
from tests.support.production_factory_seed import TABLET, factory_user, put_mark, set_cookies
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_part_claim_seed import fresh, login, make_order
from tests.support.asset_urls import hashed_asset_ref
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
PARTS = WORK_PART_KEYS  # 엣지는 보기 전용 — 완료 판정에 안 든다
UIDS = tuple(f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 7))


def setup_function() -> None:
    """오늘에 기대는 값을 셈한다. 시험을 모은 뒤 자정이 지날 수 있어 시험마다 다시 부른다."""
    global A, B
    # 오늘 묶음은 '지난 7일' 장으로 가니 내일과 모레를 쓴다.
    A = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    B = (get_today_kst() + datetime.timedelta(days=2)).isoformat()


setup_function()


def _label(day: str) -> str:
    return f"{int(day[5:7])}/{int(day[8:10])}"


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


@pytest.fixture
def people():
    return {"insp": factory_user("윤검수", part="inspect"), "admin": factory_user("정관리", role="ADMIN", team="CS")}


def split_6385():
    """6385 꼴 — 도면 0 ~ 3 은 앞 날 제품 넷, 도면 4 · 5 는 뒷 날 제품 둘."""
    seed = make_order(6)
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    names = ("붙박이장", "신발장", "화장대", "책상", "드레스룸", "수납장")
    sd["items"] = [{"uid": uid, "product_name": name, "construction_date": A if j < 4 else B}
                   for j, (uid, name) in enumerate(zip(UIDS, names))]
    for j, uid in enumerate(UIDS):
        sd["drawing_current_files"][j]["item_uids"] = [uid]
    sd["schedule"] = {"construction": {"date": A}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return seed


def _sheet(client, oid: int) -> str:
    set_cookies(client, TABLET)
    res = client.get(f"{SHEET}/{oid}")
    assert res.status_code == 200
    return with_old_tags(res.get_data(as_text=True))


def _mark_day(seed, js, who) -> None:
    for j in js:
        for part in PARTS:
            put_mark(seed, j, part, "DONE", who)


def test_6385_sheet_has_one_button_per_date(client, people):
    seed = split_6385()
    _mark_day(seed, (4, 5), people["insp"])  # 뒷 날 몫만 끝냄 — 도면 카드를 쓴 주문이라 앞 날은 회색
    login(client, people["admin"])
    html = _sheet(client, seed.id)
    assert html.count("data-foms-sheet-date=") == 2
    assert f'foms-prod-page__btn--off" data-foms-sheet-date="{A}" data-done="1"' in html
    assert f'foms-prod-page__btn--pri" data-foms-sheet-date="{B}" data-done="1"' in html
    assert f"<b>{_label(A)} {complete_words.COMPLETE}</b>" in html and f"<b>{_label(B)} {complete_words.COMPLETE}</b>" in html
    assert html.index(f"<b>{_label(A)} {complete_words.COMPLETE}</b>") < html.index(f"<b>{_label(B)} {complete_words.COMPLETE}</b>")  # 날 순
    assert f'data-foms-sheet-date-why="{_label(A)} 제품에 미완료가 있어요 — ' in html  # 덜 끝난 날 = 회색 + 서버 까닭
    assert 'data-tablet-sheet-action="production-complete"' not in html  # [제작 완료] 자리를 날짜 단추가 대신
    assert "data-production-split-note" not in html  # 옛 확인 창 글은 안 쓴다
    assert hashed_asset_ref("js/production/foms-production-sheet-date.js") in html

    _mark_day(seed, range(4), people["insp"])
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    write_date_done(sd, date_groups(sd)[0], people["insp"])
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    html = _sheet(client, seed.id)
    assert f'data-foms-sheet-date="{A}" data-done="0"' in html and f"<b>{_label(A)} {work_words.UNDO_DONE}</b>" in html  # 관리자만
    assert f"<b>{_label(B)} {complete_words.COMPLETE}</b>" in html


def test_inspect_account_sees_only_ready_date_button(client, people):
    seed = split_6385()
    _mark_day(seed, range(4), people["insp"])  # 앞 날 몫만 끝냄
    login(client, people["insp"])
    html = _sheet(client, seed.id)
    assert html.count("data-foms-sheet-date=") == 1 and f"<b>{_label(A)} 제작 완료</b>" in html  # 끝난 날만 · 취소는 없음


def test_plain_order_keeps_old_button_byte_for_byte(client, people, monkeypatch):
    plain = make_order(3)
    login(client, people["admin"])
    on = _sheet(client, plain.id)
    monkeypatch.setenv(FLAG, "0")
    off = _sheet(client, plain.id)
    assert on == off
    assert on.count('data-tablet-sheet-action="production-complete"') == 1
    assert "data-foms-sheet-date" not in on and "foms-production-sheet-date.js" not in on
    # 옛 [제작 완료] 단추 앞 줄 바꿈이 그대로(날짜 갈래가 공백을 먹지 않는다)
    assert '\n<button type="button" class="foms-prod-page__btn foms-prod-page__btn--big foms-prod-page__btn--pri" data-tablet-sheet-action="production-complete"' in on


def test_crew_card_day_is_its_date_group(client, people, monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")  # 태블릿 셸 문(도면 카드 기기 문)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    seed = split_6385()
    login(client, people["admin"])
    set_cookies(client, TABLET)
    res = client.get(f"{HOME}?tab=crew&part=cut")
    assert res.status_code == 200
    html = with_old_tags(res.get_data(as_text=True))
    days = {}
    for tag in re.findall(r"<article class=\"pp-card[^>]*>", html):
        if f'data-order-id="{seed.id}"' in tag:
            key = re.search(r'data-key="([^"]+)"', tag).group(1)
            days[key] = re.search(r'data-day="([^"]*)"', tag).group(1)
    assert days, "작업 중 탭에 카드가 없다"
    assert days[seed.keys[0]] == A and days[seed.keys[5]] == B


def test_construction_row_note_says_the_date_is_done(client, people):
    seed = split_6385()
    sd = copy.deepcopy(fresh(seed.id).structured_data)
    assert split_production_note(sd) == SPLIT_PRODUCTION_NOTE  # 끝난 날이 없으면 지금 글
    write_date_done(sd, date_groups(sd)[0], people["insp"])
    assert split_production_note(sd) == f"{_label(A)} 제품은 제작이 끝났어요"
    assert split_production_note({"items": []}) == SPLIT_PRODUCTION_NOTE  # 나눔 아님 = 지금 글


# ── 작업 시트도 그날 도면만 · 자재 칸도 그날 도면 수(사장님 2026-12-24 답 ① · ③) ──
def _day_sheet(client, oid: int, day: str) -> str:
    res = client.get(f"/erp/production/sheet/{oid}?day={day}")
    assert res.status_code == 200
    return with_old_tags(res.get_data(as_text=True))


def _shown(html: str) -> list[str]:
    return re.findall(r'data-foms-sheet-dwg-no="(\d+)"', html)


def test_sheet_opened_with_a_day_shows_only_that_day_drawings(client, people):
    seed = split_6385()
    login(client, people["admin"])
    html = _day_sheet(client, seed.id, "all")  # [전체] = 전부 + 누른 표시 없는 날짜 단추 둘
    assert _shown(html) == ["1", "2", "3", "4", "5", "6"]
    assert html.count('class="foms-prod-page__day"') == 2 and 'aria-current="date"' not in html
    assert _shown(_sheet(client, seed.id)) == ["1", "2", "3", "4"]  # 날 없이 열면 시공이 안 끝난 첫 차수
    first, second = _day_sheet(client, seed.id, A), _day_sheet(client, seed.id, B)
    assert _shown(first) == ["1", "2", "3", "4"] and _shown(second) == ["5", "6"]
    # 번호는 주문 전체 번호 그대로 — 첫 글 · 장마다 글 모두 "도면 5 / 6"
    assert re.search(r"data-foms-sheet-dwg-cap>도면 5 / 6", second)
    assert 'data-foms-sheet-dwg-cap="도면 5 / 6"' in second and 'data-foms-sheet-dwg-cap="도면 6 / 6"' in second
    assert f'?day={B}" aria-current="date"><b>2차 {_label(B)}</b><em>시공 전</em></a>' in second
    assert f'?day={A}"><b>1차 {_label(A)}</b><em>시공 전</em></a>' in second  # 다른 날은 단추로
    assert f"시공 {_label(B)}" in second and f"시공 {_label(A)}" in first  # 머리 시공일도 그 날
    assert _shown(_day_sheet(client, seed.id, "2020-01-01")) == _shown(html)  # 그 주문의 날이 아니면 전부


def test_sheet_day_keeps_undecided_drawing_on_every_day(client, people):
    seed = split_6385()
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"][0].pop("item_uids")  # 제품이 안 정해진 옛 도면 = 모든 날짜에
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    login(client, people["admin"])
    set_cookies(client, TABLET)
    assert "1" in _shown(_day_sheet(client, seed.id, A)) and "1" in _shown(_day_sheet(client, seed.id, B))


def test_plain_order_sheet_ignores_day(client, people):
    plain = make_order(3)
    login(client, people["admin"])
    html = _sheet(client, plain.id)
    assert _day_sheet(client, plain.id, A) == html and "foms-prod-page__day" not in html


PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_day_row_links_and_material_cell_follow_the_day(client, people, monkeypatch, cookies):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setenv("FOMS_PRODUCTION_MATERIALS", "on")
    seed, plain = split_6385(), make_order(3)
    login(client, people["admin"])
    set_cookies(client, cookies)
    idents = {s["key"]: s["ident"] for s in client.get(f"/api/orders/{seed.id}/production/materials").get_json()["data"]["sheets"]}
    for j, name, qty in ((0, "18T MDF", 7), (4, "15T PB", 2)):
        res = client.put(f"/api/orders/{seed.id}/production/materials/{idents[seed.keys[j]]}",
                         json={"lines": [{"name": name, "unit": "장", "qty": qty}], "none": False})
        assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()["data"]
    assert (data["done"], data["total"]) == (2, 6)  # 주문 전체 값은 그대로
    assert (data["days"][A]["done"], data["days"][A]["total"]) == (1, 4)
    assert (data["days"][B]["done"], data["days"][B]["total"], data["days"][B]["summary"]) == (1, 2, "15T PB 2")
    for day, text in ((A, "도면 1/4 넣음"), (B, "도면 1/2 넣음")):
        html = client.get(f"/erp/production/home?day={day}").get_data(as_text=True)
        assert f'href="/erp/production/sheet/{seed.id}?day={day}"' in html
        assert f'data-foms-mat="{seed.id}" data-foms-mat-day="{day}"' in html and text in html and "/6 넣음" not in html
    html = "".join(client.get(f"/erp/production/home?day={d}").get_data(as_text=True) for d in (A, B))
    if f"/erp/production/sheet/{plain.id}" in html:  # 음성 대조군 — 날이 하나인 주문은 날 표가 없다
        assert f'/erp/production/sheet/{plain.id}?day=' not in html and f'data-foms-mat="{plain.id}" data-foms-mat-day' not in html


def test_day_with_all_material_done_is_ready_even_if_other_day_is_not(client, people, monkeypatch):
    monkeypatch.setenv("FOMS_PRODUCTION_MATERIALS", "on")
    seed = split_6385()
    login(client, people["admin"])
    sheets = client.get(f"/api/orders/{seed.id}/production/materials").get_json()["data"]["sheets"]
    for s in sheets[4:]:
        client.put(f"/api/orders/{seed.id}/production/materials/{s['ident']}", json={"lines": [], "none": True})
    data = client.get(f"/api/orders/{seed.id}/production/materials").get_json()["data"]
    assert data["days"][B] == {"done": 2, "total": 2, "summary": "", "keys": list(seed.keys[4:6])}
    assert data["days"][A]["done"] == 0
    plain = make_order(2)
    assert "days" not in client.get(f"/api/orders/{plain.id}/production/materials").get_json()["data"]


def test_sheet_day_shows_only_that_day_products(client, people):
    """작업 시트 '만들 것' · 총 자수 · 머리 제품 이름도 그날 제품만(사장님 2026-12-24 답). [전체]를 누르면 전부."""
    seed = split_6385()
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    for j, item in enumerate(sd["items"]):
        item.update(spec_rows=[{"spec_width": "3000"}], color=f"색{j}")
    sd["items"].append({"uid": "00000000-0000-4000-8000-000000000099", "product_name": "취소장", "construction_date": B,
                        "cancel": {"at": "2026-12-01T00:00:00", "source": "after_confirm"}, "spec_rows": [{"spec_width": "900"}]})
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    login(client, people["admin"])

    def view(html: str) -> tuple:
        rows = re.findall(r'<li class="foms-prod-page__item[^"]*"><span[^>]*>([^<]+)<', html)
        title = re.search(r'foms-prod-page__title-prod"[^>]*> · ([^<]*)<', html).group(1)
        return rows, title, re.search(r"총 자수 ([\d.]+)", html).group(1), re.search(r'foms-prod-page__clr"[^>]*>([^<]*)<', html).group(1)

    whole = _day_sheet(client, seed.id, "all")
    first, second = ["붙박이장", "신발장", "화장대", "책상"], ["드레스룸", "수납장"]
    assert view(whole) == ([*first, *second, "취소장"], ", ".join(first + second), "60.0", "색0")
    assert view(_day_sheet(client, seed.id, A)) == (first, ", ".join(first), "40.0", "색0")
    assert view(_day_sheet(client, seed.id, B)) == ([*second, "취소장"], ", ".join(second), "20.0", "색4")
