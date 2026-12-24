"""PC 에서는 "도면 목록 창에서 완료해 주세요"(사장님 2026-12-02 답 242 (나), 글자 그대로 "(나) PC 마우스 글 고치기").

선택지 설명: "PC '남은 공정' 줄에 마우스를 올리면 "[도면으로 보기]에서 완료해 주세요"가 나오는데 PC 에는 그 단추가 없습니다."
→ "PC 에서는 "도면 목록 창에서 완료해 주세요"로 바꿉니다." 태블릿 글은 그대로.

PC(마우스 기기 — 쿠키 ``foms_ptr=fine``, 생산 화면 PC 꼴과 같은 판정)에서 같은 글이 나오는 자리 셋을 같이 바꾼다:
① '남은 공정' 줄 [<공정> 완료] 자리 막힘 칸 마우스 글(``home_pc_macros.pc_qrow`` title) ② 공정 API 409 ``STEP_PER_SHEET`` 거절 글
(낡은 화면에서 [재단 완료] · 작업 시트 공정 칸을 눌렀을 때 화면 상태 줄 · 칸 아래에 그대로 나온다) ③ 작업 시트 자료 ``per_sheet``(낡은 화면의
공정 칸 아래 글). 태블릿(``coarse``) · 모르는 기기(쿠키 없음)는 옛 글 그대로(대조군). 이름은 모두 지어낸 값이다.

되돌리면 실패: PC 줄 · 거절 글 · 작업 시트 자료가 "[도면으로 보기]에서"로 돌아가거나, 태블릿 글이 바뀜.
"""
from __future__ import annotations

import json
import time
from html import unescape

import pytest

from foms.services.production import part_progress
from foms.services.production.pc_view import EDIT_COOKIE, EDIT_COOKIE_PATH
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import PC
from tests.support.production_home_step_panel_seed import HOME, TABLET, add_order, get_html, pane_html, set_cookies
from tests.support.production_home_step_panel_seed import login as home_login
from tests.support.production_open_home import HOME as HOME_URL
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import check_step
from tests.support.production_roles import FIRST_WORK, label

TAB_MSG = "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요."
PC_MSG = "도면이 있는 주문은 도면 목록 창에서 완료해 주세요."


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _row(html: str, oid: int) -> str:
    return html.split(f'data-foms-home-qrow="{oid}"', 1)[1].split('data-foms-home-qrow="', 1)[0]


def _sheet_per_sheet(page: str) -> str | None:
    tag = page.split('aria-label="공정"', 1)[1].split(">", 1)[0]  # 공정 칸 태그 안에서만(PC 창 빈 자료 칸은 따로 있다)
    raw = tag.split('data-foms-sheet-parts="', 1)[1].split('"', 1)[0]
    return json.loads(unescape(raw)).get("per_sheet")


def _pc_edit(client) -> None:
    """PC [고치기] 켬 — 쿠키 foms_prod_edit = 켠 시각(epoch 초). 켜야 쓰기 단추 · 공정 자료가 실린다."""
    client.set_cookie(EDIT_COOKIE, str(int(time.time())), domain="localhost", path=EDIT_COOKIE_PATH)


def test_words_are_one_place():
    assert part_progress.STEP_PER_SHEET_MESSAGE == TAB_MSG
    assert getattr(part_progress, "STEP_PER_SHEET_MESSAGE_PC", None) == PC_MSG
    assert part_progress.step_per_sheet_message() == TAB_MSG  # 요청 밖(모르는 기기) = 옛 글


def test_pc_steps_row_hover_word_names_the_pc_window(client, cohort):
    many = add_order("가짜여러장", 1, pngs=3).id
    zero = add_order("가짜없음", 2, pngs=0).id  # 대조군 — 도면 0장 = [재단 완료] 단추 그대로
    home_login(client)  # 반장
    set_cookies(client, PC)
    _pc_edit(client)
    html = get_html(client, HOME + "?tab=steps")
    href = f"{HOME_URL}?tab=parts&amp;part=cut&amp;order={many}"
    assert (f'<a class="fpc-hold is-cards" href="{href}" data-foms-step-cards title="{PC_MSG}">{label("cut")} 0/3 · 3장 미완료</a>'
            in _row(html, many))  # 옛 title = "[도면으로 보기]에서 …"
    assert TAB_MSG not in html
    assert 'data-foms-home-step-done' in _row(html, zero) and f">{work_words.done('cut')}</button>" in _row(html, zero)


def test_tablet_keeps_the_button_name(client, cohort):
    many = add_order("가짜여러장", 1, pngs=3).id  # 요청 뒤 객체는 세션 밖 — id 만 쥔다
    home_login(client)
    set_cookies(client, TABLET)
    html = get_html(client, HOME + f"?tab=steps&order={many}")
    assert f'data-foms-step-cards title="{TAB_MSG}">{label(FIRST_WORK)} 0/3 · 3장 미완료</a>' in _row(html, many)
    assert f"<b>{label(FIRST_WORK)} 0/3 · 3장 미완료</b><span>{TAB_MSG}</span></a>" in pane_html(html, many)
    assert PC_MSG not in html


@pytest.mark.parametrize("cookies, want", [(PC, PC_MSG), (TABLET, TAB_MSG), (None, TAB_MSG)])
def test_refusal_and_sheet_data_follow_the_device(client, cohort, cookies, want):
    many = add_order("가짜여러장", 1, pngs=3).id  # 요청 뒤 객체는 세션 밖 — id 만 쥔다
    home_login(client)
    set_cookies(client, cookies)
    if cookies is PC:
        _pc_edit(client)
    res = check_step(client, many, "cut", True)  # 낡은 화면에서 누른 켜기
    assert res.status_code == 409 and res.get_json()["error"] == want and res.get_json()["data"]["code"] == "STEP_PER_SHEET"
    page = get_html(client, f"{SHEET}/{many}")
    if cookies is None:  # 모르는 기기 = 쓰기 단추 · 공정 자료를 안 싣는다(pc_view.production_screen_flags — 지금 그대로)
        assert PC_MSG not in page
    else:
        assert _sheet_per_sheet(page) == want
