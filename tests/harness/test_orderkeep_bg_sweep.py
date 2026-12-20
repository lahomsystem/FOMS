"""[A3] 일꾼이 뒤로 보낸 Bash 의 끝 알림을 대화 기록에서 줍는 길(`bg_sweep`) 시험.

일꾼 명령의 끝 알림은 프롬프트로 오지 않고 본 창 대화 기록에 `queue-operation` · `queued_command` 줄로만 남는다.
기록 줄은 실제 모양만 본떴다(내용은 지어낸 것). 장부는 `env` 장치가 tmp 로 돌린다.
"""

from __future__ import annotations

import json
from pathlib import Path

from test_orderkeep_edits import (  # noqa: F401 — env 는 pytest 장치
    SID,
    bash,
    edits,
    edits_bash,
    env,
    make_big,
    rows,
    sess,
)

from orderkeep import edits_sweep  # noqa: E402 — 위 가져오기가 훅 폴더를 sys.path 에 넣는다

MAIN = "656a0000-0000-0000-0000-00000000aaaa"


def _note(tid: str, task: str = "bgg3qr4tc", result: str = "") -> str:
    body = f"<task-notification>\n<task-id>{task}</task-id>\n<tool-use-id>{tid}</tool-use-id>\n" \
           f"<output-file>C:\\tmp\\{task}.output</output-file>\n<status>completed</status>\n" \
           f"<summary>Background command finished</summary>\n"
    if result:
        body += f"<result>{result}</result>\n"
    return body + "</task-notification>"


def _enqueue(tid: str, **kw) -> dict:
    return {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-12-12T01:00:00.000Z",
            "sessionId": MAIN, "content": _note(tid, **kw)}


def _queued(tid: str) -> dict:
    return {"parentUuid": "p-1", "isSidechain": True, "agentId": "a1",
            "attachment": {"type": "queued_command", "prompt": _note(tid), "commandMode": "task-notification"},
            "type": "attachment", "sessionId": MAIN}


def _user(tid: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": _note(tid)}]},
            "sessionId": MAIN}


def _write(path: Path, rows: list[dict], mode: str = "w") -> None:
    with path.open(mode, encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _worker_bg(env: dict, tid: str, cmd: str = "python -m pytest -q") -> None:
    """일꾼(agent_id 실림)이 돌린 명령이 180초 만에 저절로 뒤로 넘어간 모양으로 앞 · 뒤 훅을 지난다."""
    extra = {"agent_id": "a1b2c3", "agent_type": "fixer"}
    edits.bash_pre(bash(env, cmd, tid, **extra))
    post = bash(env, cmd, tid, name="edit_bash_bg.json", **extra)
    post["tool_input"].pop("run_in_background", None)
    post["tool_response"] = {"stdout": "Command was moved to the background (ID: bgx" + tid[-4:] + ") after running "
                             "for 180s. Output is being written to: C:\\tmp\\x.output", "stderr": "",
                             "interrupted": False, "isImage": False, "backgroundTaskId": "bgx" + tid[-4:]}
    edits.bash_post(post)


def test_bash_post_keeps_background_task_id(env):
    make_big(env)
    _worker_bg(env, "toolu_w0001")
    rec = json.loads(edits_bash.pre_path(SID, "toolu_w0001").read_text(encoding="utf-8"))
    assert rec["bg"] is True and rec["bg_task_id"] == "bgx0001"


def test_sweep_settles_queue_and_queued_command_and_resumes(env, tmp_path):
    """enqueue · queued_command · user 글 셋 다 줍고, 다른 명령 기록은 남기고, 읽은 곳에서 이어 읽는다."""
    make_big(env)
    for tid in ("toolu_w0001", "toolu_w0002", "toolu_w0003", "toolu_keep1"):
        _worker_bg(env, tid)
    log = tmp_path / "main.jsonl"
    _write(log, [{"type": "queue-operation", "operation": "enqueue", "sessionId": MAIN},
                 _enqueue("toolu_w0001"),
                 {"type": "queue-operation", "operation": "remove", "reason": "absorbed_mid_turn"},
                 _queued("toolu_w0002"),
                 _enqueue("toolu_other", result="옛 알림 인용 <tool-use-id>toolu_keep1</tool-use-id>")])
    done = edits_bash.bg_sweep(SID, str(log))
    assert done == ["toolu_w0001", "toolu_w0002"]
    assert not edits_bash.pre_path(SID, "toolu_w0001").exists()
    assert not edits_bash.pre_path(SID, "toolu_w0002").exists()
    assert edits_bash.pre_path(SID, "toolu_w0003").exists()
    assert edits_bash.pre_path(SID, "toolu_keep1").exists()  # 결과 글 속 인용은 안 걸린다
    pos = json.loads(sess("sweep.json").read_text(encoding="utf-8"))["pos"]
    assert pos == log.stat().st_size
    # 덧붙은 줄만 읽는다: 이미 읽은 enqueue 를 다시 줍지 않고, 반쪽 줄은 다음으로 미룬다
    _write(log, [_user("toolu_w0003")], mode="a")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(_enqueue("toolu_keep1"))[:40])
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_w0003"]
    assert edits_bash.pre_path(SID, "toolu_keep1").exists()
    assert json.loads(sess("sweep.json").read_text(encoding="utf-8"))["pos"] > pos


