"""가상 항목 "셸이 장부를 건드림"(`tamper`)을 판정으로 닫는 길 시험 — 설계서 [E1] 조건 5, 12-13 사장님 결정.

장부가 온전할 때만 합격이 적힘 · 합격 뒤 새 `tamper` 줄이면 다시 열림 · "장부가 깨짐"은 여전히 빠짐 ·
호출에 없던 번호는 여전히 빠짐 · 번호와 범위는 부를 때(`judge_call` 의 `tamper_no` · `tamper_upto`) 정해짐 ·
진짜 장부를 건드린 줄이 있으면 판정으로 닫지 않음 · 뒤 길에서 뺀 줄을 nudge 가 알림을 본다.
장치 · 도우미는 `test_orderkeep_judge_stop.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

import json

import pytest
from test_orderkeep_judge_stop import (  # noqa: F401 — env · clock 은 pytest 장치
    CALL_ID,
    CARD,
    FIX,
    SID,
    clock,
    env,
    judged,
    payload,
    sdir,
)

import order_ledger as ol
import task_card_state as tcs
from orderkeep import brief, judge, judge_stop, judge_tamper, nudge, turn_end
from orderkeep.judge_tamper import Refused
from task_card_state_load import sha256_file


def events_path():
    """카드 장부 경로 — 장치가 tasks 뿌리를 바꾼 뒤에 센다."""
    return ol.tasks_root() / CARD / "events.jsonl"


def add_tamper(file: str = "_log/x.jsonl") -> dict:
    return ol.append(events_path(), "tamper", "t", file=file, why="장부 파일이 없어졌습니다")


def judge_call(items: list[int], old: bool = False) -> dict:
    """[C] 가 적는 `judge_call` 줄 — 부를 때의 tamper 번호 · 범위는 훅과 같은 함수로 잰다. `old` 면 그 칸 없는 옛 줄."""
    fields = {} if old else judge_tamper.call_fields(CARD, ol.tasks_root().parent / "repo")
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID, card=CARD, items=items,
              tagged=True, **fields)
    return fields


def _with(text: str, extra: list[dict], checks: list[dict] | None = None) -> str:
    head, _, rest = text.partition("```judge-json\n")
    body = json.loads(rest.rsplit("```", 1)[0])
    body["verdicts"] += extra
    body["goal_checks"] += checks or []
    return head + "```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"


def report(env, extra: list[dict], checks: list[dict] | None = None) -> dict:
    """꾸민 보고(#1 합격 · #2 불합격 · #3 합격)에 판정 줄 `extra` · 목표 확인 줄 `checks` 를 더한 SubagentStop 입력."""
    p = payload(env)
    p["last_assistant_message"] = _with(p["last_assistant_message"], extra, checks)
    return p


def post_report(extra: list[dict]) -> dict:
    """앞 길(PostToolUse) 입력 — 같은 꾸민 보고에 판정 줄 `extra` 를 더한다."""
    post = json.loads((FIX / "judge_bypass.json").read_text(encoding="utf-8"))
    post["tool_response"]["content"][0]["text"] = _with(post["tool_response"]["content"][0]["text"], extra)
    return post


def verdict(no: int, result: str = "pass") -> dict:
    return {"item": no, "result": result, "evidence": "order_ledger.py verify → 장부가 온전합니다",
            "quote": "_log/x.jsonl 은 장부가 아님"}


def raw(kind: str, agent: str = "rawjudge01", **fields) -> dict:
    """훅을 거치지 않고 판정 줄을 직접 적는다(읽는 쪽 시험용) — 보고 글 사본과 지문은 맞춘다."""
    path = ol.tasks_root() / CARD / "verdicts" / f"{agent}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"보고 {agent}", encoding="utf-8")
    return ol.append(events_path(), kind, "t", agent=agent, report=sha256_file(path), **fields)


def state(env) -> dict:
    return tcs.card_state(CARD, repo_root=env / "repo")


def status(env, no: int) -> tuple[str, str]:
    it = next(it for it in state(env)["items"] if it["no"] == no)
    return it["auto"] or it["kind"], it["status"]


def verdict_items(**match) -> list[int]:
    return sorted(r["item"] for r in judged() if r["k"] == "verdict" and all(r.get(k) == v for k, v in match.items()))


def dropped_items() -> list[list[int]]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return [r["items"] for r in (ol.read(path) if path.is_file() else []) if r.get("rule") == "judge-dropped"]


def break_window_ledger() -> None:
    """카드에 붙은 창의 장부(owner.jsonl)를 깨뜨린다 — 끝 표시(.head)만 지운다. 카드 장부(events)는 온전하다."""
    owner = sdir() / "owner.jsonl"
    ol.append(owner, "prompt", "t", prompt_id="p1", text="셋 다 고치고 돌려 보기")
    ol.head_path(owner).unlink()


# ---------------------------------------------------------------- 부를 때 적는 칸

def test_judge_call_records_tamper_number_and_range(env):
    t = add_tamper()
    assert judge_call([]) == {"tamper_no": 4, "tamper_upto": t["n"], "last_no": 3}
    row = [r for r in ol.read(sdir() / "state.jsonl") if r["k"] == "judge_call"][-1]
    assert (row["tamper_no"], row["tamper_upto"]) == (4, t["n"])


def test_no_tamper_rows_means_no_call_fields(env):
    assert judge_tamper.call_fields(CARD, env / "repo").keys() == {"last_no"}


def test_brief_writes_tamper_fields_and_survives_read_failure(env, monkeypatch):
    """[C] 의 진짜 길 — 표지가 맞는 판정 호출이면 `judge_call` 에 두 칸이 붙고, 못 재면 칸 없이 적는다."""
    t = add_tamper()
    pre = json.loads((FIX / "agent_pre_judge.json").read_text(encoding="utf-8"))
    pre.update(session_id=SID, tool_use_id=CALL_ID)
    pre["tool_input"]["prompt"] = tcs.judge_tag(CARD)
    brief._judge_call(pre, SID, CARD)
    monkeypatch.setattr(judge_tamper, "load_card", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    brief._judge_call(pre, SID, CARD)
    rows = [r for r in ol.read(sdir() / "state.jsonl") if r["k"] == "judge_call"]
    assert (rows[0].get("tamper_no"), rows[0].get("tamper_upto")) == (4, t["n"])
    assert "tamper_no" not in rows[1] and rows[1]["tagged"] is True
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert any("'셸이 장부를 건드림' 번호를 재지 못함" in r["err"] for r in errors)


# ---------------------------------------------------------------- 닫힘

def test_tamper_pass_is_written_and_closes(env):
    t = add_tamper()
    judge_call([1, 2, 3, 4])
    out = judge_stop.handle(report(env, [verdict(4)]))
    row = next(r for r in judged() if r["k"] == "verdict" and r["item"] == 4)
    assert (row["auto"], row["upto"], row["result"]) == ("tamper", t["n"], "pass")
    assert status(env, 4) == ("tamper", "합격")
    assert 4 not in state(env)["remaining"] and state(env)["big"]
    assert "합격 3 · 불합격 1" in out["systemMessage"] and dropped_items() == []


def test_tamper_pass_on_front_path_is_written(env):
    """앞 길(PostToolUse)도 같은 함수로 적는다 — 판정 줄에 `auto` · `upto` 가 붙고 항목이 닫힌다."""
    t = add_tamper()
    judge_call([])
    out = judge.handle(post_report([verdict(4)]))
    row = next(r for r in judged() if r["k"] == "verdict" and r["item"] == 4)
    assert (row["auto"], row["upto"]) == ("tamper", t["n"])
    assert status(env, 4) == ("tamper", "합격") and "옮겨 적었습니다" in out["hookSpecificOutput"]["additionalContext"]


def test_tamper_fail_is_written_and_stays_open(env):
    add_tamper()
    judge_call([4])
    judge_stop.handle(report(env, [verdict(4, "fail")]))
    assert status(env, 4) == ("tamper", "불합격") and 4 in state(env)["remaining"]


def test_new_tamper_after_pass_reopens(env):
    add_tamper()
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    assert status(env, 4) == ("tamper", "합격")
    add_tamper("_sessions/x/edits.jsonl")
    assert status(env, 4) == ("tamper", "안 봄") and 4 in state(env)["remaining"]


def test_tamper_row_during_judging_is_not_covered(env):
    """판정하는 동안 생긴 `tamper` 줄은 합격이 덮지 못한다 — `upto` 는 적을 때가 아니라 부를 때의 마지막 줄이다."""
    t = add_tamper()
    judge_call([])
    add_tamper("_log/y.jsonl")
    judge_stop.handle(report(env, [verdict(4)]))
    row = next(r for r in judged() if r["k"] == "verdict" and r["item"] == 4)
    assert row["upto"] == t["n"]
    assert status(env, 4) == ("tamper", "안 봄") and 4 in state(env)["remaining"]


def test_pass_then_fail_reopens(env):
    """마지막 판정 줄이 이긴다 — 합격 뒤에 불합격이 오면 항목은 다시 열린다."""
    t = add_tamper()
    raw("verdict", agent="rawjudge01", item=4, result="pass", auto="tamper", upto=t["n"])
    assert status(env, 4) == ("tamper", "합격")
    raw("verdict", agent="rawjudge02", item=4, result="fail", auto="tamper", upto=t["n"])
    assert status(env, 4) == ("tamper", "불합격") and 4 in state(env)["remaining"]


def test_tamper_verdict_does_not_stick_to_later_item(env):
    """합격 뒤 완료 항목이 하나 늘어 가상 항목 번호가 밀려도, 그 판정은 새 항목(#4)이 아니라 가상 항목(#5)에 붙는다."""
    add_tamper()
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    ol.append(events_path(), "clause", "t", order=1, index=3, text="단추를 누르면 저장한다")
    assert status(env, 4) == ("clause", "안 봄")
    assert status(env, 5) == ("tamper", "합격")


def test_tamper_verdict_does_not_count_for_goal_item(env):
    """목표 기준(#3)과 번호가 같은 tamper 판정 줄은 목표 기준의 판정이 아니다."""
    raw("verdict", item=3, result="pass", auto="tamper", upto=0)
    assert status(env, 3) == ("goal", "안 봄")


def test_tamper_pass_does_not_release_claim_on_same_number(env):
    """'이미 있다' 주장이 기댄 번호(#4)에 tamper 합격이 적혀도 그 주장은 풀리지 않는다."""
    add_tamper()
    ol.append(events_path(), "already", "t", claim="저장 단추는 이미 있다", evidence="templates/a.html:3", **{"for": [4]})
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    assert status(env, 4) == ("tamper", "합격")
    assert [r["kind"] for r in state(env)["released"]] == ["already"]


# ---------------------------------------------------------------- 부른 뒤 번호가 바뀜

@pytest.mark.parametrize("items", [[], [1, 2, 3, 4]])
@pytest.mark.parametrize("result", ["pass", "fail"])
def test_number_taken_after_call_is_dropped(env, items, result):
    """부를 때 tamper 가 #4 였는데 그 뒤 완료 항목이 늘어 #4 가 장부 항목이 됐다 — 그 번호의 판정은 어디에도 적지 않는다."""
    add_tamper()
    judge_call(items)
    ol.append(events_path(), "clause", "t", order=1, index=3, text="단추를 누르면 저장한다")
    out = judge_stop.handle(report(env, [verdict(4, result)]))
    assert verdict_items() == [1, 2, 3] and dropped_items() == [[4]]
    assert status(env, 4) == ("clause", "안 봄") and status(env, 5) == ("tamper", "안 봄")
    assert "다른 항목" in out["systemMessage"] and "없던 항목" not in out["systemMessage"]


def test_goal_check_on_tamper_number_is_dropped(env):
    """목표 확인 줄(`goal_checks`)은 tamper 번호에 적지 않는다 — '전부' 호출이어도 빼고 알린다."""
    add_tamper()
    judge_call([])
    check = {"item": 4, "clause": 1, "target": "x", "measures": "y", "counterexample": "", "result": "pass"}
    judge_stop.handle(report(env, [], [check]))
    assert [r["item"] for r in judged() if r["k"] == "goal_check"] == [3]
    assert dropped_items() == [[4]]


# ---------------------------------------------------------------- 적지 않음

def test_broken_ledger_refuses_tamper_pass(env):
    """창 장부가 깨졌으면 tamper 는 #4, "장부가 깨짐"은 그 뒤 #5 다(장부가 고쳐져도 tamper 번호가 안 밀리게).
    #4 합격은 적지 않고 까닭을 알린다."""
    add_tamper()
    break_window_ledger()
    judge_call([1, 2, 3, 4, 5])
    out = judge_stop.handle(report(env, [verdict(4), verdict(5)]))
    assert verdict_items() == [1, 2, 3]
    assert status(env, 4) == ("tamper", "안 봄") and status(env, 5) == ("broken", "안 봄")
    assert "장부가 온전하지 않아" in out["systemMessage"] and "(#4)" in out["systemMessage"]
    assert "task_card_read.py status" in out["systemMessage"]
    assert "없던 항목(#5)" in out["systemMessage"] and dropped_items() == [[4, 5]]


def test_card_folder_ledger_broken_refuses_tamper_pass(env):
    """카드 폴더의 다른 장부(labels)가 깨져도 합격을 적지 않는다 — 상태 계산이 보지 않는 장부라 훅이 따로 잰다."""
    add_tamper()
    labels = ol.tasks_root() / CARD / "labels.jsonl"
    ol.append(labels, "label", "t", name="x")
    ol.head_path(labels).unlink()
    judge_call([])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3] and "장부가 온전하지 않아" in out["systemMessage"]


def test_broken_ledger_still_writes_tamper_fail(env):
    """불합격은 장부가 깨져도 적는다. 장부가 깨진 동안 상태는 '안 봄'으로 열려 있다."""
    add_tamper()
    break_window_ledger()
    judge_call([4])
    judge_stop.handle(report(env, [verdict(4, "fail")]))
    assert verdict_items(auto="tamper") == [4]
    assert status(env, 4) == ("tamper", "안 봄") and 4 in state(env)["remaining"]


def test_broken_item_is_never_closed_by_verdict(env):
    """"장부가 깨짐"은 판정 줄이 붙어도 닫히지 않는다(장부가 온전해져야 빠진다)."""
    break_window_ledger()
    raw("verdict", item=4, result="pass")
    assert status(env, 4) == ("broken", "안 봄")


@pytest.mark.parametrize("files", [["_sessions/x/edits.jsonl"], ["_log/x.jsonl", f"{CARD}/events.jsonl"],
                                   ["notes/a.jsonl"]])
def test_real_ledger_touched_refuses_pass(env, files):
    """`tamper` 줄이 진짜 장부(이름 표에 있거나 끝 표시가 있는 .jsonl)를 하나라도 가리키면 판정으로 닫지 않는다."""
    head = ol.head_path(ol.tasks_root() / "notes" / "a.jsonl")  # 이름 표에 없어도 끝 표시가 있으면 장부다
    head.parent.mkdir(parents=True, exist_ok=True)
    head.write_text("{}", encoding="utf-8")
    for f in files:
        add_tamper(f)
    judge_call([])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3] and dropped_items() == [[4]]
    assert "진짜 장부나 비교 보고서를 건드린 줄이 있어" in out["systemMessage"] and "사람이 직접 확인" in out["systemMessage"]
    assert status(env, 4) == ("tamper", "안 봄")


