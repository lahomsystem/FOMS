"""판정 옮겨 적기 훅(judge) 시험 — 설계서 [E1] · §6.3 실측 5 · 6 · 9 · 14 · 16, §7 U10."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
from orderkeep import judge  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"
AGENT = "a1b2c3d4e5f6a7b8c"
CALL_ID = "toolu_judge_001"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log) · 항목 셋(조각 둘, 목표 기준 하나)이 있는 카드."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    (tmp_path / "repo").mkdir()
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "clause", "t", order=1, index=1, text="버튼은 오른쪽에 둔다")
    ol.append(ev, "clause", "t", order=1, index=2, text="글자는 14px")
    ol.append(ev, "goal", "t", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    sdir = ol.tasks_root() / "_sessions" / SID
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "card").write_text(CARD + "\n", encoding="utf-8")
    return tmp_path


def call(items=(1, 2, 3), tagged=True, tool_use_id=CALL_ID):
    """[C] 가 적는 `judge_call` 줄."""
    ol.append(ol.tasks_root() / "_sessions" / SID / "state.jsonl", "judge_call", "t",
              tool_use_id=tool_use_id, card=CARD, items=list(items), tagged=tagged)


def fixture(name: str) -> dict:
    return json.loads((FIX / f"judge_{name}.json").read_text(encoding="utf-8"))


def events() -> list[dict]:
    return ol.read(ol.tasks_root() / CARD / "events.jsonl")


def judged(kind: str | None = None) -> list[dict]:
    return [r for r in events() if r["k"] in (kind,) or (kind is None and r["k"] in judge.JUDGE_KINDS)]


def report_of(payload: dict) -> str:
    resp = payload["tool_response"]
    return resp["handbackReport"]["text"] if "handbackReport" in resp else resp["content"][0]["text"]


def edit_report(payload: dict, fn) -> dict:
    """보고 글 끝 judge-json 을 `fn` 으로 고친 입력 사본."""
    out = copy.deepcopy(payload)
    text = report_of(out)
    head, _, rest = text.partition("```judge-json\n")
    body = json.loads(rest.rsplit("```", 1)[0])
    fn(body)
    new = head + "```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"
    resp = out["tool_response"]
    if "handbackReport" in resp:
        resp["handbackReport"]["text"] = new
    else:
        resp["content"][0]["text"] = new
    return out


def status_of(no: int) -> str:
    state = tcs.card_state(CARD, repo_root=ol.tasks_root().parent / "repo")
    return next(it for it in state["items"] if it["no"] == no)["status"]


def log_reasons() -> list[str]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    rows = ol.read(path) if path.is_file() else []
    return [x for r in rows if r.get("rule") == "judge-skip" for x in r.get("reasons", [])]


# ---------------------------------------------------------------- 잘 적히는 길

@pytest.mark.parametrize("shape", ["bypass", "auto"])
def test_report_is_copied_to_card(env, shape):
    call()
    out = judge.handle(fixture(shape))
    assert "합격 2 · 불합격 1" in out["hookSpecificOutput"]["additionalContext"]
    rows = judged("verdict")
    assert [(r["item"], r["result"], r["agent"]) for r in rows] == [
        (1, "pass", AGENT), (2, "fail", AGENT), (3, "pass", AGENT)]
    saved = ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.md"
    assert saved.read_bytes() == report_of(fixture(shape)).encode("utf-8")
    assert {r["report"] for r in judged()} == {hashlib.sha256(saved.read_bytes()).hexdigest()}
    assert [r["item"] for r in judged("goal_check")] == [3]
    assert (status_of(1), status_of(2), status_of(3)) == ("합격", "불합격", "합격")


def test_auto_reads_handback_text_not_content(env):
    """auto 의 `content` 는 안내문뿐이다. 보고는 handbackReport.text 에서 읽는다."""
    call()
    payload = fixture("auto")
    assert "judge-json" not in payload["tool_response"]["content"][0]["text"]
    assert judge.handle(payload) is not None
    assert len(judged("verdict")) == 3


def test_bypass_reads_content(env):
    call()
    payload = fixture("bypass")
    assert "handbackReport" not in payload["tool_response"]
    judge.handle(payload)
    assert len(judged("verdict")) == 3


# ---------------------------------------------------------------- 짝 맞추기

def test_pairing_uses_tool_use_id_not_handback_id(env, monkeypatch):
    """auto 의 handbackReport.toolUseId 는 다른 값이다. 그 값으로 적은 judge_call 은 짝이 아니다.

    호출 줄은 큰 일 카드에서만 적히므로 큰 일 카드로 둔다 — 가벼운 카드면 '가벼운 카드' 글이 먼저 나온다."""
    monkeypatch.setattr(tcs, "is_big", lambda *a, **k: True)
    payload = fixture("auto")
    handback_id = payload["tool_response"]["handbackReport"]["toolUseId"]
    assert handback_id != payload["tool_use_id"]
    call(tool_use_id=handback_id)
    out = judge.handle(payload)
    assert judged() == []
    assert "어느 판정 호출의 것인지" in out["hookSpecificOutput"]["additionalContext"]


def test_tagged_false_not_counted(env):
    call(tagged=False)
    out = judge.handle(fixture("bypass"))
    assert judged() == []
    assert not (ol.tasks_root() / CARD / "verdicts").exists()
    assert "표지 한 줄이 아니었습니다" in log_reasons()[0]
    assert out["hookSpecificOutput"]["additionalContext"]


def test_async_launched_not_written_and_not_logged(env):
    """백그라운드 호출은 정상 길이다 — 여기서 적지도 버림으로 남기지도 않고, 끝날 때 적힌다고만 알린다."""
    call()
    out = judge.handle(fixture("background"))
    assert judged() == []
    assert log_reasons() == []
    assert "일꾼이 끝날 때 카드에 적힙니다" in out["hookSpecificOutput"]["additionalContext"]


def test_async_launched_untagged_is_silent(env):
    call(tagged=False)
    assert judge.handle(fixture("background")) is None
    assert log_reasons() == []


def test_other_agent_type_not_written(env):
    call()
    payload = fixture("bypass")
    payload["tool_response"]["agentType"] = "reviewer"
    judge.handle(payload)
    assert judged() == []
    assert "reviewer" in log_reasons()[0]


def test_meta_json_agent_type_checked(env, tmp_path):
    call()
    payload = fixture("bypass")
    payload["transcript_path"] = str(tmp_path / "proj" / f"{SID}.jsonl")
    meta = tmp_path / "proj" / SID / "subagents" / f"agent-{AGENT}.meta.json"
    meta.parent.mkdir(parents=True)
    meta.write_text(json.dumps({"agentType": "fixer", "toolUseId": CALL_ID}), encoding="utf-8")
    judge.handle(payload)
    assert judged() == []
    assert "일꾼 기록에 적힌 종류" in log_reasons()[0]


def test_second_report_same_agent_not_written(env):
    """같은 일꾼의 두 번째 보고는 적지 않고, 이미 적힌 첫 보고로 알린다(일꾼이 끝날 때 적힌 경우와 같은 길)."""
    call()
    judge.handle(fixture("bypass"))
    before = len(events())
    out = judge.handle(fixture("auto"))
    assert len(events()) == before
    assert "옮겨 적었습니다 — 합격 2 · 불합격 1" in out["hookSpecificOutput"]["additionalContext"]


def dropped_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return [r for r in ol.read(path) if r.get("rule") == "judge-dropped"] if path.is_file() else []


def test_item_not_in_judge_call_dropped_rest_written(env):
    """부르지 않은 항목(#3)의 판정 · 목표 확인 줄만 빼고 나머지는 적는다. 뺀 번호는 gate_log 와 알림에 남는다(12-13)."""
    call(items=(1, 2))  # 3 은 부른 적이 없다
    out = judge.handle(fixture("bypass"))
    assert [(r["item"], r["result"]) for r in judged("verdict")] == [(1, "pass"), (2, "fail")]
    assert judged("goal_check") == []  # 목표 확인도 #3 줄이라 뺀다
    assert status_of(3) == "안 봄"  # 판정 일꾼이 맡지 않은 항목은 합격이든 불합격이든 적지 않는다
    assert log_reasons() == []
    (row,) = dropped_rows()
    assert (row["items"], row["agent"], row["card"]) == ([3], AGENT, CARD)
    text = out["hookSpecificOutput"]["additionalContext"]
    assert "합격 1 · 불합격 1" in text and "없던 항목(#3)" in text and row["reasons"][0] in text


def test_unknown_item_number_dropped_rest_written(env):
    """'전부'로 불렀어도 카드에 없는 번호(#9)는 합격으로 와도 적지 않고, 나머지 셋은 적는다."""
    call(items=())  # 전부
    payload = edit_report(fixture("bypass"), lambda b: b["verdicts"].append(
        {"item": 9, "result": "pass", "evidence": "", "quote": ""}))
    judge.handle(payload)
    assert [r["item"] for r in judged("verdict")] == [1, 2, 3]
    assert [r["items"] for r in dropped_rows()] == [[9]]


def test_only_foreign_items_writes_nothing_but_logs_drop(env):
    call(items=(1,))
    payload = edit_report(fixture("bypass"), lambda b: (b.update(goal_checks=[]), b.update(
        verdicts=[v for v in b["verdicts"] if v["item"] != 1])))
    out = judge.handle(payload)
    assert judged() == []
    assert [r["items"] for r in dropped_rows()] == [[2, 3]]
    assert "없던 항목(#2, #3)" in out["hookSpecificOutput"]["additionalContext"]


def test_not_judge_call_is_silent(env):
    """판정 일꾼이 아닌 호출은 아무것도 적지도 알리지도 않는다."""
    payload = fixture("bypass")
    payload["tool_response"]["agentType"] = "fixer"
    assert judge.handle(payload) is None
    assert log_reasons() == []


def test_no_card_or_off_or_other_tool_is_silent(env, monkeypatch):
    call()
    other = fixture("bypass")
    other["tool_name"] = "Bash"
    assert judge.handle(other) is None
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert judge.handle(fixture("bypass")) is None
    monkeypatch.delenv("FOMS_ORDER_GATE")
    (ol.tasks_root() / "_sessions" / SID / "card").write_text("", encoding="utf-8")
    assert judge.handle(fixture("bypass")) is None
    assert judged() == []


def test_closed_card_is_not_current_card(env):
    call()
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "closed", "t",
              ends={"owner": 1, "edits": 1, "state": 1})
    assert judge._window_card(SID) is None
    assert judge.handle(fixture("bypass")) is None
    assert judged() == []

