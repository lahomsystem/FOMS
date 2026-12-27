"""AI 에게 보내는 지시문에 회사의 브랜드 이름을 끼운 글이 옛 지시문과 글자까지 같은지 본다."""

from __future__ import annotations

from types import ModuleType

import pytest

from foms.areas.assistant.service.ai import brand
from foms.areas.assistant.service.case.memory import EDIT_REASONS
from foms.areas.assistant.service.handoff_learning import link_prompt
from foms.areas.assistant.service.handoff_learning import prompt as learning
from foms.areas.assistant.service.image import ai as image
from foms.areas.assistant.service.photo import learning_prompt as photo
from foms.areas.assistant.service.quote import ai as quote
from foms.areas.assistant.service.send import view
from foms.areas.assistant.service.weekly_fix import run as weekly
from foms.services.cs_agent import (
    brain_prompt,
    handoff_learning_link_prompt,
    handoff_learning_prompt,
    image_brain,
    photo_learning_prompt,
    quote_brain,
    send_view,
    weekly_fix,
)

PAIRS = {
    "link": (link_prompt, handoff_learning_link_prompt), "learning": (learning, handoff_learning_prompt),
    "image": (image, image_brain), "photo": (photo, photo_learning_prompt), "quote": (quote, quote_brain),
    "weekly": (weekly, weekly_fix),
}


@pytest.mark.parametrize("name", PAIRS)
def test_the_filled_prompt_is_the_old_prompt(name) -> None:
    new, old = PAIRS[name]
    assert isinstance(new, ModuleType) and brand.BRAND_MARK in new.INSTRUCTIONS
    assert brand.with_brand(new.INSTRUCTIONS) == old.INSTRUCTIONS


def test_the_brands_are_the_same() -> None:
    assert brand.ai_brands() == brain_prompt.ENABLED_BRANDS


def test_a_company_without_an_ai_brand_has_none(monkeypatch) -> None:
    monkeypatch.setattr(brand, "current_company", lambda: type("NoBrand", (), {"ai_brand": None}))
    assert brand.ai_brands() == {}
    assert brand.with_brand(f"너는 {brand.BRAND_MARK}의") == "너는 의"


def test_the_edit_reasons_keep_their_words_and_order() -> None:
    assert list(view.EDIT_REASON_LABELS.items()) == list(send_view.EDIT_REASON_LABELS.items())
    assert tuple(view.EDIT_REASON_LABELS) == EDIT_REASONS
