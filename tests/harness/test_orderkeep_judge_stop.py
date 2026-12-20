"""판정 일꾼이 끝날 때 보고를 옮겨 적는 훅(judge_stop) 시험 — 설계서 [E1], 12-12 7판(일꾼이 늘 백그라운드).

입력 모양은 실측한 SubagentStop 그대로(`fixtures/orderkeep/judge_stop_background.json`)이고, 보고 글은 꾸민 것이다.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import judge, judge_stop, judge_tamper  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"
AGENT = "a1b2c3d4e5f6a7b8c"
CALL_ID = "toolu_judge_001"


class Clock:
    """시험용 시계. 부를 때마다 `step` 초씩 간다(처음 1초). `hold()` 뒤로는 같은 초에 머문다."""

    def __init__(self) -> None:
        self.at = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
        self.step = 1

    def __call__(self) -> str:
        out = self.at
        self.at += timedelta(seconds=self.step)
        return out.isoformat(timespec="seconds")

    def hold(self) -> None:
        """다음 줄부터 같은 초에 적히게 한다."""
        self.step = 0

    def jump(self, **delta: float) -> None:
        """시계를 앞으로 돌린다(예: minutes=31)."""
        self.at += timedelta(**delta)


@pytest.fixture()
def clock() -> Clock:
    return Clock()


@pytest.fixture()
def env(tmp_path, monkeypatch, clock):
    """임시 장부 · 켜는 방식 파일(log) · 시험용 시계(`clock`) · 항목 셋이 있는 열린 카드."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    monkeypatch.setattr(ol, "now_kst", clock)
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "clause", "t", order=1, index=1, text="버튼은 오른쪽에 둔다")
    ol.append(ev, "clause", "t", order=1, index=2, text="글자는 14px")
    ol.append(ev, "goal", "t", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    sdir().mkdir(parents=True, exist_ok=True)
    (sdir() / "card").write_text(CARD + "\n", encoding="utf-8")
    return tmp_path


def sdir() -> Path:
    return ol.tasks_root() / "_sessions" / SID


def call(tagged=True) -> None:
    """[C] 가 판정 일꾼 호출 앞에서 적는 `judge_call` 줄."""
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID, card=CARD,
              items=[1, 2, 3], tagged=tagged)


def payload(env, agent_type="mockup-judge", meta_type="mockup-judge", shape="background",
            meta=True, **over) -> dict:
    """SubagentStop 입력. 일꾼 기록 옆에 `agent-<id>.meta.json` 을 둔다(실측 자리)."""
    out = json.loads((FIX / "judge_stop_background.json").read_text(encoding="utf-8"))
    sub = env / "proj" / SID / "subagents"
    sub.mkdir(parents=True, exist_ok=True)
    out["transcript_path"] = str(env / "proj" / f"{SID}.jsonl")
    out["agent_transcript_path"] = str(sub / f"agent-{AGENT}.jsonl")
    out["agent_type"] = agent_type
    if meta:
        (sub / f"agent-{AGENT}.meta.json").write_text(json.dumps(
            {"agentType": meta_type, "toolUseId": CALL_ID, "requestShape": shape}), encoding="utf-8")
    out.update(over)
    return out


def events() -> list[dict]:
    return ol.read(ol.tasks_root() / CARD / "events.jsonl")


def judged() -> list[dict]:
    return [r for r in events() if r["k"] in judge.JUDGE_KINDS]


def seen() -> list[dict]:
    path = sdir() / "state.jsonl"
    return [r for r in ol.read(path) if r["k"] == "judge_seen"] if path.is_file() else []


def log_reasons() -> list[str]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    rows = ol.read(path) if path.is_file() else []
    return [x for r in rows if r.get("rule") == "judge-skip" for x in r.get("reasons", [])]


def assert_screen_only(out: dict) -> None:
    """SubagentStop 은 화면 알림만 — decision 이 block 이면 일꾼이 멈추지 않는다."""
    assert set(out) == {"systemMessage"}, out


# ---------------------------------------------------------------- 잘 적히는 길

