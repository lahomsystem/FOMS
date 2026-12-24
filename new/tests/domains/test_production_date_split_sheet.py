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
from models import Order
from tests.support.production_factory_seed import TABLET, factory_user, put_mark, set_cookies
from tests.support.production_part_claim_seed import fresh, login, make_order
from tests.support.asset_urls import hashed_asset_ref

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
PARTS = ("cut", "assemble", "inspect")  # 엣지는 보기 전용 — 완료 판정에 안 든다
#: 오늘에 기대 날짜를 잡는다(오늘 묶음은 '지난 7일' 장으로 가니 내일 · 모레).
A = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
B = (get_today_kst() + datetime.timedelta(days=2)).isoformat()
UIDS = tuple(f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 7))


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
    res = client.get(f"/erp/production/sheet/{oid}")
    assert res.status_code == 200
    return res.get_data(as_text=True)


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
    assert f"<b>{_label(A)} 제작 완료</b>" in html and f"<b>{_label(B)} 제작 완료</b>" in html
    assert html.index(f"<b>{_label(A)} 제작 완료</b>") < html.index(f"<b>{_label(B)} 제작 완료</b>")  # 날 순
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
    assert f'data-foms-sheet-date="{A}" data-done="0"' in html and f"<b>{_label(A)} 완료 취소</b>" in html  # 관리자만
    assert f"<b>{_label(B)} 제작 완료</b>" in html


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
    res = client.get("/erp/production/home?tab=crew&part=cut")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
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
