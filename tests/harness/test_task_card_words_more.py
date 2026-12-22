"""사장님 말씀 넣기를 검토해서 나온 결함이 다시 생기지 않는지 본다(2026-12-22 검토 1~10)."""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta

import pytest

import test_task_card_words as base
from test_task_card import PICK, SID_B, answer, env, events, prompt, run, sess  # noqa: F401 — env 는 pytest 장치
from test_task_card_words import BOTH, ONE, TWO

ol, tcs, words = base.ol, base.tcs, base.words
_big, _data, _state, _left, _order_md = base._big, base._data, base._state, base._left, base._order_md
_clause_no, _typed, _stale, _judge = base._clause_no, base._typed, base._stale, base._judge


@pytest.fixture()
def tick(monkeypatch):
    """적을 때마다 1초씩 가는 시계 — 물음 앞뒤를 가른다."""
    at, n = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST), itertools.count()
    monkeypatch.setattr(ol, "now_kst", lambda: (at + timedelta(seconds=next(n))).isoformat(timespec="seconds"))


def _close_tag() -> str:
    return tcs.ask_tag("work", _state()["remaining"], "닫기")


# ---------------------------------------------------------------- 1. 기계 글

@pytest.mark.parametrize("head", ["<task-notification>", "<agent-message from=\"a\">", "<cross-session-message from=\"b\">"])
def test_machine_heads_are_not_owner_words(env, head):
    _big()
    prompt(f"{head}승인합니다. 올려 주세요.")
    assert _left() == []


@pytest.mark.parametrize("head", ["<pasted_content id=\"1\">", "<button class=\"x\">", "<input>"])
def test_other_angle_text_is_still_owner_words(env, head):
    _big()
    prompt(f"{head} 이렇게 바꿔 주세요")
    assert _left() == [f"{PICK}:1"]


# ---------------------------------------------------------------- 2. 물음 뒤에 바뀐 항목

def test_check_that_takes_over_number_makes_approval_stale(env, tick):
    """지시가 아닌 항목(확인할 것)이 물음에 적힌 번호를 이어받아도 옛 답으로 닫지 못한다."""
    _big()
    prompt(ONE)
    pick = answer("닫아 주세요", _close_tag())
    no = base._words_item()["no"]
    assert _stale(pick) == ""
    assert run("not-order", "--pick", "1", "--why", "시험") == 0
    ol.append(ol.tasks_root() / "work" / "events.jsonl", "check", "t", text="새로 볼 것")
    assert no in _state()["remaining"]
    assert f"#{no}" in _stale(pick) and "다시 여쭤 주세요" in _stale(pick)


def test_tamper_after_the_question_makes_approval_stale(env, tick):
    _big()
    path = ol.tasks_root() / "work" / "events.jsonl"
    ol.append(path, "tamper", "t", path="a", tool_use_id="x")
    pick = answer("닫아 주세요", _close_tag())
    assert _stale(pick) == ""
    ol.append(path, "tamper", "t", path="b", tool_use_id="y")
    assert "장부를 건드린" in _stale(pick)


def test_other_window_word_in_the_same_second_counts_as_late(env, monkeypatch):
    """다른 창의 말씀은 앞뒤를 줄 번호로 못 가리니, 같은 초면 나중 것으로 본다."""
    monkeypatch.setattr(ol, "now_kst", lambda: "2026-12-11T09:00:00+09:00")
    _big()
    ol.append(ol.tasks_root() / "work" / "events.jsonl", "attached", "t", session=SID_B,
              starts={"owner": 1, "edits": 1, "state": 1})
    pick = answer("닫아 주세요", "[카드 work 닫기 #1]")
    assert _stale(pick) == ""
    other = prompt(TWO, SID_B)
    assert other in _stale(pick)


def test_close_force_is_refused_after_a_late_word(env, tick, capsys):
    """명령으로 닫을 때도 물음 뒤의 말씀을 본다."""
    _big()
    prompt(ONE)
    pick = answer("닫아 주세요", _close_tag())
    prompt(TWO)
    assert run("close", "--force", "--pick", pick) == 3
    assert not [r for r in events("work") if r["k"] in ("force", "closed")]
    assert run("close", "--force", "--pick", answer("닫아 주세요", _close_tag())) == 0


# ---------------------------------------------------------------- 8. 직접 써서 하신 답

def test_typed_answer_can_close(env, tick):
    """닫을지 여쭸는데 고르지 않고 직접 쓰셔도 그 답으로 닫을 수 있다."""
    _big()
    tag = _close_tag()
    ol.append(sess(), "ask", "t", tool_use_id="q1", tag=tag, qs=[{"q": f"닫을까요? {tag}", "options": ["닫기", "두기"]}])
    row = ol.append(sess(), "answer", "t", tool_use_id="q1", q=f"닫을까요? {tag}", picked="네 닫아 주세요")
    assert _left() == [f"{PICK}:{row['n']}"]
    assert run("close", "--force", "--pick", f"{PICK}:{row['n']}") == 0


