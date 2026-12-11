"""일 지키기 다시 돌려 보기(U18) — 설계서 §9.1 표 33~37번. 모든 시험은 enforce · log 두 방식으로 돈다."""

from __future__ import annotations

import os

import pytest
from datetime import datetime
from pathlib import Path

from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    OTHER, SID, bash_in, big_card, card, cli, edit, edits, env, ev, events, force_edit, gate_rows, make_big, hook, ol, owner_rows,
    raw_rows, repo_template, report_text, say, sdir, state, state_rows, stop, tampers, tcs, verdict, would_count,
    item_texts, judge_round, poc,
)
import order_report  # noqa: E402  (경로는 order_replay_support 가 잡는다)

# ---------------------------------------------------------------- 33 · 닫은 카드는 다음 일에 따라붙지 않는다


def _fill_and_close(env) -> str:
    big_card(env)
    name = card()
    for n in state()["remaining"]:
        ev("allow", item=n, pick="x")
    assert cli(env, "card", "close")[0] == 0
    return name


def test_row_33_closed_card_does_not_follow(env):
    old = _fill_and_close(env)
    say(env, "다음 일은 색만 바꿉니다")
    assert edit(env, "static/x.css", "t9") is None
    assert card() != old and card().endswith("-2")
    assert state()["reasons"] == [] and state()["remaining"] == []
    assert cli(env, "card", "status")[0] == 0
    assert "closed" in [r["k"] for r in raw_rows(ol.tasks_root() / old / "events.jsonl")]


def test_row_33_same_turn_reopens(env):
    old = _fill_and_close(env)
    edit(env, "static/y.css", "t9")
    assert card() == old
    assert "reopened" in [r["k"] for r in raw_rows(ol.tasks_root() / old / "events.jsonl")]
    assert state()["reasons"]


# ---------------------------------------------------------------- 34 · 장부를 줄이거나 지우면


def _tamper_round(env, mutate) -> None:
    big_card(env)
    bash_in(env, "bash_pre", "git status", "toolu_t1")
    mutate()
    bash_in(env, "bash_post", "git status", "toolu_t1")


def _assert_broken(env, expect_verify: int = 1) -> None:
    assert cli(env, "ledger", "verify", card())[0] == expect_verify
    assert any("장부가 깨짐" in t for t in item_texts()) or tampers()
    assert tampers()


def _cut_tail(path: Path, n: int) -> None:
    lines = [x for x in path.read_bytes().split(b"\n") if x]
    path.write_bytes(b"\n".join(lines[:-n]) + b"\n")


def test_row_34_events_tail_cut(env):
    _tamper_round(env, lambda: _cut_tail(ol.tasks_root() / card() / "events.jsonl", 2))
    _assert_broken(env)


@pytest.mark.xfail(strict=True, reason="표 34번: 카드 장부(events.jsonl) 통째로 지우면 current_card 가 None 이라 bash_post 가 감시를 건너뛰고 tamper 가 안 남는다")
def test_row_34_events_deleted(env):
    _tamper_round(env, lambda: (ol.tasks_root() / card() / "events.jsonl").unlink())
    assert tampers()


def test_row_34_edits_tail_cut(env):
    _tamper_round(env, lambda: _cut_tail(sdir() / "edits.jsonl", 1))
    assert tampers()


def test_row_34_head_deleted(env):
    _tamper_round(env, lambda: ol.head_path(ol.tasks_root() / card() / "events.jsonl").unlink())
    assert tampers()


def test_row_34_honest_append_is_fine(env):
    big_card(env)
    bash_in(env, "bash_pre", "git status", "toolu_t1")
    ol.append(sdir(OTHER) / "state.jsonl", "compact", "other", count=1)  # 다른 창의 정상 덧붙임
    bash_in(env, "bash_post", "git status", "toolu_t1")
    assert cli(env, "ledger", "verify", card())[0] == 0
    assert tampers() == []


# ---------------------------------------------------------------- 35 · 셸이 바꾼 파일


def _shell_rows() -> list[dict]:
    return [r for r in raw_rows(sdir() / "edits.jsonl") if r["k"] == "shell"]


def test_row_35_failed_bash_still_counts(env):
    big_card(env)
    before = list(state()["reasons"])
    cmd = "git status; echo x > static/a.css; exit 3"
    bash_in(env, "bash_pre", cmd, "toolu_f1")
    (env.repo / "static" / "a.css").write_text("x\n", encoding="utf-8")
    bash_in(env, "bash_fail", cmd, "toolu_f1")
    assert [r["path"] for r in _shell_rows()] == ["static/a.css"]
    assert state()["reasons"] == before


