"""[A3] Bash 뒤 `shell` 줄은 명령 동안 달라진 파일만 — 앞에서 이미 dirty 였던 남의 파일은 빼는 시험(2026-12-13).

2026-12-13 16:50, 메인을 새 훅 판으로 올린 명령(`git merge --ff-only`)의 앞 기록은 화면 폴더만 보던 옛 판이 남겼고,
뒤는 저장소 전체를 보는 새 판이 돌았다. 앞 기록이 못 본 메인의 dirty 파일 셋(사용자 · 다른 창 것)이
이 창 `shell` 줄로 잡혔다. 그 판의 앞 기록과 `git status` 실패도 여기서 다시 만든다.
장부는 `env` 가 tmp 로 돌린다(`FOMS_ORDER_TASKS_ROOT`).
"""

from __future__ import annotations

import json
import os
import subprocess
import time

from test_orderkeep_edits import (  # noqa: F401 — env 는 pytest 장치
    bash,
    edits,
    edits_bash,
    env,
    make_big,
    rows,
    sess,
    SID,
)


def _dirty(env, rel: str, text: str = "남의 것\n", age: float = 3600) -> None:
    """명령 전부터 dirty 인 파일 — 고친 시각을 한 시간 앞으로 돌려 둔다."""
    path = env["repo"] / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    past = time.time() - age
    os.utime(path, (past, past))


def _shell(tid: str) -> list[str]:
    return sorted(r["path"] for r in rows(sess("edits.jsonl")) if r["k"] == "shell" and r["tool_use_id"] == tid)


def _post(env, cmd: str, tid: str) -> None:
    edits.bash_post(bash(env, cmd, tid, name="edit_bash_post.json"))


# ---------------------------------------------------------------- 앞 기록이 저장소 전체를 본 지금 판

def test_dirty_before_and_unchanged_is_not_shell(env):
    """앞에서 이미 dirty 였고 명령 동안 그대로인 파일(추적 안 함 · 추적 중 고침 모두)은 shell 줄이 아니다."""
    make_big(env)
    _dirty(env, "paseo.json", "{}\n")
    _dirty(env, "static/base.css", "a{color:red}\n")
    edits.bash_pre(bash(env, "echo 1", "toolu_sb1"))
    rec = json.loads(edits_bash.pre_path(SID, "toolu_sb1").read_text(encoding="utf-8"))
    assert rec["scope"] == "repo" and rec["status_ok"] is True
    assert {"paseo.json", "static/base.css"} <= set(rec["files"])  # dirty 파일마다 (크기, 고친 시각)
    _post(env, "echo 1", "toolu_sb1")
    assert _shell("toolu_sb1") == []


def test_file_written_by_command_is_shell(env):
    """명령이 새로 만들거나 고친 깨끗한 파일은 shell 줄이다 — 남의 dirty 파일은 섞이지 않는다."""
    make_big(env)
    _dirty(env, "paseo.json", "{}\n")
    edits.bash_pre(bash(env, "python gen.py", "toolu_sb2"))
    (env["repo"] / "tools").mkdir()
    (env["repo"] / "tools" / "gen.py").write_text("x = 1\n", encoding="utf-8")
    (env["repo"] / "static" / "base.css").write_text("a{color:blue}\n", encoding="utf-8")
    _post(env, "python gen.py", "toolu_sb2")
    assert _shell("toolu_sb2") == ["static/base.css", "tools/gen.py"]


def test_dirty_before_and_changed_again_is_shell(env):
    """이미 dirty 였는데 명령이 더 고친 파일은 shell 줄이다(크기나 고친 시각이 달라졌다)."""
    make_big(env)
    _dirty(env, "notes.md", "하나\n")
    _dirty(env, "static/base.css", "a{color:red}\n")
    edits.bash_pre(bash(env, "cat >> notes.md", "toolu_sb3"))
    with (env["repo"] / "notes.md").open("a", encoding="utf-8") as fh:
        fh.write("둘\n")
    _post(env, "cat >> notes.md", "toolu_sb3")
    assert _shell("toolu_sb3") == ["notes.md"]


