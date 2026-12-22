"""올리기 승인을 받은 뒤에 새 말씀이 오면 옛 답으로 올리지 못하는지 본다(2026-12-22 검토 3)."""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta

import pytest

from test_promote_open_card import NAME, SID, big_card_with_commit, env, ol, poc, tcs  # noqa: F401 — env 는 pytest 장치


def _go(env, picked: str, after: str | None, give_pick: bool = True) -> tuple[int, list[dict]]:
    """불합격 항목이 있는 카드에서 올려도 되는지 여쭙고 답을 받은 뒤, 새 말씀이 온 다음에 올려 본다."""
    at, n = datetime(2026, 12, 11, 13, 0, 0, tzinfo=ol.KST), itertools.count()
    env.mp.setattr(ol, "now_kst", lambda: (at + timedelta(seconds=next(n))).isoformat(timespec="seconds"))
    root, sha, card = big_card_with_commit(env)
    pick = card.ask(tcs.ask_tag(NAME, card.remaining(root), "올리기"), picked=picked)
    if after:
        card.prompt(after)
    res = poc.check(root, [sha], NAME, pick) if give_pick else poc.check(root, [sha])
    return res.code, [r for r in card.events() if r["k"] == "force"]


@pytest.mark.parametrize("picked, after", [
    ("올려 주세요", "표 색도 바꿔 주세요"),
    ("운영에 올리기", "잠깐만요. 표 색도 바꿔 주세요"),
    ("운영에 올리기", "아니다 아직 올리지 마세요"),
])
def test_late_word_stops_the_old_answer(env, picked, after):
    code, forces = _go(env, picked, after)
    assert code == 4 and forces == []


def test_answer_without_late_word_passes(env):
    """대조군: 새 말씀이 없으면 그 답으로 올린다."""
    code, forces = _go(env, "올려 주세요", None)
    assert code == 0 and len(forces) == 1


def test_new_consent_after_the_late_word_passes(env):
    """거절된 답 뒤에 운영에 올리라고 다시 말씀하셨으면 그 말씀으로 올린다."""
    code, _ = _go(env, "올려 주세요", "표 색은 그대로 두고 운영에 올려 주세요")
    assert code == 0


@pytest.mark.parametrize("stop", ["아직 운영에 올리지 마세요", "운영에 올리는 건 보류해 주세요"])
def test_stop_word_cancels_earlier_consent(env, stop):
    assert _go(env, "운영에 올리기", stop, give_pick=False)[0] == 4


def test_not_stopping_word_keeps_consent(env):
    """'올리지 마무리' 같은 말이나 준비 서버만 두고 하신 말은 허락을 지우지 않는다."""
    assert not poc._says_stop("올리고 마무리해 주세요")
    assert not poc._says_stop("deploy 에는 올리지 마세요")
    assert _go(env, "운영에 올리기", None, give_pick=False)[0] == 0