# ---------------------------------------------------------------- 보고 모양

def test_card_name_must_match(env):
    call()
    judge.handle(edit_report(fixture("bypass"), lambda b: b.update(card="w-other")))
    assert judged() == []
    assert "카드" in log_reasons()[0]


def test_missing_or_broken_block_not_written(env):
    call()
    payload = fixture("bypass")
    payload["tool_response"]["content"][0]["text"] = "합격입니다."
    judge.handle(payload)
    payload["tool_response"]["content"][0]["text"] = "```judge-json\n{안 읽힘\n```"
    judge.handle(payload)
    assert judged() == []
    assert len(log_reasons()) == 2


def test_result_must_be_pass_or_fail(env):
    call()
    judge.handle(edit_report(fixture("bypass"),
                             lambda b: b["verdicts"][0].update(result="maybe")))
    assert judged() == []


def test_last_block_wins(env):
    """보고 앞쪽에 인용한 틀이 있어도 맨 끝 덩어리를 읽는다."""
    call()
    payload = fixture("bypass")
    text = payload["tool_response"]["content"][0]["text"]
    payload["tool_response"]["content"][0]["text"] = '```judge-json\n{"card": "x"}\n```\n' + text
    judge.handle(payload)
    assert len(judged("verdict")) == 3


# ---------------------------------------------------------------- 목표 기준 · 새 영역

