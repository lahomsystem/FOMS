"""자동 항목 적기(`write_auto_items`)의 입력 지문 건너뛰기 시험(2026-12-15 셸 뒤 훅 빠르게).

- 같은 입력이면 두 번째부터 카드를 다시 읽지 않는다.
- 입력 파일(카드 장부 · 창 장부 셋과 끝 표시 · 켜는 방식 파일 · gate_log · 못 옮긴 tamper 기록 · repo_root)이
  하나라도 바뀌면 다시 돌고, 자동 항목이 새로 서야 하면 줄을 적는다.
- 지문 파일이 깨졌거나 지문을 못 만들면 예전처럼 끝까지 돈다.
- 셸 뒤 훅이 지문 파일을 고쳐도 '장부를 건드림'으로 잡지 않는다(카드 장부를 고치면 잡는다 — 음성 대조).

장치는 `test_task_card_state.py`(카드 짓기)와 `test_orderkeep_edits.py`(셸 훅 흐름) 것을 쓴다.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from test_orderkeep_edits import _tampers, bash, edits, make_big, ol  # noqa: F401
from test_orderkeep_edits import env as hook_env  # noqa: F401 — pytest 장치
from test_task_card_state import SID, Card, env  # noqa: F401 — env 는 pytest 장치

import task_card_state as tcs  # noqa: E402
import task_card_state_items as tcsi  # noqa: E402


@pytest.fixture()
def loads(monkeypatch):
    """자동 항목 적기가 카드를 읽은 횟수."""
    seen: list[str] = []
    real = tcsi.load_card

    def spy(name, *a, **kw):
        seen.append(name)
        return real(name, *a, **kw)

    monkeypatch.setattr(tcsi, "load_card", spy)
    return seen


def _write(c: Card, repo: Path | None = None) -> list[str]:
    return [r["auto"] for r in tcs.write_auto_items(c.name, "test", repo_root=repo or c.repo)]


def _warm(c: Card, loads: list[str]) -> None:
    """지문이 설 때까지 부른다 — 처음 부름은 붙은 창 목록을 몰라 지문을 남기지 않는다. 그 뒤로는 건너뛴다."""
    for _ in range(2):
        _write(c)
    n = len(loads)
    assert _write(c) == []
    assert len(loads) == n, "같은 입력인데 카드를 다시 읽었습니다"


def _fp(c: Card) -> Path:
    return ol.tasks_root() / c.name / tcsi.AUTO_FP_NAME


# ---------------------------------------------------------------- (a) 같은 입력이면 건너뛴다

def test_same_inputs_skip_load(env, loads):
    c = Card(env)
    c.edit("foms/a.py")
    _write(c)
    _write(c)
    n = len(loads)
    for _ in range(3):
        assert _write(c) == []
    assert len(loads) == n
    saved = json.loads(_fp(c).read_text(encoding="utf-8"))
    assert saved["sessions"] == [SID] and saved["inputs"]


def test_after_writing_rows_next_call_skips(env, loads):
    """줄을 적은 부름은 다 적은 뒤의 상태로 지문을 남긴다 — 바로 다음 부름이 건너뛴다."""
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    c.edit("templates/x/a.html")
    assert _write(c) == ["order", "cover", "goal"]
    n = len(loads)
    assert _write(c) == []
    assert len(loads) == n


# ---------------------------------------------------------------- (b) 입력이 바뀌면 다시 돈다

def test_screen_edit_line_writes_cover_and_goal(env, loads):
    """창의 고친 파일 장부에 화면 파일 줄이 생기면 건너뛰지 않고 order · cover · goal 을 적는다."""
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    _warm(c, loads)
    c.edit("templates/x/a.html")
    assert _write(c) == ["order", "cover", "goal"]


def test_state_line_writes_order_and_goal(env, loads):
    """창의 상태 장부에 큰 계획 일꾼 부름이 생기면(코드도 고친 카드) order · goal 을 적는다."""
    c = Card(env)
    c.edit("foms/a.py")
    _warm(c, loads)
    c.planner()
    assert _write(c) == ["order", "goal"]


def test_gate_window_change_writes_items(env, loads):
    """켜는 방식 파일의 `mockup_window` 만 바뀌어도 다시 돌아 시안 사유의 자동 항목을 적는다."""
    gate = Path(os.environ["FOMS_ORDER_GATE_FILE"])
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 0}), encoding="utf-8")
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    c.edit("templates/x/a.html")
    _warm(c, loads)
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 30}), encoding="utf-8")
    assert _write(c) == ["order", "cover", "goal"]


def _touch(path: Path) -> None:
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1000))


@pytest.mark.parametrize("change", [
    "events", "events_head", "owner", "owner_head", "edits_head", "state_head", "gate_log", "pending", "repo",
    "attach",
])
def test_each_input_change_reruns(env, loads, change):
    c = Card(env)
    c.edit("foms/a.py")
    c.prompt("계속")
    c.planner()
    _warm(c, loads)
    sess = ol.tasks_root() / "_sessions" / SID
    repo = None
    if change == "events":
        c.ev("no-mockup", reason="시안 없음")
    elif change == "events_head":
        _touch(ol.head_path(ol.tasks_root() / c.name / "events.jsonl"))
    elif change == "owner":
        c.prompt("하나 더")
    elif change.endswith("_head"):
        _touch(ol.head_path(sess / f"{change[:-5]}.jsonl"))
    elif change == "gate_log":
        ol.log_gate("test", "rule")
    elif change == "pending":
        (sess / "tamper_pending.json").write_text("[]", encoding="utf-8")
    elif change == "repo":
        repo = c.repo / "sub"
    elif change == "attach":
        other = "bbbb2222-0000"
        c.ev("attached", session=other, starts={"owner": 1, "edits": 1, "state": 1})
    n = len(loads)
    _write(c, repo)
    assert len(loads) == n + 1, f"{change} 가 바뀌었는데 건너뛰었습니다"


def test_new_window_ledger_is_watched_after_attach(env, loads):
    """나중에 붙은 창의 장부도 지문에 들어간다 — 그 창이 화면 파일을 고치면 다시 돌아 적는다."""
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    other = Card.__new__(Card)
    other.env, other.name, other.sid, other.repo = c.env, c.name, "bbbb2222-0000", c.repo
    c.ev("attached", session=other.sid, starts={"owner": 1, "edits": 1, "state": 1})
    _warm(c, loads)
    other.prompt("시안 그대로 해 줘")
    _warm(c, loads)
    other.edit("templates/y/b.html")
    assert _write(c) == ["order", "cover", "goal"]


# ---------------------------------------------------------------- (c) 깨진 지문 · 못 만든 지문

@pytest.mark.parametrize("text", ["{깨짐", "[]", '{"sessions": 3, "inputs": "x"}', ""])
def test_broken_fp_file_runs_fully(env, loads, text):
    c = Card(env)
    c.edit("foms/a.py")
    _warm(c, loads)
    _fp(c).write_text(text, encoding="utf-8")
    n = len(loads)
    _write(c)
    assert len(loads) == n + 1
    c.planner()  # 깨진 지문 뒤에도 바뀐 입력은 받는다
    assert _write(c) == ["order", "goal"]


def test_inputs_fail_open(env, loads, monkeypatch):
    c = Card(env)
    c.edit("foms/a.py")
    _warm(c, loads)

    def boom(*a, **kw):
        raise OSError("못 잼")

    monkeypatch.setattr(tcsi, "auto_inputs", boom)
    n = len(loads)
    _write(c)
    _write(c)
    assert len(loads) == n + 2


def test_fp_write_failure_does_not_break(env, loads, monkeypatch):
    c = Card(env)
    c.prompt("시안 그대로 해 줘")
    c.edit("templates/x/a.html")

    def boom(*a, **kw):
        raise OSError("못 씀")

    monkeypatch.setattr(tcsi.ol, "atomic_write", boom)
    assert _write(c) == ["order", "cover", "goal"]
    assert _write(c) == []
    assert not _fp(c).exists()


def test_ledger_error_clears_fp(env, loads):
    """장부가 깨져 적기가 막히면 지문을 지운다 — 다음 부름도 끝까지 돈다."""
    c = Card(env)
    c.edit("foms/a.py")
    c.ev("research", path="docs/x.md", note="잘라 낼 줄")  # 아래에서 이 줄을 잘라 붙은 창 줄은 남긴다
    _warm(c, loads)
    c.planner()
    path = ol.tasks_root() / c.name / "events.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")
    assert _write(c) == []
    assert not _fp(c).exists()
    n = len(loads)
    _write(c)
    assert len(loads) == n + 1


def test_closed_card_is_skipped_too(env, loads):
    c = Card(env)
    c.close()
    _warm(c, loads)


# ---------------------------------------------------------------- (d) 셸 뒤 훅 흐름 — 지문 파일은 장부가 아니다

def _ls(env: dict, tid: str, between=None) -> None:
    edits.bash_pre(bash(env, "ls", tid))
    if between:
        between()
    edits.bash_post(bash(env, "ls", tid, name="edit_bash_post.json"))


def test_fp_file_change_in_bash_flow_is_not_tamper(hook_env, loads):
    env = hook_env
    card = make_big(env)
    fp = ol.tasks_root() / card / tcsi.AUTO_FP_NAME
    for i in range(2):
        _ls(env, f"toolu_fp{i}")
    assert fp.is_file()
    n = len(loads)
    _ls(env, "toolu_fp2")
    assert len(loads) == n, "아무것도 안 바뀐 ls 뒤에 카드를 다시 읽었습니다"
    # 앞 사진을 찍은 뒤 지문 파일이 깨지거나 없어져도(다른 창 훅 · 셸) 장부를 건드린 것이 아니다
    _ls(env, "toolu_fp3", lambda: fp.write_text("{깨짐", encoding="utf-8"))
    _ls(env, "toolu_fp4", lambda: fp.unlink())
    assert _tampers(card) == []
    assert len(loads) == n + 2 and fp.is_file()

    # 음성 대조: 같은 흐름에서 카드 장부를 줄이면 잡는다
    def cut() -> None:
        path = ol.tasks_root() / card / "events.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        path.write_text("".join(lines[:-1]), encoding="utf-8")

    _ls(env, "toolu_fp5", cut)
    assert [r["file"] for r in _tampers(card)] == [f"{card}/events.jsonl"]
