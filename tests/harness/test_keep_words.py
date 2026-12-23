"""사장님 말씀을 적고, 압축된 뒤와 고치는 일꾼이 시작할 때 다시 넣는 일(`keep/words.py`)."""
from __future__ import annotations

import json
import re

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    AGENT, SID, answer, asked, clock, env, faults, given, keep, log_rows, ol, rows, say, words,
)

MAIN, WORKER = "이 창에서 사장님이 하신 말씀과", "총괄이 맡긴 일은 사장님의 아래 말씀에서 나왔습니다"


def _lines(text: str) -> list[str]:
    """머리글 뒤의 말씀 줄들."""
    return text.split("\n\n", 1)[1].split("\n")


# ---------------------------------------------------------------- 압축된 뒤

def test_after_compaction_every_word_is_there_letter_for_letter(env):
    """말씀 서른 개를 처음 것부터 글자 그대로, 온 차례대로, 9,000자 안에 넣는다. 무엇을 넣었는지 기록도 남는다."""
    said = [f"{i}번째 말씀입니다. 단추 {i}개를 아래로 내리고 글자는 {i + 10}px 로 맞춰 주세요" for i in range(1, 31)]
    for text in said:
        say(text)
    out = words.inject(given("compact_main"))
    assert MAIN in out and len(out) <= words.BUDGET == 9_000
    assert [line.split("  ", 1)[1] for line in _lines(out)] == said
    assert [line.split(" ", 1)[0] for line in _lines(out)] == [f"[{n}]" for n in range(1, 31)]
    assert [(r["s"], r["who"], r["when"], r["words"], r["chars"]) for r in log_rows("inject")] == [
        (SID, "main", "compact", 30, len(out))]


def test_many_long_words_stay_inside_the_limit_and_say_what_is_left_out(env):
    """한도를 넘으면 줄이되, 몇 개를 뺐고 어디에 있는지 적는다. 가장 새 말씀은 그대로 남는다."""
    for i in range(150):
        say(f"{i}번째 " + "긴 말씀 " * 30)
    out = words.inject(given("compact_main"))
    assert 8_000 < len(out) <= 9_000
    gone = re.search(r"\(앞의 (\d+)개는 장부에 있습니다: (.+)\)", out)
    left = re.findall(r"^\[(\d+)\] ", out, re.M)
    assert int(gone[1]) == 150 - len(left) > 0 and gone[2] == words.owner_file(SID).as_posix()
    assert left == [str(n) for n in range(151 - len(left), 151)]
    assert ("149번째 " + "긴 말씀 " * 30).strip() in out


def test_nothing_is_cut_while_everything_fits(env):
    """다 들어가면 한 글자도 줄이지 않는다. 줄바꿈도 살려 이어지는 줄은 두 칸 들여 쓴다."""
    long, q = "가" * 5_000, "나" * 300 + " 올릴까요?"
    say(f"첫 줄\r\n둘째 줄\r\n\n셋째 줄\r넷째 줄 {long}")
    answer(q, "올리기")
    out = words.inject(given("compact_main"))
    assert f"  첫 줄\n  둘째 줄\n  셋째 줄\n  넷째 줄 {long}\n" in out
    assert out.endswith(f"답: {q} → 올리기") and "…" not in out


def test_the_line_of_an_answer_and_of_a_merge(env, monkeypatch):
    """답은 물음 → 고르신 글, 운영에 올린 자리는 금으로 보인다. 금은 나중에 적혀도 병합한 때의 자리에 놓인다."""
    clock(monkeypatch, "2026-12-24T07:11:00+09:00")
    say("단추를 옮겨 주세요")
    answer("운영에\n  올릴까요?", "올리기")
    say("병합하는 사이에 하신 말씀")
    ol.append(words.owner_file(SID), "promoted", "t", upto=2, pr="12", bg=True, tool_use_id="t1")
    ol.append(words.owner_file(SID), "promoted", "t", upto=3, pr="", bg=False, tool_use_id="t2")
    assert _lines(words.inject(given("compact_main"))) == [
        "[1] 12-24 07:11  단추를 옮겨 주세요",
        "[2] 12-24 07:11  답: 운영에 올릴까요? → 올리기",
        "── 여기까지 운영에 올렸습니다(12-24 07:11, #12) ──",
        "[3] 12-24 07:11  병합하는 사이에 하신 말씀",
        "── 여기까지 운영에 올렸습니다(12-24 07:11) ──",
    ]
    found = words.load(SID)
    assert words.last_promoted(found) == (3, "2026-12-24T07:11:00+09:00")
    assert [w.n for w in words.said_since(found, 1)] == [2, 3]
    assert words.last_promoted([]) == (0, "")