def test_clean_before_with_old_mtime_is_still_shell(env):
    """앞 기록이 저장소 전체를 봤으면, 고친 시각을 옛날로 남기는 복사(cp -p)도 놓치지 않는다(음성 대조)."""
    make_big(env)
    edits.bash_pre(bash(env, "cp -p a b", "toolu_sb4"))
    _dirty(env, "copied.txt", "옛 시각 그대로 복사\n")
    _post(env, "cp -p a b", "toolu_sb4")
    assert _shell("toolu_sb4") == ["copied.txt"]


# ---------------------------------------------------------------- 범위를 모르는 앞 기록

def _narrow_old_record(env, tid: str) -> None:
    """화면 폴더만 보던 옛 판이 남긴 앞 기록(`scope` · `status_ok` · `t0_ns` 칸이 없다)으로 바꿔 둔다."""
    path = edits_bash.pre_path(SID, tid)
    rec = json.loads(path.read_text(encoding="utf-8"))
    for k in ("scope", "status_ok", "t0_ns"):
        rec.pop(k)
    rec["files"] = {p: v for p, v in rec["files"].items() if p.startswith(("static/", "templates/"))}
    path.write_text(json.dumps(rec), encoding="utf-8")


def test_old_narrow_record_skips_foreign_dirty_files(env):
    """16:50 그 일: 옛 판 앞 기록이 못 본 남의 dirty 파일은 shell 줄이 아니다. 명령이 고친 것은 그대로 잡는다."""
    make_big(env)
    for rel in (".claude/settings.local.json", "docs/plans/meta.md", "paseo.json"):
        _dirty(env, rel)
    edits.bash_pre(bash(env, "git merge --ff-only", "toolu_sb5"))
    _narrow_old_record(env, "toolu_sb5")
    (env["repo"] / "tools").mkdir()
    new = env["repo"] / "tools" / "new.py"
    new.write_text("y = 2\n", encoding="utf-8")
    # 옛 판 앞 기록은 초 단위 시각(float)만 있어 나노초로 바꿀 때 반올림이 생긴다 — 명령 바로 뒤에 고친 파일이
    # '명령 앞'으로 보여 가끔 떨어졌다. 명령이 고친 시각을 1초 뒤로 둬 반올림 폭 밖에 놓는다(운영 동작은 그대로).
    later = time.time() + 1
    os.utime(new, (later, later))
    _post(env, "git merge --ff-only", "toolu_sb5")
    assert _shell("toolu_sb5") == ["tools/new.py"]


def test_failed_status_before_skips_untouched_dirty_files(env, monkeypatch):
    """앞에서 git status 가 실패하면 앞 기록이 비어 있다 — 그때도 명령 앞부터 그대로인 파일은 걸지 않는다."""
    make_big(env)
    _dirty(env, "paseo.json", "{}\n")
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: edits_bash.StatusFailed())
    edits.bash_pre(bash(env, "echo 1", "toolu_sb6"))
    monkeypatch.setattr(edits_bash, "git_status", real)
    rec = json.loads(edits_bash.pre_path(SID, "toolu_sb6").read_text(encoding="utf-8"))
    assert rec["status_ok"] is False and rec["files"] == {}
    (env["repo"] / "static" / "late.css").write_text("l{}\n", encoding="utf-8")
    _post(env, "echo 1", "toolu_sb6")
    assert _shell("toolu_sb6") == ["static/late.css"]