def test_goal_counterexample_makes_fail(env):
    call()
    payload = edit_report(fixture("bypass"), lambda b: b["goal_checks"][0].update(
        counterexample="빈 칸을 모두 가려도 합격이 나온다"))
    judge.handle(payload)
    goal = [r for r in judged("verdict") if r["item"] == 3]
    assert [r["result"] for r in goal] == ["fail"]
    assert status_of(3) == "불합격"
    assert status_of(1) == "합격"


def test_goal_without_goal_check_row_is_fail(env):
    call()
    judge.handle(edit_report(fixture("bypass"), lambda b: b.update(goal_checks=[])))
    assert [r["result"] for r in judged("verdict") if r["item"] == 3] == ["fail"]


def test_goal_check_result_fail_is_fail(env):
    call()
    judge.handle(edit_report(fixture("bypass"), lambda b: b["goal_checks"][0].update(result="fail")))
    assert [r["result"] for r in judged("verdict") if r["item"] == 3] == ["fail"]


def test_new_area_fail_adds_failing_check_item(env):
    call()
    area = {"file": "templates/orders/detail.html", "what": "새 탭 '메모'", "result": "fail"}
    judge.handle(edit_report(fixture("bypass"), lambda b: b.update(new_areas=[area])))
    assert [(r["file"], r["result"]) for r in judged("new_area")] == [(area["file"], "fail")]
    checks = [r for r in events() if r["k"] == "check"]
    assert [r["item"] for r in checks] == ["새 탭 · 새 영역: templates/orders/detail.html"]
    state = tcs.card_state(CARD, repo_root=ol.tasks_root().parent / "repo")
    item = next(it for it in state["items"] if it["text"] == checks[0]["item"])
    assert item["status"] == "불합격"