def test_sweep_restarts_when_transcript_shrinks(env, tmp_path):
    make_big(env)
    log = tmp_path / "main.jsonl"
    _write(log, [{"type": "assistant", "message": {"content": "x" * 500}}])
    assert edits_bash.bg_sweep(SID, str(log)) == []
    _worker_bg(env, "toolu_w0009")
    _write(log, [_enqueue("toolu_w0009")])  # 새로 써서 줄어든 파일
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_w0009"]
    assert not edits_bash.pre_path(SID, "toolu_w0009").exists()


def test_sweep_reads_in_bounded_chunks_and_long_line_head(env, tmp_path, monkeypatch):
    """한 번에 읽는 양에 상한이 있고, 그보다 긴 줄은 머리에서만 알림을 찾고 건너뛴다."""
    make_big(env)
    monkeypatch.setattr(edits_sweep, "SWEEP_MAX_BYTES", 600)
    _worker_bg(env, "toolu_w0005")
    _worker_bg(env, "toolu_w0006")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_w0005", result="긴 결과 " * 400), _queued("toolu_w0006")])
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_w0005"]
    for _ in range(20):
        if edits_bash.bg_sweep(SID, str(log)):
            break
    assert not edits_bash.pre_path(SID, "toolu_w0006").exists()


def test_bash_pre_sweeps_transcript_from_payload(env, tmp_path):
    """다음 Bash 앞 훅이 입력의 `transcript_path` 로 줍는다 — 훅 자리를 따로 걸지 않아도 정리된다."""
    make_big(env)
    _worker_bg(env, "toolu_w0007")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_w0007")])
    edits.bash_pre(bash(env, "echo 1", "toolu_next", transcript_path=str(log)))
    assert not edits_bash.pre_path(SID, "toolu_w0007").exists()


def test_sweep_fails_open_on_missing_or_broken_transcript(env, tmp_path):
    make_big(env)
    assert edits_bash.bg_sweep(SID, str(tmp_path / "none.jsonl")) == []
    bad = tmp_path / "bad.jsonl"
    bad.write_bytes(b"{not json\n\xff\xfe\n")
    assert edits_bash.bg_sweep(SID, str(bad)) == []


def _pending() -> list[str]:
    return json.loads(sess("sweep.json").read_text(encoding="utf-8")).get("pending") or []


def test_bash_pre_sweep_leaves_git_command_to_turn_end_sweep_with_commits(env, tmp_path):
    """앞 훅 줍기엔 커밋 옮기기가 없다. git 이 든 명령은 남겨 두었다가 턴 끝 줍기가 커밋 옮기기와 함께 맞춘다."""
    make_big(env)
    cmd = "python -m pytest -q && git commit -qam done"
    _worker_bg(env, "toolu_g0001", cmd=cmd)
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_g0001")])
    edits.bash_pre(bash(env, "echo 1", "toolu_next", transcript_path=str(log)))
    assert edits_bash.pre_path(SID, "toolu_g0001").exists()
    assert _pending() == ["toolu_g0001"]
    seen: list[dict] = []
    assert edits_bash.bg_sweep(SID, str(log), lambda p=None: seen.append(p) or []) == ["toolu_g0001"]
    assert [p["tool_input"]["command"] for p in seen] == [cmd]
    assert not edits_bash.pre_path(SID, "toolu_g0001").exists()
    assert _pending() == []


