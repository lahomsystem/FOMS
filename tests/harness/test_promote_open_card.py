"""운영 올리기 앞 열린 카드 점검 시험 — 설계서 [E3] 운영 올리기 · [A3] sync_commits, §7 U13.

가짜 입력만 쓴다: 임시 git 저장소 · 임시 장부 뿌리 · 가짜 sync_commits. 원격 명령은 돌리지 않는다.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import promote_open_card as poc  # noqa: E402
import promote_own_to_production as pop  # noqa: E402
import session_commit_ledger as scl  # noqa: E402
import task_card_state as tcs  # noqa: E402
from task_card_state_load import sha256_file  # noqa: E402

SID = "aaaa1111-0000"
OTHER = "bbbb2222-0000"
NAME = "w-1211-aaaa1111"
BIG_FILES = [f"static/css/a{i}.css" for i in range(4)]  # 화면 파일 4개 = 큰 일 사유 screens
NOON = "2026-12-11T12:00:00+09:00"
EARLY = "2026-12-11T08:00:00+09:00"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.setattr(ol, "now_kst", lambda: "2026-12-11T09:00:00+09:00")
    calls: list[str] = []
    monkeypatch.setattr(poc.oc, "sync_commits", lambda r, s: calls.append(s) or [])
    return type("Env", (), {"tmp": tmp_path, "calls": calls, "mp": monkeypatch})()


def make_commit(tmp_path: Path, files: list[str], when: str = NOON) -> tuple[str, str]:
    """임시 저장소에 커밋 하나를 만들고 (저장소 뿌리, 전체 sha) 를 돌려준다. 이 창의 원장에도 올린다."""
    repo = tmp_path / "repo"
    if not repo.exists():
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for rel in files:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(f"{when}{len(list(repo.rglob('*')))}\n", encoding="utf-8")
    sub = {**os.environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when}
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "c"],
                   cwd=repo, check=True, env=sub)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    scl.append_commit(str(repo), SID, sha)
    return str(repo), sha


class Card:
    def __init__(self, name: str = NAME, sid: str = SID) -> None:
        self.name, self.sid = name, sid
        self.ev("open", base_commit="abc")
        self.ev("attached", session=sid, starts={"owner": 1, "edits": 1, "state": 1})
        d = ol.tasks_root() / "_sessions" / sid
        d.mkdir(parents=True, exist_ok=True)
        (d / "card").write_text(name + "\n", encoding="utf-8")

    def ev(self, kind: str, /, **fields) -> dict:
        return ol.append(ol.tasks_root() / self.name / "events.jsonl", kind, "test", **fields)

    def events(self) -> list[dict]:
        return ol.read(ol.tasks_root() / self.name / "events.jsonl")

    def _win(self, f: str) -> Path:
        return ol.tasks_root() / "_sessions" / self.sid / f"{f}.jsonl"

    def commits(self, root: str, sha: str, files: list[str]) -> None:
        for rel in files:
            ol.append(self._win("edits"), "shell-commit", "test", path=rel, root=root, sha="s", commit=sha,
                      existed=True, tool_use_id="x")

    def edits(self, files: list[str]) -> None:
        for rel in files:
            ol.append(self._win("edits"), "edit", "test", path=rel, root="C:/DEV/FOMS", sha="s", tool_use_id="x",
                      existed=True, tool="Edit", agent_type=None)

    def fail(self, agent: str = "judge01") -> int:
        """원문 조각 하나를 더하고 불합격 판정을 붙인다(보고 글 사본과 지문까지). 그 항목 번호를 돌려준다."""
        self.ev("clause", order=1, index=1, text="단추 색을 시안대로")
        no = sum(1 for r in self.events() if r["k"] in ("cover", "clause", "goal", "check"))
        report = ol.tasks_root() / self.name / "verdicts" / f"{agent}.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("## 판정 보고\n불합격\n", encoding="utf-8")
        self.ev("verdict", item=no, result="fail", evidence="a.html:1", quote="원문", agent=agent,
                report=sha256_file(report))
        return no

    def remaining(self, root: str) -> list[int]:
        return tcs.card_state(tcs.load_card(self.name, Path(root)), Path(root))["remaining"]

    def ask(self, tag: str, picked: str = "올려 주세요") -> str:
        ol.append(self._win("owner"), "ask", "test", tool_use_id="t1", qs=[{"q": f"올릴까요? {tag}"}], tag=tag)
        row = ol.append(self._win("owner"), "answer", "test", tool_use_id="t1", q=0, picked=picked)
        return f"{self.sid[:8]}:{row['n']}"

    def prompt(self, text: str) -> str:
        row = ol.append(self._win("owner"), "prompt", "test", prompt_id="p", text=text)
        return f"{self.sid[:8]}:{row['n']}"


def gate_rows() -> list[dict]:
    p = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(p) if p.is_file() else []


def big_card_with_commit(env, when: str = NOON, failed: bool = True):
    """큰 카드 + 올릴 커밋. `failed` 면 불합격 판정이 난 항목도 하나 붙인다(막는 까닭은 불합격뿐이다)."""
    root, sha = make_commit(env.tmp, BIG_FILES, when)
    card = Card()
    card.commits(root, sha, BIG_FILES)
    if failed:
        card.fail()
    return root, sha, card


# ---------------------------------------------------------------- 1. 불합격 항목 → 4 · would

def test_enforce_stops_with_code_4_when_commit_card_has_failed_item(env, capsys):
    root, sha, card = big_card_with_commit(env)
    failed = [it["no"] for it in tcs.card_state(tcs.load_card(NAME, Path(root)), Path(root))["items"]
              if it["status"] == "불합격"]
    assert len(card.remaining(root)) > len(failed) == 1  # 안 봄 · 자동 칸도 남아 있다
    res = poc.check(root, [sha])
    out = capsys.readouterr().out
    assert res.code == 4 and NAME in out and "불합격 판정이 난 항목이 1개" in out and "단추 색" in out
    assert [(r.get("did"), r.get("remaining")) for r in gate_rows()] == [("deny", failed)]


def test_unseen_and_auto_items_alone_pass_with_one_warning(env, capsys):
    """불합격 판정이 없으면 막지 않는다(12-15 막음 가르기에서 헛막음 8/8 — 사장님 결정)."""
    root, sha, card = big_card_with_commit(env, failed=False)
    card.ev("clause", order=1, index=1, text="아직 판정 전")
    assert card.remaining(root)
    assert poc.check(root, [sha]).code == 0
    assert gate_rows() == []
    assert len([x for x in capsys.readouterr().err.splitlines() if "판정을 안 받은 항목" in x]) == 1


def test_log_mode_passes_with_warning_and_would_line_once(env, capsys):
    env.mp.setenv("FOMS_ORDER_GATE", "log")
    root, sha, card = big_card_with_commit(env)
    assert poc.check(root, [sha]).code == 0
    assert "경고" in capsys.readouterr().err
    assert poc.check(root, [sha]).code == 0
    would = [r for r in gate_rows() if r.get("would") == "deny"]
    assert len(would) == 1 and would[0]["card"] == NAME


def test_promote_tool_returns_4_before_any_git_command(env, capsys):
    root, sha, _ = big_card_with_commit(env)
    assert pop.promote_own_commits(root, [sha]) == 4  # fetch 앞에서 멈춘다(원격 없음)
    assert "불합격 판정이 난 항목" in capsys.readouterr().out


def test_card_force_without_pick_is_usage_error():
    with pytest.raises(SystemExit):
        pop.main(["--card-force", NAME])


# ---------------------------------------------------------------- 2. 파일만 겹침 → 0 + 경고 한 줄

def test_other_window_big_card_same_file_warns_once_and_passes(env, capsys):
    root, sha = make_commit(env.tmp, ["static/css/a0.css", "docs/x.md"])
    other = Card("w-1211-bbbb2222", OTHER)
    other.edits(BIG_FILES)
    res = poc.check(root, [sha])
    err = capsys.readouterr().err
    lines = [x for x in err.splitlines() if "같은 파일" in x]
    assert res.code == 0
    assert lines == ["경고: 카드 w-1211-bbbb2222 이 같은 파일 static/css/a0.css 를 고치는 중입니다"]


# ---------------------------------------------------------------- 3. 가벼운 카드만 → 0

def test_light_card_only_passes(env):
    root, sha = make_commit(env.tmp, ["docs/a.md"])
    card = Card()
    card.commits(root, sha, ["docs/a.md"])
    assert card.remaining(root) == []
    assert poc.check(root, [sha]).code == 0


# ---------------------------------------------------------------- 4. --card-force 와 표지 종류

def test_card_force_with_promote_tag_passes_and_writes_force_row(env):
    root, sha, card = big_card_with_commit(env)
    rest = card.remaining(root)
    pick = card.ask(tcs.ask_tag(NAME, rest, "올리기"))
    assert poc.check(root, [sha], NAME, pick).code == 0
    forces = [r for r in card.events() if r["k"] == "force"]
    assert forces and forces[-1]["pick"] == pick
    assert card.remaining(root) == rest  # force 줄은 항목 상태를 바꾸지 않는다


def test_card_force_with_close_tag_is_refused(env, capsys):
    root, sha, card = big_card_with_commit(env)
    pick = card.ask(tcs.ask_tag(NAME, card.remaining(root), "닫기"))
    res = poc.check(root, [sha], NAME, pick)
    out = capsys.readouterr().out
    assert res.code == 4 and "으로는 올릴 수 없습니다" in out
    assert not [r for r in card.events() if r["k"] == "force"]


# ---------------------------------------------------------------- 5. 핫픽스 글 번호

def test_hotfix_prompt_number_as_pick_passes(env):
    root, sha, card = big_card_with_commit(env)
    pick = card.prompt("핫픽스 로그인 단추가 안 눌려요")
    assert poc.check(root, [sha], NAME, pick).code == 0


def test_hotfix_prompt_older_than_commit_is_refused(env):
    root, sha, card = big_card_with_commit(env, EARLY)  # 커밋이 글(09:00)보다 앞선다
    pick = card.prompt("핫픽스 로그인 단추가 안 눌려요")
    assert poc.check(root, [sha], NAME, pick).code == 4


def test_plain_prompt_number_is_not_hotfix(env):
    root, sha, card = big_card_with_commit(env)
    assert poc.check(root, [sha], NAME, card.prompt("로그인 단추 고쳐 주세요")).code == 4


# ---------------------------------------------------------------- 8. 이미 닫은 카드 범위의 커밋

def test_commits_inside_already_closed_card_pass(env):
    root, sha, card = big_card_with_commit(env)
    card.ev("closed", ends={"owner": 1, "edits": 1 + len(BIG_FILES), "state": 1})
    assert poc.check(root, [sha]).code == 0


# ---------------------------------------------------------------- 9. 풀어 준 줄 보여 주기

def test_stop_message_shows_released_lines_with_kind_and_reason(env, capsys):
    root, sha, card = big_card_with_commit(env)
    card.ev("no-mockup", reason="시안 없는 서버 일이라 봄")
    assert poc.check(root, [sha]).code == 4
    out = capsys.readouterr().out
    assert "총괄이 풀어 준 줄" in out and 'no-mockup "시안 없는 서버 일이라 봄"' in out


# ---------------------------------------------------------------- 10. 남은 것 0 · 풀어 준 줄만

def test_released_only_passes_with_one_warning_and_pr_note(env, capsys):
    root, sha, _ = big_card_with_commit(env)
    released = [{"n": 7, "kind": "small", "why": "한 줄 고침"}]
    env.mp.setattr(poc, "_state", lambda d: {"remaining": [], "released": released, "items": [], "reasons": [],
                                             "big": True})
    res = poc.check(root, [sha])
    err = capsys.readouterr().err
    assert res.code == 0
    assert len([x for x in err.splitlines() if "풀어 준 줄" in x and "경고" in x]) == 1
    assert any("small" in x and "한 줄 고침" in x for x in res.notes)


# ---------------------------------------------------------------- 11. sync_commits 가 먼저

def test_sync_commits_runs_first_and_its_rows_decide(env, capsys):
    root, sha = make_commit(env.tmp, BIG_FILES)
    card = Card()  # 카드에는 커밋 줄이 아직 없다 — sync 가 옮겨 줘야 걸린다

    def fake(r, s):
        env.calls.append(s)
        if s == SID and not env.calls[:-1]:
            card.commits(root, sha, BIG_FILES)
        return []

    env.mp.setattr(poc.oc, "sync_commits", fake)
    card.fail()
    assert poc.check(root, [sha]).code == 4
    assert env.calls and env.calls[0] == SID


def test_off_mode_does_nothing(env):
    env.mp.setenv("FOMS_ORDER_GATE", "off")
    root, sha, _ = big_card_with_commit(env)
    assert poc.check(root, [sha]).code == 0 and env.calls == []


# ---------------------------------------------------------------- 12. log 방식은 어떤 경우에도 멈추지 않는다

def _hook_errors() -> list[dict]:
    p = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return ol.read(p) if p.is_file() else []


def test_log_mode_bad_card_force_pick_does_not_stop(env, capsys):
    env.mp.setenv("FOMS_ORDER_GATE", "log")
    root, sha, _ = big_card_with_commit(env)
    assert poc.check(root, [sha], NAME, "zzzz9999:1").code == 0
    assert "경고" in capsys.readouterr().err


def test_enforce_bad_card_force_pick_still_stops(env):
    root, sha, _ = big_card_with_commit(env)
    assert poc.check(root, [sha], NAME, "zzzz9999:1").code == 4


def test_log_mode_broken_gate_log_does_not_stop(env, capsys):
    env.mp.setenv("FOMS_ORDER_GATE", "log")
    root, sha, _ = big_card_with_commit(env)
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("garbage\n", encoding="utf-8")
    assert poc.check(root, [sha]).code == 0
    assert "경고" in capsys.readouterr().err


def test_enforce_broken_gate_log_still_stops(env):
    root, sha, _ = big_card_with_commit(env)
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("garbage\n", encoding="utf-8")
    assert poc.check(root, [sha]).code == 4


@pytest.mark.parametrize("way", ["log", "enforce"])
def test_broken_order_gate_file_does_not_stop_even_without_cards(env, capsys, way):
    env.mp.setenv("FOMS_ORDER_GATE", way)
    (env.tmp / "order_gate.json").write_text("{bad", encoding="utf-8")
    assert poc.check(str(env.tmp), ["deadbeef00"]).code == 0
    assert "경고" in capsys.readouterr().err
    assert _hook_errors()


@pytest.mark.parametrize("way", ["log", "enforce"])
def test_unexpected_exception_in_check_warns_and_passes(env, capsys, way):
    env.mp.setenv("FOMS_ORDER_GATE", way)
    root, sha, _ = big_card_with_commit(env)

    def boom(*a, **k):
        raise RuntimeError("상태 셈 고장")

    env.mp.setattr(poc.tcs, "card_state", boom)
    assert poc.check(root, [sha]).code == 0
    assert "경고" in capsys.readouterr().err
    assert "RuntimeError" in _hook_errors()[-1]["err"]


def test_called_from_outside_the_repo_reads_ledger_of_project_root(env, tmp_path):
    for name in ("FOMS_ORDER_TASKS_ROOT", "FOMS_ORDER_GATE_FILE"):
        env.mp.delenv(name)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    env.mp.chdir(repo)  # 장부는 이 저장소 안에 만든다
    root, sha, _ = big_card_with_commit(type("E", (), {"tmp": tmp_path})())
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    env.mp.chdir(elsewhere)  # 저장소 밖
    assert poc.check(root, [sha]).code == 4


# ---------------------------------------------------------------- 13. 장부가 깨지면 판정 불가 · 짧은 해시

def _break_first_edit_line() -> Path:
    p = ol.tasks_root() / "_sessions" / SID / "edits.jsonl"
    lines = p.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace('"n":1', '"n":9')
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_enforce_stops_when_window_edits_ledger_is_broken(env, capsys):
    root, sha, _ = big_card_with_commit(env)
    path = _break_first_edit_line()
    assert poc.check(root, [sha]).code == 4
    out = capsys.readouterr().out
    assert "장부가 깨짐" in out and "edits.jsonl" in out and SID in out
    assert path.name in out


def test_log_mode_broken_window_ledger_warns_and_writes_would_once(env, capsys):
    env.mp.setenv("FOMS_ORDER_GATE", "log")
    root, sha, _ = big_card_with_commit(env)
    _break_first_edit_line()
    assert poc.check(root, [sha]).code == 0
    assert poc.check(root, [sha]).code == 0
    err = capsys.readouterr().err
    assert "장부가 깨짐" in err and "edits.jsonl" in err
    assert len([r for r in gate_rows() if r.get("would") == "deny"]) == 1


def test_intact_ledger_is_not_reported_as_broken(env, capsys):
    root, sha, _ = big_card_with_commit(env)
    poc.check(root, [sha])
    assert "장부가 깨짐" not in capsys.readouterr().out


@pytest.mark.parametrize("pick_len", [4, 7, 12])
def test_short_sha_is_resolved_before_the_check(env, pick_len):
    root, sha, _ = big_card_with_commit(env)
    assert poc.check(root, [sha[:pick_len]]).code == 4


def test_head_ref_is_resolved_before_the_check(env):
    root, sha, _ = big_card_with_commit(env)
    assert poc.check(root, ["HEAD"]).code == 4


def test_promote_open_card_is_a_promote_tool_file():
    assert "tools/harness/promote_open_card.py" in pop.PROMOTE_TOOL_FILES


# ---------------------------------------------------------------- 틈 G: 커밋을 장부로 옮기지 못하면

def _sync_fails_for(env, bad: str) -> None:
    def fake(r, s):
        env.calls.append(s)
        if s == bad:
            raise OSError("디스크 고장")
        return []
    env.mp.setattr(poc.oc, "sync_commits", fake)


def test_enforce_stops_when_owner_window_sync_fails(env, capsys):
    root, sha = make_commit(env.tmp, BIG_FILES)  # 카드가 아직 모르는 커밋 — 옮기지 못하면 점검을 빠져나간다
    _sync_fails_for(env, SID)
    assert poc.check(root, [sha]).code == 4
    out = capsys.readouterr().out
    assert "장부로 옮기지 못함" in out and SID in out
    assert [r for r in gate_rows() if r.get("rule") == poc.SYNC_RULE and r.get("did") == "deny"]


def test_log_mode_sync_failure_warns_and_writes_would_once(env, capsys):
    env.mp.setenv("FOMS_ORDER_GATE", "log")
    root, sha = make_commit(env.tmp, BIG_FILES)
    _sync_fails_for(env, SID)
    assert poc.check(root, [sha]).code == 0
    assert poc.check(root, [sha]).code == 0
    assert "장부로 옮기지 못함" in capsys.readouterr().err
    assert len([r for r in gate_rows() if r.get("rule") == poc.SYNC_RULE and r.get("would") == "deny"]) == 1


def test_sync_failure_of_non_owner_window_does_not_stop(env):
    env.mp.setenv("CLAUDE_CODE_SESSION_ID", OTHER)  # 지금 창은 올릴 커밋을 만들지 않았다
    root, sha = make_commit(env.tmp, ["docs/a.md"])
    _sync_fails_for(env, OTHER)
    assert poc.check(root, [sha]).code == 0