def test_new_area_pass_adds_no_check_item(env):
    call()
    area = {"file": "templates/orders/detail.html", "what": "작은 칸", "result": "pass"}
    judge.handle(edit_report(fixture("bypass"), lambda b: b.update(new_areas=[area])))
    assert [r for r in events() if r["k"] == "check"] == []
    assert [r["result"] for r in judged("new_area")] == ["pass"]


def test_written_rows_pass_reread_validation(env):
    """적은 줄이 읽을 때 유효 조건(보고 글 사본 + 지문)을 통과한다. 손으로 고친 글 사본은 빠진다."""
    call()
    judge.handle(fixture("bypass"))
    data = tcs.load_card(CARD, repo_root=ol.tasks_root().parent / "repo")
    from task_card_state_items import valid_judge_rows
    assert len(valid_judge_rows(data)) == 4
    saved = ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.md"
    saved.write_bytes(saved.read_bytes() + b"x")
    assert valid_judge_rows(data) == []


def test_output_is_post_tool_use_context(env):
    """SubagentStop 이 아니라 PostToolUse 의 additionalContext 로 알린다."""
    call()
    out = judge.handle(fixture("auto"))
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"


# ---------------------------------------------------------------- 0줄 보고 뒤 다시 보고(앞에서 부른 길)

def _empty_post() -> dict:
    return edit_report(fixture("bypass"), lambda b: b.update(verdicts=[], goal_checks=[], new_areas=[]))


def _marker():
    return ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.empty"


def test_post_tool_use_report_after_empty_report_is_written_and_marker_removed(env):
    """판정 줄 0개 보고 뒤 같은 일꾼이 다시 보고하면 적고, `.empty` 는 지우고, 세 번째는 두 번째 보고로 버린다.
    `_record` 가 `take_report` 에 카드를 넘기지 않으면 첫 단계에서 두 번째 보고로 버려져 이 시험이 깨진다."""
    call()
    first = judge.handle(_empty_post())
    assert judge.MSG_EMPTY.format(card=CARD) in first["hookSpecificOutput"]["additionalContext"]
    assert _marker().is_file() and judged() == []
    again = judge.handle(fixture("bypass"))
    assert "옮겨 적었습니다 — 합격 2 · 불합격 1" in again["hookSpecificOutput"]["additionalContext"]
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3
    assert not _marker().exists() and (_marker().parent / f"{AGENT}.md").is_file()
    third = judge.handle(fixture("bypass"))
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3
    assert "옮겨 적었습니다" in third["hookSpecificOutput"]["additionalContext"]  # 이미 적힌 첫 보고로 알린다


def test_take_report_gets_card_from_post_tool_use_route(env, monkeypatch):
    """PostToolUse 길이 `take_report` 에 카드 이름을 넘긴다(넘기지 않으면 `.empty` 예외가 죽는다)."""
    call()
    seen_args = []
    real = judge.take_report

    def spy(sid, tool_use_id, agent, card=""):
        seen_args.append(card)
        return real(sid, tool_use_id, agent, card)

    monkeypatch.setattr(judge, "take_report", spy)
    judge.handle(fixture("bypass"))
    assert seen_args == [CARD]


def test_report_after_send_is_dropped_even_with_empty_marker(env):
    """`.empty` 가 있어도 덧말(`judge_sent`)을 받은 일꾼의 보고는 버린다 — `.empty` 는 두 번째 보고만 풀어 준다."""
    call()
    judge.handle(_empty_post())
    assert _marker().is_file()
    ol.append(ol.tasks_root() / "_sessions" / SID / "state.jsonl", "judge_sent", "t", agent_id=AGENT,
              tool_use_id="toolu_send")
    judge.handle(fixture("bypass"))
    assert judged() == [] and _marker().is_file()
    assert judge.MSG_SENT in log_reasons()[-1]
