"""생산 화면 영어 보기 — 태블릿으로 연 작업 시트(설계서 docs/specs/2026-12-03-production-english_SPEC.md §2-2 · §4-3 · §5 · §6).

- 스위치 꺼짐: 계정 칸이 영어여도 작업 시트 마크업이 한글 계정과 바이트까지 같다. 켬 + 한글 계정도 같다(작업 시트에는 [한 | EN] 단추가 없다).
- 영어 계정 · 태블릿: 머리 줄 · 도면 칸 · 공정 칸(보기 줄 · 칸 옆 글) · 바뀐 것 · 만들 것 · 고객 칸 · 아래 단추 줄이 영어, 사람이 적은 글(손님 · 품목 ·
  규격 · 보류 사유 · 주소)만 한글. 몸통에 lang="en" · 스크립트 표 JSON 하나. 저장되는 사유 값(data-foms-sheet-defect-reason)은 한글 그대로.
- PC 꼴 작업 시트도 영어(답 257 — PC 조각). 인쇄지는 영어 계정이어도 한글(§2-3).
- 서버 글(lang_sheet.line_words): 공정 보기 줄 · 칸 옆 글의 우리가 정한 조각만 영어, 이름 · 때는 그대로.
되돌리면 실패: 꺼짐에 새 마크업 · 영어 시트에 한글 남음 · 인쇄지가 영어. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from foms.services.production import lang
from foms.services.production.lang_sheet import line_words
from tests.domains.test_production_lang_date import (  # noqa: F401 — 준비물(seeded · cohort)을 같이 쓴다
    HUMAN, _get, _norm, _set_lang, cohort, seeded,
)
from tests.support.production_factory_seed import PC

HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글 — 보류 사유 · 주소 · 규격 · 전화 칸
SHEET_HUMAN = HUMAN | {"자재", "가짜시"}


def _url(ids, key="hold") -> str:
    return f"/erp/production/sheet/{ids[key]}"


def _visible(html: str) -> set[str]:
    """작업 시트 몸통(머리 줄 ~ 단추 줄)에 보이는 한글 — 출고 패킹 칸(출고 화면 공용 조각, 이번 범위 밖 · 보고에 넘김)은 뺀다."""
    start = html.index('<section class="foms-prod-page"')
    body = html[start:html.rindex("<script", start, html.index("tablet-domain-sheets.js", start))]
    body = re.sub(r'<button type="button" class="foms-prod-page__btn foms-pk-prod".*?foms-packing\.js[^>]*></script>', " ", body, flags=re.S)
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", body, flags=re.S)
    return set(HANGUL.findall(re.sub(r"<[^>]+>", " ", body))) - SHEET_HUMAN


def test_switch_off_sheet_markup_is_the_same_even_for_english_column(client, seeded, monkeypatch):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    lead, ids = seeded
    korean = _norm(_get(client, lead, url=_url(ids)))
    _set_lang(lead.id, "en")
    assert _norm(_get(client, lead, url=_url(ids))) == korean
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _set_lang(lead.id, None)
    assert _norm(_get(client, lead, url=_url(ids))) == korean  # 켬 + 한글 계정도 같다
    assert "제작 시작 취소" in korean and "인쇄" in korean and "data-foms-prod-words" not in korean  # 대조군


def test_english_account_sees_english_tablet_sheet(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=_url(ids))
    assert 'lang="en" data-foms-prod-words="' in html
    for text in ("Production</a>", ">On hold</span>", "Print</a>", "Details</a>", "Drawing 1 / 3", "Steps <small",
                 ">Cutting</span>", "Customer", "Measured", "Install ", "To make", "Report a defect",
                 "Release hold", ">Cancel start<", ">Complete</b>", "Online", 'data-foms-sheet-defect-reason="자재 불량"'):
        assert text in html, text
    assert _visible(html) == set()


def test_pc_sheet_is_english_and_print_stays_korean_for_english_account(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    printed = _norm(_get(client, lead, url=f"/erp/production/print/{ids['hold']}"))
    _set_lang(lead.id, "en")
    pc = _get(client, lead, url=_url(ids), cookies=PC)
    assert 'lang="en"' in pc and 'data-foms-pc-due>Install ' in pc  # PC 로 연 작업 시트도 영어(답 257 — 남은 한글 0 은 test_production_lang_pc)
    assert _norm(_get(client, lead, url=f"/erp/production/print/{ids['hold']}")) == printed  # 종이 작업지시서는 한글(§2-3)


def test_step_line_words_keep_names_and_times():
    assert line_words("2/3 완료 · 김재단 11/27 09:30부터 작업 중") == "2/3 done · 김재단 in progress since 11/27 09:30"
    assert line_words("완료 · 기본 2장 · 김재단 · 오재단 외 1 11/27 10:32 · 바뀜 1") == \
        "Done · Standard 2 · 김재단 · 오재단 +1 11/27 10:32 · Changed 1"
    assert line_words("미정") == "To do" and line_words("2/3 완료 · 미정") == "2/3 done · To do"
    assert line_words("도면 2/5 · 3장 미완료 · 바뀜 1") == "Drawings 2/5 · 3 left · Changed 1"


def test_no_install_date_reads_install_not_set(client, seeded, monkeypatch):
    """사장님 답 261 — 시공일이 없는 주문은 'Install: not set'(태블릿 날짜 줄 표 · 작업 시트 머리 · 주소 칸). 한글은 '시공 미정' 그대로."""
    from db import db_session
    from models import Order
    from tests.domains.test_production_lang_date import _order

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _ids = seeded
    oid = _order("미정날", off=1)
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["schedule"] = {}
    order.structured_data, order.erp_construction_date = sd, None
    db_session.commit()
    korean = _get(client, lead, url=f"/erp/production/sheet/{oid}")
    assert "시공 미정" in korean and "Install: not set" not in korean  # 대조군: 한글 그대로
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=f"/erp/production/sheet/{oid}")
    assert "Install: not set" in html and "Install To do" not in html
    assert lang.t("시공일 없음", "en") == "Install: not set" and lang.t("미정", "en") == "To do"  # 다른 '미정'은 To do 그대로


#: 태블릿에 남았던 한글 둘 — 연결이 끊겼을 때 · 서버 글이 없을 때 경고 창 기본 글(tablet-domain-sheets.js) · [수정 제작] 고르기 창의
#: 안내 줄(sheet-rework.js 가 고른 칸으로 이어 붙여 사유 창에 싣는다 — 몸통 밖이라 화면 글 바꾸기가 못 본다).
LEFTOVER = [
    ("연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.", "Connection lost. Tap again once you are back online."),
    ("처리하지 못했어요", "Could not save. Try again."),
    ("사유 입력 창을 불러오지 못했어요. 새로고침한 뒤 다시 시도해 주세요.", "Could not open the reason box. Refresh and try again."),
    ("재단 · 엣지를 다시 해요. 그 공정만 미완료로 돌아가요.", "Redo Cutting · Edging. Only the chosen steps go back to not done."),
    ("검수를 다시 해요. 그 공정만 미완료로 돌아가요.", "Redo Inspection. Only the chosen steps go back to not done."),
    ("도면 2번(1장)을 다시 만들어요. 재단 · 엣지 · 조립 · 검수가 모두 미정으로 돌아가요.",
     "Remake drawing 2 (1 drawing). Cutting · Edging · Assembly · Inspection all go back to To do."),
    ("도면 1 · 3번(2장)을 다시 만들어요. 재단 · 엣지 · 조립 · 검수가 모두 미정으로 돌아가요.",
     "Remake drawings 1 · 3 (2 drawings). Cutting · Edging · Assembly · Inspection all go back to To do."),
]


def test_tablet_warning_and_rework_lines_are_english_only_for_english_account():
    """경고 창 · 수정 제작 안내 줄 — 영어 표가 있을 때(생산 화면 영어 계정)만 영어, 표가 없으면(한글 · 출고 화면) 한글 그대로."""
    import json
    from pathlib import Path

    from tests.domains.test_production_lang_board import _node

    cases = [ko for ko, _en in LEFTOVER]
    assert [lang.tr_text(ko, "en") for ko in cases] == [en for _ko, en in LEFTOVER]
    assert [lang.tr_text(ko, "ko") for ko in cases] == cases
    assert _node(cases, json.dumps(lang.script_words("en"), ensure_ascii=False))["text"] == [en for _ko, en in LEFTOVER]  # 화면 스크립트도 같은 글
    assert _node(cases, None)["text"] == cases  # 표 없음(한글 계정 · 출고 화면) = 그대로
    root = Path(__file__).resolve().parents[2] / "static/js"
    sheets = (root / "foms/tablet-domain-sheets.js").read_text(encoding="utf-8")
    # 생산 경고 창 열하나는 표를 거치고, 출고 서랍 저장 둘(출고 화면 전용 — '권한이 없습니다.' · '오류: …')은 그대로
    assert sheets.count("window.alert(") == 13 and sheets.count("window.alert(PT(") == 11
    assert 'window.alert(data.message || "권한이 없습니다.");' in sheets
    assert "L.on && L.on() && L.text ? L.text(s) : s" in sheets  # 영어 표가 켜졌을 때만
    rework = (root / "production/foms-production-sheet-rework.js").read_text(encoding="utf-8")
    assert rework.count("note: TX(") == 2 and "L && L.on && L.on() && L.text ? L.text(s) : s" in rework