def test_render_shortens_in_the_agreed_order_one_at_a_time():
    """한도를 조금씩 낮추면 정한 차례대로, 저마다 오래된 것부터 하나씩만 준다(지적 17)."""
    asks, saids = [200] * 8, [1_500] * 8
    want = [(tuple(asks), tuple(saids))]

    def step(row: list[int], at: int, size: int) -> None:
        row[at] = size
        want.append((tuple(asks), tuple(saids)))

    for i in range(8):
        step(asks, i, 60)         # 물음을 끝 60자만
    for i in range(8):
        step(saids, i, 1_000)     # 말씀을 앞 1,000자만
    for i in range(7):
        step(asks, i, 0)          # 물음을 뺌. 가장 새 답의 물음은 남긴다.
    for i in range(3):
        step(saids, i, 80)        # 오래된 말씀을 앞 80자만. 가장 새 다섯은 그대로 둔다.
    want += [(tuple(asks[i:]), tuple(saids[i:])) for i in range(1, 8)]   # 맨 앞 줄부터 뺌

    given_words = [words.Word(n, "", "answer", "나" * 1_500, q="가" * 200) for n in range(1, 9)]
    seen = []
    for budget in range(15_000, 1_300, -7):
        out = words.render(given_words, budget, path="장부")
        assert len(out) <= budget
        found = [line for line in out.split("\n") if line.startswith("[")]
        state = tuple(line.count("가") for line in found), tuple(line.count("나") for line in found)
        if not seen or seen[-1] != state:
            seen.append(state)
        gone = 8 - len(found)
        assert out.startswith(f"(앞의 {gone}개는 장부에 있습니다: 장부)\n") if gone else out.startswith("[1] ")
    assert seen == want


def test_a_shortened_word_shows_its_whole_length_and_the_end_of_the_question():
    long = words.Word(1, "2026-12-24T07:11:00+09:00", "answer", "나" * 1_234, q="앞" * 70 + "올릴까요?")
    out = words.render([long, words.Word(2, "", "prompt", "다음 말씀")], 1_120)
    assert out == ("[1] 12-24 07:11  답: …" + "앞" * 55 + "올릴까요? → " + "나" * 1_000 + "…(모두 1,234자)\n[2] 때 모름  다음 말씀")


def test_the_last_line_is_cut_rather_than_dropped():
    """한 줄도 다 안 들어가면 그 줄을 한도에서 자른다. 남은 자리가 없으면 빈 글이다."""
    word = words.Word(7, "", "prompt", "가" * 3_000)
    assert words.render([word], 500) == ("[7] 때 모름  " + "가" * 3_000)[:500]
    assert words.render([word], 0) == words.render([word], -30) == ""


def test_only_words_are_counted_as_left_out():
    """운영에 올린 자리(금)를 뺀 것은 뺀 말씀의 수에 넣지 않는다."""
    given_words = [words.Word(1, "", "prompt", "가" * 400), words.Word(2, "", "promoted", "12", upto=1), words.Word(3, "", "prompt", "나" * 400)]
    assert words.render(given_words, 460, path="장부") == "(앞의 1개는 장부에 있습니다: 장부)\n[3] 때 모름  " + "나" * 400


# ---------------------------------------------------------------- 무엇을 말씀으로 보나

