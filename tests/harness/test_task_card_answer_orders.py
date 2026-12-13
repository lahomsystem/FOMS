"""질문 창 답을 원문으로 올릴 때 물음과 함께 올리는지, 카드 머리가 직접 쓰신 글과 가르는지 본다(2026-12-13 검토 지적)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import task_card as tc  # noqa: E402
import task_card_state as tcs  # noqa: E402
from test_task_card import PICK, answer, env, events, kinds, prompt, run, start  # noqa: E402,F401

Q = "옛 잣대를 빼고 마무리할까요? [카드 work #1]"
HEAD_TITLE = "질문 창에서 고르신 답(물음 → 고른 글):"


def _head() -> str:
    return tcs.brief_head("work")


def test_order_from_answer_keeps_question_with_picked(env):
    start()
    assert run("order", "--pick", answer("빼기 (추천)", Q)) == 0
    order = next(r for r in events("work") if r["k"] == "order")
    assert order["text"] == f"[질문 창 답] {Q} → 빼기 (추천)" == tcs.answer_order_text(Q, "빼기 (추천)")
    assert order["text"] in (ol.tasks_root() / "work" / "ORDER.md").read_text(encoding="utf-8")
    assert [r["text"] for r in events("work") if r["k"] == "clause"] == [order["text"]]  # 한 쌍은 한 조각
    assert tc.order_matches_ledger(order)


def test_order_matches_ledger_catches_changed_text(env):
    start()
    prompt("시안대로 해 주세요.")
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert run("order", "--pick", answer("빼기", "뺄까요?")) == 0
    typed, picked = [r for r in events("work") if r["k"] == "order"]
    assert tc.order_matches_ledger(typed) and tc.order_matches_ledger(picked)
    assert not tc.order_matches_ledger({**picked, "text": "빼기"})  # 고른 글만 남기면 어긋난다
    assert not tc.order_matches_ledger({**typed, "text": typed["text"] + "!"})
    assert not tc.order_matches_ledger({**typed, "pick": f"{PICK}:99"})


def test_order_from_blank_answer_exits_3(env):
    start()
    assert run("order", "--pick", answer("  ", "뺄까요?")) == 3
    assert "order" not in kinds("work")


def test_brief_head_splits_typed_words_from_picked_answers(env):
    start()
    prompt("판정 적는 길을 고쳐 주세요.")
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert run("order", "--pick", answer("빼기 (추천)", "옛 잣대를 뺄까요?")) == 0
    typed, picked = _head().split(HEAD_TITLE)
    assert "사장님 원문:\n판정 적는 길을 고쳐 주세요." in typed and "빼기" not in typed
    assert picked.strip().startswith("- 옛 잣대를 뺄까요? → 빼기 (추천)") and "[질문 창 답]" not in picked
    assert "질문 창에서 고르신 답" in tcs.ORIGIN_SENTENCE and "총괄이 쓴 글" in tcs.ORIGIN_SENTENCE


def test_brief_head_answers_only(env):
    start()
    assert run("order", "--pick", answer("빼기", "뺄까요?")) == 0
    head = _head()
    assert "(직접 쓰신 글은 아직 올리지 않았다)" in head and f"{HEAD_TITLE}\n- 뺄까요? → 빼기" in head


def test_brief_head_cuts_long_answers(env):
    start()
    for i in range(30):
        assert run("order", "--pick", answer(f"답{i}" * 10, "물음" * 40)) == 0
    head = _head()
    assert "고르신 답이 길어 여기까지만" in head and "ORDER.md" in head and "답29" in head and "답0답0" not in head  # 새 답부터 담는다


def test_order_part_on_answer_is_refused(env):
    start()
    assert run("order", "--pick", answer("빼기 (추천)", Q), "--part", "[카드 work #1] → 빼기 (추천)") == 3
    assert "order" not in kinds("work")


def test_part_of_answer_passes_extract_part_so_guard_is_what_refuses():
    text = tcs.answer_order_text(Q, "빼기 (추천)")
    assert tc.extract_part(text, "[카드 work #1] → 빼기 (추천)") is not None  # 가드가 없으면 잘린 조각이 올라가는 글


def test_split_orders_uses_whole_text_for_answer_rows(env):
    start()
    prompt("시안대로 해 주세요.")
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert run("order", "--pick", answer("빼기", Q)) == 0
    data = tcs.load_card("work")
    for r in data.events:  # 옛 장부에 잘린 조각이 남아 있어도 전체 글로 가른다
        if r.get("k") == "order" and tcs.is_answer_text(r["text"]):
            r["part"] = Q
    typed, picked = tcs.split_orders(data)
    assert typed == ["시안대로 해 주세요."] and picked == [f"{Q} → 빼기"]


def test_brief_head_keeps_newest_answers_when_long(env):
    start()
    for i in range(30):
        assert run("order", "--pick", answer(f"가{i:02d}" * 10, "물음" * 40)) == 0
    head = _head()
    assert "가29가29" in head and "가00가00" not in head
    assert head.index("가28가28") < head.index("가29가29")  # 보일 때는 올린 차례대로


def test_effective_text_keeps_whole_answer_line_even_with_part():
    text = tcs.answer_order_text(Q, "빼기 (추천)")
    assert tc.effective_text({"text": text, "part": "[카드 work #1] → 빼기 (추천)"}) == text  # 물음 → 고른 글 전체
    assert tc.effective_text({"text": "시안대로 해 주세요. 그리고요.", "part": "그리고요."}) == "그리고요."


def test_rebuild_order_md_writes_whole_answer_line(env):
    start()
    assert run("order", "--pick", answer("빼기 (추천)", Q)) == 0
    data = tcs.load_card("work")
    for r in data.events:
        if r.get("k") == "order":
            r["part"] = "[카드 work #1] → 빼기 (추천)"  # 옛 장부의 잘린 조각
    text = tc.effective_text(next(r for r in data.events if r.get("k") == "order"))
    assert text == f"[질문 창 답] {Q} → 빼기 (추천)"
    assert text in tc.rebuild_order_md("work").read_text(encoding="utf-8")


def test_origin_sentence_names_last_arrow():
    assert "맨 마지막 화살표 뒤의 글" in tcs.ORIGIN_SENTENCE
