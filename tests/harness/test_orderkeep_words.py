"""사장님 말씀이 훅을 거쳐 일꾼 · 압축 뒤 글 · 총괄 알림 · ORDER.md 에 닿는지 본다(2026-12-22 사장님 승인 ①)."""

from __future__ import annotations

from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    assert_close_blocked,
    card,
    clause_no,
    cli,
    context_of,
    env,
    hook,
    make_big,
    ol,
    repo_template,
    say,
)

LATE = "표 머리글은 회색 말고 하늘색으로 해 주세요."


def _forgotten(env) -> None:
    """첫 말씀만 올리고, 나중 말씀은 총괄이 잊은 큰 일 카드."""
    say(env, "버튼은 오른쪽에 두세요.")
    make_big(env)
    assert cli(env, "card", "order", "--pick", "1")[0] == 0
    say(env, LATE)


def _sent(env, kind: str) -> str:
    """이 종류의 일꾼이 시작할 때 저절로 받는 글."""
    return context_of(hook(env, "sub_start", "agent_start", agent_type=kind))


def test_forgotten_word_reaches_worker_compact_and_order_md(env):
    _forgotten(env)
    assert LATE in _sent(env, "fixer")
    assert LATE in context_of(hook(env, "session_start", "session_start", source="compact"))
    assert LATE in (ol.tasks_root() / card() / "ORDER.md").read_text(encoding="utf-8")


def test_judge_sees_unsorted_and_dismissed_words(env):
    """판정 일꾼에게는 총괄이 '지시 아님' 으로 돌린 말씀도 까닭과 함께 간다."""
    _forgotten(env)
    assert cli(env, "card", "not-order", "--pick", "2", "--why", "혼잣말")[0] == 0
    sent = _sent(env, "mockup-judge")
    assert LATE in sent and "ORDER.md" in sent and "지시 아님(까닭: 혼잣말)" in sent


def test_lead_is_told_every_turn_until_sorted(env):
    _forgotten(env)
    for text in ("계속해 주세요.", "어디까지 했나요?"):
        assert "확인 안 한 말씀" in context_of(say(env, text))
    assert cli(env, "card", "not-order", "--pick", "2", "3", "4", "--why", "시험")[0] == 0
    assert f"({SID[:8]}:5)" in context_of(say(env, "고마워요."))  # 갈라 낸 것은 빠지고 새 글만 남는다


def test_close_waits_for_unsorted_words(env):
    _forgotten(env)
    assert_close_blocked(env, "확인 안 한 말씀")


def test_compact_uses_unsorted_word_when_no_order_was_raised(env):
    """원문을 하나도 안 올렸으면 압축 뒤 글의 맨 처음 원문 자리에 첫 말씀이 온다."""
    say(env, "버튼은 오른쪽에 두세요.")
    make_big(env)
    text = context_of(hook(env, "session_start", "session_start", source="compact"))
    assert "사장님 원문(맨 처음):\n버튼은 오른쪽에 두세요." in text


def test_compact_marks_first_order_that_was_changed(env):
    """첫 원문에 나중에 바꾸신 지시가 있으면 그렇다고 적고, 바꾸신 글을 바로 뒤에 붙인다."""
    say(env, "버튼은 오른쪽에 두세요.")
    make_big(env)
    assert cli(env, "card", "order", "--pick", "1")[0] == 0
    say(env, "버튼은 왼쪽에 두세요.")
    assert cli(env, "card", "replace", str(clause_no()), "--pick", "2")[0] == 0
    text = context_of(hook(env, "session_start", "session_start", source="compact"))
    assert "나중에 바꾸신 지시가 있다" in text
    assert f"#{clause_no()} 「버튼은 오른쪽에 두세요.」 → 「버튼은 왼쪽에 두세요.」" in text


def test_hooks_refresh_order_md(env):
    """말씀이 들어온 턴의 알림 훅과 일꾼이 시작할 때의 훅이 저마다 ORDER.md 를 새로 만든다."""
    _forgotten(env)
    path = ol.tasks_root() / card() / "ORDER.md"
    assert LATE in path.read_text(encoding="utf-8")  # 알림 훅
    for kind in ("fixer", "mockup-judge"):
        path.unlink()
        _sent(env, kind)
        assert LATE in path.read_text(encoding="utf-8"), kind
