"""생산 화면 영어 보기 — 태블릿 '남은 공정' 탭(설계서 docs/specs/2026-12-03-production-english_SPEC.md §4-2 · §4-3 · §5 · §6, 답 254 · 256 · 257).

- 스위치 꺼짐: 계정 칸이 영어여도 '남은 공정' 탭 마크업이 한글 계정과 바이트까지 같다. 켬 + 한글 계정은 [한 | EN] 단추만 더해진다.
- 영어 계정: 공정 탭 · 줄 · [<공정> 완료] 자리 막힘 칸 · '곧 올 것' · 오른쪽 판(색 · 앞 공정 · 다음 공정 · 그림 칸 · '끝내면 다음은')이
  영어, 사람이 적은 글(손님 · 품목 · 색 · 영업 담당 · 보류 사유)만 한글. 판 하나 조각(view=panel)도 영어. PC 꼴도 영어(답 257).
- 서버 글: 판 자료(production_home_step_panel) · 막힘 칸(localize_block) · 다 만든 문장 꼴 맞추기(reply_text)는 언어를 받아 문장째, 한글은 예전과 같다.
되돌리면 실패: 꺼짐에 새 마크업 · 영어 화면에 한글 남음 · 한글 판 글 바뀜. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from foms.services.production import lang
from foms.services.production.home_step_panel import production_home_step_panel
from foms.services.production.lang_reply import localize_block, reply_text
from tests.domains.test_production_lang_date import (  # noqa: F401 — 준비물(seeded · cohort)을 같이 쓴다
    HUMAN, _get, _norm, _section, _set_lang, cohort, seeded,
)
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login
from tests.support.production_roles import label

STEPS = f"{HOME}?tab=steps"
HANGUL = re.compile(r"[가-힣]+")
#: 보류 사유(사람이 적은 글)
STEP_HUMAN = HUMAN | {"자재"}


def _visible(html: str) -> set[str]:
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", _section(html), flags=re.S)
    return set(HANGUL.findall(re.sub(r"<[^>]+>", " ", body))) - STEP_HUMAN


def test_switch_off_steps_markup_is_the_same_even_for_english_column(client, seeded, monkeypatch):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    lead, _ids = seeded
    korean = _norm(_get(client, lead, url=STEPS))
    _set_lang(lead.id, "en")
    assert _norm(_get(client, lead, url=STEPS)) == korean
    assert "data-foms-step-pane=" in korean and "곧 올 것" in korean and "앞 공정" in korean  # 대조군: 판 · 한글 글이 있다


def test_switch_on_korean_account_steps_only_adds_the_toggle(client, seeded, monkeypatch):
    lead, _ids = seeded
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    off = _norm(_get(client, lead, url=STEPS))
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    on = _norm(_get(client, lead, url=STEPS))
    for tg in re.findall(r'<span class="foms-prod-lang foms-prod-lang--(?:bar|rail)[^"]*".*?</span>', on, re.S):
        on = on.replace(tg, "", 1)
    assert on == off


def test_english_account_sees_english_steps_tab(client, seeded, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, ids = seeded
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=STEPS)
    for text in ('aria-label="Steps"', ">Cutting <small>", ">Assembly <small>", "Coming next", "Not started — tap [Start production]",
                 "Cutting 0/3 · 3 left", "mark done in [View drawings].", "Color", "Previous step", "Next step", ">Assembly</dd>",
                 "Production started", "3 drawings", "Tap to enlarge", "No orders at Inspection.", ">On hold</span>",
                 "Report a defect", "Put on hold"):
        assert text in html, text
    assert _visible(html) == set()
    # 판 하나 조각(다른 줄을 누를 때 받는 판)도 영어
    login(client, lead)
    set_cookies(client, TABLET)
    pane = client.get(f"{STEPS}&view=panel&step=assemble&order={ids['asm']}").get_data(as_text=True)
    assert "Cutting done" in pane and "Next step" in pane and ">Inspection</dd>" in pane
    text = re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", " ", pane, flags=re.S))
    assert set(HANGUL.findall(text)) - STEP_HUMAN == set()


def test_pc_steps_follow_the_account_language_too(client, seeded, monkeypatch):
    """PC '남은 공정'도 계정 언어(사장님 답 257 — test_production_lang_pc)."""
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _ids = seeded
    korean = _norm(_get(client, lead, url=STEPS, cookies=PC))
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=STEPS, cookies=PC)
    assert _norm(html) != korean and "orders at Cutting" in html


def _row(**kw):
    row = {"id": 7, "customer_name": "가람", "v3_product_label": "붙박이장", "v3_spec_display": "W2400", "v3_material": "화이트",
           "structured_data": {"items": [{"product_name": "붙박이장", "handle": "블랙"}],
                               "production": {"steps": [{"key": "cut", "done": True, "by_name": "박반장"}]}}}
    row.update(kw)
    return row


def test_step_panel_words_take_lang_and_korean_is_unchanged():
    ko = production_home_step_panel(_row(), "assemble", None)
    en = production_home_step_panel(_row(), "assemble", None, "en")
    assert (ko["prev"], ko["color"], ko["pic"]["label"], ko["next_step"]) == (f"{work_words.done('cut')} · 박반장", "화이트 · 손잡이 블랙", "도면 없음", label("inspect"))
    assert (en["prev"], en["color"], en["pic"]["label"]) == ("Cutting done · 박반장", "화이트 · Handle 블랙", "No drawing")
    assert en["sub"] == ko["sub"] == "붙박이장 · W2400"  # 품목 · 규격은 사람이 적은 글
    first = production_home_step_panel(_row(v3_product_label=""), "cut", None, "en")
    assert first["prev"] == "Production started" and first["sub"] == "No item · W2400"


def test_blocks_and_finished_sentences_become_english_sentence_by_sentence():
    block = {"kind": "cards", "text": f"{label('cut')} 2/5 · 3장 미완료", "why": "도면 3장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요.",
             "code": "PART_USES_CARDS"}
    assert localize_block(block, "ko") is block
    en = localize_block(block, "en")
    assert en["text"] == "Cutting 2/5 · 3 left" and en["why"].startswith("Drawings not done: 3.") and block["text"] == f"{label('cut')} 2/5 · 3장 미완료"
    assert reply_text("2공장 작업", "en") == "Factory 2 work"  # 도면 판과 같은 글(같은 표 · 같은 규칙)
    assert reply_text("도면 2 · 3 수정 중", "en") == "Drawing 2 · 3 being fixed"
    assert reply_text("표에 없는 글", "en") == "표에 없는 글" and reply_text(work_words.REVISING_TAG, "ko") == work_words.REVISING_TAG
