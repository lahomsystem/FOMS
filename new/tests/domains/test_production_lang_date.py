"""생산 화면 영어 보기 — 태블릿 날짜 탭(설계서 docs/specs/2026-12-03-production-english_SPEC.md §4-2 · §4-3 · §4-6 · §6, 답 254 · 256 · 257).

- 스위치 꺼짐: 계정 칸이 영어여도 마크업이 한글 계정과 바이트까지 같다(새 마크업 0).
- 스위치 켬 + 한글 계정: [한 | EN] 단추 조각 하나만 더해지고 나머지는 꺼짐과 같다.
- 영어 계정: 몸통 lang="en" · 스크립트 표 JSON 하나 · 위 줄 · 날짜 칸 · 장 · 줄 글이 영어, 사람이 적은 글(이름 · 품목 · 영업 담당)만 한글.
  날짜 숫자는 한글 화면과 같다('12/3 (Thu)', 'D-3' 그대로 — 답 256). 날 조각(?view=day)도 같다.
- 저장되는 글은 한글: 도면 마감 알림 글(day_md)은 영어 계정이어도 한글. PC 꼴 · 작업 시트도 계정 언어(답 257 — test_production_lang_pc).
- 서버 글 함수는 언어를 받아 문장째로: 늦음 줄 · 희망일 · 마감 · 품목 취소 표(한글 출력은 예전과 같다).
되돌리면 실패: 꺼짐에 단추 · 한글 계정 글 바뀜 · 영어 화면에 한글 남음. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import html as html_lib
import json
import re

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang
from foms.services.production.drawing_arrival import day_md, deadline_head, SOON
from foms.services.production.item_cancel_tag import cancel_short, cancel_tag
from foms.services.production.late_rule import production_late_view
from foms.services.production.lang_en import SCRIPT, WORDS
from foms.services.production.part_constants import PRODUCTION_PART_DEFS
from models import Order, ProductionRun, User
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.support import production_words_home as home_words
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import login, make_user
from tests.support.production_roles import label

HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글(설계서 §2-2) + 언어 이름 단추 '한' — 영어 화면에 남아도 되는 한글.
HUMAN = {"가람", "구름", "솔바람", "노을", "하늘", "새벽", "붙박이장", "영업가짜", "박반장", "한"}


def _day(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, *, stage: str = "PRODUCTION", run: bool = True, hold: bool = False, done=(), off: int = 1) -> int:
    steps = [{"key": k, "label": lb, "done": k in done} for k, lb in PRODUCTION_PART_DEFS]
    sd = {"schedule": {"construction": {"date": _day(off)}}, "items": [{"product_name": "붙박이장", "spec_width": "2400"}],
          "workflow": {"stage": stage}, "production": {"steps": steps, **({"hold": {"active": True, "reason": "자재"}} if hold else {})},
          "parties": {"customer": {"name": name}, "manager": {"name": "영업가짜"}},
          "drawing_current_files": [{"key": f"ld/{name}/{j}.png", "filename": f"{j}.png", "sheet_id": f"ld-{name}-{j}"} for j in range(3)]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=_day(off), structured_data=sd)
    db_session.add(order)
    db_session.commit()
    if run:
        db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
        db_session.commit()
    return order.id


@pytest.fixture
def seeded(cohort):  # noqa: F811
    lead = make_user("박반장", lead=True)
    ids = {
        "hold": _order("가람", hold=True),  # 보류 — 늦음 줄 '… on hold at Cutting'
        "ready": _order("구름", run=False),  # 제작 대기 — '… not started yet'
        "asm": _order("솔바람", done=("cut",)),  # 조립 차례(엣지는 보기만 — 담당 없음 → 'Assembly · To do')
        "wait": _order("노을", stage="DRAWING", run=False),  # 도면 기다림 칸
        "done": _order("하늘", stage="CONSTRUCTION"),  # 제작 완료 칸
        "later": _order("새벽", off=4),  # D-4 날
    }
    return lead, ids


def _set_lang(uid: int, value) -> None:
    user = db_session.get(User, uid)
    user.production_lang = value
    db_session.commit()


def _get(client, who, url=HOME + "?day=" , cookies=TABLET) -> str:
    login(client, who)
    set_cookies(client, cookies)
    resp = client.get(url if not url.endswith("=") else url + _day(1))
    assert resp.status_code == 200, resp.status_code
    return resp.get_data(as_text=True)


def _norm(html: str) -> str:
    """요청마다 바뀌는 값(CSRF · 시각 · 요청 번호)만 지운다."""
    html = re.sub(r'(name="csrf-token" content=")[^"]*', r"\1", html)
    html = re.sub(r'(data-(?:pp-since|foms-prod-edit-now|csrf[\w-]*|request-id|foms-req[\w-]*)=")[^"]*', r"\1", html)
    return re.sub(r'(nonce=")[^"]*', r"\1", html)


def _section(html: str) -> str:
    start = html.index('<section class="foms-prod-home')
    return html[start:html.rindex("</section>", start, html.index("</main>", start))]  # 생산 몸통(레일 · 아래 메뉴 = 공용 메뉴 밖)


def _visible_hangul(html: str) -> set[str]:
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", _section(html), flags=re.S)
    text = re.sub(r"<[^>]+>", " ", body)
    return set(HANGUL.findall(text)) - HUMAN


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 · 한글 계정 — 마크업 그대로
# --------------------------------------------------------------------------- #
def test_switch_off_markup_is_the_same_even_for_english_column(client, seeded, monkeypatch):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    lead, _ids = seeded
    korean = _norm(_get(client, lead))
    _set_lang(lead.id, "en")
    stored_en = _norm(_get(client, lead))
    assert stored_en == korean
    assert "foms-prod-lang" not in korean and 'lang="en"' not in korean and "data-foms-prod-words" not in korean
    assert "출고일 2주" in korean and "방금 받음" in korean  # 대조군: 한글 글이 그대로 있다


def test_switch_on_korean_account_only_adds_the_toggle(client, seeded, monkeypatch):
    lead, _ids = seeded
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    off = _norm(_get(client, lead))
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    on = _norm(_get(client, lead))
    toggles = re.findall(r'<span class="foms-prod-lang foms-prod-lang--(?:bar|rail)[^"]*".*?</span>', on, re.S)
    assert len(toggles) == 2 and all('aria-pressed="true">한</button>' in tg for tg in toggles)  # 위 줄 · 레일 바닥 자리(CSS 가 하나만)
    for tg in toggles:
        on = on.replace(tg, "", 1)
    assert on == off
    pc = _get(client, lead, cookies=PC)
    assert pc.count('class="foms-prod-lang foms-prod-lang--bar"') == 1  # PC 는 위 줄 하나(답 257 — test_production_lang_pc)


# --------------------------------------------------------------------------- #
# 영어 계정 — 날짜 탭
# --------------------------------------------------------------------------- #
def test_english_account_sees_english_date_tab(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    html = _get(client, lead)
    assert 'lang="en" data-foms-prod-words="' in html
    words = json.loads(html_lib.unescape(re.search(r'data-foms-prod-words="([^"]*)"', html).group(1)))  # 영어 글의 ' 는 &#39;
    assert words == {k: list(v) if isinstance(v, tuple) else v for k, v in {**WORDS, **SCRIPT}.items()}  # 스크립트가 그린 조각도 같은 표로
    tomorrow = get_today_kst() + datetime.timedelta(days=1)
    wd = "Mon Tue Wed Thu Fri Sat Sun".split()[tomorrow.weekday()]
    for text in ("Ship dates · 2 weeks", "To make / All", "Past 7 days", f"{wd} · Tomorrow", f"Tomorrow {tomorrow.month}/{tomorrow.day} ({wd})",
                 "Steps left", "Changes", "Search", "Updated", "Refresh", ">Text<", "View drawings", ">Dates</a>",
                 "To make", "Waiting for drawing or confirm", "Complete", "Waiting for install", "Lead", "Steps",
                 "On hold", "Not started", "Assembly · To do", "3 drawings",  # 단계 칸 끝 낱말은 안 꺾이게(stage_words) "Late — install tomorrow, on hold at Cutting",
                 "Late — install tomorrow, not started yet", "aria-pressed=\"true\">EN</button>"):
        assert text in html, text
    assert _visible_hangul(html) == set()


def test_english_day_fragment_is_english_too(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _ids = seeded
    _set_lang(lead.id, "en")
    login(client, lead)
    set_cookies(client, TABLET)
    pane = client.get(f"{HOME}?view=day&day={_day(4)}").get_data(as_text=True)
    later = get_today_kst() + datetime.timedelta(days=4)
    assert "To make 1" in pane and f"{later.month}/{later.day} (" in pane  # 날짜 숫자는 한글 화면과 같다(답 256)
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", " ", pane, flags=re.S))
    assert set(HANGUL.findall(text)) - HUMAN == set()


def test_pc_and_sheet_follow_the_account_language_too(client, seeded, monkeypatch):
    """PC 생산 화면 · PC 로 연 작업 시트도 계정 언어(사장님 답 257 "PC 생산 화면도" — 자세한 것은 test_production_lang_pc)."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    korean_pc = _norm(_get(client, lead, cookies=PC))
    _set_lang(lead.id, "en")
    english_pc = _norm(_get(client, lead, cookies=PC))
    assert english_pc != korean_pc and 'lang="en"' in english_pc and "View only" in english_pc and "보기 전용" in korean_pc
    assert 'lang="en"' in _get(client, lead, url=f"{SHEET}/{ids['hold']}", cookies=PC)