def test_background_judge_stop_is_written(env):
    call()
    p = payload(env)
    out = judge_stop.handle(p)
    assert_screen_only(out)
    assert "합격 2 · 불합격 1" in out["systemMessage"]
    verdicts = [(r["item"], r["result"], r["agent"]) for r in judged() if r["k"] == "verdict"]
    assert verdicts == [(1, "pass", AGENT), (2, "fail", AGENT), (3, "pass", AGENT)]
    saved = ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.md"
    assert saved.read_bytes() == p["last_assistant_message"].encode("utf-8")
    assert {r["report"] for r in judged()} == {hashlib.sha256(saved.read_bytes()).hexdigest()}
    assert [(r["tool_use_id"], r["agent_id"]) for r in seen()] == [(CALL_ID, AGENT)]
    assert log_reasons() == []


def test_post_tool_use_after_stop_says_written(env):
    """앞에서 부른 일꾼이 Stop 에서 이미 적혔으면, 뒤따르는 PostToolUse 는 다시 적지 않고 적었다고만 알린다."""
    call()
    judge_stop.handle(payload(env))
    before = len(events())
    post = json.loads((FIX / "judge_bypass.json").read_text(encoding="utf-8"))
    out = judge.handle(post)
    assert len(events()) == before
    assert "옮겨 적었습니다" in out["hookSpecificOutput"]["additionalContext"]


# ---------------------------------------------------------------- 짝 없는 Stop · 두 번째 Stop

def test_unpaired_stop_is_silent(env):
    """압축 요약기처럼 짝(judge_call) 없는 Stop 은 아무것도 적지 않는다."""
    assert judge_stop.handle(payload(env, agent_type="", meta=False)) is None
    call()
    assert judge_stop.handle(payload(env, agent_type="", meta=False)) is None  # meta.json 이 없다
    assert judged() == [] and seen() == [] and log_reasons() == []
    assert not (ol.tasks_root() / "_log" / "gate_log.jsonl").exists()


def test_second_stop_not_written_even_if_first_was_dropped(env):
    """첫 Stop 이 judge-json 이 없어 버려져도, 다시 깨운 두 번째 Stop 은 적지 않는다."""
    call()
    out = judge_stop.handle(payload(env, last_assistant_message="합격입니다."))
    assert_screen_only(out)
    assert judged() == []
    out = judge_stop.handle(payload(env))  # 이번에는 멀쩡한 보고
    assert_screen_only(out)
    assert judged() == []
    assert not (ol.tasks_root() / CARD / "verdicts").exists()
    assert judge.MSG_SECOND in log_reasons()[-1]
    assert len(seen()) == 1


# ---------------------------------------------------------------- 적지 않는 조건

def test_edit_during_judging_not_written(env):
    call()
    ol.append(sdir() / "edits.jsonl", "edit", "t", path="templates/a.html", root="C:/DEV/FOMS", tool="Edit",
              agent_type=None, sha="s1", existed=True, tool_use_id="tu")
    out = judge_stop.handle(payload(env))
    assert_screen_only(out)
    assert judged() == []
    assert judge.MSG_CHANGED in log_reasons()[0]
    assert "다시 불러 주세요" in out["systemMessage"]


def test_claim_during_judging_not_written(env):
    call()
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "no-mockup", "t", reason="시안 없음")
    judge_stop.handle(payload(env))
    assert judged() == []
    assert judge.CLAIM_WORDS["no-mockup"] in log_reasons()[0]


def test_edit_before_call_is_fine(env):
    ol.append(sdir() / "edits.jsonl", "edit", "t", path="templates/a.html", root="C:/DEV/FOMS", tool="Edit",
              agent_type=None, sha="s1", existed=True, tool_use_id="tu")
    call()
    judge_stop.handle(payload(env))
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3


@pytest.mark.parametrize("meta_type,agent_type", [("fixer", "mockup-judge"), ("mockup-judge", "fixer")])
def test_other_agent_type_not_written(env, meta_type, agent_type):
    call()
    out = judge_stop.handle(payload(env, agent_type=agent_type, meta_type=meta_type))
    assert_screen_only(out)
    assert judged() == []
    assert "fixer" in log_reasons()[0]