# ---------------------------------------------------------------- 4 · 5. 바꾸신 지시

def _change(old_text: str, new_text: str, *part: str) -> None:
    no = _clause_no(old_text)
    pick = prompt(new_text)
    assert run("replace", str(no), "--pick", pick, *part) == 0


def test_one_word_that_changes_many_is_shown_once(env):
    _big()
    prompt(BOTH)
    assert run("order", "--pick", "1") == 0
    a, b = _clause_no("오른쪽"), _clause_no("하늘색")
    prompt(TWO)
    assert run("replace", f"{a},{b}", "--pick", "2") == 0
    lines = words.changed_lines(_data())
    assert len(lines) == 1 and lines[0].count(TWO) == 1 and f"#{a} 「" in lines[0] and f"#{b} 「" in lines[0]


def test_long_changes_are_cut_with_a_note_and_newest_stays(env):
    """바꾸신 지시가 아무리 길어도 자리를 다 먹지 않고, 줄였거나 못 넣은 것은 그렇다고 적는다."""
    _big()
    texts = [f"{c} 단추를 옮긴다 " + c * 900 for c in "가나다라"]
    prompt(texts[0])
    assert run("order", "--pick", "1") == 0
    for old, new in zip(texts, texts[1:]):
        _change(old[:9], new)
    block = "\n".join(words.changed_block(_data(), 1200, "ORDER.md"))
    assert "「라 단추를" in block and "…」" in block
    assert words.CHANGED_CUT_NOTE.format(order_md="ORDER.md") in block
    assert "바꾸신 지시 1개는 자리가 없어" in block and len(block) < 1500
    assert texts[3] in _order_md()  # 파일에는 그대로 있다
    assert "바꾸신 지시 3개는" in "\n".join(words.changed_block(_data(), 0, "ORDER.md"))


def test_replace_shows_only_the_part_that_changed_it(env):
    _big()
    prompt(ONE)
    assert run("order", "--pick", "1") == 0
    no = _clause_no("오른쪽")
    prompt("버튼은 왼쪽에 둔다. 표는 하늘색으로 한다.")
    assert run("order", "--pick", "2", "--part", "표는 하늘색으로 한다.") == 0
    assert run("replace", str(no), "--pick", "2", "--part", "버튼은 왼쪽에 둔다.") == 0
    assert words.changed_lines(_data()) == [f"- #{no} 「{ONE}」 → 「버튼은 왼쪽에 둔다.」"]


# ---------------------------------------------------------------- 6 · 10. 남은 글

def test_raising_one_of_two_same_sentences_keeps_the_other(env):
    """같은 문장이 두 번 있으면 올린 만큼만 지운다."""
    assert words._left_text({"k": "prompt", "text": "크게 한다. 표. 크게 한다."}, [{"part": "크게 한다."}]).count("크게 한다.") == 1


def test_bare_list_number_is_not_left_text(env):
    _big()
    prompt("1. 버튼을 키운다.\n2. 글자를 줄인다.")
    assert run("order", "--pick", "1", "--part", "버튼을 키운다.") == 0
    assert run("order", "--pick", "1", "--part", "글자를 줄인다.") == 0
    assert _left() == []


# ---------------------------------------------------------------- 7. owner --unsorted

def test_unsorted_list_shows_the_whole_word(env, capsys):
    _big()
    long = "가" * 900 + " 끝말"
    prompt(long)
    prompt(BOTH)
    assert run("order", "--pick", "2", "--part", ONE) == 0
    capsys.readouterr()
    assert run("owner", "--unsorted") == 0
    out = capsys.readouterr().out
    assert long in out and "표는 하늘색으로 한다." in out and ONE not in out


# ---------------------------------------------------------------- 9 · 10. ORDER.md · 판정

def test_broken_edits_ledger_still_refreshes_order_md(env):
    """고친 파일 장부만 깨졌으면 사장님 글은 온전하니 ORDER.md 를 새로 만든다."""
    _big()
    path = sess(f="edits")
    path.write_bytes(b"{broken\n" + path.read_bytes())
    prompt(ONE)
    data = _data()
    assert data.problems
    words.refresh_order_md(data)
    assert ONE in _order_md()


def test_judge_sees_words_not_sorted_yet(env):
    _big()
    prompt(ONE)
    assert any(ONE in x and "아직 가르지 않음" in x for x in _judge())