# --------------------------------------------------------------------------- #
# 서버 글 함수 — 언어를 받아 문장째로 · 저장 글은 한글
# --------------------------------------------------------------------------- #
def _row(**kw) -> dict:
    today = get_today_kst()
    row = {"home_stage": "보류", "home_view": "prod", "home_has_run": True, "ship_kind": "시공",
           "home_steps": [{"key": "cut", "label": label("cut"), "done": False}], "ship_due": today + datetime.timedelta(days=1)}
    row.update(kw)
    return row


def test_late_line_is_a_whole_sentence_per_language():
    today = get_today_kst()
    ko, en = production_late_view(_row(), today), production_late_view(_row(), today, lang="en")
    assert ko["line"] == f"늦음 — 내일 시공, 아직 {label('cut')}에서 보류" and en["line"] == "Late — install tomorrow, on hold at Cutting"
    assert ko["tip"] == en["tip"]  # PC 마우스 글은 늘 한글
    wish = _row(ship_kind="희망일", ship_mark={"k": "희망일", "md": "12/3"}, home_has_run=False)
    assert production_late_view(wish, today)["line"].startswith("늦음 — 희망 내일 12/3, 아직 시작 전 보류")
    assert production_late_view(wish, today, lang="en")["line"] == "Late — wish date tomorrow 12/3, on hold before start"
    past = _row(ship_due=today - datetime.timedelta(days=3), home_stage=f"{label('cut')} 작업 중")
    assert production_late_view(past, today, lang="en")["line"] == "Late — install 3 days ago, still at Cutting"
    assert production_late_view(past, today)["line"] == f"늦음 — 시공 3일 지남, 아직 {label('cut')} 단계"


