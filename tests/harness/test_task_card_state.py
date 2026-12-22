"""카드 상태 계산(task_card_state) 시험 — 설계서 §3.2 · [A] · [C] · [E1] · [I], §7 U2a."""

from __future__ import annotations

import ast
import hashlib
import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
import task_card_state as tcs  # noqa: E402

SID = "aaaa1111-0000"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 뿌리 · 켜는 방식 파일 · 1초씩 늘어나는 시계."""
    root = tmp_path / "tasks"
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst",
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    (tmp_path / "repo").mkdir()
    return tmp_path


class Card:
    """시험용 카드 짓기 — 장부 줄은 모두 `order_ledger.append()` 로 적는다."""

    def __init__(self, env: Path, name: str = "w-1211-aaaa1111", sid: str = SID) -> None:
        self.env, self.name, self.sid = env, name, sid
        self.repo = env / "repo"
        self.ev("open", base_commit="abc")
        self.ev("attached", session=sid, starts={f: self._count(f) + 1 for f in ("owner", "edits", "state")})

    def _path(self, f: str) -> Path:
        return ol.tasks_root() / "_sessions" / self.sid / f"{f}.jsonl"

    def _count(self, f: str) -> int:
        return len(ol.read(self._path(f))) if self._path(f).is_file() else 0

    def ev(self, kind: str, /, **fields) -> dict:
        return ol.append(ol.tasks_root() / self.name / "events.jsonl", kind, "test", **fields)

    def prompt(self, text: str = "계속") -> None:
        ol.append(self._path("owner"), "prompt", "test", prompt_id="p", text=text)

    def edit(self, path: str, existed: bool = True, kind: str = "edit", sha: str = "s1") -> None:
        fields = {"path": path, "root": "C:/DEV/FOMS", "sha": sha, "tool_use_id": "tu"}
        if kind != "shell":
            fields["existed"] = existed
        if kind == "edit":
            fields.update(tool="Edit", agent_type=None)
        if kind == "shell-commit":
            fields["commit"] = "c0ffee"
        ol.append(self._path("edits"), kind, "test", **fields)

    def planner(self) -> None:
        ol.append(self._path("state"), "planner_call", "test", tool_use_id="tp")

    def close(self) -> None:
        self.ev("closed", ends={self.sid: {f: self._count(f) for f in ("owner", "edits", "state")}})

    def verdict(self, item: int, result: str = "pass", kind: str = "verdict", agent: str = "ag1",
                **extra) -> None:
        """판정 일꾼 보고 글 사본을 두고 판정 줄을 적는다([E1] 훅이 하는 것과 같은 모양)."""
        vdir = ol.tasks_root() / self.name / "verdicts"
        vdir.mkdir(parents=True, exist_ok=True)
        report = vdir / f"{agent}.md"
        report.write_text(f"보고 {agent}", encoding="utf-8")
        sha = hashlib.sha256(report.read_bytes()).hexdigest()
        self.ev(kind, item=item, result=result, agent=agent, report=sha, **extra)

    def state(self) -> dict:
        return tcs.card_state(self.name, repo_root=self.repo)

    def reasons(self) -> list[str]:
        return tcs.big_reasons(self.name, repo_root=self.repo)


def _status(state: dict, no: int) -> dict:
    return next(it for it in state["items"] if it["no"] == no)


# ---------------------------------------------------------------- 큰 일 사유 경계

def test_screens_three_no_four_yes(env):
    c = Card(env)
    for i in range(3):
        c.edit(f"static/css/a{i}.css")
    assert "screens" not in c.reasons()
    c.edit("templates/x/b.html")
    assert "screens" in c.reasons()


def test_files_ten_no_eleven_yes(env):
    c = Card(env)
    for i in range(10):
        c.edit(f"foms/m{i}.py")
    c.edit("foms/m0.py")  # 같은 경로는 한 번만
    assert "files" not in c.reasons()
    c.edit("foms/m10.py")
    assert "files" in c.reasons()


def test_weak_shell_lines_not_counted(env):
    c = Card(env)
    for i in range(12):
        c.edit(f"static/w{i}.css", kind="shell")
    assert c.reasons() == []


def test_mockup_word_expires_after_three_prompts(env):
    c = Card(env)
    c.prompt("시안대로 만들어 주세요")
    for _ in range(3):
        c.prompt()
    c.edit("templates/x/a.html")
    assert "mockup" not in c.reasons()


def test_mockup_word_within_window(env):
    c = Card(env)
    c.prompt("목업 보고 해 줘")
    c.prompt()
    c.prompt()
    c.edit("templates/x/a.html")
    assert "mockup" in c.reasons()


@pytest.mark.parametrize("text", ["시안 없이 해 주세요", "목업은 없고 말로만 설명할게요"])
def test_mockup_negated_word_not_counted(env, text):
    c = Card(env)
    c.prompt(text)
    c.edit("templates/x/a.html")
    assert "mockup" not in c.reasons()


def test_mockup_file_stays_until_close_and_not_in_next_card(env):
    c = Card(env)
    c.edit("docs/design/mockups/a.html", existed=False)
    for _ in range(6):
        c.prompt()
    assert "mockup" in c.reasons()
    c.close()
    c2 = Card(env, name="w-1211-aaaa1111-2")
    c2.edit("templates/x/a.html")
    assert "mockup" not in c2.reasons()


def test_new_card_after_close_ignores_old_lines(env):
    c = Card(env)
    for i in range(11):
        c.edit(f"foms/m{i}.py")
    c.planner()
    assert c.reasons() == ["planner", "files"]
    c.close()
    c2 = Card(env, name="w-1211-aaaa1111-2")
    c2.edit("foms/z.py")
    assert c2.reasons() == []


def test_reopened_card_keeps_range(env):
    c = Card(env)
    for i in range(6):
        c.edit(f"foms/m{i}.py")
    c.close()
    c.ev("reopened")
    for i in range(6, 11):
        c.edit(f"foms/m{i}.py")
    assert "files" in c.reasons()


def test_spec_needs_code_edit(env):
    c = Card(env)
    c.edit("docs/specs/2026-12-11-x_SPEC.md", existed=False)
    assert c.reasons() == []
    c.edit("foms/x.py")
    assert c.reasons() == ["spec"]


def test_planner_needs_code_edit(env):
    c = Card(env)
    c.planner()
    c.edit("docs/notes.md")
    assert c.reasons() == []
    c.edit("foms/x.py")
    assert c.reasons() == ["planner"]


def test_partials_are_not_new_screen(env):
    c = Card(env)
    c.edit("templates/partials/a.html", existed=False)
    c.edit("templates/x/_row.html", existed=False)
    assert "new-screen" not in c.reasons()
    c.edit("templates/x/page.html", existed=False)
    assert "new-screen" in c.reasons()


def test_shell_commit_new_screen_counts(env):
    c = Card(env)
    c.edit("templates/x/page.html", existed=False, kind="shell-commit")
    assert "new-screen" in c.reasons()


def test_existed_falls_back_to_pre_line(env):
    c = Card(env)
    ol.append(c._path("state"), "pre", "test", tool_use_id="t9", path="templates/y/new.html",
              existed=False)
    ol.append(c._path("edits"), "edit", "test", path="templates/y/new.html", root="C:/DEV/FOMS",
              tool="Write", agent_type=None, sha="s", tool_use_id="t9")
    assert "new-screen" in c.reasons()


# ---------------------------------------------------------------- 항목 상태

def _big(c: Card) -> None:
    for i in range(11):
        c.edit(f"foms/m{i}.py")


def test_light_card_has_no_remaining(env):
    c = Card(env)
    c.ev("clause", order=1, index=1, text="단추를 남색으로")
    st = c.state()
    assert st["big"] is False and st["remaining"] == []
    assert tcs.remaining_items(c.name, repo_root=c.repo) == []


def test_big_card_without_cover_needs_goal(env):
    c = Card(env)
    _big(c)
    st = c.state()
    names = {it["auto"] for it in st["items"] if it["no"] in st["remaining"]}
    assert names == {"order", "goal"}
    c.ev("goal", criterion="시험 통과", cmd="pytest", **{"for": [1]}, watch=[])
    assert all(it["auto"] != "goal" for it in c.state()["items"] if it["no"] in c.state()["remaining"])


def test_mockup_only_without_screen_edit_needs_only_order(env):
    c = Card(env)
    c.edit("docs/design/mockups/a.html", existed=False)
    st = c.state()
    assert st["reasons"] == ["mockup"]
    assert [it["auto"] for it in st["items"] if it["no"] in st["remaining"]] == ["order"]
    assert tcs.due_auto_items(c.name, repo_root=c.repo) == ["order"]


def test_hand_appended_verdict_not_counted(env):
    c = Card(env)
    _big(c)
    c.ev("clause", order=1, index=1, text="단추를 남색으로")
    c.ev("verdict", item=1, result="pass", evidence="x", agent="fake", report="0" * 64)
    assert _status(c.state(), 1)["status"] == "안 봄"
    c.verdict(1)  # 보고 글 사본과 지문이 맞는 판정은 센다(대조군)
    assert _status(c.state(), 1)["status"] == "합격"


def _cover_card(env, screen_sha_in_report: str) -> Card:
    c = Card(env)
    mock = c.repo / "docs/design/mockups/m.html"
    mock.parent.mkdir(parents=True)
    mock.write_text("<p>시안</p>", encoding="utf-8")
    c.edit("templates/x/a.html", sha="s2")
    c.ev("cover", mockup="docs/design/mockups/m.html", lines="1-9", state="첫 화면", viewport="pc",
         data="", sha=hashlib.sha256(mock.read_bytes()).hexdigest(), anchor="시안")
    report = ol.tasks_root() / c.name / "compare" / "r1" / "report.json"
    report.parent.mkdir(parents=True)
    report.write_text(json.dumps({"code": 0, "screen_shas": {"templates/x/a.html": screen_sha_in_report}}),
                      encoding="utf-8")
    c.ev("compare", report="compare/r1/report.json",
         sha=hashlib.sha256(report.read_bytes()).hexdigest(), cover=1, code=0)
    c.verdict(1)
    return c


def test_cover_report_with_other_fingerprint_is_recheck(env):
    c = _cover_card(env, screen_sha_in_report="s1")
    assert _status(c.state(), 1)["status"] == "다시 확인"


def test_cover_report_with_same_fingerprint_passes(env):
    c = _cover_card(env, screen_sha_in_report="s2")
    assert _status(c.state(), 1)["status"] == "합격"
    (c.repo / "docs/design/mockups/m.html").write_text("<p>바뀐 시안</p>", encoding="utf-8")
    assert _status(c.state(), 1)["status"] == "다시 확인"


def _goal_card(env) -> Card:
    c = Card(env)
    _big(c)
    c.ev("goal", criterion="시험 통과", cmd="pytest", **{"for": [1]}, watch=["tests/test_x.py"])
    return c


def test_watch_file_edit_marks_ruler_changed(env):
    c = _goal_card(env)
    c.verdict(1)
    c.verdict(1, kind="goal_check", agent="ag1", clause=1, target="t", measures="m", counterexample="")
    assert _status(c.state(), 1)["status"] == "합격"
    c.edit("tests/test_x.py", kind="shell")
    it = _status(c.state(), 1)
    assert "잣대가 바뀜" in it["notes"] and it["status"] == "다시 확인"


def test_goal_check_counterexample_fails(env):
    c = _goal_card(env)
    c.verdict(1)
    c.verdict(1, kind="goal_check", agent="ag1", clause=1, target="t", measures="m",
              counterexample="시험만 통과하고 화면은 그대로")
    assert _status(c.state(), 1)["status"] == "불합격"


def test_goal_pass_without_goal_check_fails(env):
    c = _goal_card(env)
    c.verdict(1)
    assert _status(c.state(), 1)["status"] == "불합격"


def test_approved_item(env):
    c = Card(env)
    _big(c)
    c.ev("clause", order=1, index=1, text="단추를 남색으로")
    c.ev("short", item=1, pick="aaaa1111:3")
    assert _status(c.state(), 1)["status"] == "승인됨"
    assert 1 not in c.state()["remaining"]


def test_released_no_mockup_listed(env):
    c = Card(env)
    c.prompt("시안 보고 해 줘")
    c.edit("templates/x/a.html")
    c.ev("no-mockup", reason="시안 얘기는 예전 일")
    rel = tcs.released_lines(c.name, repo_root=c.repo)
    assert [r["kind"] for r in rel] == ["no-mockup"] and "예전 일" in rel[0]["why"]


def test_released_cleared_by_valid_pass(env):
    c = Card(env)
    c.prompt("시안 보고 해 줘")
    c.edit("templates/x/a.html")
    c.ev("check", item="시안 칸 적기", kind="화면", auto="cover")
    c.ev("no-mockup", reason="시안 얘기는 예전 일")
    c.verdict(1)
    st = c.state()
    assert st["released"] == [] and _status(st, 1)["status"] == "합격"


def test_judge_meta_agent_type_rechecked(env):
    c = Card(env)
    c.prompt("시안 보고 해 줘")
    c.edit("templates/x/a.html")
    c.ev("check", item="저장 단추가 동작", kind="화면", auto="")
    c.verdict(1, agent="ag1")
    sub = env / "subagents"
    sub.mkdir()
    assert _status(c.state(), 1)["status"] == "합격"
    # meta.json 이 없으면 따지지 않는다
    assert _status(tcs.card_state(c.name, c.repo, subagents_dir=sub), 1)["status"] == "합격"
    (sub / "agent-ag1.meta.json").write_text('{"agentType": "fixer"}', encoding="utf-8")
    assert _status(tcs.card_state(c.name, c.repo, subagents_dir=sub), 1)["status"] != "합격"
    (sub / "agent-ag1.meta.json").write_text('{"agentType": "mockup-judge"}', encoding="utf-8")
    assert _status(tcs.card_state(c.name, c.repo, subagents_dir=sub), 1)["status"] == "합격"


def test_tamper_and_broken_ledger_make_items(env):
    c = Card(env)
    _big(c)
    c.ev("tamper", file="events.jsonl", why="sed")
    path = c._path("edits")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:3] + lines[4:]), encoding="utf-8")
    st = c.state()
    assert st["broken"] and {"tamper", "broken"} <= set(st["due_auto"])


def test_missing_events_is_broken_with_remaining(env):
    c = Card(env)
    (ol.tasks_root() / c.name / "events.jsonl").unlink()
    st = c.state()
    assert st["status"] == "missing" and st["remaining"]
    with pytest.raises(ol.LedgerError):
        tcs.card_state("no-such-card", repo_root=c.repo)


# ---------------------------------------------------------------- 카드 머리 · 표지

def test_brief_head_has_order_and_rules(env):
    c = Card(env)
    c.ev("order", pick="aaaa1111:1", text="가" * 2500, part=None)
    head = tcs.brief_head(c.name, repo_root=c.repo)
    first, rest = head.split("\n", 1)
    assert first == f"[작업 카드 머리 {c.name}]"
    assert "ORDER.md" in rest and "먼저" in rest and "가" * 2001 not in rest
    assert tcs.KOREAN_RULE in rest and "비교 보고서 경로" in rest


def test_tags_round_trip(env):
    assert tcs.judge_tag("c1", [5, 3]) == "[판정 c1 #3 #5]"
    assert tcs.judge_tag("c1") == "[판정 c1 전부]"
    assert tcs.judge_tag("c1", goals=True) == "[판정 c1 목표]"
    assert chk.find_tags(tcs.ask_tag("c1", [2, 1], "닫기")) == [("c1", "닫기", {1, 2})]
    assert chk.find_tags(tcs.ask_tag("c1", [4])) == [("c1", "", {4})]
    with pytest.raises(ol.LedgerError):
        tcs.ask_tag("c1", [])


def test_module_does_not_import_subprocess():
    tools = REPO / "tools" / "harness"
    for path in [*tools.glob("task_card_state*.py"), tools / "order_ledger.py"]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        assert "subprocess" not in names, path.name


# ---------------------------------------------------------------- 큰 일 표시가 꺼지지 않게(9.1 표 34 · 36)

def _cut_last_line(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")


def test_cut_edits_tail_keeps_big_with_broken_item(env):
    """화면 파일 4개 카드에서 고친 파일 장부 끝 줄을 잘라 3개로 줄여도 큰 일로 남고 "장부가 깨짐"이 남는다."""
    c = Card(env)
    for i in range(4):
        c.edit(f"static/css/a{i}.css")
    _cut_last_line(c._path("edits"))
    st = c.state()
    assert st["reasons"] == [] and st["broken"]
    assert st["big"] is True
    names = {it["auto"] for it in st["items"] if it["no"] in st["remaining"]}
    assert "broken" in names


def test_tamper_row_keeps_big(env):
    c = Card(env)
    c.ev("tamper", file="events.jsonl", why="sed")
    st = c.state()
    assert st["reasons"] == [] and st["big"] is True and st["remaining"]


def test_written_auto_item_keeps_big(env):
    """장부에 자동 항목이 적혔으면 한 번 큰 일이었다는 증거다."""
    c = Card(env)
    c.ev("check", item="목표 기준 적기", kind="자동", auto="goal")
    st = c.state()
    assert st["reasons"] == [] and st["big"] is True and st["remaining"] == [1]


def test_write_auto_items_same_numbers_and_once(env):
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    c.edit("templates/x/a.html")
    before = [(it["no"], it["auto"]) for it in c.state()["items"] if it["virtual"]]
    assert before == [(1, "order"), (2, "cover"), (3, "goal"), (4, "words")]  # 말씀은 늘 가상, 맨 뒤
    rows = tcs.write_auto_items(c.name, "test", repo_root=c.repo)
    assert [r["auto"] for r in rows] == ["order", "cover", "goal"]
    after = [(it["no"], it["auto"], it["virtual"]) for it in c.state()["items"]]
    assert after == [(1, "order", False), (2, "cover", False), (3, "goal", False), (4, "words", True)]
    assert tcs.write_auto_items(c.name, "test", repo_root=c.repo) == []


def test_write_auto_items_skips_broken_and_tamper(env):
    """broken · tamper 는 가상으로만 두고, 깨진 카드 장부엔 조용히 아무것도 안 적는다."""
    c = Card(env)
    _big(c)
    c.ev("tamper", file="events.jsonl", why="sed")
    rows = tcs.write_auto_items(c.name, "test", repo_root=c.repo)
    assert [r["auto"] for r in rows] == ["order", "goal"]
    _cut_last_line(ol.tasks_root() / c.name / "events.jsonl")
    assert tcs.write_auto_items(c.name, "test", repo_root=c.repo) == []
    st = c.state()
    assert {"broken", "tamper"} <= {it["auto"] for it in st["items"] if it["virtual"]}
