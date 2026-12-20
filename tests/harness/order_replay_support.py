"""일 지키기 다시 돌려 보기 시험(U18)의 공용 도구 — 설계서 §9.1 표 시험이 함께 쓴다.

임시 git 저장소 · 임시 장부 뿌리 · 1초씩 늘어나는 시계를 만들고, 훅 입력 JSON(`fixtures/order_replay/`)을
채워 `order_hook.run()` 에 곧바로 넣는다. 진짜 장부(`~/.claude` · 메인 체크아웃)는 읽지도 쓰지도 않는다.
"""

from __future__ import annotations

import itertools
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "order_replay"
for _p in (REPO / "tools" / "harness", REPO / ".claude" / "hooks", REPO / "tools" / "qa"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import order_hook  # noqa: E402
import promote_open_card as poc  # noqa: E402,F401
import session_commit_ledger as scl  # noqa: E402,F401
import order_ledger as ol  # noqa: E402
import task_card  # noqa: E402
import task_card_read as trc  # noqa: E402
import task_card_state as tcs  # noqa: E402,F401
from orderkeep import edits  # noqa: E402

REAL_SYNC_COMMITS = trc.oc.sync_commits  # env 가 끄기 전의 진짜 함수(9번 real_commit 시험이 되살린다)
SID = "63b61339-aaaa-bbbb-cccc-000000000001"
OTHER = "bbbb2222-aaaa-bbbb-cccc-000000000002"
_RUN = subprocess.run


def _git(cwd: Path, *args: str) -> str:
    done = _RUN(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


@pytest.fixture(scope="session")
def repo_template(tmp_path_factory):
    """작은 git 저장소 하나를 한 번만 만들고, 시험마다 복사해 쓴다(0.5초 안에 끝내려고)."""
    repo = tmp_path_factory.mktemp("tpl") / "repo"
    (repo / "static").mkdir(parents=True)
    (repo / "templates").mkdir()
    (repo / "static" / "base.css").write_text("a{}\n", encoding="utf-8")
    (repo / "templates" / "old.html").write_text("<div></div>\n", encoding="utf-8")
    _git(repo.parent, "init", "-q", "-b", "main", str(repo))
    _git(repo, "remote", "add", "origin", "https://example.invalid/foms.git")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


@pytest.fixture(params=["enforce", "log"])
def env(request, tmp_path, monkeypatch, repo_template, capsys):
    """모든 시험이 enforce · log 두 방식으로 한 번씩 돈다."""
    repo = tmp_path / "repo"
    shutil.copytree(repo_template, repo)
    gate_file = tmp_path / "order_gate.json"
    gate_file.write_text(json.dumps({"mode": request.param, "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate_file))
    monkeypatch.setenv("FOMS_ORDER_GATE", request.param)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(repo)
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst", lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    monkeypatch.setenv("FOMS_CLAUDE_PROJECTS_DIR", str(tmp_path / "projects"))  # 진짜 ~/.claude/projects 를 안 읽게
    monkeypatch.setattr(trc, "PROJECT_ROOT", repo)
    monkeypatch.setattr(trc.oc, "sync_commits", lambda r, s, **_: [])  # 진짜 길은 9번의 real_commit 시험만 탄다
    box = SimpleNamespace(repo=repo, tasks=tmp_path / "tasks", tmp=tmp_path, mode=request.param,
                          enforce=request.param == "enforce", mp=monkeypatch, capsys=capsys, allow_errors=False)
    yield box
    if not box.allow_errors:  # 장치가 예외를 삼켜 None 을 돌려주면 "출력 없음"으로 지나가 버린다
        assert error_rows() == [], error_rows()


# ---------------------------------------------------------------- 훅 입력 · 부르기

def fx(env, name: str, **over: Any) -> dict[str, Any]:
    """`fixtures/order_replay/<name>.json` 의 자리표시자를 채우고 `over` 로 덮어쓴다."""
    text = (FIX / f"{name}.json").read_text(encoding="utf-8")
    text = text.replace("{REPO}", env.repo.as_posix()).replace("{SID}", over.pop("sid", SID))
    text = text.replace("{SCRATCH}", (env.tmp / "scratch").as_posix())
    out = json.loads(text)
    out.update(over)
    return out


def hook(env, name: str, fixture: str, **over: Any):
    """`order_hook.run(<훅 이름>, <채운 입력>)` — 장치 출력을 합친 값."""
    return order_hook.run(name, fx(env, fixture, **over))


def say(env, text: str, sid: str = SID):
    """사장님 글 하나를 `prompt` 훅으로 넣는다."""
    return hook(env, "prompt", "prompt", prompt=text, sid=sid)


def stop(env):
    return hook(env, "turn_end", "stop")


def edit_input(env, rel: str, tid: str = "toolu_e1", content: str = "x\n", sid: str = SID) -> dict[str, Any]:
    full = env.repo / rel
    return fx(env, "edit", tool_use_id=tid, tool_input={"file_path": full.as_posix(), "content": content}, sid=sid)


def edit(env, rel: str, tid: str = "toolu_e1", content: str = "x\n", sid: str = SID):
    """고치기 하나 — 앞 훅을 거치고, 막히지 않았으면 파일을 쓰고 뒤 훅까지 돈다. 앞 훅 출력을 돌려준다."""
    p = edit_input(env, rel, tid, content, sid)
    out = order_hook.run("edit_pre", p)
    if not is_deny(out):
        (env.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (env.repo / rel).write_text(content, encoding="utf-8")
        order_hook.run("edit_post", {**p, "hook_event_name": "PostToolUse", "tool_response": {"success": True}})
    return out


def force_edit(env, rel: str, tid: str = "toolu_f1", content: str = "x\n", sid: str = SID) -> None:
    """규칙을 거치지 않고 고친 것으로 장부에 남긴다(준비용)."""
    p = edit_input(env, rel, tid, content, sid)
    edits.open_card(p)
    edits.note_pre(p)
    (env.repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (env.repo / rel).write_text(content, encoding="utf-8")
    edits.edit_post(p)


def is_deny(out: Any) -> bool:
    return isinstance(out, dict) and out.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"


def reason_of(out: Any) -> str:
    return out["hookSpecificOutput"]["permissionDecisionReason"]


def context_of(out: Any) -> str:
    if isinstance(out, dict):
        return str(out.get("hookSpecificOutput", {}).get("additionalContext", ""))
    return str(out or "")


# ---------------------------------------------------------------- 장부 읽기 · 적기

def sdir(sid: str = SID) -> Path:
    return ol.tasks_root() / "_sessions" / sid


def card(sid: str = SID) -> str:
    return (sdir(sid) / "card").read_text(encoding="utf-8").strip()


def events(name: str | None = None) -> list[dict]:
    return ol.read(ol.tasks_root() / (name or card()) / "events.jsonl")


def ev(row_kind: str, /, **fields: Any) -> dict:
    return ol.append(ol.tasks_root() / card() / "events.jsonl", row_kind, "test", **fields)


def kinds(row_kind: str, name: str | None = None) -> list[dict]:
    return [r for r in events(name) if r.get("k") == row_kind]


def owner_rows(sid: str = SID) -> list[dict]:
    path = sdir(sid) / "owner.jsonl"
    return ol.read(path) if path.is_file() else []


def gate_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(path) if path.is_file() else []


def error_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return ol.read(path) if path.is_file() else []


def state() -> dict[str, Any]:
    from task_card_state import card_state
    return card_state(card(), Path.cwd())


def make_big(env, sid: str = SID) -> None:
    """화면 파일 4개를 고친 것으로 남겨 `screens` 사유를 세운다(규칙을 거치지 않는다)."""
    for i in range(4):
        force_edit(env, f"static/big{i}.css", f"toolu_big{i}", sid=sid)


def as_window(env, sid: str) -> None:
    """명령줄 도구(`task_card` 등)가 이 창으로 일하게 한다."""
    env.mp.setenv("CLAUDE_CODE_SESSION_ID", sid)


def bash_in(env, name: str, command: str, tid: str, **over: Any):
    """Bash 앞 · 뒤 · 실패 훅 입력(`bash_pre` · `bash_post` · `bash_fail`)을 채워 넣는다."""
    event = {"bash_pre": "PreToolUse", "bash_post": "PostToolUse", "bash_fail": "PostToolUseFailure"}[name]
    extra = {"tool_response": {"stdout": "", "stderr": "", "interrupted": False}} if name == "bash_post" else {}
    if name == "bash_fail":
        extra = {"error": "Exit code 3"}
    return hook(env, name, "bash", hook_event_name=event, tool_use_id=tid, tool_input={"command": command},
                **{**extra, **over})


def order_line(text: str = "사장님 원문입니다. 두 번째 문장입니다.") -> None:
    ev("order", pick=f"{SID[:8]}:1", text=text, part=1)


def would_count(rule: str | None = None) -> int:
    return sum(1 for r in gate_rows() if r.get("would") and (rule is None or r.get("rule") == rule))


def did_count(rule: str | None = None) -> int:
    return sum(1 for r in gate_rows() if r.get("did") == "deny" and (rule is None or r.get("rule") == rule))


def judge_report(name: str, card_name: str, item: int = 1) -> str:
    """판정 보고 글 준비물. `item` 을 주면 보고 속 항목 1 을 그 번호로 바꾼다."""
    text = (FIX / f"{name}.md").read_text(encoding="utf-8").replace("{CARD}", card_name)
    return text.replace('"item": 1,', f'"item": {item},')


def judge_round(env, report: str, agent: str = "a1b2c3d4e5f6a7b8c", items: str = "#1", tid: str = "toolu_j1"):
    """판정 일꾼 한 번: 앞 훅(표지 한 줄 호출) → 뒤 훅(보고 글). 뒤 훅 출력을 돌려준다."""
    tag = f"[판정 {card()} {items}]"
    pre = fx(env, "agent", tool_use_id=tid, tool_input={"subagent_type": "mockup-judge", "prompt": tag})
    order_hook.run("brief", pre)
    post = {**pre, "hook_event_name": "PostToolUse", "tool_response": {
        "status": "completed", "agentId": agent, "agentType": "mockup-judge",
        "content": [{"type": "text", "text": report}]}}
    return order_hook.run("judge", post)


# ---------------------------------------------------------------- 명령 돌리기

def cli(env, tool: str, *argv: str) -> tuple[int, str, str]:
    """`task_card` · `task_card_read` · `order_ledger` 명령을 한 프로세스 안에서 돌린다."""
    mod = {"card": task_card, "read": trc, "ledger": ol}[tool]
    code = mod.main(list(argv))
    cap = env.capsys.readouterr()
    return code, cap.out, cap.err


def assert_blocked(env, out: Any, rule: str) -> None:
    """enforce 면 막혔고(`did: deny`), log 면 출력 없이 `would` 한 줄만 있어야 한다."""
    if env.enforce:
        assert is_deny(out), out
        assert did_count(rule) >= 1
        assert would_count(rule) == 0
    else:
        assert out is None
        assert would_count(rule) == 1
        assert did_count() == 0


def assert_passes(out: Any) -> None:
    assert not is_deny(out), out


def report_text(card_name: str, verdicts: list[dict], goal_checks: list[dict] | None = None,
                new_areas: list[dict] | None = None) -> str:
    """판정 보고 글(끝에 `judge-json` 덩어리)을 만든다. 시험마다 다른 모양은 이것으로 짠다."""
    body = {"card": card_name, "verdicts": verdicts, "goal_checks": goal_checks or [],
            "new_areas": new_areas or [], "outside_cover": [], "unclear_words": [], "notes": []}
    return "## 판정 보고\n\n```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"


def verdict(item: int, result: str = "pass") -> dict:
    return {"item": item, "result": result, "evidence": "templates/a.html:1", "quote": "원문", "note": "시험"}


def goal_check(item: int, counterexample: str = "", result: str = "pass") -> dict:
    return {"item": item, "clause": 1, "target": "빈 칸이 없다", "measures": "빈 칸 수를 센다",
            "counterexample": counterexample, "result": result}


def state_rows(row_kind: str, sid: str = SID) -> list[dict]:
    """이 창의 `state.jsonl` 에서 한 종류의 줄(예: `judge_call` · `compact`)."""
    path = sdir(sid) / "state.jsonl"
    return [r for r in ol.read(path) if r.get("k") == row_kind] if path.is_file() else []


def big_card(env, text: str = "버튼은 오른쪽에 두세요. 글자는 14px 로 하세요.") -> None:
    """큰 일 카드 하나: 사장님 글 → 화면 파일 넷 → `order --pick`(원문 + 조각 줄)."""
    say(env, text)
    make_big(env)
    assert cli(env, "card", "order", "--pick", f"{SID[:8]}:1")[0] == 0


def raw_rows(path: Path) -> list[dict]:
    """사슬을 따지지 않고 줄을 그대로 읽는다(깨진 장부도 읽으려고)."""
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def tampers() -> list[dict]:
    """`tamper` 줄: 카드 장부 또는(카드 장부가 깨졌으면) `gate_log.jsonl`."""
    rows = raw_rows(ol.tasks_root() / card() / "events.jsonl") + raw_rows(ol.tasks_root() / "_log" / "gate_log.jsonl")
    return [r for r in rows if r.get("k") == "tamper"]


def item_texts() -> list[str]:
    return [it["text"] for it in state()["items"]]


def item_no(*, kind: str | None = None, auto: str | None = None, text: str | None = None, nth: int = 0) -> int:
    """카드 상태에서 종류 · 자동 이름 · 글로 항목을 찾아 번호를 돌려준다.

    자동 항목(order · cover · goal)이 장부에 먼저 적혀 앞 번호를 차지하므로, 시험은 번호를 숫자로 박지 않는다."""
    items = state()["items"]
    hits = [it["no"] for it in items if (kind is None or it["kind"] == kind)
            and (auto is None or it.get("auto") == auto) and (text is None or text in it["text"])]
    assert len(hits) > nth, items
    return hits[nth]


def clause_no(nth: int = 0) -> int:
    """`nth` 번째(0부터) 원문 조각의 항목 번호."""
    return item_no(kind="clause", nth=nth)


def assert_close_blocked(env, *must: str) -> None:
    """`task_card.py close` 가 막히는지: enforce 면 끝 코드 1 과 거절 글(`must` 가 다 든), log 면 `would` 한 줄.

    log 에서 장부가 깨진 카드는 닫는 줄을 덧붙이지 못해 끝 코드 2 로 끝난다(닫히지 않는다)."""
    code, out, err = cli(env, "card", "close")
    if env.enforce:
        assert code == 1, out + err
        assert all(m in out for m in must), out
    else:
        assert code in (0, 2) and would_count("close-remaining") == 1, (code, err, gate_rows())
