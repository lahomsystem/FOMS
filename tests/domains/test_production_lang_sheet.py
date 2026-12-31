"""생산 화면 영어 보기 — 태블릿으로 연 작업 시트(설계서 docs/specs/2026-12-03-production-english_SPEC.md §2-2 · §4-3 · §5 · §6).

- 스위치 꺼짐: 계정 칸이 영어여도 작업 시트 마크업이 한글 계정과 바이트까지 같다. 켬 + 한글 계정도 같다(작업 시트에는 [한 | EN] 단추가 없다).
- 영어 계정 · 태블릿: 머리 줄 · 도면 칸 · 공정 칸(보기 줄 · 칸 옆 글) · 바뀐 것 · 만들 것 · 고객 칸 · 아래 단추 줄이 영어, 사람이 적은 글(손님 · 품목 ·
  규격 · 보류 사유 · 주소)만 한글. 몸통에 lang="en" · 스크립트 표 JSON 하나. 저장되는 사유 값(data-foms-sheet-defect-reason)은 한글 그대로.
- PC 꼴 작업 시트도 영어(답 257 — PC 조각).
- [패킹] 단추와 그 창(출고 화면과 같이 쓰는 조각 — 답 265 "패킹 칸도 영어로") · 셸의 '주문 진행' 창 글도 생산 작업 시트 영어 계정만 영어.
  출고 화면은 영어 계정이어도 한글 그대로(조각은 그대로 — 작업 시트가 그린 글만 바꾼다).
- 서버 글(lang_sheet.line_words): 공정 보기 줄 · 칸 옆 글의 우리가 정한 조각만 영어, 이름 · 때는 그대로.
되돌리면 실패: 꺼짐에 새 마크업 · 영어 시트에 한글 남음. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from foms.services.production import lang
from foms.services.production.lang_sheet import line_words
from tests.domains.test_production_lang_date import (  # noqa: F401 — 준비물(seeded · cohort)을 같이 쓴다
    HUMAN, _get, _norm, _set_lang, cohort, seeded,
)
from tests.support import production_words_work as work_words
from tests.support import production_words_complete as complete_words, production_words_home as home_words
from tests.support.production_factory_seed import PC
from tests.support.production_open_sheet import SHEET
from tests.support.production_roles import label

HANGUL = re.compile(r"[가-힣]+")
#: 사람이 적은 글 — 보류 사유 · 주소 · 규격 · 전화 칸
SHEET_HUMAN = HUMAN | {"자재", "가짜시"}


def _url(ids, key="hold") -> str:
    return f"{SHEET}/{ids[key]}"


def _visible(html: str) -> set[str]:
    """작업 시트 몸통(머리 줄 ~ 단추 줄 · [패킹] 창)에 보이는 한글 — 사람이 적은 글(SHEET_HUMAN)만 남아야 한다."""
    start = html.index('<section class="foms-prod-page"')
    body = html[start:html.rindex("<script", start, html.index("tablet-domain-sheets.js", start))]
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
    assert f"{work_words.START_ORDER} 취소" in korean and "상세" in korean and "data-foms-prod-words" not in korean  # 대조군


def test_english_account_sees_english_tablet_sheet(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=_url(ids))
    assert 'lang="en" data-foms-prod-words="' in html
    for text in ("Production</a>", ">On hold</span>", "Details</a>", "Drawing 1 / 3", "Steps <small",
                 ">Cutting</span>", "Customer", "Measured", "Install ", "To make", "Report a defect",
                 "Release hold", ">Cancel start<", ">Complete</b>", "Online", 'data-foms-sheet-defect-reason="자재 불량"'):
        assert text in html, text
    assert _visible(html) == set()


def test_pc_sheet_is_english_for_english_account(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    pc = _get(client, lead, url=_url(ids), cookies=PC)
    assert 'lang="en"' in pc and 'data-foms-pc-due>Install ' in pc  # PC 로 연 작업 시트도 영어(답 257 — 남은 한글 0 은 test_production_lang_pc)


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
    korean = _get(client, lead, url=f"{SHEET}/{oid}")
    assert "시공 미정" in korean and "Install: not set" not in korean  # 대조군: 한글 그대로
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=f"{SHEET}/{oid}")
    assert "Install: not set" in html and "Install To do" not in html
    assert lang.t(home_words.NO_INSTALL_DAY, "en") == "Install: not set" and lang.t("미정", "en") == "To do"  # 다른 '미정'은 To do 그대로


#: 태블릿에 남았던 한글 둘 — 연결이 끊겼을 때 · 서버 글이 없을 때 경고 창 기본 글(tablet-domain-sheets.js) · [수정 제작] 고르기 창의
#: 안내 줄(sheet-rework.js 가 고른 칸으로 이어 붙여 사유 창에 싣는다 — 몸통 밖이라 화면 글 바꾸기가 못 본다).
LEFTOVER = [
    ("연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.", "Connection lost. Tap again once you are back online."),
    ("처리하지 못했어요", "Could not save. Try again."),
    ("사유 입력 창을 불러오지 못했어요. 새로고침한 뒤 다시 시도해 주세요.", "Could not open the reason box. Refresh and try again."),
    (f"{label('cut')} · {label('edge')}를 다시 해요. 그 공정만 미완료로 돌아가요.", "Redo Cutting · Edging. Only the chosen steps go back to not done."),
    (f"{label('inspect')}를 다시 해요. 그 공정만 미완료로 돌아가요.", "Redo Inspection. Only the chosen steps go back to not done."),
    (f"도면 2번(1장)을 다시 만들어요. {label('cut')} · {label('edge')} · {label('assemble')} · {label('inspect')}가 모두 미정으로 돌아가요.",
     "Remake drawing 2 (1 drawing). Cutting · Edging · Assembly · Inspection all go back to To do."),
    (f"도면 1 · 3번(2장)을 다시 만들어요. {label('cut')} · {label('edge')} · {label('assemble')} · {label('inspect')}가 모두 미정으로 돌아가요.",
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


def test_packing_window_and_order_progress_are_english_only_on_the_production_sheet(client, seeded, monkeypatch):
    """[패킹] 단추 · 창(답 265) · 셸 '주문 진행' 창 — 생산 작업 시트 영어 계정만 영어, 한글 계정 · 출고 화면(영어 계정이어도)은 한글 그대로.
    줄 이름 · 체크한 사람은 스크립트가 표지를 달고(foms-packing.js), 오류 글 · 단추 글은 같은 표를 화면 스크립트가 바꾼다."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    korean = _get(client, lead, url=_url(ids, "asm"))
    assert "foms-pk-prod" in korean and ">출고 패킹<" in korean and "주문 진행</h5>" in korean  # 대조군
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=_url(ids, "asm"))
    for text in ('aria-label="Open packing check"', ">Packing for shipping<", ">Check the packing items for each product.<", ">Report missing<",
                 'placeholder="Add an item (e.g. glass top)"', ">Add<", ">Loading done → Report departure<", ">Not received<",
                 "Order progress</h5>", ">Loading...<"):
        assert text in html, text
    assert _visible(html) == set()
    # 출고 화면은 같은 조각이 그대로(영어 계정이어도) — 조각 틀 · 스크립트 글은 고치지 않았다
    from foms.services.production.lang import tr_text

    sheet = (Path(__file__).resolve().parents[2] / "templates/shipment/partials/packing_sheet.html").read_text(encoding="utf-8")
    assert ">출고 패킹<" in sheet and "제품별 패킹 항목을 체크하세요." in sheet
    for ko in ("출고 패킹 수정 권한이 없습니다.", "전 항목 체크 후 출발 보고", "요청에 실패했습니다.", "출발 보고 완료", "한 번 더 탭해 확정"):
        assert lang.HANGUL_RE.search(tr_text(ko, "en")) is None, ko  # 오류 · 단추 글은 표에 있다(화면 스크립트가 같은 표로 바꾼다)