@pytest.mark.parametrize("name", ["prompt_task_notification", "prompt_agent_message", "prompt_other_window", "prompt_scheduled"])
def test_machine_text_is_not_a_word(env, name):
    """일꾼 보고 · 다른 창의 글 · 예약 글은 적지 않는다. 옛 장치가 이미 적어 둔 것도 넣을 때 뺀다."""
    words.record_prompt(given(name))
    assert rows() == []
    ol.append(words.owner_file(SID), "prompt", "order_hook", prompt_id="old", text=given(name)["prompt"])
    say("이건 사장님 말씀입니다")
    assert [w.text for w in words.load(SID)] == ["이건 사장님 말씀입니다"]


@pytest.mark.parametrize("text", [
    "<command-name>/compact</command-name>", "<local-command-stdout>ok</local-command-stdout>", "<bash-input>ls</bash-input>",
    "<system-reminder>알림</system-reminder>", "[Cross-session message from bbbb2222]\n끝났습니다", "[밤 AI 시험 두 번] 시작",
    "[작업 카드 w-1211-aaaa1111]", "[카드 w-1211-aaaa1111 #1] 다음 차례를 시작한다",
    '<cross-session-message from="bbbb2222">끝났습니다</cross-session-message>', "Continue from where you left off.", "FOMS 지식 온톨로지 2주 지켜보기(12-11~12-25): 재기",
    "2주 지켜보기(12-11~12-25) 하루 재기", "\n  <task-notification>끝</task-notification>",
    "<pasted_content id=\"a1\">\n표\n</pasted_content id=\"a1\">\n<task-notification>끝</task-notification>"])
def test_other_machine_heads(text):
    assert words.is_machine(text)


@pytest.mark.parametrize("text", [
    "<div class=\"demo\">이 칸을 넓혀 주세요</div>", "카드 색을 바꿔 주세요", "[예약] 단추를 없애 주세요", "[예약 목록] 단추는 위로", "[카드 결제] 단추 색 바꿔",
    "[작업 카드 ] 칸을 빼 줘", "[밤 시공] 표시는 빼", "2주 지켜보기 끝났어?", "FOMS 지식 온톨로지 화면에 단추 하나", "/compact 하기 전에 저장해",
    "아까 <task-notification> 이라고 나온 것은 뭐야?", "<commander> 라는 글자를 빼 주세요", ""])
def test_the_owner_may_start_with_brackets(text):
    assert not words.is_machine(text)


def test_a_word_that_starts_with_html_is_kept(env):
    """꺾쇠로 시작한다고 기계 글로 보지 않는다."""
    words.record_prompt(given("prompt_span"))
    out = words.inject(given("compact_main"))
    assert '<span class="demo-amt">12,000</span> 이 칸 글자를 키워 주세요' in out


def test_pasted_text_leaves_its_size_and_the_words_after_it(env):
    """붙여 넣으신 글은 글자 수만 보이고, 그 뒤에 치신 말씀은 남는다. 원문은 장부에 그대로 있고 어디 있는지 알린다."""
    payload = given("prompt_pasted")
    words.record_prompt(payload)
    pasted = re.search(r">\n(.*)\n</pasted_content", payload["prompt"], re.S)[1]
    out = words.inject(given("compact_main"))
    assert f"(붙여 넣으신 글 {len(pasted)}자)\n  이 표에 있는 칸 이름 그대로 화면에 적어 주세요" in out
    assert "가상 책장" not in out and f"원문은 {words.owner_file(SID).as_posix()} 에 같은 번호로 있습니다" in out
    assert rows()[0]["text"] == payload["prompt"]
    assert words.pasted_note([words.Word(1, "", "prompt", "붙인 글 없음")], "장부") == ""


def test_a_late_answer_is_read_as_an_answer(env):
    """창이 닫힌 뒤에 하신 답은 글로 온다. 물음과 답으로 풀어 보인다. 장부에는 치신 글 그대로 남는다."""
    words.record_prompt(given("prompt_late_answer"))
    assert "답: 단추를 어디에 둘까요? → 화면 맨 아래" in words.inject(given("compact_main"))
    word = words.load(SID)[0]
    assert (word.kind, word.row_kind, word.q, word.text, word.prompt_id) == (
        "answer", "prompt", "단추를 어디에 둘까요?", "화면 맨 아래", "p-1")


