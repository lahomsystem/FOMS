"""보류 안내 글 — 직원 · 반장 글을 나누기(사장님 2026-12-02 답 193, 글자 그대로 "직원 · 반장 글을 나누기 (Recommended)").

전에는 카드 말풍선이 "보류된 주문이라 지금은 못 눌러요. 반장에게 보류를 풀어 달라고 해 주세요.", 작업 시트가 "보류 중인 주문이에요.
반장에게 …"로 서로 달랐고, 반장 본인에게도 "반장에게 풀어 달라고…"가 떴다. 이제 글은 둘:

* 직원(보류를 못 푸는 사람 — 파트 계정 · 검수 계정 · 보기만 하는 사람): "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."
* 반장 · 관리자(보류를 풀 수 있는 사람 — [보류 해제] API 문과 같은 ``can_revert_completed``): "보류 중인 주문이에요. 작업 시트에서
  [보류 해제]를 눌러 주세요." — 단추 이름은 작업 시트 단추 글("보류 해제") 그대로.

같은 두 글이 카드 말풍선(판 · 30초 받아 오기) · 카드 누름 거절 · 공장 완료 거절 · PC 도면 목록 창 · 작업 시트 안내 글(JS)에 나온다.

되돌리면 실패: 반장 · 관리자에게 "반장에게…" · 직원 글이 옛 글 · 작업 시트 JS 글이 카드 글과 다름 · 받아 오기 캐시가 반장 글을 직원에게 줌.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pathlib

import pytest

from foms.services.production.part_mark_gates import HOLD_LEAD_MESSAGE, HOLD_MESSAGE, hold_message
from tests.domains.test_production_factory_done import _all_done, _api
from tests.support.production_factory_seed import TABLET, factory_user, mixed_order, set_cookies
from tests.support.production_part_claim_seed import code, login, make_order, make_user, mark, patch_sd

ROOT = pathlib.Path(__file__).resolve().parents[2]
STAFF = "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."
LEAD = "보류 중인 주문이에요. 작업 시트에서 [보류 해제]를 눌러 주세요."
HOME = "/erp/production/home"
SYNC = "/api/production/part-marks"


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _held(n: int = 2):
    seed = make_order(n)
    patch_sd(seed.id, hold={"active": True, "reason": "자재 기다림"})
    return seed


def _page(client, who, url: str) -> str:
    login(client, who)
    set_cookies(client, TABLET)
    resp = client.get(url)
    assert resp.status_code == 200, resp.status_code
    return resp.get_data(as_text=True)


def test_two_texts_and_the_button_name_on_the_sheet(client):
    assert (HOLD_MESSAGE, HOLD_LEAD_MESSAGE) == (STAFF, LEAD)
    assert (hold_message(False), hold_message(True)) == (STAFF, LEAD)
    seed = _held()
    login(client, make_user("박반장", lead=True))
    set_cookies(client, TABLET)
    sheet = client.get(f"/erp/production/sheet/{seed.id}").get_data(as_text=True)
    assert '</svg>보류 해제</button>' in sheet  # 글 속 [보류 해제] = 작업 시트 단추 글 그대로


def test_card_bubble_is_split_by_who_looks(client, cohort):
    seed = _held()
    part_html = _page(client, factory_user("최재단", part="cut"), HOME + "?tab=parts")
    lead_html = _page(client, make_user("박반장", lead=True), HOME + "?tab=parts&part=cut")
    admin_html = _page(client, factory_user("정관리", role="ADMIN", team="CS"), HOME + "?tab=parts&part=cut")
    assert f'data-pp-why="{STAFF}"' in part_html and LEAD not in part_html
    for html in (lead_html, admin_html):
        assert f'data-pp-why="{LEAD}"' in html and STAFF not in html  # 반장 본인에게 "반장에게…"가 뜨던 것(D2)
    assert str(seed.id) in part_html


def test_card_press_refusal_and_factory_done_follow_the_presser(client):
    seed = _held()
    login(client, factory_user("최재단", part="cut"))
    staff = mark(client, seed, 0, "cut", "take", "none")
    login(client, make_user("박반장", lead=True))
    lead = mark(client, seed, 0, "cut", "take", "none")
    assert (staff.status_code, code(staff), staff.get_json()["error"]) == (409, "HOLD_ACTIVE", STAFF)
    assert (lead.status_code, code(lead), lead.get_json()["error"]) == (409, "HOLD_ACTIVE", LEAD)

    mixed = mixed_order(3, f2=(2,))
    inspector, boss = factory_user("강검수", factory=2, part="inspect"), factory_user("강반장", factory=2, lead=True)
    _all_done(mixed, (2,), inspector)
    patch_sd(mixed.id, hold={"active": True, "reason": "자재 기다림"})
    login(client, inspector)
    assert _api(client, mixed.id, 2).get_json()["error"] == STAFF
    login(client, boss)
    assert _api(client, mixed.id, 2).get_json()["error"] == LEAD


def test_sync_blocks_and_pc_sheet_follow_the_viewer(client):
    seed = _held()
    query = {"order_ids": str(seed.id), "since": "2000-01-01T00:00:00"}
    part, lead = factory_user("최재단", part="cut"), make_user("박반장", lead=True)
    for who, text in ((part, STAFF), (lead, LEAD), (part, STAFF)):  # 캐시 칸이 사람 따라 갈린다(반장 글이 직원에게 안 감)
        login(client, who)
        data = client.get(SYNC, query_string=query).get_json()["data"]
        assert data["blocks"][str(seed.id)]["all"]["why"] == text, who.name
        sheet = client.get("/api/production/part-sheet", query_string={"order_id": seed.id, "part": "cut"}).get_json()["data"]
        assert {r["block"]["why"] for r in sheet["rows"]} == {text}, who.name


def test_sheet_js_staff_line_is_the_card_text():
    js = (ROOT / "static/js/foms/tablet-domain-sheets.js").read_text(encoding="utf-8")
    assert f'var text = "{STAFF}";' in js and "반장에게 보류를 풀어" not in js