def test_real_ledger_touched_still_writes_fail(env):
    add_tamper("_sessions/x/edits.jsonl")
    judge_call([])
    judge_stop.handle(report(env, [verdict(4, "fail")]))
    assert verdict_items(auto="tamper") == [4] and status(env, 4) == ("tamper", "불합격")


def test_unreadable_ledger_says_so(env, monkeypatch):
    """적기 전에 장부를 못 읽으면 합격을 적지 않고 '장부를 읽지 못해'라고 알린다(호출에 없던 항목이 아니다)."""
    add_tamper()
    judge_call([])
    monkeypatch.setattr(judge_tamper, "load_card", lambda *a, **k: (_ for _ in ()).throw(OSError("잠김")))
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3]
    assert "장부를 읽지 못해" in out["systemMessage"] and "없던 항목" not in out["systemMessage"]


def test_card_without_tamper_is_not_read_again(env, monkeypatch):
    """`judge_call` 에 tamper 번호가 없으면 판정을 적을 때 카드를 다시 읽지 않는다."""
    judge_call([])
    monkeypatch.setattr(judge_tamper, "load_card", lambda *a, **k: (_ for _ in ()).throw(AssertionError("읽음")))
    judge_stop.handle(report(env, []))
    assert verdict_items() == [1, 2, 3]