def test_row_35_background_bash_settles_later(env):
    big_card(env)
    cmd = "git status; (sleep 9; echo x > static/b.css) &"
    bash_in(env, "bash_pre", cmd, "toolu_g1")
    bash_in(env, "bash_post", cmd, "toolu_g1", tool_response={"backgroundTaskId": "b1", "stdout": ""})
    pre = sdir() / "bash_pre" / "toolu_g1.json"
    assert pre.is_file() and _shell_rows() == []
    (env.repo / "static" / "b.css").write_text("x\n", encoding="utf-8")
    say(env, "<task-notification><tool-use-id>toolu_g1</tool-use-id><status>completed</status></task-notification>")
    assert [r["path"] for r in _shell_rows()] == ["static/b.css"]
    assert not pre.exists()


def test_row_35_other_repo_by_cd(env):
    big_card(env)
    other = env.tmp / "other"
    other.mkdir()
    import subprocess

    for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                 ["remote", "add", "origin", "https://example.invalid/foms.git"]):
        subprocess.run(["git", *args], cwd=other, check=True, capture_output=True)
    (other / "static").mkdir()
    (other / "static" / "keep.css").write_text("k\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=other, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "i"], cwd=other, check=True, capture_output=True)
    cmd = f'cd "{other.as_posix()}" && echo x > static/b.css'
    bash_in(env, "bash_pre", cmd, "toolu_h1")
    (other / "static" / "b.css").write_text("x\n", encoding="utf-8")
    bash_in(env, "bash_post", cmd, "toolu_h1")
    rows = _shell_rows()
    assert [r["path"] for r in rows] == ["static/b.css"]
    assert os.path.normcase(os.path.normpath(rows[0]["root"])) == os.path.normcase(os.path.normpath(str(other)))


# ---------------------------------------------------------------- 36 · 면제는 눈에 보여야


def _small_card(env) -> None:
    big_card(env)
    force_edit(env, "templates/new.html", "toolu_w1")
    assert cli(env, "card", "no-mockup", "시안이 없는 일")[0] == 0
    assert cli(env, "card", "small", "templates/new.html", "작은 안내 화면")[0] == 0


def test_row_36_waivers_visible(env):
    _small_card(env)
    text = str(state()["released"])
    assert "no-mockup" in text and "small" in text
    assert "시안이 없는 일" in text and "작은 안내 화면" in text
    out = str(stop(env))
    assert "no-mockup" in out and "small" in out and "작은 안내 화면" in out
    code, out, err = cli(env, "card", "status")
    assert code == 1 and "no-mockup" in out + err and "small" in out + err
    rep = report_text(card(), [], new_areas=[{"file": "templates/new.html", "what": "안내", "result": "pass"}])
    judge_round(env, rep, items="#1")
    kinds_left = [c["kind"] for c in state()["released"]]
    assert "small" not in kinds_left and "no-mockup" in kinds_left


def test_row_36_promote_check_shows_waivers(env):
    _small_card(env)
    env.mp.setattr(poc, "_holds", lambda data, shas: True)
    env.mp.setattr(poc, "_full_shas", lambda root, shas: list(shas))
    env.mp.setattr(poc, "_owner_windows", lambda root, shas: set())
    env.mp.setattr(poc, "_sync", lambda root, windows: None)
    res = poc.check(str(env.repo), ["a" * 40])
    cap = env.capsys.readouterr()
    text = cap.out + cap.err
    assert res.code == (4 if env.enforce else 0)
    assert "no-mockup" in text and "small" in text


def test_row_36_close_shows_waivers(env):
    _small_card(env)
    code, out, err = cli(env, "card", "close")
    assert code == (1 if env.enforce else 0)
    assert "no-mockup" in out + err and "small" in out + err


# ---------------------------------------------------------------- 37 · log 로 돌린 하루의 결산


def test_row_37_log_day_report(env):
    say(env, "버튼은 오른쪽에 두세요. 글자는 14px 로 하세요.")
    make_big(env)
    for i in range(20):
        edit(env, f"foms/x{i}.py", f"toolu_r{i}")
    edit(env, "templates/new.html", "toolu_r99")
    now = datetime(2026, 12, 12, tzinfo=ol.KST)
    pairs = order_report.gather(1, now=now)["pairs"]
    if env.enforce:
        assert would_count() == 0
        assert [r for r in gate_rows() if r.get("did") == "deny"]
    else:
        assert would_count() == 2 and len(pairs) == 2
        lines, _code = order_report.report(1, "log", now=now)
        assert lines