def test_untagged_call_not_written(env):
    call(tagged=False)
    judge_stop.handle(payload(env))
    assert judged() == []
    assert "표지 한 줄이 아니었습니다" in log_reasons()[0]


def test_closed_card_not_written(env):
    call()
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "closed", "t", ends={"owner": 1, "edits": 1, "state": 1})
    out = judge_stop.handle(payload(env))
    assert_screen_only(out)
    assert judged() == []
    assert "닫혔습니다" in log_reasons()[0]


def test_empty_last_message_not_written(env):
    call()
    out = judge_stop.handle(payload(env, last_assistant_message=""))
    assert_screen_only(out)
    assert judged() == []
    assert "보고 글이 비어" in log_reasons()[0]


def test_empty_message_of_foreground_judge_is_left_to_post_tool_use(env):
    """앞에서 부른 일꾼은 Stop 의 마지막 말이 비어도 조용히 넘기고(표시도 안 남김), PostToolUse 가 적는다."""
    call()
    assert judge_stop.handle(payload(env, shape="foreground", last_assistant_message="")) is None
    assert log_reasons() == [] and seen() == []
    post = json.loads((FIX / "judge_auto.json").read_text(encoding="utf-8"))
    judge.handle(post)
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3
    assert len(seen()) == 1


def test_foreground_judge_with_message_is_left_to_post_tool_use(env):
    """[8] 앞에서 부른 일꾼은 마지막 말이 있어도 Stop 이 아무것도 안 하고 PostToolUse 에 맡긴다."""
    call()
    assert judge_stop.handle(payload(env, shape="foreground")) is None
    assert judged() == [] and seen() == [] and log_reasons() == []
    judge.handle(json.loads((FIX / "judge_bypass.json").read_text(encoding="utf-8")))
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3


def test_off_mode_or_bad_ids_are_silent(env, monkeypatch):
    call()
    assert judge_stop.handle(payload(env, agent_id="../x")) is None
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert judge_stop.handle(payload(env)) is None
    assert judged() == [] and seen() == []


# ---------------------------------------------------------------- 작업 폴더 지문(tree_print) — 백그라운드 길

def _tree_repo(env, monkeypatch, main: bool = False) -> Path:
    """지문을 켜고, 이 창이 혼자 쓰는 작업 폴더 하나(git init)를 만든다.

    `main` 이면 그 폴더를 메인으로 적고, 부를 때 메인에서 일하던 창(`tree_main_mode="solo"`)으로 적는다.
    """
    import subprocess

    from orderkeep import tree_print

    monkeypatch.delenv(tree_print.SWITCH_ENV, raising=False)
    repo = env / "wrepo"
    repo.mkdir()
    (repo / "a.py").write_text("X = 1\n", encoding="utf-8")
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, check=True,
                       capture_output=True)
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID, card=CARD, items=[1, 2, 3],
              tagged=True, tree=tree_print.measure([str(repo)], "brief", SID),
              **({"tree_main": str(repo), "tree_main_mode": "solo"} if main else {}))
    return repo


def test_background_stop_dropped_when_tree_changed(env, monkeypatch):
    """백그라운드 일꾼이 끝날 때(SubagentStop)도 부를 때 적은 지문과 견줘, 셸 고침이 있으면 버린다."""
    repo = _tree_repo(env, monkeypatch)
    (repo / "a.py").write_text("X = 22\n", encoding="utf-8")  # 훅을 거치지 않은 고침
    out = judge_stop.handle(payload(env))
    assert_screen_only(out)
    assert judged() == []
    assert "판정하는 동안 작업 폴더의 파일이 바뀌었습니다" in log_reasons()[0] and str(repo) in log_reasons()[0]
    assert "다른 창에서 고쳤을 수도" not in log_reasons()[0]  # 메인 칸이 없는 줄이면 덧붙이지 않는다


