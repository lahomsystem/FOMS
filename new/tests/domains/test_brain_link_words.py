"""연결 카드 맨 위 문장 · 물음(2026-12-08 사장님 '무슨 말인지 모르겠다') — 서버 사전 시험."""

from __future__ import annotations

import pytest

from foms.services.brain.constants import LINK_KINDS, OP_LINK_ADD, OP_LINK_REMOVE
from foms.services.brain.link_words import LINK_QUESTIONS, LINK_SENTENCES, link_question, link_sentence
from foms.services.brain.plan_links import LINK_REASONS

HANJA = [chr(c) for c in range(0x4E00, 0xA000)]


def test_answers_sentence_names_both_ends():
    got = link_sentence(OP_LINK_ADD, "answers", "도면·현장 사진 요청", "주방 보조장(하프장) 맞춤 견적 문의")
    assert got == "손님이 「주방 보조장(하프장) 맞춤 견적 문의」를 물으면 AI가 「도면·현장 사진 요청」 문구를 참고해 답합니다."


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_every_kind_has_sentence_question_and_no_leftover_marks(kind):
    assert kind in LINK_SENTENCES and kind in LINK_QUESTIONS
    for text in (link_sentence(OP_LINK_ADD, kind, "가나", "다라"), link_question(kind, "가나", "다라")):
        assert "「가나」" in text and "「다라」" in text
        assert "{" not in text and "(" not in text and not any(ch in text for ch in HANJA)


def test_josa_follows_last_letter():
    assert link_question("refines", "부엌가구", "차감 금액").startswith("「부엌가구」는 「차감 금액」을 ")
    assert link_question("refines", "견적 문", "가격표").startswith("「견적 문」은 「가격표」를 ")
    assert "「3번 규격」을" in link_question("uses", "글", "3번 규격")


def test_remove_card_explains_cutting_and_unknown_kind_falls_back():
    assert link_sentence(OP_LINK_REMOVE, "answers", "가", "나").startswith("이 연결을 끊습니다.")
    assert "「가」" in link_sentence(OP_LINK_ADD, "brand_new", "가", "나")


def test_reasons_cover_every_kind_with_a_pair_rule():
    missing = {"answers", "uses", "refines", "broader", "part_of", "quantity_from", "supersedes", "evidence_of"}
    assert missing <= set(LINK_REASONS)