def test_sweep_one_failure_keeps_others_and_retries_next_time(env, tmp_path, monkeypatch):
    """한 알림이 잠금 시간 초과로 깨져도 같은 덩어리의 나머지는 맞추고, 깨진 것은 다음 줍기가 다시 맞춘다."""
    make_big(env)
    for tid in ("toolu_f0001", "toolu_f0002"):
        _worker_bg(env, tid)
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_f0001"), _enqueue("toolu_f0002")])
    real = edits_bash.settle

    def flaky(sid, tid, *a, **kw):
        if tid == "toolu_f0001":
            raise TimeoutError("잠금 시간 초과")
        return real(sid, tid, *a, **kw)

    monkeypatch.setattr(edits_bash, "settle", flaky)
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_f0002"]
    assert edits_bash.pre_path(SID, "toolu_f0001").exists()  # 쥐었던 기록은 제 이름으로 돌아온다
    assert not edits_bash.pre_path(SID, "toolu_f0001").with_suffix(".claim").exists()
    assert _pending() == ["toolu_f0001"]
    assert json.loads(sess("sweep.json").read_text(encoding="utf-8"))["pos"] == log.stat().st_size
    monkeypatch.setattr(edits_bash, "settle", real)
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_f0001"]  # 새 줄이 없어도 남은 것을 다시 맞춘다
    assert _pending() == []


def test_bash_pre_sweep_reuses_its_git_status_for_same_repo(env, tmp_path, monkeypatch):
    """앞 훅이 부른 git status 하나를 같은 저장소 기록 맞추기에 같이 쓴다 — 알림마다 git 을 더 부르지 않는다."""
    make_big(env)
    tids = ["toolu_c0001", "toolu_c0002", "toolu_c0003"]
    for tid in tids:
        _worker_bg(env, tid)
    (env["repo"] / "static" / "late.css").write_text("b{}\n", encoding="utf-8")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue(t) for t in tids])
    seen: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: seen.append(repo) or real(repo, watch))
    edits.bash_pre(bash(env, "echo 1", "toolu_next", transcript_path=str(log)))
    assert not any(edits_bash.pre_path(SID, t).exists() for t in tids)
    assert len(seen) == 1
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell" and r["tool_use_id"] in tids]
    assert "static/late.css" in {r["path"] for r in shell}


def test_same_notification_settled_by_two_hooks_writes_shell_once(env, tmp_path, monkeypatch):
    """본 창과 일꾼 앞 훅이 같은 알림을 함께 주워도 앞 기록을 먼저 쥔 쪽만 맞춘다."""
    make_big(env)
    _worker_bg(env, "toolu_r0001")
    (env["repo"] / "static" / "race.css").write_text("r{}\n", encoding="utf-8")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_r0001")])
    real = edits_bash.settle
    other: list = []

    def racing(sid, tid, *a, **kw):
        if not other:  # 맞추는 사이 다른 훅이 같은 알림을 맞추러 들어온다
            other.append(edits_bash.bg_settle(tid, sid))
        return real(sid, tid, *a, **kw)

    monkeypatch.setattr(edits_bash, "settle", racing)
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_r0001"]
    assert other == [[]]
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell" and r["path"] == "static/race.css"]
    assert len(shell) == 1


def test_quoted_or_non_enqueue_notification_is_not_settled(env, tmp_path):
    """글 첫머리가 알림이 아닌 사람 글 속 인용, `enqueue` 가 아닌 큐 줄은 끝난 것으로 치지 않는다."""
    make_big(env)
    _worker_bg(env, "toolu_q0001")
    _worker_bg(env, "toolu_q0002")
    log = tmp_path / "main.jsonl"
    _write(log, [{"type": "user", "message": {"role": "user", "content": "이 알림 뭐예요?\n" + _note("toolu_q0001")}},
                 {"type": "queue-operation", "operation": "remove", "content": _note("toolu_q0002")}])
    assert edits_bash.bg_sweep(SID, str(log)) == []
    assert edits_bash.pre_path(SID, "toolu_q0001").exists()
    assert edits_bash.pre_path(SID, "toolu_q0002").exists()


def test_sweep_restarts_on_other_transcript_even_if_longer(env, tmp_path):
    """다른 대화 기록이면 그쪽이 더 길어도 처음부터 읽는다."""
    make_big(env)
    _worker_bg(env, "toolu_p0001")
    first = tmp_path / "a.jsonl"
    _write(first, [{"type": "assistant", "message": {"content": "x" * 300}}])
    assert edits_bash.bg_sweep(SID, str(first)) == []
    second = tmp_path / "b.jsonl"
    _write(second, [_enqueue("toolu_p0001"), {"type": "assistant", "message": {"content": "y" * 800}}])
    assert edits_bash.bg_sweep(SID, str(second)) == ["toolu_p0001"]


def test_long_line_tail_is_not_read_as_its_own_line(env, tmp_path, monkeypatch):
    """한 번 읽을 양보다 긴 줄의 꼬리는 그 자리가 알림 글처럼 보여도 따로 읽지 않는다."""
    make_big(env)
    monkeypatch.setattr(edits_sweep, "SWEEP_MAX_BYTES", 600)
    _worker_bg(env, "toolu_t0001")
    log = tmp_path / "main.jsonl"
    log.write_bytes(b"x" * 600 + json.dumps(_user("toolu_t0001")).encode("utf-8") + b"\n")
    for _ in range(4):
        assert edits_bash.bg_sweep(SID, str(log)) == []
    assert edits_bash.pre_path(SID, "toolu_t0001").exists()


