"""일 지키기 다시 돌려 보기(U18) — 설계서 §9.1 표 33~37번. 모든 시험은 enforce · log 두 방식으로 돈다."""

from __future__ import annotations

import os

from datetime import datetime
from pathlib import Path

from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    OTHER, SID, assert_close_blocked, bash_in, big_card, card, cli, edit, edits, env, ev, events, force_edit,
    gate_rows, make_big, hook, item_no, ol, owner_rows, raw_rows, repo_template, report_text, say, sdir, state,
    state_rows, stop, tampers, tcs, verdict, would_count, item_texts, judge_round, poc,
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


def _assert_broken(env, card_verify: int = 1, why: str = "") -> None:
    """표 34: `verify <카드>` · 인자 없는 `verify` 끝 코드, "장부가 깨짐" 항목, tamper 줄, 닫히지 않음."""
    code, out, _ = cli(env, "ledger", "verify", card())
    assert code == card_verify, out
    code, out, _ = cli(env, "ledger", "verify")
    assert code == 1 and why in out, out
    assert "장부가 깨짐" in item_texts(), item_texts()
    assert item_no(text="장부가 깨짐") in state()["remaining"]
    assert tampers()
    assert state()["big"]
    assert_close_blocked(env, "장부가 깨짐")


def _cut_tail(path: Path, n: int) -> None:
    lines = [x for x in path.read_bytes().split(b"\n") if x]
    path.write_bytes(b"\n".join(lines[:-n]) + b"\n")


def test_row_34_events_tail_cut(env):
    _tamper_round(env, lambda: _cut_tail(ol.tasks_root() / card() / "events.jsonl", 2))
    _assert_broken(env, why="끝이 어긋납니다")


def test_row_34_events_deleted(env):
    _tamper_round(env, lambda: (ol.tasks_root() / card() / "events.jsonl").unlink())
    assert cli(env, "ledger", "verify", card())[0] == 1
    code, out, _ = cli(env, "ledger", "verify")
    assert code == 1 and "통째로 없어졌습니다" in out, out
    assert item_texts() == ["장부가 깨짐"] and state()["remaining"] == [1]
    assert [t["why"] for t in tampers()] == ["장부 파일이 없어졌습니다"]
    code, _, err = cli(env, "card", "close")  # 통째로 지운 카드는 어느 방식에서도 닫히지 않는다
    assert code == 2 and "통째로 없어져" in err, err


def test_row_34_edits_tail_cut(env):
    _tamper_round(env, lambda: _cut_tail(sdir() / "edits.jsonl", 1))
    assert state()["reasons"] == []  # 고친 파일 줄이 줄어 사유가 꺼져도
    _assert_broken(env, card_verify=0, why="edits.jsonl: 끝이 어긋납니다")  # 카드 장부는 멀쩡, 창 장부가 깨짐


def test_row_34_head_deleted(env):
    _tamper_round(env, lambda: ol.head_path(ol.tasks_root() / card() / "events.jsonl").unlink())
    _assert_broken(env, why="`.head` 가 없습니다")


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


MOCKUP_ORDER = "이 화면은 시안 그대로 만들어 주세요. 버튼은 오른쪽에 두세요."
WAIVER_TEXTS = ("no-mockup", "시안이 없는 일", "small", "작은 안내 화면")


def _small_card(env) -> None:
    """시안 사유가 선 큰 일 카드에 판정 합격이 없는 `no-mockup` · `small` 줄."""
    big_card(env, MOCKUP_ORDER)
    assert "mockup" in state()["reasons"]
    force_edit(env, "templates/new.html", "toolu_w1")
    assert cli(env, "card", "no-mockup", "시안이 없는 일")[0] == 0
    assert cli(env, "card", "small", "templates/new.html", "작은 안내 화면")[0] == 0


def test_row_36_waivers_visible(env):
    _small_card(env)
    text = str(state()["released"])
    assert all(w in text for w in WAIVER_TEXTS), text
    out = stop(env)
    assert all(w in out["systemMessage"] for w in WAIVER_TEXTS), out
    code, out, err = cli(env, "card", "status")
    assert code == 1 and all(w in out + err for w in WAIVER_TEXTS)
    cover = item_no(auto="cover")  # 시안 사유 카드의 "시안 칸 적기" — no-mockup 에 합격을 주는 자리
    rep = report_text(card(), [verdict(cover)],
                      new_areas=[{"file": "templates/new.html", "what": "안내", "result": "pass"}])
    judge_round(env, rep, items=f"#{cover}")
    assert state()["released"] == []  # 두 줄 모두 합격으로 거둬진다
    assert cover not in state()["remaining"]
    for n in state()["remaining"]:
        ev("allow", item=n, pick="x")
    assert cli(env, "card", "close")[0] == 0
    assert would_count("close-remaining") == 0


def test_row_36_promote_check_shows_waivers(env):
    _small_card(env)
    env.mp.setattr(poc, "_holds", lambda data, shas: True)
    env.mp.setattr(poc, "_full_shas", lambda root, shas: list(shas))
    env.mp.setattr(poc, "_owner_windows", lambda root, shas: set())
    env.mp.setattr(poc, "_sync", lambda root, windows: None)
    res = poc.check(str(env.repo), ["a" * 40])
    cap = env.capsys.readouterr()
    text = cap.out + cap.err
    assert res.code == 0  # 12-15: 불합격 판정이 없으면 막지 않는다 — 풀어 준 줄은 경고 + PR 본문으로 보인다
    assert "풀어 준 줄 2개" in text, text
    assert all(w in "\n".join(res.notes) for w in WAIVER_TEXTS), res.notes


def test_row_36_close_shows_waivers(env):
    _small_card(env)
    code, out, err = cli(env, "card", "close")
    assert code == (1 if env.enforce else 0)
    assert all(w in out + err for w in WAIVER_TEXTS), out + err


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
