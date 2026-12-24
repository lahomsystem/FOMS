"""생산 화면 영어 보기 — 태블릿 '불량' 탭 · 불량 알리기 창 · 확인 창 겉(설계서 docs/specs/2026-12-03-production-english_SPEC.md §2-1 · §2-2 · §5 · §6).

- 스위치 꺼짐: 계정 칸이 영어여도 '불량' 탭 마크업이 한글 계정과 바이트까지 같다.
- 영어 계정: 탭 머리 · 날 묶음 머리('Today 12/3 (Thu)' — 숫자 꼴은 날짜 화면과 같다, 답 256) · 사유 이름 · 몇 번째 · 알린 사람 역할 ·
  처리 표시 · [처리했어요] · [Undo] · 빈 화면 글이 영어, 사람이 적은 글(손님 · 처리한 사람 이름 · 메모)만 한글. 저장되는 사유 값은 한글 그대로.
- 불량 알리기 창(스위치 FOMS_PRODUCTION_DEFECT_EXTRA)과 확인 창 겉 단추도 영어(닫기 = Close · 사유 칩).
되돌리면 실패: 꺼짐에 새 마크업 · 영어 탭에 한글 남음 · 사유 저장 값이 영어. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from foms.api.production.orders import _PRODUCTION_DEFECT_REASONS
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang
from foms.services.production.defect_board import SWITCH_ENV as BOARD_SWITCH
from foms.services.production.defect_board_read import _day_label, _nth_label, kst_day_start_utc
from models import User
from tests.domains.test_production_defect_board_resolve import _defect
from tests.domains.test_production_flow_read import _order, cohort  # noqa: F401
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_user

DEFECTS = f"{HOME}?tab=defects"
HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글(손님 · 처리한 사람 · 반장 이름 · 품목)
HUMAN = {"정하늘", "박반장", "박엣지", "붙박이장", "한"}


@pytest.fixture
def world(cohort, monkeypatch):  # noqa: F811
    monkeypatch.setenv(BOARD_SWITCH, "on")
    lead = make_user("박반장", lead=True)
    order = _order("정하늘", 2)
    base = kst_day_start_utc(get_today_kst())
    _defect(order.id, base + datetime.timedelta(hours=2), reason="가공 오류")
    _defect(order.id, base + datetime.timedelta(hours=1), reason="파손", resolved_by_name="박반장",
            resolved_at=base + datetime.timedelta(hours=16, minutes=20))
    return lead


def _page(client, who, url: str = DEFECTS) -> str:
    login(client, who)
    set_cookies(client, TABLET)
    resp = client.get(url)
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def _norm(html: str) -> str:
    html = re.sub(r'(name="csrf-token" content=")[^"]*', r"\1", html)
    html = re.sub(r'(data-(?:pp-since|foms-prod-edit-now|csrf[\w-]*|request-id|foms-req[\w-]*)=")[^"]*', r"\1", html)
    return re.sub(r'(nonce=")[^"]*', r"\1", html)


def _set_lang(user, value) -> None:
    row = db_session.get(User, user.id)
    row.production_lang = value
    db_session.commit()


def _visible(html: str) -> set[str]:
    start = html.index('<section class="foms-prod-home')
    body = html[start:html.rindex("</section>", start, html.index("</main>", start))]
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", body, flags=re.S)
    return set(HANGUL.findall(re.sub(r"<[^>]+>", " ", body))) - HUMAN


def test_switch_off_defects_markup_is_the_same_even_for_english_column(client, world, monkeypatch):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    korean = _norm(_page(client, world))
    _set_lang(world, "en")
    assert _norm(_page(client, world)) == korean
    assert "처리했어요" in korean and "가공 오류" in korean and "이 주문 두 번째" in korean  # 대조군


def test_english_account_sees_english_defects_tab(client, world, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _set_lang(world, "en")
    html = _page(client, world)
    today = get_today_kst()
    wd = "Mon Tue Wed Thu Fri Sat Sun".split()[today.weekday()]
    for text in (f"Today {today.month}/{today.day} ({wd})", "Last 14 days", "2 defects", "Machining error", "Damage",
                 "2nd for this order", '<i>Edging</i> <span translate="no">박엣지</span>',"Resolved by 박반장", "Mark resolved", ">Cancel resolved</button>"):
        assert text in html, text
    assert 'data-foms-defect-act="resolve"' in html and _visible(html) == set()


def test_report_dialog_and_confirm_shell_are_english(client, world, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_EXTRA", "on")
    _set_lang(world, "en")
    html = _page(client, world, f"{HOME}?tab=steps")  # 창은 쓰기 단추가 있는 판 화면에 한 번
    for text in ("What kind of defect?", ">Material defect</button>", "Add photo", 'placeholder="One line (optional)"', ">Send</button>",
                 "data-foms-sheet-confirm-no>Close</button>"):
        assert text in html, text
    assert 'data-foms-defect-report-reason="자재 불량"' in html  # 저장되는 사유 값은 한글 그대로
    assert _visible(html) == set()


def test_server_words_take_lang_and_korean_is_unchanged():
    today = datetime.date(2026, 12, 3)
    assert _day_label(today, today) == "오늘 12월 3일 (목)" and _day_label(today, today, "en") == "Today 12/3 (Thu)"
    assert _day_label(datetime.date(2026, 12, 2), today, "en") == "Yesterday 12/2 (Wed)"
    assert (_nth_label(2), _nth_label(2, "en"), _nth_label(11, "en"), _nth_label(23, "en")) == \
        ("이 주문 두 번째", "2nd for this order", "11th for this order", "23rd for this order")
    assert _PRODUCTION_DEFECT_REASONS == ("자재 불량", "가공 오류", "파손", "기타")  # 저장 값은 한글
