"""생산 화면 영어 보기 — 태블릿 도면 판 · 작업 중 · 내 공정과 창(설계서 docs/specs/2026-12-03-production-english_SPEC.md §4-2 · §4-3 · §4-4 · §6).

이 화면들은 틀 · 스크립트가 한글 원문 그대로 그리고 그린 글 조각을 표로 통째 바꾼다(lang.tr_text · tr_html, JS FomsProdLang.text · tree).
- 한글(스위치 꺼짐 · 한글 계정): 받은 글 · HTML 그대로(표를 안 본다) — 판 마크업이 꺼짐과 바이트까지 같다(단추 조각만 더해짐).
- 영어: 꼭 같은 열쇠 → 자리 꼴(공정 · 수 · 날 · 요일 자리는 받는 글이 정해져 있다) → 두 문장 · ' · ' 조각마다. 이름 · 품목 · 색은 그대로.
- 서버 글과 화면 스크립트가 같은 표 · 같은 규칙(Node 로 JS 를 돌려 서버 결과와 견준다).
- 영어 계정의 도면 판 · 작업 중 · 내 공정 화면(서버 그림)에 사람이 적은 글 말고 한글이 없다.
되돌리면 실패: 자리 꼴 차례가 틀리거나('재단 완료 취소' → '재단 완료 cancelled') · 아무 글 자리만 있는 열쇠가 조각에 맞거나 · JS 가 서버와 다르거나 ·
판에 거르개를 빼면. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from markupsafe import Markup

from foms.services.production import lang
from foms.services.production.lang import tr_html, tr_text
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_lang_date import HOME, _day, _get, _norm, _order, _section, _set_lang
from tests.support import production_words_work as work_words
from tests.support import production_words_complete as complete_words, production_words_factory as factory_words
from tests.support.production_part_claim_seed import make_user
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "tests/support/production_lang_text_checks.js"
HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글(§2-2 — 이름 · 품목 · 영업 담당 · 보류 사유 · 색) + 언어 단추 '한'.
HUMAN = {"가람", "구름", "솔바람", "노을", "하늘", "새벽", "붙박이장", "영업가짜", "박반장", "박엣지", "박조립", "자재", "한"}

#: (한글 조각, 영어) — 화면에 실제로 그려지는 꼴(시안 · 설계서 §3 낱말).
CASES = [
    (work_words.start("edge"), "Start Edging"), (work_words.start_ask("edge"), "Start Edging?"), (f"{label('edge')} 완료했어요", "Edging marked done"),
    (work_words.done("cut"), "Cutting done"), (f"{work_words.done('cut')} 취소", "Cancel Cutting done"), (f"{work_words.start('edge')}\xa0취소", "Cancel Edging start"),
    (f"{label('edge')} 같이\xa0작업", "Join Edging"), (f"{work_words.done('cut')} · 박반장", "Cutting done · 박반장"), ("이시영 완료", "이시영 done"),
    ("같은 색 3장", "Same color ×3"), ("전체 도면", "All drawings"), (complete_words.COMPLETE_ASK, "Mark production complete?"),
    ("내일 12/4 (금)", "Tomorrow 12/4 (Fri)"), ("12/6 (일)", "12/6 (Sun)"), ("금 · 내일", "Fri · Tomorrow"), ("토 · D-2", "Sat · D-2"),
    ("도면 · 시공일 바뀜", "Drawing · Install date changed"), ("보류 · 자재 기다림", "On hold · 자재 기다림"),
    (f"{label('cut')} 미정 27장 ›", "Cutting · To do 27 ›"), (f"· {label('edge')} 1장", "· Edging 1 drawing"), ("1장 기본으로 했어요", "1 drawing marked standard"),
    ("3장 기본으로 했어요", "3 drawings marked standard"), ("2공장", "Factory 2"), ("이시영 · 김재단 외\xa01 작업\xa0중", "이시영 · 김재단 +1 · In progress"),
    (f"{label('edge')} 완료했어요 · 내 공정에 담았어요 · {work_words.START_ORDER}도 같이 됐어요", "Edging marked done · Added to My work · Production started too"),
    ("지금: 다른 사람 작업 중", "Now: Someone else · In progress"),
    ("담당을 박엣지에서 김재단으로 바꿀까요?", "Change owner from 박엣지 to 김재단?"), ("담당을 박엣지에서 오기로 바꿀까요?", "Change owner from 박엣지 to 오기?"),
    (f"박반장이 작업 시트에서 {label('cut')} 칸을 작업 완료 처리했어요. 다시 해야 하면 박반장에게 말해 주세요.",
     "박반장 marked the Cutting box done on the work sheet. To redo it, tell 박반장."),
    (work_words.HOLD_NOTE, "This order is on hold. Ask a lead to release it."),
    (f"아직 검수할 수 없어요. {label('edge')}(박엣지 작업 중) · {label('assemble')}({work_words.NOBODY_OWNER})이 미완료예요. 완료되면 검수할 수 있어요.",
     "Inspection cannot start yet. Not done yet: Edging (박엣지 · In progress) · Assembly (To do (no owner)). You can inspect when they are done."),
    ("이시영 · 김재단 외 2명이 먼저 시작했어요.", "이시영 · 김재단 +2 started first."),
    (f"[{work_words.start_cancel('edge')}] · [{work_words.done('cut')} 취소]를 누르면 {work_words.START_ORDER}도 같이 취소돼요.",
     "If you tap [Cancel Edging start] · [Cancel Cutting done], the production start is cancelled too."),
    (f"2공장에 미완료가 있어요 — {label('edge')} 1장 · {label('inspect')} 2장", "Factory 2 has work not done — Edging 1 · Inspection 2"),
    ("김가짜 #3 · 도면 3장이 모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요.",
     "김가짜 #3 · All 3 drawings are done. Completing moves this order to Waiting for install."),
    ("붙박이장 · Tomorrow 12/4 (Fri) 출고", "붙박이장 · Shipping Tomorrow 12/4 (Fri)"),
    ("Shipping 13 · Loading 1 · 도면 나온 10건", "Shipping 13 · Loading 1 · 10 orders with drawings"),
    ("Edge · Asm 미완료", "Not done: Edge · Asm"),  # 검수 판 막힘 칸 — 스크립트가 영어 카드 줄(줄인 이름, 답 262)에서 읽어 잇는다
]
#: 표에 없는 조각 · 사람이 적은 글 — 영어 화면에서도 그대로.
SAME = ["겨울바뀜", "화이트", "붙박이장", "표에 없는 글이에요", "W2400 × D620 × H2300", "12/3 (Thu)"]


def _node(cases: list[str], words: str | None) -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(CHECK)], input=json.dumps({"words": words, "cases": cases}, ensure_ascii=False),
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


# --------------------------------------------------------------------------- #
# 글 조각 바꾸기 — 서버(lang.tr_text · tr_html)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(("ko", "en"), CASES)
def test_english_fragment(ko, en):
    assert tr_text(ko, "en") == en
    assert tr_text(f"  {ko} ", "en") == f"  {en} "  # 앞뒤 빈칸은 그대로(틀 들여쓰기)


def test_korean_is_untouched_and_unknown_stays():
    for ko, _en in CASES:
        assert tr_text(ko, "ko") == ko
    assert all(tr_text(s, "en") == s for s in SAME)
    html = Markup(f'<b aria-label="겨울바뀜 도면 1/3 크게 보기">{work_words.start("edge")}</b>')
    assert tr_html(html, "ko") is html  # 한글은 받은 HTML 그대로(같은 객체 — 글자 하나 안 바뀜)


def test_pattern_order_and_anchoring():
    # 고정 글이 긴 열쇠 먼저 · 같으면 받는 글이 정해진 자리 먼저('{part} 완료'가 '{name} 완료'보다)
    assert tr_text(work_words.done("cut"), "en") == "Cutting done" and tr_text("박엣지 완료", "en") == "박엣지 done"
    assert tr_text(work_words.start_cancel("edge"), "en") == "Cancel Edging start" and tr_text("박엣지 시작 취소", "en") == "Cancel 박엣지's start"
    # 아무 글 자리만 있는 열쇠('{rel} {word}' — 문장 조립용)는 조각에 안 맞는다(대조군: 문장 조립으로는 쓰인다)
    keys = [k for _p, k, _n in lang._patterns()]
    assert "{rel} {word}" not in keys and "{part} 완료 취소" in keys
    assert keys.index("{part} 완료 취소") < keys.index("{name} 취소")
    assert lang.t("{rel} {word}", "en", rel="tomorrow", word="Install") == "Install tomorrow"


def test_tr_html_changes_text_and_reading_attributes_only():
    html = Markup(f'<p class="pp-why" data-pp-why="{work_words.HOLD_NOTE}">'
                  f'<b>겨울바뀜</b> <span aria-label="겨울바뀜 도면 1/3 크게 보기">{work_words.start("edge")}&nbsp;취소</span>'
                  f'<small data-pp-other="cut">{label("cut")}</small></p>')
    out = tr_html(html, "en")
    assert isinstance(out, Markup)
    assert 'data-pp-why="This order is on hold. Ask a lead to release it."' in out
    assert 'aria-label="겨울바뀜 · Drawing 1/3 · View large"' in out and ">Cancel Edging start<" in out
    assert "<b>겨울바뀜</b>" in out and 'data-pp-other="cut">Cutting<' in out  # 이름 그대로 · 표지 값(cut)은 손대지 않는다
    assert tr_html("<i>Tom &amp; Jerry</i>", "en") == "<i>Tom &amp; Jerry</i>"  # 한글 없는 조각은 이스케이프째 그대로


# --------------------------------------------------------------------------- #
# 같은 표 · 같은 규칙 — 화면 스크립트(FomsProdLang)
# --------------------------------------------------------------------------- #
def test_script_matches_server_for_every_case():
    words = json.dumps(lang.script_words("en"), ensure_ascii=False)
    cases = [ko for ko, _en in CASES] + SAME
    out = _node(cases, words)
    assert out["text"] == [tr_text(c, "en") for c in cases]
    assert out["tree"] == {"nodes": [" Start Edging ", "겨울바뀜", "Same color ×3"], "aria": "겨울바뀜 · Drawing 1/3 · View large",
                           "why": "This order is on hold. Ask a lead to release it."}
    assert out["has"] is True


def test_script_without_table_is_korean():
    cases = [ko for ko, _en in CASES]
    out = _node(cases, None)
    assert out["text"] == cases  # 한글 화면 = 표 없음 = 받은 글 그대로
    assert out["tree"]["nodes"] == [f" {work_words.start('edge')} ", "겨울바뀜", "같은 색 3장"]


# --------------------------------------------------------------------------- #
# 화면 — 도면 판 · 작업 중 · 내 공정
# --------------------------------------------------------------------------- #
@pytest.fixture
def board(cohort):  # noqa: F811
    lead = make_user("박반장", lead=True)
    edge = make_user("박조립", part="assemble")  # 엣지 계정은 보기만이라 '내 공정'이 없다 — 일하는 파트(조립) 계정으로 본다
    ids = {"hold": _order("가람", hold=True), "asm": _order("솔바람", done=("cut",)), "later": _order("새벽", off=4)}
    return lead, edge, ids


def _visible_hangul(html: str) -> set[str]:
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", _section(html), flags=re.S)
    text = re.sub(r"<[^>]+>", " ", body)
    attrs = " ".join(re.findall(r'(?:aria-label|title|placeholder|data-pp-why)="([^"]*)"', body))
    return set(HANGUL.findall(text + " " + attrs)) - HUMAN


def _pages(lead, edge):
    return [(edge, f"{HOME}?tab=parts&day={_day(1)}"), (edge, f"{HOME}?tab=mine"), (lead, f"{HOME}?tab=crew"),
            (lead, f"{HOME}?tab=parts&part=edge&day={_day(1)}"), (lead, f"{HOME}?day={_day(1)}")]


def test_english_board_pages_have_no_hangul_left(client, board, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, edge, _ids = board
    _set_lang(lead.id, "en")
    _set_lang(edge.id, "en")
    seen = {}
    for who, url in _pages(lead, edge):
        html = _get(client, who, url=url)
        assert _visible_hangul(html) == set(), url
        seen[url] = html
    part = seen[f"{HOME}?tab=parts&day={_day(1)}"]
    for text in ("Drawings left", ">Start Assembly<", "Same color", "Turn the tablet sideways to see drawings.", "Drawing 1/3"):
        assert text in part, text
    assert "Drawings I took" in seen[f"{HOME}?tab=mine"] and "All days" in seen[f"{HOME}?tab=mine"]
    assert "Pick a part" in seen[f"{HOME}?tab=crew"]
    assert "가람" in part or "솔바람" in part  # 대조군: 손님 이름은 한글 그대로


def test_board_pages_unchanged_for_korean(client, board, monkeypatch):
    lead, edge, _ids = board
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    off = {url: _norm(_get(client, who, url=url)) for who, url in _pages(lead, edge)}
    _set_lang(edge.id, "en")
    _set_lang(lead.id, "en")
    stored = {url: _norm(_get(client, who, url=url)) for who, url in _pages(lead, edge)}
    assert stored == off  # 스위치 꺼짐 — 계정 칸이 영어여도 바이트 그대로
    assert f">{work_words.start('assemble')}<" in off[f"{HOME}?tab=parts&day={_day(1)}"] and "출고일 2주" in off[f"{HOME}?tab=mine"]


# --------------------------------------------------------------------------- #
# 카드 좁은 줄 — 공정 이름만 줄임(사장님 답 262 "나 · 공정 이름만 줄임")
# --------------------------------------------------------------------------- #
def test_card_lines_use_short_words_only_inside_the_card_filter():
    snippet = Markup(f'<div class="pp-duerow"><span class="fph-due"><i>시공</i><b>내일 12/4 (금)</b></span><em class="pp-chg">{factory_words.INSTALL_DAY_CHANGED}</em></div>'
                     f'<span class="fph-dr__by pp-by"><span class="fph-by" aria-label="{label("cut")} · 미정"><i>{label("cut")}</i> 미정</span>'
                     f'<span class="fph-by"><i>{label("assemble")}</i> {work_words.NO_ASSEMBLY}</span><span class="fph-by"><i>{label("inspect")}</i> 완료</span></span>')
    card = tr_html(snippet, "en", lang.CARD_SCOPE)
    for text in ("<i>Install</i>", "<b>Tom. 12/4 (Fri)</b>", ">Changed<", "<i>Cut</i> To do", "<i>Asm</i> No assembly", "<i>Insp</i> Done"):
        assert text in card, text
    assert 'aria-label="Cutting · To do"' in card  # 읽기 글 칸은 줄이지 않은 글
    plain = tr_html(snippet, "en")  # 카드 밖(같은 글이 다른 자리) = 보통 열쇠
    assert "<i>Cutting</i>" in plain and "Tomorrow 12/4 (Fri)" in plain and "Install date changed" in plain
    assert tr_html(snippet, "ko", lang.CARD_SCOPE) is snippet  # 한글은 그대로


def test_english_board_card_lines_are_short_and_buttons_are_not(client, board, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _lead, edge, _ids = board
    _set_lang(edge.id, "en")
    html = _get(client, edge, url=f"{HOME}?tab=parts&day={_day(1)}")
    lines = re.findall(r'<span class="fph-dr__by pp-by[^"]*">(.*?)</span>\s*\n', html)
    assert lines and all("<i>Cut</i>" in ln and "Cutting" not in ln for ln in lines)  # 카드 작은 공정 줄 = 줄인 이름
    assert "Tom. " in html and ">Start Assembly<" in html and "Assembly" in html.split('class="foms-prod-home__title"', 1)[1][:200]  # 카드 밖은 그대로