def test_old_call_without_fields_drops_tamper_verdict(env):
    """두 칸이 없는 옛 `judge_call` 이면 tamper 판정은 적지 않는다(호출에 없던 항목처럼 뺀다)."""
    add_tamper()
    judge_call([], old=True)
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3] and dropped_items() == [[4]]
    assert "없던 항목(#4)" in out["systemMessage"]


def test_tamper_number_not_in_call_is_dropped(env):
    add_tamper()
    judge_call([1, 2, 3])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3]
    assert status(env, 4) == ("tamper", "안 봄") and dropped_items() == [[4]]
    assert "없던 항목(#4)" in out["systemMessage"]


def test_no_tamper_rows_means_no_virtual_number(env):
    """tamper 줄이 없으면 가상 항목도 없다 — '전부'라도 #4 판정은 호출에 없던 항목으로 빠진다."""
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == [1, 2, 3]
    assert dropped_items() == [[4]]


# ---------------------------------------------------------------- 알림

def test_background_refusal_reaches_lead_once(env):
    """뒤 길(SubagentStop)에서 합격을 적지 않았으면 nudge 가 다음 턴에 총괄에게 한 번 알린다."""
    add_tamper("_sessions/x/edits.jsonl")
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    (text, mark), = nudge.judge_skip_lines(SID, set())
    assert "옮겨 적었지만 알려 드릴 것이 있습니다" in text and "진짜 장부나 비교 보고서를 건드린 줄이 있어" in text and CARD in text
    mark()
    seen = {str(r.get("what")) for r in turn_end.notified_rows(SID)}
    assert nudge.judge_skip_lines(SID, seen) == []


