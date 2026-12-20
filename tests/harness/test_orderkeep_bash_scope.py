"""[A3] 셸 감시 범위 · 앞 기록 쥐기 · 장부 감시 겹침 시험(2026-12-13 고침 다섯).

- 셸로 고친 `.claude/` · `tools/` · `tests/` 도 `shell` 줄로 들어온다(화면 폴더만 보던 구멍).
- `.claim` 은 이름이 바뀌는 순간부터 쥔 때를 단다 — 그 틈에 다른 훅이 되돌려 쥐지 않는다.
- 되돌린 기록을 다시 맞춰도 같은 tamper 줄을 겹쳐 적지 않는다.
- 줍기는 남이 막 쥔 기록(`.claim`)을 `pending` 에 남긴다.
- 사슬 없는 기록 파일(옛 `_log/hook_ms.jsonl`)은 장부가 아니다. 진짜 장부는 여전히 잡는다(음성 대조).

장치 · 도우미는 `test_orderkeep_edits.py` · `test_orderkeep_bg_sweep.py` 것을 쓴다. 장부는 `env` 가 tmp 로 돌린다.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from test_orderkeep_bg_sweep import _enqueue, _pending, _worker_bg, _write
from test_orderkeep_edits import (  # noqa: F401 — env 는 pytest 장치
    OTHER,
    SID,
    _tampers,
    bash,
    edits,
    edits_bash,
    env,
    make_big,
    ol,
    owner_says,
    sess,
)

from orderkeep import edits_sweep  # noqa: E402 — 위 가져오기가 훅 폴더를 sys.path 에 넣는다
import order_ledger_checks as chk  # noqa: E402


# ---------------------------------------------------------------- 1. 저장소 전체를 본다

def test_shell_edit_outside_screen_folders_is_shell_line(env):
    """python 고쳐 쓰기 · cat >> · cp 로 고친 하네스 · 도구 · 시험 파일도 커밋 전에 `shell` 줄이 된다."""
    make_big(env)
    cmd = "python - <<EOF"
    edits.bash_pre(bash(env, cmd, "toolu_sc1"))
    for rel in (".claude/hooks/x.py", "tools/harness/y.py", "tests/harness/test_z.py", "static/s.css"):
        target = env["repo"] / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x\n", encoding="utf-8")
    out = edits.bash_post(bash(env, cmd, "toolu_sc1", name="edit_bash_post.json"))
    assert sorted(r["path"] for r in out if r["k"] == "shell") == [
        ".claude/hooks/x.py", "static/s.css", "tests/harness/test_z.py", "tools/harness/y.py"]


# ---------------------------------------------------------------- 2. 쥔 때는 이름 바꾸기 전에

def test_claim_is_fresh_the_moment_it_appears(env, monkeypatch):
    """이름이 `.claim` 으로 바뀐 바로 그때 다른 훅이 봐도 막 쥔 것으로 본다(옛 시각을 보고 되돌려 쥐지 않는다)."""
    make_big(env)
    _worker_bg(env, "toolu_cr01")
    src = edits_bash.pre_path(SID, "toolu_cr01")
    past = time.time() - 3600
    os.utime(src, (past, past))
    real = os.replace
    seen: list[bool] = []

    def racing(a, b):
        real(a, b)
        if not seen and str(b).endswith(".claim"):
            seen.append(True)  # 아래 줍기가 되돌릴 때 다시 들어오지 않게 먼저 표시
            seen.append(edits_sweep._waiting_claim(SID, "toolu_cr01"))  # 다른 훅이 바로 그 틈에 본다

    monkeypatch.setattr(edits_bash.os, "replace", racing)
    claim = edits_bash.claim_pre(SID, "toolu_cr01")
    monkeypatch.setattr(edits_bash.os, "replace", real)
    assert seen == [True, True]  # 막 쥔 것 — 건너뛴다
    assert claim is not None and claim.exists() and not src.exists()


# ---------------------------------------------------------------- 3. 다시 맞춰도 tamper 한 번

def test_retried_settle_does_not_repeat_tamper(env, monkeypatch):
    """맞추다 깨져 앞 기록을 되돌린 뒤 다시 맞춰도, 이미 적은 tamper 줄은 다시 적지 않는다."""
    card = make_big(env)
    owner_says("다른 창 글", sid=OTHER)
    owner_says("다른 창 글 둘", sid=OTHER)
    _worker_bg(env, "toolu_tp01")
    path = sess("owner.jsonl", OTHER)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")  # 뒤에서 도는 명령이 장부를 줄였다
    real = edits_bash._shell_rows

    def boom(*a, **kw):
        raise TimeoutError("잠금 시간 초과")

    monkeypatch.setattr(edits_bash, "_shell_rows", boom)
    with pytest.raises(TimeoutError):
        edits_bash.bg_settle("toolu_tp01", SID)
    assert edits_bash.pre_path(SID, "toolu_tp01").exists()  # 되돌려 두었다
    monkeypatch.setattr(edits_bash, "_shell_rows", real)
    edits_bash.bg_settle("toolu_tp01", SID)
    mine = [r for r in _tampers(card) if r["file"] == f"_sessions/{OTHER}/owner.jsonl"]
    assert len(mine) == 1 and mine[0]["why"] == "장부 파일이 줄었습니다"


# ---------------------------------------------------------------- 4. 남이 막 쥔 기록은 pending 에

def test_sweep_keeps_record_grabbed_by_other_hook_pending(env, tmp_path, monkeypatch):
    """확인과 쥐기 사이에 다른 훅이 `.claim` 으로 쥐었으면, 그 알림을 버리지 않고 `pending` 에 남긴다."""
    make_big(env)
    _worker_bg(env, "toolu_gr01")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_gr01")])

    def other_hook_wins(sid, tid):
        src = edits_bash.pre_path(sid, tid)
        os.replace(src, src.with_suffix(".claim"))
        return None

    monkeypatch.setattr(edits_bash, "claim_pre", other_hook_wins)
    assert edits_bash.bg_sweep(SID, str(log)) == []
    assert _pending() == ["toolu_gr01"]


# ---------------------------------------------------------------- 5. 사슬 없는 기록 파일은 장부가 아니다

def _plain_log(text: str = '{"ms": 12}\n') -> Path:
    p = ol.tasks_root() / "_log" / "hook_ms.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_removing_unchained_log_file_is_not_tamper(env):
    card = make_big(env)
    plain = _plain_log()
    edits.bash_pre(bash(env, "rm hook_ms.jsonl", "toolu_lg1"))
    plain.unlink()
    edits.bash_post(bash(env, "rm hook_ms.jsonl", "toolu_lg1", name="edit_bash_post.json"))
    plain = _plain_log('{"ms": 1}\n{"ms": 2}\n')
    edits.bash_pre(bash(env, "echo", "toolu_lg2"))
    plain.write_text('{"ms": 1}\n', encoding="utf-8")  # 줄여도
    edits.bash_post(bash(env, "echo", "toolu_lg2", name="edit_bash_post.json"))
    assert _tampers(card) == []


@pytest.mark.parametrize("rel_of", [
    lambda: f"_sessions/{SID}/state.jsonl",
    lambda: "_log/hook_errors.jsonl",
])
def test_removing_real_ledger_with_its_head_is_still_tamper(env, rel_of):
    """음성 대조: 진짜 장부는 끝 표시까지 같이 지워도 '장부 파일이 없어졌습니다' 로 잡힌다."""
    card = make_big(env)
    ol.log_error("test", "고장 한 줄", SID)
    rel = rel_of()
    path = ol.tasks_root() / rel
    assert path.is_file()
    edits.bash_pre(bash(env, "rm -f x", "toolu_lg3"))
    path.unlink()
    ol.head_path(path).unlink()
    edits.bash_post(bash(env, "rm -f x", "toolu_lg3", name="edit_bash_post.json"))
    assert [r["why"] for r in _tampers(card) if r["file"] == rel] == ["장부 파일이 없어졌습니다"]


def test_verify_skips_unchained_log_but_catches_real_ledgers(env):
    card = make_big(env)
    _plain_log("이건 JSON 이 아님\n")
    assert chk.verify() == {}
    events = ol.tasks_root() / card / "events.jsonl"
    lines = events.read_text(encoding="utf-8").splitlines(keepends=True)
    events.write_text("".join(lines[1:]), encoding="utf-8")  # 음성 대조: 진짜 장부 첫 줄을 지움
    state = sess("state.jsonl")
    ol.head_path(state).unlink()  # 음성 대조: 진짜 장부의 끝 표시만 지움
    bad = chk.verify()
    assert f"{card}/events.jsonl" in bad and f"_sessions/{SID}/state.jsonl" in bad
    assert "_log/hook_ms.jsonl" not in bad


def test_is_ledger_rel_by_name_or_head():
    assert chk.is_ledger_rel("_sessions/a/edits.jsonl", has_head=False)
    assert chk.is_ledger_rel("_log/custom.jsonl", has_head=True)
    assert not chk.is_ledger_rel("_log/hook_ms.jsonl", has_head=False)
    assert not chk.is_ledger_rel("_log/hook_ms.log", has_head=True)