def test_half_a_character_does_not_lose_the_word(env):
    """반쪽 글자는 파일에 적을 수 없다. 그 글자만 물음표로 바꾸고 말씀은 적는다."""
    say("단추 \ud83d 를 옮겨 주세요")
    assert rows()[0]["text"] == "단추 ? 를 옮겨 주세요"


# ---------------------------------------------------------------- 질문 창의 답

def test_the_picked_answer_is_recorded(env):
    assert words.record_answer(given("prompt_ask_post_picked")) == ""
    row = rows()[0]
    assert (row["k"], row["tool_use_id"], row["picked"]) == ("answer", "toolu_ask_1", "줄여서 하기")
    assert row["q"].startswith("[카드 w-1211-aaaa1111 #1 #2] 1번과 2번을") and "label" not in row
    assert words.load(SID)[0].tool_use_id == "toolu_ask_1"


@pytest.mark.parametrize("picked, options, label", [
    ("1", ("올리기", "미루기"), "올리기"), ("2번", ("올리기", "미루기"), "미루기"), ("1, 3", ("가", "나", "다"), "가, 다"),
    ("1번 2번", ("가", "나"), "가, 나"), ("올리기", ("올리기", "미루기"), ""), ("3", ("올리기", "미루기"), ""), ("0", ("올리기",), ""),
    ("3", ("1", "2", "3"), ""), ("2개만 올려", ("올리기", "미루기"), "")])
def test_a_number_answer_carries_the_words_of_that_choice(env, picked, options, label):
    """번호로 답하시면 그 보기의 글을 함께 적고, 넣을 때는 그 글로 보인다. 보기 이름이 숫자 그 자체면 그대로 둔다."""
    answer("운영에 올릴까요?", picked, options)
    assert (rows()[0]["picked"], rows()[0].get("label", "")) == (picked, label)
    assert _lines(words.inject(given("compact_main")))[0].endswith(f"답: 운영에 올릴까요? → {label or picked}")


def test_several_picks_are_joined(env):
    assert answer("무엇을 고칠까요?", ["단추", "글자"], ("단추", "글자", "색")) == ""
    assert rows()[0]["picked"] == "단추, 글자"


@pytest.mark.parametrize("skipped", [None, "", "  ", "[No preference]", "No preference", []])
def test_a_question_without_an_answer_is_asked_again(env, skipped):
    """건너뛰신 물음은 `no-answer` 로 적고, 어느 물음인지 짚어 다시 여쭈라고 한다. 다른 물음의 답은 그대로 적는다."""
    note = words.record_answer(asked({"색을 바꿀까요?": skipped, "단추를 뺄까요?": "빼기"}, ("빼기", "두기")))
    assert note == '답이 없었습니다. 이 물음에 기댄 일은 하지 말고 다시 여쭈십시오: "색을 바꿀까요?"'
    assert [(r["k"], r["q"]) for r in rows()] == [("answer", "단추를 뺄까요?"), ("no-answer", "색을 바꿀까요?")]
    assert [w.q for w in words.load(SID)] == ["단추를 뺄까요?"]


@pytest.mark.parametrize("side", ["tool_input", "tool_response"])
def test_the_questions_are_read_from_either_side(env, side):
    """물음과 보기는 입력에도 결과에도 있다. 한쪽에만 있어도 번호의 보기 글과 답이 없는 물음을 찾는다."""
    payload = asked({"색을 바꿀까요?": "2", "단추를 뺄까요?": None}, ("바꾸기", "두기"))
    del payload[side]["questions"]
    assert "단추를 뺄까요?" in words.record_answer(payload)
    assert [(r["k"], r["q"], r.get("label")) for r in rows()] == [("answer", "색을 바꿀까요?", "두기"), ("no-answer", "단추를 뺄까요?", None)]


