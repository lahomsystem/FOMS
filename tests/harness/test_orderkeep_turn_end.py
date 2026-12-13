"""턴 끝 알림 훅(turn_end) 시험 — 설계서 [E2], §7 U11, §7 시험 36(풀어 준 줄은 크게)."""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
from orderkeep import turn_end  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"
SCREENS = ("templates/a.html", "templates/b.html", "static/c.css", "static/d.js")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log) · 1초씩 늘어나는 시계."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst",
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    return tmp_path


def sdir() -> Path:
    return ol.tasks_root() / "_sessions" / SID


def ev(kind: str, **fields) -> dict:
    return ol.append(ol.tasks_root() / CARD / "events.jsonl", kind, "test", **fields)


def make_card(screens: tuple[str, ...] = ()) -> None:
    """창 SID 에 붙은 열린 카드. `screens` 의 화면 파일을 고친 줄을 적는다(넷 넘으면 큰 일)."""
    ev("open", base_commit="abc")
    ev("attached", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    sdir().mkdir(parents=True, exist_ok=True)
    (sdir() / "card").write_text(CARD + "\n", encoding="utf-8")
    for rel in screens:
        ol.append(sdir() / "edits.jsonl", "edit", "test", path=rel, root="C:/DEV/FOMS", tool="Edit",
                  agent_type=None, sha="s1", existed=True, tool_use_id="tu")


def judge_pass(**extra) -> None:
    """판정 일꾼 합격 줄(`new_area`)과 보고 글 사본."""
    vdir = ol.tasks_root() / CARD / "verdicts"
    vdir.mkdir(parents=True, exist_ok=True)
    report = vdir / "ag1.md"
    report.write_text("보고", encoding="utf-8")
    sha = hashlib.sha256(report.read_bytes()).hexdigest()
    ev("new_area", result="pass", agent="ag1", report=sha, **extra)


def stop() -> dict | None:
    return turn_end.handle({"hook_event_name": "Stop", "session_id": SID, "cwd": str(REPO)})


def texts(out: dict) -> tuple[str, object]:
    """(systemMessage, 모델에게 넣는 글 — Stop 에서는 늘 없어야 한다)."""
    return out["systemMessage"], (out.get("hookSpecificOutput") or {}).get("additionalContext")


# ---------------------------------------------------------------- 남은 항목

def test_two_remaining_items_shown_on_screen_only(env):
    """Stop 은 화면 글만 낸다 — additionalContext 를 내면 Claude Code 가 턴을 이어 가 9번 되풀이된다(12-12 U20b)."""
    make_card(SCREENS)
    assert len(tcs.card_state(CARD)["remaining"]) == 2  # 원문 올리기 · 목표 기준 적기
    out = stop()
    system, context = texts(out)
    assert context is None and "hookSpecificOutput" not in out and "decision" not in out
    assert f"작업 카드 {CARD}: 남은 항목 2개" in system


def test_unfinished_judge_counted_at_end(env):
    """판정 일꾼을 부르고 아직 보고를 맡지 않았으면 끝에 "판정 중 N명"(12-12 7판)."""
    make_card(SCREENS)
    state = sdir() / "state.jsonl"
    ol.append(state, "judge_call", "test", tool_use_id="toolu_j1", card=CARD, items=[], tagged=True)
    ol.append(state, "judge_call", "test", tool_use_id="toolu_j2", card=CARD, items=[], tagged=True)
    ol.append(state, "judge_call", "test", tool_use_id="toolu_j3", card=CARD, items=[], tagged=False)
    ol.append(state, "judge_call", "test", tool_use_id="toolu_j4", card="w-other", items=[], tagged=True)
    ol.append(state, "judge_seen", "test", tool_use_id="toolu_j1", agent_id="a1")
    out = stop()
    system, _ = texts(out)
    assert system.endswith(" · 판정 중 1명") and "hookSpecificOutput" not in out and "decision" not in out
    ol.append(state, "judge_seen", "test", tool_use_id="toolu_j2", agent_id="a2")
    assert "판정 중" not in texts(stop())[0]


def test_stop_hook_active_says_nothing(env):
    make_card(SCREENS)
    out = turn_end.handle({"hook_event_name": "Stop", "session_id": SID, "cwd": str(REPO),
                           "stop_hook_active": True})
    assert out is None


def test_zero_remaining_says_closable(env):
    make_card(SCREENS)
    ev("order", pick="1", text="화면을 고쳐라", part="화면을 고쳐라")
    ev("goal", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    ev("allow", item=1, pick="1")  # 사장님 승인으로 목표 기준 항목이 풀림
    assert tcs.card_state(CARD)["remaining"] == []
    assert "남은 항목 없음 — 닫을 수 있습니다" in texts(stop())[0]


def test_light_card_window_returns_none(env):
    make_card(("templates/a.html",))
    assert stop() is None


def test_no_card_window_returns_none(env):
    assert stop() is None


def test_off_mode_returns_none(env, monkeypatch):
    make_card(SCREENS)
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert stop() is None


def test_closed_card_returns_none(env):
    make_card(SCREENS)
    ev("closed", ends={"owner": 0, "edits": 4, "state": 0})
    assert stop() is None


# ---------------------------------------------------------------- 큰 일로 잡힘 · 풀어 준 줄

def test_big_reason_is_shown_only_once(env):
    make_card(SCREENS)
    first = texts(stop())[0]
    assert "큰 일로 잡혔습니다(사유: 화면 파일을 네 개 이상 고침)" in first
    again = texts(stop())[0]
    assert "큰 일로 잡혔습니다" not in again and "남은 항목" in again


def test_unjudged_no_mockup_line_is_loud_and_then_drops(env):
    make_card(SCREENS)
    ev("small", file="templates/x.html", reason="글자 한 줄 고침")
    system, context = texts(stop())
    assert "총괄이 풀어 준 줄" in system and "small templates/x.html" in system
    assert "글자 한 줄 고침" in system and context is None
    judge_pass(file="templates/x.html", what="작은 고침")
    assert "총괄이 풀어 준 줄" not in texts(stop())[0]


def test_no_mockup_reason_is_quoted_even_with_zero_remaining(env):
    make_card(SCREENS)
    ev("no-mockup", reason="시안이 없는 일입니다")
    assert 'no-mockup "시안이 없는 일입니다"' in texts(stop())[0]


def test_released_text_formats_each_kind():
    rows = [{"n": 1, "kind": "no-mockup", "why": "까닭 하나"},
            {"n": 2, "kind": "small", "why": "templates/x.html — 까닭 둘"},
            {"n": 3, "kind": "already", "why": "이미 있음 (증거 a.py)"}]
    text = turn_end.released_text(rows)
    assert text.startswith("총괄이 풀어 준 줄: ")
    assert '`no-mockup "까닭 하나"`' in text
    assert '`small templates/x.html "까닭 둘"`' in text
    assert '`already "이미 있음 (증거 a.py)"`' in text
    assert turn_end.released_text([]) == ""


def test_turn_end_text_does_not_shorten_a_long_released_reason(env):
    """턴 끝 글은 풀어 준 줄의 까닭을 줄이지 않는다 — 줄이는 것은 알림 줄(nudge)뿐이다."""
    make_card(SCREENS)
    ev("no-mockup", reason="가" * 300)
    ev("small", file="templates/" + "d" * 150 + ".html", reason="나" * 300)
    system = texts(stop())[0]
    assert "가" * 300 in system and "나" * 300 in system and "d" * 150 in system and "…" not in system
    assert "가" * 300 in turn_end.released_text(
        [{"n": 1, "kind": "no-mockup", "why": "가" * 300}])


def test_released_parts_cut_a_long_file_name_of_a_small_line():
    """줄이는 길(`why_max`)에서는 작은 고침 줄의 파일 이름도 까닭처럼 줄인다."""
    rows = [{"n": 1, "kind": "small", "why": "templates/" + "d" * 150 + ".html — 까닭"}]
    cut = turn_end.released_parts(rows, 100)[0]
    file = cut.split(" ", 1)[1].rsplit(' "', 1)[0]
    assert len(file) == 100 and file.endswith("…") and cut.endswith('"까닭"`')
    assert "d" * 150 in turn_end.released_parts(rows)[0]


def test_released_parts_flatten_line_breaks_when_cutting():
    """줄이는 길은 줄바꿈 · 겹친 빈칸을 한 칸으로 펴서 알림 줄이 여러 줄로 갈라지지 않게 한다."""
    rows = [{"n": 1, "kind": "no-mockup", "why": "첫째\n둘째   셋째"},
            {"n": 2, "kind": "small", "why": "templates/a\n.html — 넷째\r\n다섯째"}]
    assert turn_end.released_parts(rows, 100) == ['`no-mockup "첫째 둘째 셋째"`',
                                                  '`small templates/a .html "넷째 다섯째"`']


# ---------------------------------------------------------------- 고장은 일을 막지 않는다

def test_broken_state_ledger_is_logged_not_raised(env):
    make_card(SCREENS)
    stop()  # 첫 알림 표시가 state.jsonl 에 적힌다
    path = sdir() / "state.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"n":1', '"n":9'), encoding="utf-8")
    assert stop() is None
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errors and errors[-1]["device"] == "turn_end" and errors[-1]["session"] == SID


def test_bad_session_id_returns_none(env):
    assert turn_end.handle({"hook_event_name": "Stop", "session_id": "../x"}) is None
    assert turn_end.handle({"hook_event_name": "Stop"}) is None


def test_reason_words_say_what_happened_in_plain_words():
    """큰 일 사유 이름은 무엇 때문에 큰 일이 됐는지 알 수 있는 말이어야 한다(영어 이름 · 흐린 말 금지)."""
    words = turn_end.REASON_WORDS
    assert set(words) == {"spec", "planner", "new-screen", "screens", "files", "mockup"}
    assert "시안(목업) 파일을 고쳤" in words["mockup"] and "시안이 걸린" not in " ".join(words.values())
    assert "코드나 화면도 고침" in words["spec"] and "코드나 화면도 고침" in words["planner"]
    assert turn_end.reason_words(["screens", "mockup"]).startswith("화면 파일을 네 개 이상 고침 · 시안(목업)")


EXPECTED_REASON_WORDS = {
    "spec": "설계서나 계획서를 새로 쓰고 코드나 화면도 고침",
    "planner": "큰 계획 일꾼에게 계획을 받고 코드나 화면도 고침",
    "new-screen": "새 화면 파일을 만듦",
    "screens": "화면 파일을 네 개 이상 고침",
    "files": "파일을 열한 개 이상 고침",
    "mockup": "시안(목업) 파일을 고쳤거나, 시안 얘기가 나온 뒤 화면 파일을 고침",
}


def test_reason_words_are_exactly_the_agreed_text_and_card_summary_says_the_same():
    """훅(알림 · 막힘)과 카드 요약이 큰 일 사유를 같은 글로 말한다 — 요약 쪽 글을 옛 글로 되돌리면 깨진다."""
    import task_card_read_summary as summary
    import task_card_state_reasons as tcr
    assert turn_end.REASON_WORDS == EXPECTED_REASON_WORDS
    assert summary.REASON_TEXT == turn_end.REASON_WORDS
    for name, text in EXPECTED_REASON_WORDS.items():
        assert summary.reasons_text({"big": True, "reasons": [name]}) == f"큰 일 사유: {text}"
    # 글의 숫자는 코드의 기준(`> SCREENS_OVER` · `> FILES_OVER`)보다 하나 큰 값에서 시작한다.
    assert (tcr.SCREENS_OVER, tcr.FILES_OVER) == (3, 10)
    assert "네 개 이상" in tcr.REASON_TEXT["screens"] and "열한 개 이상" in tcr.REASON_TEXT["files"]
