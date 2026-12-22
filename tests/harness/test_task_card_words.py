"""사장님 말씀이 카드에 저절로 들어가는지, 총괄이 가른 결과가 어디에 어떻게 보이는지 본다(2026-12-22 사장님 승인 ①②③)."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
import task_card_state as tcs  # noqa: E402
import task_card_state_load as tcsl  # noqa: E402
import task_card_words as words  # noqa: E402
from test_task_card import (  # noqa: E402,F401
    MOCK,
    PICK,
    SID_B,
    answer,
    edit,
    env,
    events,
    prompt,
    run,
    sess,
    start,
)

ONE = "버튼은 오른쪽에 둔다."
TWO = "아니다, 버튼은 왼쪽에 둔다."


def _big() -> None:
    start()
    for i in range(4):
        edit(f"static/b{i}.css")


def _data():
    return tcsl.load_card("work")


def _state() -> dict:
    return tcs.card_state("work", REPO)


def _words_item() -> dict | None:
    return next((it for it in _state()["items"] if it.get("auto") == words.WORDS), None)


def _left() -> list[str]:
    return [words.label(r) for r in words.unsorted_words(_data())]


def _order_md() -> str:
    return (ol.tasks_root() / "work" / "ORDER.md").read_text(encoding="utf-8")


def _clause_no(text: str) -> int:
    return next(it["no"] for it in _state()["items"] if it["kind"] == "clause" and text in str(it["text"]))


def _typed(picked: str, options: list[str]) -> str:
    """고를 거리가 있는 질문 창에 답한 줄."""
    tid = f"typed{len(ol.read(sess()))}"
    ol.append(sess(), "ask", "t", tool_use_id=tid, qs=[{"q": "어떻게 할까요?", "options": options}], tag="")
    row = ol.append(sess(), "answer", "t", tool_use_id=tid, q="어떻게 할까요?", picked=picked)
    return f"{PICK}:{row['n']}"


# ---------------------------------------------------------------- 저절로 들어간다

def test_forgotten_word_stays_as_remaining_item_and_reaches_worker(env):
    """총괄이 아무것도 올리지 않아도 말씀이 남은 항목이 되고 일꾼 머리 글에 글자 그대로 나온다."""
    _big()
    no = prompt(ONE)
    item = _words_item()
    assert item and item["virtual"] and item["no"] in _state()["remaining"]
    head = tcs.brief_head("work")
    assert words.UNSORTED_HEAD in head and f"- {no}: {ONE}" in head


def test_light_card_shows_nothing(env):
    start()
    prompt(ONE)
    assert _words_item() is None
    assert "확인 안 한 말씀" not in words.order_md_text(_data())


def test_machine_text_and_picked_answers_are_not_words(env):
    """기계 글과 고를 거리를 그대로 고르신 답은 뺀다. 직접 써 넣으신 답은 말씀이다."""
    _big()
    prompt("<task-notification>끝남</task-notification>")
    _typed("그대로 두기", ["그대로 두기", "바꾸기"])
    _typed("그대로 두기, 바꾸기", ["그대로 두기", "바꾸기"])  # 여러 개 고르기
    assert _left() == []
    no = _typed("글씨만 키워 줘", ["그대로 두기", "바꾸기"])
    assert _left() == [no]
    assert "[질문 창 답] 어떻게 할까요? → 글씨만 키워 줘" in tcs.brief_head("work")


def test_item_goes_away_only_when_every_word_is_sorted(env):
    _big()
    prompt(ONE)
    prompt("어디까지 했어?")
    assert run("order", "--pick", "1") == 0  # 줄 번호만 줘도 이 창의 글이다
    assert any(r.get("pick") == f"{PICK}:1" for r in events("work") if r["k"] == "order")
    assert _words_item() is not None and _left() == [f"{PICK}:2"]
    assert run("not-order", "--pick", "2", "--why", "진행 확인") == 0
    assert _words_item() is None and _left() == []


def test_words_item_is_last_and_never_written_to_ledger(env):
    _big()
    prompt(ONE)
    items = _state()["items"]
    assert items[-1]["auto"] == words.WORDS
    tcs.write_auto_items("work", "test", repo_root=REPO)
    assert words.WORDS not in {r.get("auto") for r in events("work")}


def test_other_window_with_same_line_number_is_not_mixed(env):
    """두 창의 글 줄 번호가 같아도 창 번호로 가른다."""
    _big()
    prompt(ONE)
    ol.append(ol.tasks_root() / "work" / "events.jsonl", "attached", "t", session=SID_B,
              starts={"owner": 1, "edits": 1, "state": 1})
    other = prompt("둘째 창 말씀입니다.", SID_B)
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert _left() == [other]


# ---------------------------------------------------------------- 지시 아님 · 바꾸심

def test_not_order_refuses_bad_input_and_writes_nothing(env):
    _big()
    prompt(ONE)
    prompt("고마워")
    assert run("order", "--pick", "1") == 0
    before = len(events("work"))
    assert run("not-order", "--pick", "2", "1", "--why", "인사") != 0  # 이미 올린 글이 섞임
    assert run("not-order", "--pick", "2", "--why", "  ") != 0
    assert run("not-order", "--pick", "99", "--why", "인사") == 3
    assert len(events("work")) == before


def test_not_order_can_be_raised_later(env):
    """'지시 아님' 으로 잘못 갈랐어도 다시 원문으로 올릴 수 있고, 그러면 지시 아님 칸에서 빠진다."""
    _big()
    prompt(ONE)
    assert run("not-order", "--pick", "1", "--why", "물음") == 0
    assert "## 지시 아님" in _order_md() and any("지시 아님(까닭: 물음)" in x for x in _judge())
    assert run("order", "--pick", "1") == 0
    assert "## 지시 아님" not in _order_md() and _judge() == []


def _judge() -> list[str]:
    return [line for block in words.judge_lines(_data()) for line in block.splitlines()]


def test_replace_marks_old_clause_changed_and_out_of_remaining(env):
    _big()
    prompt(ONE)
    assert run("order", "--pick", "1") == 0
    old = _clause_no("오른쪽")
    prompt(TWO)
    assert run("replace", str(old), "--pick", "2") == 0
    st = _state()
    item = next(it for it in st["items"] if it["no"] == old)
    assert item["status"] == "바뀜" and old not in st["remaining"]
    assert _clause_no("왼쪽") in st["remaining"]  # 새 지시는 남은 항목이다
    line = f"#{old} 「{ONE}」 → 「{TWO}」"
    assert line in tcs.brief_head("work") and line in _order_md() and any(line in x for x in _judge())
    assert words.unsorted_words(_data()) == []


def test_replace_refuses_earlier_or_same_word(env):
    """앞서 하신 말씀이나 같은 말씀으로는 지시를 지울 수 없다."""
    _big()
    prompt(ONE)
    prompt(TWO)
    assert run("order", "--pick", "2") == 0
    new = _clause_no("왼쪽")
    before = len(events("work"))
    assert run("replace", str(new), "--pick", "1") == 3
    assert run("replace", str(new), "--pick", "2") == 3
    assert run("replace", "없음", "--pick", "2") != 0
    assert len(events("work")) == before


# ---------------------------------------------------------------- 길 때 · 파일

def test_long_words_keep_newest_and_say_where_the_rest_is(env):
    _big()
    prompt("옛 말씀 " + "가" * 1500)
    prompt("새 말씀 " + "나" * 1500)
    block = "\n".join(words.unsorted_block(_data(), 2000, "ORDER.md"))
    assert "새 말씀" in block and "옛 말씀" not in block and "나머지는 ORDER.md 에 있다" in block
    whole = "\n".join(words.unsorted_block(_data(), 5000, "ORDER.md"))
    assert whole.index("옛 말씀") < whole.index("새 말씀") and "나머지는" not in whole
    short = "\n".join(words.unsorted_block(_data(), 100, "ORDER.md"))
    assert "새 말씀" in short and "나머지는" in short


def test_order_md_is_written_only_when_text_changes(env):
    _big()
    prompt(ONE)
    path = words.rebuild_order_md("work")
    assert f"## 확인 안 한 말씀 · 장부 {PICK}:1" in _order_md() and ONE in _order_md()
    stamp = path.stat().st_mtime_ns
    words.rebuild_order_md("work")
    assert path.stat().st_mtime_ns == stamp


def test_nudge_line_counts_and_names(env):
    _big()
    assert words.nudge_line(_data()) == ""
    for i in range(7):
        prompt(f"말씀 {i}")
    line = words.nudge_line(_data())
    assert "확인 안 한 말씀 7개" in line and f"{PICK}:7" in line and f"{PICK}:1 " not in line and "등)" in line


# ---------------------------------------------------------------- 작은 결함

def test_mockup_with_other_newlines_is_the_same_file(env):
    """git 이 줄 끝을 바꿔 놓은 것뿐이면 시안은 그대로다. 글이 바뀌면 다르다."""
    path = env / "repo" / MOCK
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    path.write_bytes(lf)
    sha_lf = hashlib.sha256(lf).hexdigest()
    path.write_bytes(lf.replace(b"\n", b"\r\n"))
    sha_crlf = hashlib.sha256(path.read_bytes()).hexdigest()
    assert tcsl.same_text_sha(path, sha_lf) and tcsl.same_text_sha(path, sha_crlf)
    path.write_bytes(lf)
    assert tcsl.same_text_sha(path, sha_crlf)
    path.write_bytes(lf + b"<p>new</p>\n")
    assert not tcsl.same_text_sha(path, sha_lf) and not tcsl.same_text_sha(path, sha_crlf)


def test_clause_is_never_a_bare_number_or_rule(env):
    assert chk.clause_sentences("1. 하나 해.\n둘\n2. 셋\n---") == ["1. 하나 해.", "둘", "2. 셋\n---"]
    start()
    prompt("1. 버튼을 키운다.\n2. 글자를 줄인다.")
    assert run("order", "--pick", "1") == 0
    texts = [r["text"] for r in events("work") if r["k"] == "clause"]
    assert texts == ["1. 버튼을 키운다.", "2. 글자를 줄인다."]


# ---------------------------------------------------------------- 검토에서 나온 결함(2026-12-22)

BOTH = "버튼은 오른쪽에 둔다. 표는 하늘색으로 한다."


def test_partly_raised_word_keeps_the_rest_visible(env):
    """`--part` 로 일부만 올리면 남은 글이 사라지지 않고, 마저 올리거나 지시 아님으로 갈라야 빠진다."""
    _big()
    prompt(BOTH)
    assert run("order", "--pick", "1", "--part", ONE) == 0
    assert _left() == [f"{PICK}:1"] and _words_item() is not None
    block = "\n".join(words.unsorted_block(_data(), 2000, "ORDER.md"))
    assert "표는 하늘색으로 한다." in block and ONE not in block
    assert "표는 하늘색으로 한다." in _order_md()
    assert run("order", "--pick", "1", "--part", "표는 하늘색으로 한다.") == 0
    assert _left() == []


def test_rest_of_partly_raised_word_can_be_dismissed(env):
    _big()
    prompt(BOTH)
    assert run("order", "--pick", "1", "--part", ONE) == 0
    assert run("not-order", "--pick", "1", "--why", "혼잣말") == 0
    assert _left() == []
    assert any("혼잣말" in x and "표는 하늘색으로 한다." in x and ONE not in x for x in _judge())


def test_replace_with_part_keeps_the_rest_visible(env):
    _big()
    prompt(ONE)
    assert run("order", "--pick", "1") == 0
    prompt("버튼은 왼쪽에 둔다. 표는 하늘색으로 한다.")
    assert run("replace", str(_clause_no("오른쪽")), "--pick", "2", "--part", "버튼은 왼쪽에 둔다.") == 0
    assert _left() == [f"{PICK}:2"]


def _stale(pick: str) -> str:
    return words.stale_approval(_data(), _state()["remaining"], pick)


def test_word_after_the_question_makes_approval_stale(env):
    """닫아도 된다는 답을 받은 뒤 새 말씀이 오면 항목 번호가 같아도 그 답으로 닫지 못한다."""
    _big()
    prompt(ONE)
    pick = answer("닫아 주세요", "[카드 work 닫기 #1]")
    assert _stale(pick) == ""  # 물음 앞의 말씀과 그 답 자체는 까닭이 아니다
    late = prompt(TWO)
    assert late in _stale(pick)
    assert run("not-order", "--pick", late, "--why", "시험") == 0
    assert _stale(pick) == ""


def test_order_raised_after_the_question_makes_approval_stale(env, monkeypatch):
    """새 말씀을 원문으로 올리면 조각이 "확인 안 한 말씀" 의 번호를 이어받는다 — 그래도 옛 답은 못 쓴다."""
    _big()
    prompt(ONE)
    pick = answer("닫아 주세요", "[카드 work 닫기 #1]")
    monkeypatch.setattr(ol, "now_kst", lambda: "2099-01-01T00:00:00+09:00")
    late = prompt(TWO)
    assert run("order", "--pick", late) == 0
    assert run("not-order", "--pick", "1", "--why", "시험") == 0
    assert "다시 여쭤 주세요" in _stale(pick)


def test_replace_refuses_already_changed_clause(env, capsys):
    """이미 바뀐 조각을 또 바꾸면 적은 척하지 않고, 지금 살아 있는 조각 번호를 알려 준다."""
    _big()
    for i, text in enumerate((ONE, TWO, "버튼은 가운데에 둔다."), 1):
        prompt(text)
        if i == 1:
            assert run("order", "--pick", "1") == 0
    old = _clause_no("오른쪽")
    assert run("replace", str(old), "--pick", "2") == 0
    before = len(events("work"))
    capsys.readouterr()
    assert run("replace", str(old), "--pick", "3") != 0
    assert len(events("work")) == before
    got = capsys.readouterr()
    assert f"#{_clause_no('왼쪽')}" in got.out + got.err


def test_broken_ledger_does_not_overwrite_order_md(env):
    """장부가 깨지면 읽힌 줄만으로 원문 파일을 덮어쓰지 않는다."""
    _big()
    prompt(ONE)
    words.rebuild_order_md("work")
    path = sess()
    path.write_bytes(b"{broken\n" + path.read_bytes())
    data = _data()
    assert data.problems
    words.refresh_order_md(data)
    assert ONE in _order_md()


def test_no_room_still_says_words_exist(env):
    _big()
    assert words.unsorted_block(_data(), 0, "ORDER.md") == []
    prompt(ONE)
    block = words.unsorted_block(_data(), 0, "ORDER.md")
    assert len(block) == 1 and "1개" in block[0] and "ORDER.md" in block[0]


def test_answer_without_known_options_is_kept(env):
    """물음 줄을 못 찾는 답은 고른 글인지 알 수 없으니 놓치지 않게 보인다."""
    _big()
    row = ol.append(sess(), "answer", "t", tool_use_id="gone", q="어떻게 할까요?", picked="글씨만 키워 줘")
    assert _left() == [f"{PICK}:{row['n']}"]