def test_front_path_refusal_is_told_directly_not_by_nudge(env):
    """앞 길은 알림 글에 바로 실린다 — nudge 가 같은 말을 또 하지 않는다."""
    add_tamper("_sessions/x/edits.jsonl")
    judge_call([])
    out = judge.handle(post_report([verdict(4)]))
    assert "진짜 장부나 비교 보고서를 건드린 줄이 있어" in out["hookSpecificOutput"]["additionalContext"]
    assert nudge.judge_skip_lines(SID, set()) == []


def test_drop_note_splits_refused(env):
    note = judge.drop_note([4, Refused(5)])
    assert "없던 항목(#4)" in note and "항목(#5)의 합격은 적지 않았습니다" in note
    assert judge.drop_note([Refused(5)]).startswith("장부가 온전하지 않아")
    assert judge.drop_note([Refused(6, "unread")]).startswith("장부를 읽지 못해")
    assert "번호(#7)" in judge.drop_note([Refused(7, "moved")])
    assert judge.drop_note([]) == ""
    assert "order_ledger.py verify <카드>" in judge.drop_note([Refused(5)])  # 장부 이름 표 밖(labels 등)도 이걸로 본다
    assert "사장님 승인(줄여서 하기)" in judge.drop_note([Refused(8, "ledger")])  # 다음에 할 일까지 알린다