def test_an_answer_outside_the_list_of_questions_is_kept(env):
    """물음 목록과 답의 물음이 글자 하나라도 다르면 짝이 안 맞는다. 그래도 고르신 답은 적는다."""
    payload = asked({"색을 바꿀까요?": "바꾸기"})
    payload["tool_response"]["answers"] = {"색을 바꿀까요": "바꾸기"}
    words.record_answer(payload)
    assert [(r["k"], r["q"]) for r in rows()] == [("answer", "색을 바꿀까요"), ("no-answer", "색을 바꿀까요?")]


def test_a_closed_question_window_is_not_an_answer(env):
    """질문 창이 답 없이 닫히면 `answers` 가 비어 온다."""
    note = words.record_answer(given("prompt_ask_post_empty"))
    assert note.startswith("답이 없었습니다.") and "줄여서 해도 됩니까? 12월 11일까지 3건" in note
    assert [r["k"] for r in rows()] == ["no-answer"]


def test_an_unknown_result_shape_is_a_fault_not_a_missing_answer(env):
    """결과의 모양을 모를 때 "답이 없었습니다"라고 하면 거짓말이 된다. 고장으로만 남긴다."""
    assert words.record_answer(given("prompt_ask_post_picked", tool_response={"questions": []})) == ""
    assert not words.owner_file(SID).exists()
    assert [where for where, _ in faults()] == ["record_answer"]


def test_a_result_that_came_as_text_is_read_too(env):
    payload = given("prompt_ask_post_picked")
    words.record_answer({**payload, "tool_response": json.dumps(payload["tool_response"])})
    assert [r["picked"] for r in rows()] == ["줄여서 하기"]


# ---------------------------------------------------------------- 두 번 온 훅 · 끔

def test_the_same_hook_twice_writes_once(env):
    """훅 걸이가 겹쳐 같은 훅이 두 번 와도 한 번만 적는다. 같은 말씀을 또 하신 것은 두 번 다 적는다."""
    for _ in range(2):
        words.record_prompt(given("prompt_owner"))
        words.record_answer(given("prompt_ask_post_picked"))
        words.record_answer(given("prompt_ask_post_empty", tool_use_id="toolu_other"))
    assert [r["k"] for r in rows()] == ["prompt", "answer", "no-answer"]
    say("버튼은 오른쪽에 두세요")
    words.record_answer(given("prompt_ask_post_picked", tool_use_id="toolu_again"))
    assert [r["k"] for r in rows()] == ["prompt", "answer", "no-answer", "prompt", "answer"]


def test_other_words_under_the_same_id_are_not_a_repeat(env):
    """번호가 같아도 글이 다르면 겹친 훅이 아니다. 두 말씀을 다 적는다."""
    for text in ("단추를 옮겨 주세요", "글자도 키워 주세요"):
        words.record_prompt(given("prompt_owner", prompt=text))
    assert [r["text"] for r in rows()] == ["단추를 옮겨 주세요", "글자도 키워 주세요"]


def test_without_an_id_nothing_is_taken_for_a_repeat(env):
    """훅이 번호를 안 주면 겹친 것인지 알 수 없다. 말씀을 잃느니 두 번 적는다."""
    for _ in range(2):
        words.record_prompt(given("prompt_owner", prompt_id=None))
        words.record_answer(given("prompt_ask_post_picked", tool_use_id=None))
    assert [r["k"] for r in rows()] == ["prompt", "answer"] * 2


def test_blank_prompts_are_not_words(env):
    for text in ("", "  \n ", None, 5):
        words.record_prompt(given("prompt_owner", prompt=text))
    assert not words.owner_file(SID).exists()


def test_words_are_written_even_when_the_device_is_off(env, monkeypatch):
    """끄더라도 말씀은 적는다. 그때 안 적은 말씀은 되살릴 수 없다. 넣는 글과 되묻는 글만 멈춘다."""
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    words.record_prompt(given("prompt_owner"))
    assert words.record_answer(given("prompt_ask_post_empty")) == ""
    assert [r["k"] for r in rows()] == ["prompt", "no-answer"]
    assert words.inject(given("compact_main")) == "" and log_rows("inject") == []


