"""생산 화면 영어 보기 — PC(마우스) 꼴(사장님 답 257 "PC 생산 화면도", 설계서 docs/specs/2026-12-03-production-english_SPEC.md §5 3단계).

- 스위치 꺼짐: 계정 칸이 영어여도 PC 마크업이 한글 계정과 바이트까지 같다. 켬 + 한글 계정은 위 줄 [한 | EN] 단추 하나만 더해진다.
- 영어 계정 PC: 날짜 · 남은 공정 · 찾기 · 바뀐 것 · 불량 탭과 PC 로 연 작업 시트에 사람이 적은 글 말고 한글이 없다 — PC 틀(home_pc_*)은
  그려진 글 조각을 통째 바꾸고(tr_html), 사람 글 칸에는 표지(translate="no")가 붙는다. [한 | EN] 단추는 위 줄 하나(레일 쌍둥이 없음).
- 사람 글이 표 낱말과 같아도('취소' · '완료' · '기본' · '보류') PC 에서도 한글 그대로(대조군: 같은 낱말이 상태 자리에서는 영어).
- 생산 API 답 글도 PC 로 누른 영어 계정이면 영어. 종이 작업지시서는 한글(§2-3 — test_production_lang_sheet).
- PC 도면 목록 창 자료(API): 줄 이름은 몇째 장(Drawing 1/3), 다시 그린 공정 칸은 직원 이름 칸에 표지. 공정 칸 마우스 글은 조각째 영어
  (서버 · 화면 스크립트 같은 글).
되돌리면 실패: PC 를 늘 한글로 묶거나 · PC 틀 거르개를 빼거나 · 표지를 빼거나 · API 가 언어를 안 묶으면. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from foms.services.production import lang
from foms.services.production.defect_board import SWITCH_ENV as DEFECT_SWITCH
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_lang_date import HOME, HUMAN, _day, _get, _norm, _set_lang, seeded  # noqa: F401
from tests.domains.test_production_lang_raw import _Split, _split, human_words  # noqa: F401
from tests.support import production_words_home as home_words, production_words_work as work_words
from tests.support.production_factory_seed import PC
from tests.support.production_open_sheet import SHEET
from tests.support.production_roles import label

HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글(§2-2) + 언어 단추 '한' + 시트의 보류 사유 · 주소.
PC_HUMAN = HUMAN | {"자재", "가짜시"}
PAGES = (f"{HOME}?day={_day(1)}", f"{HOME}?tab=steps", f"{HOME}?tab=all", f"{HOME}?tab=changes", f"{HOME}?tab=defects")


def _visible(html: str) -> set[str]:
    """생산 몸통(첫 화면 section.foms-prod-home · 작업 시트 section.foms-prod-page)에 보이는 한글 — 표지 칸 밖만, 사람 글 빼고."""
    if '<section class="foms-prod-home' in html:
        _inside, outside = _split(html)
    else:  # 작업 시트 — 몸통 section 만(공용 셸 · 패킹 조각 앞)
        p = _Split()
        start = html.index('<section class="foms-prod-page"')
        p.feed(html[start:html.index("</section>", html.rindex('<section class="foms-prod-page"'))])
        outside = " ".join(p.outside)
    return set(HANGUL.findall(outside)) - PC_HUMAN


def test_pc_switch_off_is_the_same_and_korean_account_only_gets_the_bar_toggle(client, seeded, monkeypatch):
    lead, _ids = seeded
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    off = _norm(_get(client, lead, cookies=PC))
    _set_lang(lead.id, "en")
    assert _norm(_get(client, lead, cookies=PC)) == off  # 꺼짐 — 계정 칸이 영어여도 바이트 그대로
    _set_lang(lead.id, None)
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    on = _norm(_get(client, lead, cookies=PC))
    toggles = re.findall(r'<span class="foms-prod-lang foms-prod-lang--[^"]*".*?</span>', on, re.S)
    assert len(toggles) == 1 and "foms-prod-lang--bar" in toggles[0] and "--twin" not in toggles[0]  # PC = 위 줄 하나(레일 없음)
    assert 'aria-pressed="true">한</button>' in toggles[0]
    assert on.replace(toggles[0], "", 1) == off  # 단추 말고는 그대로
    assert "보기 전용" in off and "만들 것" in off  # 대조군: 한글 PC 글이 그대로 있다


def test_english_pc_pages_and_sheet_have_no_hangul_left(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    monkeypatch.setenv(DEFECT_SWITCH, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    seen = {}
    for url in (*PAGES, f"{SHEET}/{ids['hold']}", f"{SHEET}/{ids['asm']}"):
        html = _get(client, lead, url=url, cookies=PC)
        assert 'lang="en"' in html and _visible(html) == set(), url
        seen[url] = html
    date = seen[PAGES[0]]
    for text in ("View only", ">Edit<", "To make", "Late — install tomorrow", "work day", "Install", 'foms-prod-lang--bar'):
        assert text in date, text
    steps = seen[PAGES[1]]
    assert "orders at Cutting" in steps and "Earliest ship date first" in steps and "Previous step" in steps
    assert "Install " in seen[f"{SHEET}/{ids['hold']}"]


def test_pc_human_words_stay_korean(client, human_words, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _asm, _plain, _held = human_words
    _set_lang(lead.id, "en")
    for url in (f"{HOME}?day={_day(1)}", f"{HOME}?tab=steps", f"{HOME}?tab=all"):
        html = _get(client, lead, url=url, cookies=PC)
        inside, outside = _split(html)
        assert "취소" in HANGUL.findall(inside) and '<b translate="no">취소</b>' in html, url  # 손님 이름 '취소'
        assert set(HANGUL.findall(outside)) - {"한", "파손", "기타"} == set(), url  # 문장 자리 사람 글(보류 사유 · 직원 이름)만
    date = _get(client, lead, url=f"{HOME}?day={_day(1)}", cookies=PC)
    assert '<span translate="no">기본</span>' in date  # 품목 이름 '기본'
    assert "To do" in date and "On hold" in date and ">Cutting <small>" in _get(client, lead, url=f"{HOME}?tab=steps", cookies=PC)  # 대조군: 우리 글 자리는 영어


def test_pc_drawing_list_api_names_the_drawing_and_marks_people(client, human_words, monkeypatch):
    """PC 도면 목록 창 자료 — 줄 이름 '도면 1/3' 은 몇째 장(Drawing 1/3, 날짜 탭 내려온 수 'Drawings 11/14' 와 다름), 다시 그린 공정 칸은
    직원 이름 칸에 표지(화면 스크립트가 바꿀 때 건너뛴다 — 이름이 표 낱말 '기타'여도 그대로). 한글 계정은 그대로."""
    import json

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _asm, plain, _held = human_words
    url = f"/api/production/part-sheet?order_id={plain.id}&part=assemble"
    ko = json.loads(_get(client, lead, url=url, cookies=PC))["data"]
    _set_lang(lead.id, "en")
    en = json.loads(_get(client, lead, url=url, cookies=PC))["data"]
    n = len(ko["rows"])
    assert n >= 1 and [r["label"] for r in ko["rows"]] == [f"도면 {i}/{n}" for i in range(1, n + 1)]
    assert [r["label"] for r in en["rows"]] == [f"Drawing {i}/{n}" for i in range(1, n + 1)]
    assert "기타" in ko["cells_html"] and 'translate="no"' not in ko["cells_html"]  # 대조군: 한글은 표지 없음
    assert 'class="fpc-s__m" translate="no"><b>기타</b>' in en["cells_html"], en["cells_html"]
    # 그 칸 마우스 글은 영어 화면에서 조각째 영어(이름 자리가 앞 조각 "조립 0/2 · 2장 미완료"까지 삼키지 않는다)
    date = _get(client, lead, url=f"{HOME}?day={_day(1)}", cookies=PC)
    assert 'data-tip="Assembly 0/2 · 2 left · 기타 · In progress"' in date


#: PC 공정 칸 마우스 글(part_holders._pc_tip) — 서버 · 화면 스크립트가 같은 영어(스크립트는 API 로 다시 그린 칸을 바꾼다).
TIPS = [
    (f"{label('edge')} 0/2 · 2장 미완료 · 기타 작업 중", "Edging 0/2 · 2 left · 기타 · In progress"),
    (f"{label('edge')} 0/2 · 2장 미완료 · {work_words.NOBODY_OWNER}", "Edging 0/2 · 2 left · To do (no owner)"),
    (f"{label('cut')} 1/3 · 2장 미완료 · 김재단 외 1 작업 중 · 박엣지에서 바뀜 14:20 · 함께 하는 사람 오재단",
     "Cutting 1/3 · 2 left · 김재단 +1 · In progress · Taken over from 박엣지 14:20 · Working with 오재단"),
    (f"{label('cut')} 1/3 · 2장 미완료 · 김재단 작업 중 · 박엣지에서 바뀜 · 어제", "Cutting 1/3 · 2 left · 김재단 · In progress · Taken over from 박엣지 · Yesterday"),
]


def test_pc_step_tips_read_whole_in_english_on_server_and_script():
    import json

    from tests.domains.test_production_lang_board import _node

    assert [lang.tr_text(ko, "en") for ko, _en in TIPS] == [en for _ko, en in TIPS]
    assert _node([ko for ko, _en in TIPS], json.dumps(lang.script_words("en"), ensure_ascii=False))["text"] == [en for _ko, en in TIPS]
    assert [lang.tr_text(ko, "ko") for ko, _en in TIPS] == [ko for ko, _en in TIPS]  # 한글은 그대로


def test_pc_api_reply_is_english_for_english_account(client, seeded, monkeypatch):
    from tests.domains.test_production_lang_reply import _post  # 같은 길(누른 계정 언어) — PC 도 같다(답 257)

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    url = f"/api/orders/{ids['asm']}/production/steps"
    assert _post(client, lead, url, {"key": "zzz", "done": True}, cookies=PC).get_json()["error"] == "key 또는 done 값이 올바르지 않아요."
    _set_lang(lead.id, "en")
    assert _post(client, lead, url, {"key": "zzz", "done": True}, cookies=PC).get_json()["error"] == "The key or done value is not valid."


def test_pc_defects_tab_marks_customer_names_and_memo(client, monkeypatch):
    """PC '불량' 탭(스테이징에서 표지 밖 한글로 잡힌 손님 이름) — 손님 이름 · 메모에 표지, 사유 · 처리 글은 영어. 한글 계정은 표지 없음."""
    import datetime

    from foms.services.datetime_kst import get_today_kst
    from foms.services.production.defect_board_read import kst_day_start_utc
    from tests.domains.test_production_defect_board_resolve import _defect
    from tests.domains.test_production_flow_read import _order
    from tests.support.production_part_claim_seed import make_user

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    monkeypatch.setenv(DEFECT_SWITCH, "on")
    lead = make_user("박반장", lead=True)
    order = _order("정하늘", 2)
    base = kst_day_start_utc(get_today_kst())
    _defect(order.id, base + datetime.timedelta(hours=2), reason="가공 오류", memo="모서리 깨짐")
    url = f"{HOME}?tab=defects"
    korean = _get(client, lead, url=url, cookies=PC)
    assert "<b>정하늘</b>" in korean and 'translate="no"' not in korean.split('data-foms-defect-list', 1)[1]  # 대조군
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=url, cookies=PC)
    assert '<b translate="no">정하늘</b>' in html and 'fdf-memo" translate="no">모서리 깨짐<' in html
    inside, outside = _split(html)
    assert set(HANGUL.findall(outside)) - {"한", "박반장", "박엣지", "붙박이장"} == set()
    assert ">Machining error<" in html


def test_pc_strip_reads_dwg_only_in_the_strip_and_tab_words_shorten_with_the_defect_tab(client, seeded, monkeypatch):
    """답 264: 왼쪽 날짜 띠 칸만 'Dwg x/n'(장 머리는 'Drawings x/n in'), 답 265: 불량 탭이 켜져 탭이 늘면 '남은 공정' 탭만 'Steps'.
    한글은 그대로 · 불량 탭 꺼짐은 'Steps left' 그대로."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _ids = seeded
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=f"{HOME}?day={_day(1)}", cookies=PC)
    strip = re.findall(r'<span class="fph-sd__dw is-[^"]*">([^<]*)</span>', html)
    assert strip and all(s.startswith("Dwg ") for s in strip), strip
    assert re.search(r'class="fph-dwst is-[^"]*">Drawings \d+/\d+ in<', html)  # 장 머리는 줄이지 않은 글
    assert ">Steps left <small" in html and "Steps <small" not in html  # 불량 탭 꺼짐 = 지금 글
    monkeypatch.setenv(DEFECT_SWITCH, "on")
    html = _get(client, lead, url=f"{HOME}?day={_day(1)}", cookies=PC)
    assert ">Steps <small" in html and "Steps left" not in html.split('<nav class="foms-prod-home__nav', 1)[1].split("</nav>", 1)[0]
    _set_lang(lead.id, None)
    korean = _get(client, lead, url=f"{HOME}?day={_day(1)}", cookies=PC)
    assert f">{home_words.TAB_REMAINING} <small" in korean and re.search(r'class="fph-sd__dw is-[^"]*">도면 \d+/\d+', korean)  # 대조군


def test_english_status_column_is_wider_only_for_english():
    """답 264 — 영어 계정 PC 줄만 상태 칸 11rem(아주 넓음 12rem) · 접는 문턱도 영어만 4rem 위로. 한글 칸 폭 규칙은 그대로."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[2] / "static/css/contexts/production/pc.css").read_text(encoding="utf-8")
    en = '.foms-prod-home-page[lang="en"] '
    assert ".fpc-r { display: grid; grid-template-columns: 8.5rem 7rem minmax(14rem, 1.3fr) minmax(19rem, 2fr)" in css  # 한글 그대로
    assert f"{en}.fpc-r {{ grid-template-columns: 8.5rem 11rem minmax(14rem, 1.5fr) minmax(19rem, 1.8fr)" in css
    assert "@container fpc (max-width: calc(66.75rem + 78px - 0.02px))" in css and "@container fpc (max-width: calc(62.75rem + 78px - 0.02px))" in css
    assert f"{en}.fpc-r:not(.fpc-r--mini) {{ grid-template-columns: 9rem 12rem" in css
    assert f"{en}.foms-prod-home.is-pc .foms-prod-home__nav--tight .foms-prod-home__navtab {{ padding-left: 6px; padding-right: 6px; }}" in css