def test_other_server_words_take_lang_and_korean_is_unchanged():
    today = datetime.date(2026, 12, 3)
    soon = datetime.date(2026, 12, 4)
    assert deadline_head(soon, today, SOON) == "마감 내일 12/4 (금)"
    assert deadline_head(soon, today, SOON, "en") == "Deadline tomorrow 12/4 (Fri)"
    assert (cancel_tag(["화장대", "수납장"]), cancel_tag(["화장대", "수납장"], "en")) == ("화장대 외 1 취소", "화장대 +1 cancelled")
    assert (cancel_short(["화장대"]), cancel_short(["화장대"], "en")) == ("취소 1", "Cancelled 1")


def test_stored_alert_words_stay_korean_inside_an_english_request(app, monkeypatch):
    """도면 마감 자동 알림 글(day_md — 저장되는 알림 글)은 영어 계정 요청 안에서도 한글이다."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    from types import SimpleNamespace
    from foms.web.production.blueprint import bind_production_lang, bound_production_lang
    with app.test_request_context(HOME):
        assert bind_production_lang(SimpleNamespace(production_lang="en")) == "en" and bound_production_lang() == "en"
        assert day_md(datetime.date(2026, 12, 4)) == "12/4 (금)"


def test_tablet_six_tabs_shorten_two_tab_words_only_in_english(client, seeded, monkeypatch):
    """사장님 답 265 "관리자 위 줄 한 줄로" — 불량 탭이 켜져 탭이 여섯이면 영어 위 줄만 'Working' · 'Steps'(탭 전용 열쇠 — 뼈대 낱말
    'In progress' 는 탭 밖에서 그대로). 불량 탭 꺼짐 · 한글은 지금 글 그대로. 탭 양옆 여백 5px 는 영어 + 여섯 탭(home.css)만."""
    from pathlib import Path

    from foms.services.production.defect_board import SWITCH_ENV as DEFECT_SWITCH

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _ids = seeded
    _set_lang(lead.id, "en")

    def nav(page: str) -> str:
        return page.split('<nav class="foms-prod-home__nav', 1)[1].split("</nav>", 1)[0]

    five = nav(_get(client, lead))
    assert ">In progress <small" in five and ">Steps left <small" in five and "--tight" not in five  # 불량 탭 꺼짐 = 지금 글
    monkeypatch.setenv(DEFECT_SWITCH, "on")
    six = nav(_get(client, lead))
    assert "foms-prod-home__nav--tight" in six and ">Working <small" in six and ">Steps <small" in six and ">Defects <small" in six
    assert "In progress" not in six and "Steps left" not in six
    _set_lang(lead.id, None)
    korean = nav(_get(client, lead))
    assert ">작업 중 <small" in korean and f">{home_words.TAB_REMAINING} <small" in korean  # 대조군: 한글 그대로
    assert lang.t("작업 중", "en") == "In progress" and lang.t("탭 줄: 작업 중", "en") == "Working"  # 뼈대 낱말은 그대로
    css = (Path(__file__).resolve().parents[2] / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert '.foms-prod-home-page[lang="en"] .foms-prod-home__nav--tight .foms-prod-home__navtab { padding: 0 5px; }' in css