def test_packing_scripts_mark_people_and_use_24h_only_when_the_english_table_is_on():
    root = Path(__file__).resolve().parents[2] / "static/js/shipment"
    pk = (root / "foms-packing.js").read_text(encoding="utf-8")
    view = (root / "foms-packing-factory-view.js").read_text(encoding="utf-8")
    for src in (pk, view):
        assert "function raw(n) { var L = window.FomsProdLang; return L && L.raw ? L.raw(n) : n; }" in src  # 표가 없으면(출고 화면) 그대로
        assert "return !!(L && L.on && L.on());" in src
    assert pk.count("hourCycle: en() ? 'h23' : undefined") == 2 and view.count("hourCycle: en() ? 'h23' : undefined") == 1
    assert "var label = raw(document.createElement('span'));" in pk and "var meta = raw(document.createElement('span'));" in pk
    assert "raw(input).setAttribute('aria-label', item.label);" in pk
    assert "raw(el('span', 'foms-packing-row__label', it.label))" in view and "raw(el('span', 'foms-packing-row__meta'" in view
    # 출발 보고한 사람 이름 — 영어면 표지 칸으로 따로(날짜 '2026. 12. 3.' 의 점 때문에 글 바꾸기가 문장으로 갈라 이름까지 바꿀 수 있다)
    fac = (root / "foms-packing-factory.js").read_text(encoding="utf-8")
    assert "(departedByName && !en() ? ' · ' + departedByName : '')" in pk and "raw(status.appendChild(document.createElement('span'))).textContent = ' · ' + departedByName" in pk
    assert "(d.departed_by_name && !en() ? ' · ' + d.departed_by_name : '')" in fac and "raw(status.appendChild(document.createElement('span'))).textContent = ' · ' + d.departed_by_name" in fac