def test_background_stop_keeps_main_mode(env, monkeypatch):
    """백그라운드 길도 부를 때 적은 `tree_main_mode` 를 쓴다 — 메인 창이면 겹치지 않는 메인 고침에도 버린다."""
    repo = _tree_repo(env, monkeypatch, main=True)
    (repo / "a.py").write_text("X = 22\n", encoding="utf-8")  # 이 카드 고침과 겹치지 않는 메인 고침
    judge_stop.handle(payload(env))
    assert judged() == [] and "판정하는 동안 메인 폴더의 파일이 바뀌었습니다" in log_reasons()[0]
    assert "다른 창에서 고쳤을 수도 있으니" in log_reasons()[0]


def test_background_stop_written_when_tree_same(env, monkeypatch):
    _tree_repo(env, monkeypatch)
    judge_stop.handle(payload(env))
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3


def test_second_report_is_dropped_before_measuring(env, monkeypatch):
    """이미 적힌 일꾼의 보고는 지문을 다시 뜨지 않고 두 번째 보고로 버린다(`_check_first` 가 먼저)."""
    repo = _tree_repo(env, monkeypatch)
    p = payload(env)
    judge_stop.handle(p)
    (repo / "a.py").write_text("X = 3\n", encoding="utf-8")
    call_row = [r for r in ol.read(sdir() / "state.jsonl") if r["k"] == "judge_call"][-1]
    with pytest.raises(judge.Skip) as caught:
        judge.record(CARD, AGENT, p["last_assistant_message"], call_row, SID)
    assert str(caught.value) == judge.MSG_SECOND


# ---------------------------------------------------------------- 총괄에게 넘기는 글(nudge) — 백그라운드 길

TAIL_MAIN = "다른 창에서 고쳤을 수도 있으니, 그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요"


def test_long_tree_drop_reaches_lead_with_last_sentence(env, monkeypatch):
    """파일 여럿이 바뀐 메인 버림 글이 길어도, 총괄에게 가는 글에서 마지막 문장(다른 창 말)은 잘리지 않는다."""
    from orderkeep import nudge

    repo = _tree_repo(env, monkeypatch, main=True)
    for i in range(4):
        (repo / f"{'아주_긴_파일_이름_' * 4}{i}.py").write_text("Y = 1\n", encoding="utf-8")
    out = judge_stop.handle(payload(env))
    reason = log_reasons()[0]
    assert out["systemMessage"].endswith(f"{TAIL_MAIN}.")  # 지문 버림 화면 글에는 표지 · judge-json 꼬리가 없다
    assert len(reason) > nudge.SKIP_REASON_MAX and reason.endswith(TAIL_MAIN)
    (text, _mark), = nudge.judge_skip_lines(SID, set())
    shown = text.split(f"카드 {CARD} — ", 1)[1].split(". 판정이 필요하면", 1)[0].removesuffix(".")
    assert "다시 부르세요" not in text  # 까닭 글이 이미 다시 부르라고 하니 꼬리를 또 붙이지 않는다
    assert shown.endswith(f"… {TAIL_MAIN}") and len(shown) <= nudge.SKIP_REASON_MAX


def test_empty_report_reaches_lead(env):
    """매긴 항목이 하나도 없는 보고 — 화면 글만으로는 총괄이 모르므로 버림 줄과 같은 길로 한 번 알린다."""
    call()
    p = payload(env)
    msg = p["last_assistant_message"]
    head = msg[:msg.index("```judge-json")]
    body = {"card": CARD, "verdicts": [], "goal_checks": [], "new_areas": [], "outside_cover": [],
            "unclear_words": [], "notes": []}
    p["last_assistant_message"] = head + "```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"
    out = judge_stop.handle(p)
    assert out["systemMessage"] == judge.MSG_EMPTY.format(card=CARD)
    assert log_reasons() == [judge.MSG_NOTHING]
    from orderkeep import nudge

    (text, _mark), = nudge.judge_skip_lines(SID, set())
    assert f"카드 {CARD} — {judge.MSG_NOTHING}" in text


def _empty_report(env) -> dict:
    p = payload(env)
    msg = p["last_assistant_message"]
    body = {"card": CARD, "verdicts": [], "goal_checks": [], "new_areas": [], "outside_cover": [],
            "unclear_words": [], "notes": []}
    p["last_assistant_message"] = msg[:msg.index("```judge-json")] + "```judge-json\n" + json.dumps(
        body, ensure_ascii=False) + "\n```\n"
    return p


