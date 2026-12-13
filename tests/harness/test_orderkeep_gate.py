"""[E0] 고치기 막기(U7b) 시험 — 임시 폴더의 작은 git 저장소에서 훅 함수를 곧바로 부른다."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import edits, gate  # noqa: E402

SID = "63b61339-aaaa-bbbb-cccc-000000000001"
_REAL_RUN = subprocess.run
GATE_LOG = "_log/gate_log.jsonl"


def _git(cwd: Path, *args: str) -> None:
    _REAL_RUN(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd,
              check=True, capture_output=True)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "static").mkdir(parents=True)
    (repo / "templates").mkdir()
    (repo / "static" / "base.css").write_text("a{}\n", encoding="utf-8")
    (repo / "templates" / "old.html").write_text("<div></div>\n", encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _git(repo, "remote", "add", "origin", "https://example.invalid/foms.git")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return {"repo": repo, "tasks": tmp_path / "tasks"}


def payload(env: dict, rel: str, tid: str = "toolu_g1", content: str = "x") -> dict:
    text = (FIX / "edit_write.json").read_text(encoding="utf-8")
    text = text.replace("{REPO}", env["repo"].as_posix()).replace("{SID}", SID)
    p = json.loads(text)
    p["hook_event_name"] = "PreToolUse"
    p["tool_use_id"] = tid
    full = Path(rel) if Path(rel).is_absolute() else env["repo"] / rel
    p["tool_input"] = {"file_path": full.as_posix(), "content": content}
    return p


def pre(env: dict, rel: str, **kw):
    """훅 앞 단계만(`gate.edit_pre`). 실제 파일은 쓰지 않는다."""
    return gate.edit_pre(payload(env, rel, **kw))


def do_write(env: dict, rel: str, tid: str = "toolu_w1") -> None:
    """실제로 고친 것으로 장부에 남긴다(카드 열기 → pre → 쓰기 → edit_post)."""
    p = payload(env, rel, tid)
    edits.open_card(p)
    edits.note_pre(p)
    target = env["repo"] / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"x\n")
    edits.edit_post(p)


def card() -> str:
    return (edits.session_dir(SID) / "card").read_text(encoding="utf-8").strip()


def ev(kind: str, **fields) -> None:
    ol.append(ol.tasks_root() / card() / "events.jsonl", kind, "test", **fields)


def owner_says(text: str) -> None:
    ol.append(edits.session_dir(SID) / "owner.jsonl", "prompt", "test", prompt_id="p", text=text)


def order() -> None:
    ev("order", pick="1", text="사장님 원문", part=1)


def make_big(env: dict) -> None:
    do_write(env, "docs/design/mockups/m.html", "toolu_mock")


def gate_rows() -> list[dict]:
    path = ol.tasks_root() / GATE_LOG
    return ol.read(path) if path.is_file() else []


def reason_of(out) -> str:
    return out["hookSpecificOutput"]["permissionDecisionReason"]


def is_deny(out) -> bool:
    return bool(out) and out["hookSpecificOutput"].get("permissionDecision") == "deny"


# 규칙마다 걸리게 만드는 준비와 고칠 파일(규칙 이름 · 준비 · 파일)
def setup_rule1(env):
    return "docs/harness/runtime/tasks/x/events.jsonl"


def setup_rule2(env):
    make_big(env)
    return "a.txt"


def setup_rule3(env):
    do_write(env, "a.txt")
    owner_says("시안 그대로 만들어 주세요")
    return "static/base.css"


def setup_rule4(env):
    do_write(env, "a.txt")
    return "templates/new_page.html"


RULES = [("rule-1", setup_rule1), ("rule-2", setup_rule2), ("rule-3", setup_rule3),
         ("rule-4", setup_rule4)]


# ---------------------------------------------------------------- 1. 규칙 1~4 · enforce 와 log

@pytest.mark.parametrize(("rule", "setup"), RULES)
def test_enforce_denies_and_logs_did(env, rule, setup):
    rel = setup(env)
    out = pre(env, rel)
    assert is_deny(out)
    rows = [r for r in gate_rows() if r.get("rule") == rule]
    assert len(rows) == 1 and rows[0]["did"] == "deny" and rows[0]["device"] == "gate"


@pytest.mark.parametrize(("rule", "setup"), RULES)
def test_log_mode_is_silent_and_writes_one_would(env, monkeypatch, rule, setup):
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    rel = setup(env)
    assert pre(env, rel) is None
    rows = [r for r in gate_rows() if r.get("rule") == rule]
    assert len(rows) == 1 and rows[0]["would"] == "deny"


def test_off_mode_does_nothing(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert pre(env, "docs/harness/runtime/tasks/x/events.jsonl") is None
    assert not (edits.session_dir(SID) / "card").exists() and gate_rows() == []


def test_outside_repo_file_is_never_hit(env, tmp_path):
    out = pre(env, (tmp_path / "scratch.txt").as_posix())
    assert out is None and not (edits.session_dir(SID) / "card").exists()


# ---------------------------------------------------------------- 2. 가벼운 카드

def test_plain_edit_in_light_card_passes(env):
    do_write(env, "a.txt")
    assert pre(env, "b.txt") is None
    assert pre(env, "static/base.css") is None
    assert gate_rows() == []


# ---------------------------------------------------------------- 3. 화면 파일 넷째 · 다섯째

def test_fourth_screen_file_passes_then_deny_until_order(env):
    for i in range(3):
        do_write(env, f"static/s{i}.css", f"toolu_s{i}")
    assert pre(env, "static/s3.css", tid="toolu_s3") is None  # 넷째: 사유가 아직 안 섰다
    do_write(env, "static/s3.css", "toolu_s3")
    out = pre(env, "static/s4.css", tid="toolu_s4")
    assert is_deny(out) and "화면 파일을 네 개 이상 고침" in reason_of(out)
    order()
    assert pre(env, "static/s4.css", tid="toolu_s4") is None


# ---------------------------------------------------------------- 4. 시안 말 · no-mockup · 사장님 글 세 개

def test_mockup_word_denies_screen_edit_until_no_mockup(env):
    do_write(env, "a.txt")
    owner_says("시안 보고 만들어 주세요")
    assert is_deny(pre(env, "static/base.css"))
    ev("no-mockup", reason="시안 없는 작은 일")
    assert pre(env, "static/base.css") is None


def test_mockup_word_expires_after_three_owner_messages(env):
    do_write(env, "a.txt")
    owner_says("시안 보고 만들어 주세요")
    for text in ("하나", "둘"):
        owner_says(text)
    assert is_deny(pre(env, "static/base.css"))  # 시안 글 뒤 두 번째 글까지
    owner_says("셋")
    assert pre(env, "static/base.css") is None


def test_non_screen_edit_ignores_mockup_word(env):
    do_write(env, "a.txt")
    owner_says("시안 보고 만들어 주세요")
    assert pre(env, "b.txt") is None


# ---------------------------------------------------------------- 5. 핫픽스

def test_hotfix_skips_rules_two_to_four_until_promoted(env):
    make_big(env)
    owner_says("시안 보고 고쳐 주세요")
    owner_says("핫픽스 바로 고쳐 주세요")
    for rel in ("a.txt", "static/base.css", "templates/new_page.html"):
        assert not is_deny(pre(env, rel))  # 알림 글은 올 수 있어도 막지는 않는다
    # 규칙 1은 핫픽스여도 건다
    assert is_deny(pre(env, "docs/harness/runtime/tasks/x/events.jsonl"))
    ol.append(edits.session_dir(SID) / "state.jsonl", "promoted", "test")
    assert is_deny(pre(env, "a.txt"))


# ---------------------------------------------------------------- 6. 새 템플릿 · small

def test_new_template_denied_until_small(env):
    do_write(env, "a.txt")
    assert is_deny(pre(env, "templates/new_page.html"))
    ev("small", file="templates/other.html", reason="다른 파일")
    assert is_deny(pre(env, "templates/new_page.html"))  # 파일이 다르면 풀리지 않는다
    ev("small", file="templates/new_page.html", reason="작은 안내 화면")
    assert pre(env, "templates/new_page.html") is None


def test_existing_template_is_not_new_screen(env):
    do_write(env, "a.txt")
    assert pre(env, "templates/old.html") is None


# ---------------------------------------------------------------- 7. 닫은 큰 카드 뒤 새 카드

def test_new_card_after_closed_big_card_is_light(env):
    make_big(env)
    name = card()
    ends = {f: len(ol.read(edits.session_dir(SID) / (f + ".jsonl")))
            for f in ("owner", "edits", "state")}
    ol.append(ol.tasks_root() / name / "events.jsonl", "closed", "test", ends=ends)
    (edits.session_dir(SID) / "card").write_text("", encoding="utf-8")
    owner_says("다음 일 해 주세요")
    do_write(env, "a.txt", "toolu_w2")
    assert card() == name + "-2"
    assert pre(env, "b.txt") is None


# ---------------------------------------------------------------- 8. 시안 파일을 고친 카드

def test_mockup_file_card_needs_cover_not_no_mockup(env):
    make_big(env)
    order()
    assert is_deny(pre(env, "static/base.css"))
    for text in ("하나", "둘", "셋", "넷", "다섯"):
        owner_says(text)
    assert is_deny(pre(env, "static/base.css"))  # 글이 지나도 그대로
    ev("no-mockup", reason="시안 없는 일")
    out = pre(env, "static/base.css")
    assert is_deny(out) and "no-mockup" in reason_of(out)
    ev("cover", mockup="docs/design/mockups/m.html", lines="1-2", state="a", viewport="pc",
       data="d", sha="s", anchor="a")
    assert pre(env, "static/base.css") is None


# ---------------------------------------------------------------- 9. 새 조각 템플릿

def test_new_partials_pass_and_log_one_new_area(env):
    do_write(env, "a.txt")
    first = pre(env, "templates/partials/a.html")
    second = pre(env, "templates/_row.html", tid="toolu_g2")
    assert not is_deny(first) and not is_deny(second)
    area = [r for r in gate_rows() if r.get("rule") == "new-area"]
    assert len(area) == 1
    assert not [r for r in gate_rows() if r.get("rule") == "rule-4"]


# ---------------------------------------------------------------- 10. would 는 한 번만

def test_would_written_once_per_card_and_rule(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    do_write(env, "a.txt")
    for i in range(3):
        assert pre(env, "templates/new_page.html", tid=f"toolu_g{i}") is None
    assert len([r for r in gate_rows() if r.get("rule") == "rule-4"]) == 1
    owner_says("시안대로 해 주세요")
    pre(env, "static/base.css")
    pre(env, "static/base.css", tid="toolu_g9")
    assert len([r for r in gate_rows() if r.get("rule") == "rule-3"]) == 1


# ---------------------------------------------------------------- 11. 돌려주는 말

def test_rules_three_and_four_texts_say_it_shows_as_is(env):
    do_write(env, "a.txt")
    owner_says("시안 그대로 해 주세요")
    assert "그대로 보입니다" in reason_of(pre(env, "static/base.css"))
    assert "그대로 보입니다" in reason_of(pre(env, "templates/new_page.html"))


def test_rule_two_text_names_reason_and_order_command(env):
    make_big(env)
    text = reason_of(pre(env, "a.txt"))
    assert "order --pick" in text and "시안(목업) 파일을 고쳤거나" in text and "(mockup)" not in text


def test_cut_edits_tail_still_big_denies_until_order(env):
    """edits.jsonl 끝 줄을 잘라 사유가 꺼져도 큰 일이라 원문을 올릴 때까지 막는다."""
    make_big(env)
    path = edits.session_dir(SID) / "edits.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")
    assert gate.tcs.big_reasons(card()) == [] and gate.tcs.card_state(card())["big"] is True
    out = pre(env, "a.txt")
    assert is_deny(out) and "order --pick" in reason_of(out) and "잘렸" in reason_of(out)
    order()
    assert pre(env, "a.txt") is None


def test_hook_failure_is_logged_and_does_not_block(env, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("고장")
    monkeypatch.setattr(gate.edits, "open_card", boom)
    assert pre(env, "a.txt") is None
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and errs[-1]["device"] == "gate"


def _break_with_junk(path: Path) -> None:
    """장부 끝에 JSON 이 아닌 줄을 하나 붙인다(`.head` 는 그대로 — 깨진 줄 하나)."""
    with open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write("{깨진 줄\n")


@pytest.mark.parametrize("ledger", ["state.jsonl", "owner.jsonl"])
def test_enforce_still_denies_with_one_broken_line_in_session_ledger(env, ledger):
    """창의 state.jsonl · owner.jsonl 에 깨진 줄이 하나 있어도 막음이 통과로 바뀌지 않는다(12-13 검토).

    깨진 곳은 hook_errors 에 남고, 판정은 깨진 곳 앞 줄들로 이어 간다.
    """
    rel = setup_rule2(env)
    owner_says("이 일 해 주세요")
    path = edits.session_dir(SID) / ledger
    assert path.is_file()
    _break_with_junk(path)
    out = pre(env, rel)
    assert is_deny(out) and "order --pick" in reason_of(out)
    assert [r for r in gate_rows() if r.get("rule") == "rule-2"][-1]["did"] == "deny"
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert any(e["device"] == "gate" and ledger in e["err"] for e in errs)


def test_broken_owner_line_after_mockup_word_still_denies_rule_three(env):
    """owner.jsonl 의 깨진 줄 앞에 있는 시안 말은 그대로 살아 규칙 3 으로 막는다."""
    rel = setup_rule3(env)
    _break_with_junk(edits.session_dir(SID) / "owner.jsonl")
    out = pre(env, rel)
    assert is_deny(out) and "`cover`" in reason_of(out)


def test_would_row_failure_leaves_no_mark_so_next_call_writes_it(env, monkeypatch):
    """gate_log 적기가 틀어지면 표시를 남기지 않는다 — 다음 호출에서 줄이 적힌다(fail-open)."""
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    do_write(env, "a.txt")
    real = gate._log_row
    monkeypatch.setattr(gate, "_log_row", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    try:
        pre(env, "templates/new_page.html")
    except OSError:
        pass
    assert [r for r in gate_rows() if r.get("rule") == "rule-4"] == []
    monkeypatch.setattr(gate, "_log_row", real)
    assert pre(env, "templates/new_page.html", tid="toolu_g2") is None
    assert len([r for r in gate_rows() if r.get("rule") == "rule-4"]) == 1


def test_enforce_deny_survives_gate_log_write_failure(env, monkeypatch):
    """enforce 에서 gate_log 적기가 터져도 막음 응답은 그대로 나가고, 고장은 hook_errors 에 남는다."""
    rel = setup_rule2(env)

    def boom(*a, **k):
        raise OSError("lock timeout")
    monkeypatch.setattr(gate, "_log_row", boom)
    assert is_deny(pre(env, rel))
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and errs[-1]["device"] == "gate" and "gate_log" in errs[-1]["err"]


def test_enforce_deny_survives_both_ledgers_failing(env, monkeypatch):
    """gate_log 와 hook_errors 가 함께 못 적혀도 막음 응답은 그대로 나간다."""
    rel = setup_rule2(env)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(gate, "_log_row", boom)
    monkeypatch.setattr(ol, "log_error", boom)
    assert is_deny(pre(env, rel))