@pytest.mark.parametrize("variable, gate, want", [
    (None, '{"mode": "log"}', "words judge merge"), (None, '{"mode": "enforce"}', "words judge merge"),
    (None, '{"mode": "off"}', ""), (None, '{"mode": "log", "devices": {"judge": "off", "merge": "log"}}', "words merge"),
    (None, '{"mode": "log", "devices": "이상한 값"}', "words judge merge"), (None, "깨진 파일", "words judge merge"),
    (None, None, "words judge merge"), ("off", '{"mode": "log"}', ""), (" OFF ", '{"mode": "log"}', ""),
    ("on", '{"mode": "off"}', "words judge merge"), ("log", '{"mode": "off"}', "words judge merge"),
    ("enforce", '{"mode": "off"}', "words judge merge"), ("words, judge", '{"mode": "off"}', "words judge"),
    ("모르는 값", '{"mode": "off"}', ""), ("words,오타", '{"mode": "log"}', "words judge merge"), ("", '{"mode": "off"}', "")])
def test_on_and_off(env, monkeypatch, variable, gate, want):
    """환경 변수가 먼저고, 없거나 모르는 값이면 방식 파일을 본다. 방식 파일이 깨졌으면 켠 것으로 본다."""
    if variable is not None:
        monkeypatch.setenv("FOMS_ORDER_GATE", variable)
    if gate is None:
        env.gate.unlink()
    else:
        env.gate.write_text(gate, encoding="utf-8")
    assert " ".join(name for name in keep.DEVICES if keep.on(name)) == want


# ---------------------------------------------------------------- 누구에게 넣나

@pytest.mark.parametrize("name, more, head", [
    ("compact_main", {}, MAIN), ("compact_worker", {}, WORKER), ("agent_start", {}, WORKER),
    ("compact_main", {"agent_type": "reviewer"}, MAIN),            # 일꾼 이름으로 연 총괄 창에는 agent_id 가 없다
    ("compact_worker", {"agent_type": ""}, WORKER), ("compact_worker", {"agent_type": "reviewer"}, None),
    ("compact_worker", {"agent_type": "mockup-judge"}, None), ("agent_start", {"agent_type": "reviewer"}, None),
    ("agent_start", {"agent_type": "mockup-judge"}, None), ("compact_main", {"source": "startup"}, None),
    ("compact_main", {"source": "resume"}, None), ("compact_main", {"source": "clear"}, None),
    ("compact_main", {"hook_event_name": "PreCompact"}, None), ("prompt_owner", {}, None)])
def test_who_gets_the_words(env, name, more, head):
    """압축된 총괄, 막 시작했거나 압축된 고치는 일꾼만 받는다. 저마다 머리글이 다르다."""
    say("단추를 옮겨 주세요")
    out = words.inject(given(name, **more))
    if head is None:
        assert out == "" and log_rows("inject") == []
        return
    assert out.startswith("[사장님 말씀]") and head in out and words.ANSWER_NOTE in out
    assert out.endswith("  단추를 옮겨 주세요")
    assert [(r["who"], r["when"]) for r in log_rows("inject")] == [
        ("main" if head == MAIN else "fixer", "start" if name == "agent_start" else "compact")]


def test_an_empty_ledger_gives_nothing_but_leaves_a_trace(env):
    """말씀이 없으면 머리글만 넣지 않는다. 훅이 돌았다는 것은 0자로 남긴다."""
    assert words.inject(given("compact_main")) == ""
    assert [(r["words"], r["chars"]) for r in log_rows("inject")] == [(0, 0)]


def test_another_window_keeps_its_own_words(env):
    say("이 창의 말씀")
    say("다른 창의 말씀", sid="bbbb2222-0000")
    assert "다른 창의 말씀" not in words.inject(given("compact_main"))
    assert "다른 창의 말씀" in words.inject(given("agent_start", session_id="bbbb2222-0000", agent_id=AGENT))