#: 패킹 창에서 스크립트가 그리는 글(줄 · 단추 · 상태 · 오류) — 서버 · 화면 스크립트가 같은 영어(사람 이름 · 때는 그대로).
PACKING = [
    ("주문 #12 · 제품별 패킹 항목을 체크하세요.", "Order #12 · Check the packing items for each product."),
    ("누락 · 미입고", "Missing · Not received"), ("누락 · 파손", "Missing · Damage"), ("패킹 3/6", "Packing 3/6"),
    ("출발 보고됨 · 2026. 12. 3. 16:28", "Departure reported · 2026. 12. 3. 16:28"),  # 이름은 영어일 때 표지 칸으로 따로(스크립트)
    (" 상차 완료 14:20 기타", " Loading done 14:20 기타"),  # 공장 칩 뒤 글 — 이름이 표 낱말('기타')이어도 그대로
    ("한 번 더 탭해 확정", "Tap again to confirm"), ("보고 중...", "Reporting..."), ("출발 보고 완료", "Departure report done"),
    ("1공장 줄은 1공장에서 체크해요. 내 공장(2공장) 줄만 체크할 수 있어요.",
     "Factory 1 rows are checked at Factory 1. You can check only your factory (Factory 2) rows."),
    (f"2공장 {complete_words.COMPLETE} 뒤에 상차 완료할 수 있어요.", "Factory 2 can mark loading done only after it is Complete."),
    ("출고 패킹 수정 권한이 없습니다.", "You cannot change the shipping packing."),
    ("연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.", "Connection lost. Tap again once you are back online."),
]


def test_packing_script_words_match_server():
    import json

    from tests.domains.test_production_lang_board import _node

    assert [lang.tr_text(ko, "en") for ko, _en in PACKING] == [en for _ko, en in PACKING]
    assert _node([ko for ko, _en in PACKING], json.dumps(lang.script_words("en"), ensure_ascii=False))["text"] == [en for _ko, en in PACKING]
    assert _node([ko for ko, _en in PACKING], None)["text"] == [ko for ko, _en in PACKING]  # 표 없음(출고 화면 · 한글) = 그대로