# ---------------------------------------------------------------- 12-13 재검토 더함

def gate_tamper(file: str, card: str = CARD) -> dict:
    """카드 장부를 못 써서 `_log/gate_log.jsonl` 로 간 `tamper` 줄(`edits_bash.watch_ledgers`)."""
    return ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", "t", session=SID, card=card, file=file,
                     why="장부 파일이 없어졌습니다")


@pytest.mark.parametrize("card, refused", [(CARD, True), ("w-1211-other000", False)])
def test_gate_log_real_ledger_tamper_refuses_pass(env, card, refused):
    """카드 장부가 깨진 동안 gate_log 로 간 이 카드의 진짜 장부 tamper 줄도 합격을 막는다(다른 카드 줄은 상관없다)."""
    add_tamper()
    gate_tamper("_sessions/x/edits.jsonl", card)
    judge_call([])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert ("진짜 장부나 비교 보고서를 건드린 줄이 있어" in out["systemMessage"]) is refused
    assert status(env, 4) == ("tamper", "안 봄" if refused else "합격")


def test_compare_report_tamper_refuses_pass(env):
    """비교 보고서(`<카드>/compare/…/report.json`)를 건드린 줄도 판정으로 닫지 않는다."""
    add_tamper(f"{CARD}/compare/20261213-0900-1/report.json")
    judge_call([])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert "진짜 장부나 비교 보고서를 건드린 줄이 있어" in out["systemMessage"]
    assert verdict_items(auto="tamper") == [] and status(env, 4) == ("tamper", "안 봄")


