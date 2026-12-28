"""생산 화면 영어 보기 — 태블릿 '바뀐 것' · '찾기' 탭(설계서 docs/specs/2026-12-03-production-english_SPEC.md §2-2 · §4-3 · §5 · §6).

- 스위치 꺼짐: 계정 칸이 영어여도 두 탭 마크업이 한글 계정과 바이트까지 같다.
- 영어 계정 '바뀐 것': 머리 · 바뀐 것 머리 글 · '누가 · 언제'(팀 짧은 이름 · n분 전) · 뒤 글의 우리가 정한 조각("Drawing 2 changed · Note:") ·
  [Mark as seen] · 묘비(취소된 주문) 글이 영어, 메모 본문 · 손님 · 바꾼 사람 이름 · 품목 · 주소는 적힌 그대로.
- 영어 계정 '찾기': 보기 단추 · 찾기 칸 · 펼침 줄 · 묶음 건수 · 단계 글 · 바뀐 줄(누가 · 언제 포함)이 영어. PC 꼴도 영어(답 257).
- 뒤 글 바꾸기(detail_words): 메모 · 사유 머리 뒤는 손대지 않는다. 한글 '누가 · 언제' 글은 예전과 같다.
되돌리면 실패: 꺼짐에 새 마크업 · 영어 탭에 한글 남음 · 메모 본문이 영어로 바뀜. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.production import lang
from foms.services.production.lang_tabs import detail_words
from foms.services.production_home_changes import change_when_label
from models import User
from tests.domains.test_production_home_changes import _date_changed, _drawing_entry, _login, _order, _user
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import HOME

HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글 — 손님 · 바꾼 사람 · 보는 사람 이름 · 품목 · 주소 · 메모 본문 · 언어 단추 '한'
HUMAN = {"영업바꿈", "도면바꿈", "지운집", "나영업", "다도면", "가생산", "거실장", "사는", "곳", "상판", "깊이", "한"}


@pytest.fixture
def world(client):
    viewer = _user("lc_viewer", "가생산", "PRODUCTION")
    sales = _user("lc_sales", "나영업", "SALES")
    drawer = _user("lc_drawer", "다도면", "DRAWING")
    a = _order("PRODUCTION", "영업바꿈", run=True)
    _date_changed(a, datetime.timedelta(minutes=10), sales)
    entry = _drawing_entry("TRANSFER", datetime.timedelta(minutes=5), drawer, "상판 깊이")
    entry["changed"] = {"replaced": [2]}
    _order("PRODUCTION", "도면바꿈", run=True, history=[entry])
    gone = _order("PRODUCTION", "지운집", run=True)
    gone.original_status, gone.status = "PRODUCTION", "DELETED"
    gone.deleted_at = (now_utc_naive() - datetime.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    db_session.commit()
    return viewer


def _page(client, who, tab: str, cookies=TABLET) -> str:
    _login(client, who)
    set_cookies(client, cookies)
    resp = client.get(f"{HOME}?tab={tab}")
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


@pytest.mark.parametrize("tab", ["changes", "all"])
def test_switch_off_markup_is_the_same_even_for_english_column(client, world, monkeypatch, tab):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    korean = _norm(_page(client, world, tab))
    _set_lang(world, "en")
    assert _norm(_page(client, world, tab)) == korean
    assert "영업 나영업 · 10분 전" in korean  # 대조군: 한글 '누가 · 언제'


def test_english_account_sees_english_changes_tab(client, world, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _set_lang(world, "en")
    html = _page(client, world, "changes")
    for text in ('<h2 class="fph-inbox__h">Changes <b>3</b></h2>', "<b>Install date changed</b>", "Sales 나영업 · 10 min ago",
                 "Drawing team 다도면 · 5 min ago · Drawing 2 changed · Note: 상판 깊이", ">Mark as seen</button>",
                 "<b>Order cancelled</b>", "Please stop making it"):
        assert text in html, text
    assert _visible(html) == set()


def test_english_account_sees_english_search_tab(client, world, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _set_lang(world, "en")
    html = _page(client, world, "all")
    for text in (">All <small>", ">In production <small>", 'placeholder="Search by name · address · number"', "2 orders",
                 "Install date changed 11/10 → 11/12 · Sales 나영업 · 10 min ago", ">Cutting</span>"):
        assert text in html, text
    assert _visible(html) == set()


def test_pc_changes_follow_the_account_language_too(client, world, monkeypatch):
    """PC '바뀐 것'도 계정 언어(사장님 답 257 — test_production_lang_pc)."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    korean = _norm(_page(client, world, "changes", PC))
    _set_lang(world, "en")
    html = _page(client, world, "changes", PC)
    assert _norm(html) != korean and 'lang="en"' in html and _visible(html) == set()


def test_detail_words_keep_human_text_and_korean_when_words_are_unchanged():
    assert detail_words("도면 2 · 3 바뀜 · 도면 6 새로 추가 · 메모: 도면 2 다시 · 깊이 600") == \
        "Drawing 2 · 3 changed · Drawing 6 added · Note: 도면 2 다시 · 깊이 600"  # 메모 뒤는 사람이 적은 글
    assert detail_words("도면 3 · 사유: 치수 다름") == "Drawing 3 · Reason: 치수 다름"
    assert detail_words("도면 2/2 1공장 → 2공장") == "Drawing 2/2 1공장 → 2공장"  # 공장 이름(칩)은 그대로
    assert detail_words("고객 변심(색 바꿈) · 기타", "item_cancel") == "Customer changed mind(색 바꿈) · Other"
    now = datetime.datetime(2026, 12, 3, 3, 0)
    at = now - datetime.timedelta(hours=2)
    assert (change_when_label(at, now), change_when_label(at, now, "en")) == ("2시간 전", "2 hours ago")