def test_left_claim_stays_pending_and_stale_claim_is_retried(env, tmp_path):
    """쥔 훅이 맞추다 죽어 `.claim` 만 남아도 줍기 목록에서 빠지지 않고, 5분 넘으면 되돌려 다시 맞춘다."""
    import os
    import time

    make_big(env)
    _worker_bg(env, "toolu_s0001")
    (env["repo"] / "static" / "stale.css").write_text("s{}\n", encoding="utf-8")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_s0001")])
    claim = edits_bash.claim_pre(SID, "toolu_s0001")  # 쥔 훅이 여기서 죽었다
    assert edits_bash.bg_sweep(SID, str(log)) == []  # 아직 5분 안 — 누가 맞추는 중일 수 있다
    assert claim.exists() and _pending() == ["toolu_s0001"]
    past = time.time() - edits_sweep.STALE_CLAIM_SECONDS - 5
    os.utime(claim, (past, past))
    assert edits_bash.bg_sweep(SID, str(log)) == ["toolu_s0001"]  # 새 줄이 없어도 남은 것을 다시 맞춘다
    assert not claim.exists() and not edits_bash.pre_path(SID, "toolu_s0001").exists()
    assert _pending() == []
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell" and r["path"] == "static/stale.css"]
    assert len(shell) == 1


def test_claim_marks_time_it_was_taken(env):
    """`.claim` 의 때는 쥔 때다 — 앞 기록이 오래전에 적혔어도 막 쥔 것을 죽은 것으로 보지 않는다."""
    import os
    import time

    make_big(env)
    _worker_bg(env, "toolu_s0002")
    src = edits_bash.pre_path(SID, "toolu_s0002")
    past = time.time() - 3600
    os.utime(src, (past, past))
    claim = edits_bash.claim_pre(SID, "toolu_s0002")
    assert time.time() - claim.stat().st_mtime < edits_sweep.STALE_CLAIM_SECONDS


def test_turn_end_sweep_calls_git_status_once_per_repo(env, tmp_path, monkeypatch):
    """턴 끝 · 판정 끝 줍기(따로 넘긴 status_cache 없음)도 한 번 줍는 안에서 같은 저장소 git status 는 한 번이다."""
    make_big(env)
    tids = ["toolu_n0001", "toolu_n0002", "toolu_n0003"]
    for tid in tids:
        _worker_bg(env, tid)
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue(t) for t in tids])
    seen: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: seen.append(repo) or real(repo, watch))
    assert edits_bash.bg_sweep(SID, str(log), lambda p=None: []) == tids
    assert len(seen) == 1


def test_sweep_skips_rewriting_state_when_nothing_changed(env, tmp_path, monkeypatch):
    """새 줄도 남은 것도 그대로면 `sweep.json` 을 다시 쓰지 않는다."""
    make_big(env)
    log = tmp_path / "main.jsonl"
    _write(log, [{"type": "assistant", "message": {"content": "x" * 100}}])
    assert edits_bash.bg_sweep(SID, str(log)) == []
    writes: list[str] = []
    real = edits_sweep.core.dump_json
    monkeypatch.setattr(edits_sweep.core, "dump_json", lambda p, o: writes.append(Path(p).name) or real(p, o))
    assert edits_bash.bg_sweep(SID, str(log)) == []
    assert "sweep.json" not in writes
    _write(log, [{"type": "assistant", "message": {"content": "y"}}], mode="a")
    edits_bash.bg_sweep(SID, str(log))
    assert writes == ["sweep.json"]  # 읽은 곳이 바뀌면 쓴다


def test_sweep_does_not_run_commits_for_record_held_by_other_hook(env, tmp_path, monkeypatch):
    """줍기는 앞 기록을 못 쥐면(다른 훅이 먼저 쥐었으면) 커밋 옮기기도 부르지 않는다 — 그 알림은 쥔 쪽 몫이다."""
    make_big(env)
    _worker_bg(env, "toolu_h0001", cmd="git commit -qam x")
    log = tmp_path / "main.jsonl"
    _write(log, [_enqueue("toolu_h0001")])
    monkeypatch.setattr(edits_bash, "claim_pre", lambda sid, tid: None)
    seen: list = []
    assert edits_bash.bg_sweep(SID, str(log), lambda p=None: seen.append(p) or []) == []
    assert seen == []