def test_real_ledger_row_after_call_does_not_refuse_but_reopens(env):
    """부른 뒤 생긴 진짜 장부 줄은 `upto` 밖이라 합격을 막지 않는다 — 대신 항목은 열린 채 남고 알림에 까닭이 붙는다."""
    t = add_tamper()
    judge_call([])
    add_tamper("_sessions/x/edits.jsonl")
    out = judge_stop.handle(report(env, [verdict(4)]))
    row = next(r for r in judged() if r["k"] == "verdict" and r["item"] == 4)
    assert row["result"] == "pass" and row["upto"] == t["n"]
    assert "진짜 장부나 비교 보고서" not in out["systemMessage"]
    assert "판정하는 사이" in out["systemMessage"] and "열린 채 남았습니다" in out["systemMessage"]
    assert status(env, 4) == ("tamper", "안 봄") and dropped_items() == [[]]
    (text, _), = nudge.judge_skip_lines(SID, set())
    assert "옮겨 적었지만 알려 드릴 것이 있습니다" in text and "판정하는 사이" in text


def test_background_refusal_only_is_one_true_line(env):
    """뒤 길에서 한 줄도 못 적고 빼기만 했으면 알림은 한 줄 — '옮겨 적지 않았다'고 맞게 말한다."""
    add_tamper("_sessions/x/edits.jsonl")
    judge_call([4])
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items() == []
    assert "옮겨 적지 않았습니다" in out["systemMessage"] and "하나도 없어" not in out["systemMessage"]
    (text, _), = nudge.judge_skip_lines(SID, set())
    assert text.startswith("판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다") and "진짜 장부나 비교 보고서" in text
    assert "빼고 적었습니다" not in text and "하나도 없어" not in text


def test_gate_log_only_tamper_opens_item_and_refuses_pass(env):
    """두 번에 나눠 되감아 카드 장부엔 흔적이 없고 gate_log 에만 진짜 장부 줄이 남아도 항목이 열리고 판정으로 닫히지 않는다."""
    gate_tamper(f"{CARD}/events.jsonl")
    assert judge_call([]) == {"tamper_no": 4, "tamper_upto": 0, "last_no": 3}
    out = judge_stop.handle(report(env, [verdict(4)]))
    assert verdict_items(auto="tamper") == [] and status(env, 4) == ("tamper", "안 봄")
    assert "사람이 장부를 직접 확인한 뒤, 사장님 승인(줄여서 하기)을 받으면 이 항목을 빼고 카드를 닫을 수 있습니다" in (
        out["systemMessage"])


def test_gate_log_only_record_file_closes_then_later_gate_row_reopens(env):
    """gate_log 쪽 줄이 기록 파일만 가리키면 합격으로 닫히고, 그 뒤 gate_log 에 새 줄이 생기면 다시 열린다."""
    gate_tamper("_log/x.jsonl")
    judge_call([])
    judge_stop.handle(report(env, [verdict(4)]))
    assert status(env, 4) == ("tamper", "합격")
    gate_tamper("_log/x.jsonl")
    assert status(env, 4) == ("tamper", "안 봄") and 4 in state(env)["remaining"]


def test_item_created_after_call_is_not_judged():
    """부른 뒤 생긴 지시가 가상 항목의 번호를 이어받아도, 판정 일꾼이 본 적 없는 지시라 판정을 적지 않는다."""
    from orderkeep import judge_plan

    rows = [{"k": "clause", "n": n, "order": 1, "index": n, "text": f"지시 {n}"} for n in (1, 2)]
    body = {"verdicts": [verdict(1), verdict(2)]}

    def judged(call: dict) -> tuple[list[int], list[int]]:
        dropped: list[int] = []
        plan = judge_plan._plan(body, rows, call, dropped)
        return [f["item"] for k, f in plan if k == "verdict"], dropped

    assert judged({"items": ["#1", "#2"], "last_no": 1}) == ([1], [2])
    assert judged({"items": [], "last_no": 1}) == ([1], [2])
    assert judged({"items": ["#1", "#2"]}) == ([1, 2], [])  # 칸이 없는 옛 줄은 예전 그대로