def test_empty_report_leaves_no_report_file_and_next_report_is_written(env):
    """판정 줄이 0개인 보고는 보고 글 파일을 남기지 않고, 같은 일꾼이 다시 보고하면 그때 적힌다.
    줄이 1개 이상인 보고가 적힌 뒤의 세 번째 보고는 여전히 두 번째 보고로 버려진다."""
    call()
    first = judge_stop.handle(_empty_report(env))
    assert first["systemMessage"] == judge.MSG_EMPTY.format(card=CARD)
    assert not (ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.md").exists()
    assert not [r for r in judged() if r["k"] == "verdict"]
    again = judge_stop.handle(payload(env))
    assert "옮겨 적었습니다" in again["systemMessage"]
    assert (ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.md").is_file()
    assert [(r["item"], r["result"]) for r in judged() if r["k"] == "verdict"] == [(1, "pass"), (2, "fail"), (3, "pass")]
    third = judge_stop.handle(payload(env))
    assert judge.MSG_SECOND in third["systemMessage"]
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3


def test_report_after_empty_report_clears_marker_and_lead_hears_the_written_result(env):
    """0줄 보고 → 같은 일꾼의 3줄 보고: `.empty` 가 지워지고, 총괄 알림은 낡은 '적지 않았습니다'가 아니라
    실제로 적은 결과다. 네 번째 보고는 두 번째 보고로 막힌다."""
    from orderkeep import nudge

    call()
    marker = ol.tasks_root() / CARD / "verdicts" / f"{AGENT}.empty"
    judge_stop.handle(_empty_report(env))
    assert marker.is_file()
    again = judge_stop.handle(payload(env))
    assert "옮겨 적었습니다 — 합격 2 · 불합격 1" in again["systemMessage"]
    assert not marker.exists() and (marker.parent / f"{AGENT}.md").is_file()
    (text, _mark), = nudge.judge_skip_lines(SID, set())
    assert text.startswith("앞선 보고에 옮겨 적을 것이 없었던 판정 일꾼이 다시 보고했습니다. "
                           f"판정 보고를 카드 {CARD} 에 옮겨 적었습니다 — 합격 2 · 불합격 1")
    assert "적지 않았습니다" not in text and "다시 부르세요" not in text
    fourth = judge_stop.handle(payload(env))
    assert judge.MSG_SECOND in fourth["systemMessage"]
    assert len([r for r in judged() if r["k"] == "verdict"]) == 3
    assert judge.MSG_SECOND in log_reasons()[-1]


def test_blank_message_text_is_plain_and_ends_by_asking_again(env):
    """보고 글이 빈 까닭 글은 앞말과 이어 읽어도 같은 말이 겹치지 않는 한 문장이고, "이번에는"으로 경우를 한정해
    다시 불러 달라는 말로 끝나며 영어 낱말이 없다. 화면 글과 총괄에게 가는 글 둘 다 실제 알림 전체로 본다(검토 11차 6)."""
    from orderkeep import nudge

    msg = judge_stop.MSG_BLANK
    call()
    screen = judge_stop.handle(payload(env, last_assistant_message=""))["systemMessage"]
    (lead, _mark), = nudge.judge_skip_lines(SID, set())
    assert screen == f"판정 보고를 카드 {CARD} 에 옮겨 적지 않았습니다 — {msg}."
    assert lead == f"판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다: 카드 {CARD} — {msg}."
    for full in (screen, lead):
        assert full.count("옮겨 적지") == 1 and "적지 못했습니다" not in full
        assert full.count("백그라운드") == 1 and full.count("판정 일꾼의 보고") <= 1
        assert full.endswith("이번에는 끝날 때까지 기다리는 방식으로 표지 한 줄만 써서 다시 불러 주세요.")
        assert "백그라운드로 불러도" not in full  # "주세요"로 끝나 꼬리 안내가 붙지 않는다
    assert not any(w in msg for w in ("auto", "tagged"))


def test_light_card_reason_has_no_call_again_tail_on_either_channel(env, monkeypatch):
    """가벼운 카드 창은 다시 불러도 판정이 적히지 않으니 화면 글에도 총괄에게 가는 글에도 다시 부르라는 꼬리가 없다."""
    from orderkeep import nudge

    assert judge_stop.MSG_LIGHT.endswith(nudge.NO_RETRY_END)
    monkeypatch.setattr(judge_stop, "_light_kind", lambda *_a: judge_stop.judge.LIGHT)
    screen = judge_stop.handle(payload(env))["systemMessage"]
    (lead, _mark), = nudge.judge_skip_lines(SID, set())
    assert screen == f"판정 보고를 카드 {CARD} 에 옮겨 적지 않았습니다 — {judge_stop.MSG_LIGHT}."
    assert lead == f"판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다: 카드 {CARD} — {judge_stop.MSG_LIGHT}."
    assert "다시 부르" not in lead and "다시 불러" not in screen and "judge-json" not in screen


def test_other_skip_reasons_keep_the_call_again_tail(env):
    """가벼운 카드가 아닌 까닭에는 다시 부르라는 꼬리가 화면 글과 총괄에게 가는 글 둘 다에 그대로 붙는다."""
    from orderkeep import nudge

    screen = judge_stop._skip(SID, CARD, judge.MSG_NOTHING)["systemMessage"]
    (lead, _mark), = nudge.judge_skip_lines(SID, set())
    assert "judge-json 덩어리가 있어야 합니다" in screen
    assert lead.endswith("판정 일꾼을 다시 부르세요.")


def test_empty_report_screen_text_survives_skip_log_failure(env, monkeypatch):
    """0줄 보고의 버림 줄을 못 써도(장부 쓰기 실패) 화면 글은 그대로 나가고 고장 줄만 남는다(검토 7차 E)."""
    call()

    def _broken(*_a, **_k):
        raise OSError("장부 쓰기 실패")

    monkeypatch.setattr(judge, "log_skip", _broken)
    out = judge_stop.handle(_empty_report(env))
    assert out["systemMessage"] == judge.MSG_EMPTY.format(card=CARD)
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert any("판정 줄이 없다는 기록을 남기지 못했습니다" in r["err"] and "OSError" in r["err"] for r in errors)


def test_virtual_tamper_item_under_all_call_is_written_and_closes(env):
    """12-13 실제 창: '전부'로 부른 판정에 가상 항목(셸이 장부를 건드림, #4)의 판정이 섞여도 나머지는 적는다.
    12-13 사장님 결정("닫는 길 만들기") 뒤로는 #4(부를 때 적은 tamper_no)도 '전부'에 들어 합격이 적히고 닫힌다.
    호출에 없던 항목 · 번호가 밀린 항목을 빼는 길은 `test_orderkeep_judge_tamper.py` 가 따로 본다."""
    import task_card_state as tcs

    ol.append(ol.tasks_root() / CARD / "events.jsonl", "tamper", "t", file="_log/x.jsonl", why="장부 파일이 없어졌습니다")
    fields = judge_tamper.call_fields(CARD, env / "repo")
    assert fields["tamper_no"] == 4
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID, card=CARD, items=[], tagged=True, **fields)
    p = payload(env)
    msg = p["last_assistant_message"]
    head, _, rest = msg.partition("```judge-json\n")
    body = json.loads(rest.rsplit("```", 1)[0])
    body["verdicts"].append({"item": 4, "result": "pass", "evidence": "", "quote": ""})
    p["last_assistant_message"] = head + "```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"
    out = judge_stop.handle(p)
    assert sorted(r["item"] for r in judged() if r["k"] == "verdict") == [1, 2, 3, 4]
    state = tcs.card_state(CARD, repo_root=env / "repo")
    assert next(it for it in state["items"] if it["no"] == 4)["status"] == "합격"
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    assert not [r for r in (ol.read(path) if path.is_file() else []) if r.get("rule") == "judge-dropped"]
    assert "없던 항목" not in out["systemMessage"] and "합격 3 · 불합격 1" in out["systemMessage"]