def test_empty_status_is_not_failure(env):
    """바뀐 것 없는 저장소의 빈 결과는 실패가 아니다 — 앞 기록을 믿는다."""
    make_big(env)
    # make_big 이 남긴 시안 파일을 커밋해 바뀐 것 없는 저장소로 만든다
    subprocess.run(["git", "add", "-A"], cwd=env["repo"], check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"],
                   cwd=env["repo"], check=True)
    assert edits_bash.git_status(str(env["repo"]), []) == []
    edits.bash_pre(bash(env, "echo 1", "toolu_sb7"))
    rec = json.loads(edits_bash.pre_path(SID, "toolu_sb7").read_text(encoding="utf-8"))
    assert rec["status_ok"] is True and rec["files"] == {}


# ---------------------------------------------------------------- 캐시를 앞 상태로 쓴 앞 기록(12-17, `edits_defer`)

def _cached_pre(env, monkeypatch) -> int:
    """미루기를 켜고 명령 하나를 돌려 캐시를 남긴다 — 다음 앞 훅은 git 없이 캐시를 쓴다. 캐시 잰 때를 낸다."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(edits.__file__).resolve().parent))
    import status_bg
    from orderkeep import edits_defer

    monkeypatch.setenv("FOMS_ORDER_DEFER", "1")
    monkeypatch.setattr(edits_defer, "spawn",
                        lambda repo, out: status_bg.write_result(out, status_bg.measure(repo)) or True)
    make_big(env)
    edits.bash_pre(bash(env, "echo 0", "toolu_c0"))
    _post(env, "echo 0", "toolu_c0")
    edits_defer.join([SID])
    (entry,) = json.loads(sess("status_cache.json").read_text(encoding="utf-8")).values()  # 열쇠는 앞 기록의 repo 글자
    return entry["t_ns"]


def test_cached_baseline_three_windows(env, monkeypatch):
    """캐시 잰 때 앞(cp -p 옛 시각) → 적음, 캐시 잰 때 ~ 명령 앞(다른 창) → 뺌, 명령 앞 뒤(이 명령) → 적음."""
    since = _cached_pre(env, monkeypatch)
    _dirty(env, "other.txt", "다른 창이 명령 앞에 고침\n", age=0)  # since 뒤 · 명령 앞
    time.sleep(0.04)  # 시계 한 칸(Windows 기본 15.6ms)을 넘겨야 고친 시각이 명령 앞 시각보다 확실히 앞선다
    calls: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: calls.append(repo) or real(repo, watch))
    edits.bash_pre(bash(env, "python gen.py", "toolu_c1"))
    rec = json.loads(edits_bash.pre_path(SID, "toolu_c1").read_text(encoding="utf-8"))
    assert calls == [] and rec["since_ns"] == since and rec["status_ok"] is True  # 앞 훅은 git 을 부르지 않았다
    monkeypatch.delenv("FOMS_ORDER_DEFER")  # 뒤는 예전 길(git 바로)로 견준다 — 가르는 잣대만 본다
    _dirty(env, "copied.txt", "옛 시각 그대로 복사\n")  # 이 명령이 cp -p — 고친 시각이 캐시 잰 때보다 앞
    (env["repo"] / "made.txt").write_text("이 명령\n", encoding="utf-8")
    _post(env, "python gen.py", "toolu_c1")
    assert _shell("toolu_c1") == ["copied.txt", "made.txt"]


def test_cached_baseline_restats_cached_paths(env, monkeypatch):
    """캐시에 든(앞서 dirty 였던) 파일은 앞 훅 때 다시 재므로, 이번 명령이 더 고치면 적고 그대로면 안 적는다."""
    _dirty(env, "notes.md", "하나\n")
    _dirty(env, "keep.md", "그대로\n")
    _cached_pre(env, monkeypatch)
    edits.bash_pre(bash(env, "cat >> notes.md", "toolu_c2"))
    with (env["repo"] / "notes.md").open("a", encoding="utf-8") as fh:
        fh.write("둘\n")
    monkeypatch.delenv("FOMS_ORDER_DEFER")
    _post(env, "cat >> notes.md", "toolu_c2")
    assert _shell("toolu_c2") == ["notes.md"]
