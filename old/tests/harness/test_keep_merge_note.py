"""운영 병합이 정말 됐는지 확인해 적고, 허락하신 말씀을 보고에 적게 한다(`keep/merge_note.py`). 깃허브는 늘 가짜다."""
from __future__ import annotations

import subprocess
from itertools import count
from types import SimpleNamespace

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    SID, answer, ask_github, clock, env, given, judge_run, keep, log_rows, merge_note, rows, say, words,
)

OTHER = "bbbb2222-0000"
MERGE = "gh pr merge 12 --merge"
_NEW = count(1)


@pytest.fixture
def github(env, monkeypatch):
    """가짜 깃허브. `merged` 에 든 PR 은 운영에 합쳐졌고, `other` 에 든 PR 은 다른 가지로 간다. 물은 번호는 `asked` 에 쌓인다."""
    fake = SimpleNamespace(merged=set(), other=set(), asked=[])

    def view(pr: str, seconds: float) -> str:
        assert 0 < seconds <= 5
        fake.asked.append(pr)
        return merge_note.OTHER if pr in fake.other else "MERGED" if pr in fake.merged else "OPEN"

    monkeypatch.setattr(merge_note, "state_on_github", view)
    return fake


def bash(command: str, out: str = "", sid: str = SID, **response) -> str:
    """셸 명령이 `out` 을 찍고 끝났다. 훅이 낸 글을 돌려준다."""
    return merge_note.note(given("edit_bash_post", session_id=sid, tool_input={"command": command}, tool_use_id=f"toolu_{next(_NEW)}",
                                 tool_response={"stdout": out, "stderr": "", "interrupted": False, "isImage": False, **response}))


def in_background(command: str, sid: str = SID) -> str:
    """뒤에서 돌린 명령. 훅은 명령이 끝날 때가 아니라 시작할 때 오고, 결과에 `backgroundTaskId` 가 있다."""
    more = given("edit_bash_bg")
    return merge_note.note({**more, "session_id": sid, "tool_use_id": f"toolu_{next(_NEW)}", "tool_input": {**more["tool_input"], "command": command}})


def promoted(sid: str = SID) -> list[tuple]:
    return [(r["pr"], r["upto"], r["bg"]) for r in rows(sid) if r["k"] == "promoted"]


# ---------------------------------------------------------------- 됐는지 알아보기

def test_the_whole_text_after_a_merge(env, monkeypatch):
    """할 일 → 최근 말씀 → 남은 '안 됐다' 차례로 알린다. 깃허브가 답하지 않을 때라, 결과에 보이는 `MERGED` 를 믿은 것이다."""
    clock(monkeypatch, "2026-12-24T07:11:00+09:00")
    say("단추는 오른쪽에 두세요")
    answer("운영에 올릴까요?", "네, 올리기", ("네, 올리기", "나중에"))
    judge_run.finish(given("judge_stop_items"))
    assert bash(MERGE, "MERGED") == """운영에 올라갔습니다(#12). 보고에 허락하신 말씀의 번호와 원문을 적으십시오. 없으면 '허락 말씀 없이 올렸습니다'라고 적으십시오.

올리기 전에 하신 가장 최근 말씀들입니다. 앞의 숫자가 번호입니다.
[1] 12-24 07:11  단추는 오른쪽에 두세요
[2] 12-24 07:11  답: 운영에 올릴까요? → 네, 올리기

판정에서 '안 됐다'로 나와 아직 남은 것입니다. 고치거나, 그대로 두는 까닭을 보고에 적으십시오.
- [2] 글자는 크게 — 그대로 13px 입니다 (static/css/demo.css:40)"""
    row = rows()[-1]
    assert promoted() == [("12", 2, False)] and row["tool_use_id"].startswith("toolu_") and row["by"] == merge_note.BY
    assert log_rows("merge") == []


@pytest.mark.parametrize("out", ["", "✓ 병합했습니다", "MERGED"])
def test_github_is_asked_once(github, out):
    """병합 명령마다 깃허브에 한 번 묻는다. 합쳐졌다고 할 때만 적는다. 결과에 무엇이 찍혔든 깃허브의 답이 먼저다."""
    say("운영에 올려 주세요")
    assert bash(MERGE, out) == "" and github.asked == ["12"] and promoted() == []
    assert [(r["s"], r["state"], r["pr"], r["upto"], r["bg"]) for r in log_rows("merge")] == [(SID, "wait", "12", 1, False)]
    github.merged.add("12")
    assert bash(MERGE, out).startswith("운영에 올라갔습니다(#12).") and github.asked == ["12"] * 2 and promoted() == [("12", 1, False)]


@pytest.mark.parametrize("out", ["MERGED", '{"state":"MERGED"}', "state:\tMERGED\n", "2026-12-24 MERGED main", "끝\nMERGED"])
def test_what_counts_as_proof(env, out):
    """깃허브가 답하지 않으면 결과에 찍힌 `MERGED` 를 믿는다."""
    say("올려 주세요")
    assert bash(MERGE, out) and promoted() == [("12", 1, False)]


@pytest.mark.parametrize("out", ["", "✓ 병합했습니다", "MERGED=0a1b2c3", "x=MERGED", "UNMERGED", "MERGED_AT", "Merged pull request"])
def test_what_is_not_proof(env, out):
    """깃허브도 답하지 않고 결과에도 `MERGED` 가 없거나, 병합이 안 됐어도 찍힐 수 있는 꼴이면 적지 않는다."""
    assert bash(MERGE, out) == "" and promoted() == [] and [r["state"] for r in log_rows("merge")] == ["wait"]


def test_a_merge_into_another_branch_is_not_told(github):
    """`deploy` 로 가는 PR 은 합쳐져도 운영에 올라간 것이 아니다. 알리지도, 말씀 사이에 금을 긋지도, 다시 묻지도 않는다."""
    github.other |= {"12", "13"}
    assert bash(MERGE, "MERGED") == in_background("gh pr merge 13") == bash("cat out.txt", "MERGED") == bash("cat out.txt", "MERGED") == ""
    assert github.asked == ["12", "13"] and promoted() == []
    assert [(r["pr"], r["state"]) for r in log_rows("merge")] == [("12", "other"), ("13", "wait"), ("13", "other")]
    assert bash(MERGE, "MERGED", backgroundTaskId="b0gcng4ya") == "" and github.asked == ["12", "13", "12"]     # 찍고 나서 뒤로 넘어간 명령


def test_proof_may_come_on_the_error_side(env):
    assert bash(MERGE, stderr="MERGED") and bash("gh pr merge 13", "", stdout=None, stderr="state: MERGED")
    assert promoted() == [("12", 0, False), ("13", 0, False)]


def test_one_word_does_not_prove_two_merges(github):
    """한 명령에서 둘을 병합했으면 `MERGED` 하나로는 어느 것인지 모른다. 하나씩 묻는다."""
    github.merged.add("13")
    out = bash("gh pr merge 12 --merge; gh pr merge 13 --merge", "MERGED")
    assert out.startswith("운영에 올라갔습니다(#13).") and promoted() == [("13", 0, False)]
    github.merged |= {"12", "14"}
    assert bash("gh pr merge 14 --merge", "MERGED").startswith("운영에 올라갔습니다(#14 · #12).")
    assert promoted() == [("13", 0, False), ("14", 0, False), ("12", 0, False)]


def test_a_word_on_screen_proves_only_the_merge_just_made(env):
    """깃허브가 답하지 않을 때 화면의 `MERGED` 로 적는 것은 방금 한 병합 하나뿐이다. 둘을 함께 했거나 앞서 기다리던 것은 그대로 둔다."""
    assert bash("gh pr merge 12; gh pr merge 13", "MERGED") == "" and promoted() == []
    assert bash("gh pr merge 14", "MERGED").startswith("운영에 올라갔습니다(#14).") and promoted() == [("14", 0, False)]
    assert [(r["pr"], r["state"]) for r in log_rows("merge")] == [("12", "wait"), ("13", "wait")]


def test_the_same_pull_request_is_told_once(github):
    github.merged.add("12")
    assert bash(MERGE, "MERGED")
    assert bash(MERGE, "MERGED") == bash(MERGE) == bash("gh pr view 12", "MERGED") == ""
    assert promoted() == [("12", 0, False)] and github.asked == ["12"] and log_rows("merge") == []


def test_two_hooks_at_once_write_and_tell_once(env, monkeypatch):
    """함께 온 두 훅은 저마다 적히기 전의 장부를 읽는다. 잠근 뒤에 다시 보고 하나만 적는다."""
    say("올려 주세요")
    before = words.load(SID)
    assert bash(MERGE, "MERGED")
    with monkeypatch.context() as patch:
        patch.setattr(words, "load", lambda sid: before)
        assert bash(MERGE, "MERGED") == ""
    assert promoted() == [("12", 1, False)]


def test_a_merge_without_a_number_is_told_too(github):
    """번호를 읽지 못한 병합도 `MERGED` 가 보이면 적는다. 안 보이면 물을 번호가 없어 적지 않는다."""
    say("올려 주세요")
    assert bash("gh pr merge --merge 2>&1") == "" and github.asked == [] and promoted() == []
    assert bash("gh pr merge --merge", "MERGED").startswith("운영에 올라갔습니다. 보고에")
    assert bash("gh pr merge --merge", "MERGED").startswith("운영에 올라갔습니다. 보고에")      # 다음 병합은 다른 일이다
    assert promoted() == [("", 1, False)] * 2


def test_an_earlier_merge_shows_as_a_line_between_the_words(env, monkeypatch):
    """앞서 올린 자리에는 금이 보인다. 그때의 허락을 이번 허락으로 잘못 옮겨 적지 않게 한다."""
    clock(monkeypatch, "2026-12-24T07:11:00+09:00")
    say("올려 주세요")
    bash(MERGE, "MERGED")
    say("목록도 고쳐 주세요")
    assert """
[1] 12-24 07:11  올려 주세요
── 여기까지 운영에 올렸습니다(12-24 07:11, #12) ──
[3] 12-24 07:11  목록도 고쳐 주세요""" in bash("gh pr merge 13", "MERGED")       # 금도 장부의 한 줄이라 번호를 하나 쓴다


# ---------------------------------------------------------------- 나중에 확인하기

def test_a_background_merge_is_written_when_it_shows(github):
    """뒤에서 돌린 병합은 끝난 것이 보일 때 적는다. 금은 병합을 시킨 때의 말씀에 긋고, 그 뒤 말씀은 보이지 않는다."""
    say("운영에 올려 주세요")
    assert in_background(MERGE) == "" and github.asked == [] and promoted() == []       # 이제 막 시작했다
    say("다음은 목록을 고쳐 주세요")
    github.merged.add("12")
    assert bash("ls") == "" and github.asked == []
    out = bash("cat C:/tmp/scratch/tasks/b0gcng4ya.output", "MERGED")
    assert "운영에 올려 주세요" in out and "목록을 고쳐" not in out
    assert promoted() == [("12", 1, True)] and github.asked == ["12"]
    assert bash("cat C:/tmp/scratch/tasks/b0gcng4ya.output", "MERGED") == "" and github.asked == ["12"]


def test_an_unconfirmed_merge_is_asked_again_at_the_next_one(github):
    """확인하지 못한 병합은 이 창에서 병합을 또 할 때 다시 묻는다. 같은 PR 을 다시 병합했으면 그 병합으로 친다.

    둘이 함께 확인되면 나중 병합 때까지의 말씀을 보인다.
    """
    say("올려 주세요")
    bash(MERGE)
    bash("gh pr merge 13 --merge")
    assert github.asked == ["12", "13", "12"] and promoted() == []
    assert [r["pr"] for r in log_rows("merge")] == ["12", "13"]        # 다시 물었다고 또 적지 않는다. 하루는 시킨 때부터 센다
    say("다시 올려 주세요")
    github.merged |= {"12", "13"}
    out = bash("gh pr merge 13 --merge")
    assert out.startswith("운영에 올라갔습니다(#13 · #12).") and out.endswith("  다시 올려 주세요")
    assert promoted() == [("13", 2, False), ("12", 1, False)]


def test_starting_a_merge_in_the_background_asks_about_the_earlier_one(github):
    """이제 막 시작한 병합은 물어도 소용없다. 앞서 기다리던 병합은 그때 묻는다."""
    in_background(MERGE)
    github.merged |= {"12", "13"}
    assert in_background("gh pr merge 13").startswith("운영에 올라갔습니다(#12).")
    assert github.asked == ["12"] and promoted() == [("12", 0, True)]


def test_a_merge_of_another_window_is_left_alone(github):
    """기록은 창들이 함께 쓴다. 다른 창이 기다리는 병합을 제 것으로 적지 않는다."""
    in_background(MERGE, OTHER)
    github.merged.add("12")
    assert bash("cat out.txt", "MERGED") == "" and github.asked == []
    assert bash("cat out.txt", "MERGED", OTHER) and promoted(OTHER) == [("12", 0, True)]


def test_a_day_later_it_is_not_asked_any_more(github, monkeypatch):
    with monkeypatch.context() as patch:
        clock(patch, "2026-01-02T09:00:00+09:00")
        in_background(MERGE)
    github.merged.add("12")
    assert bash("cat out.txt", "MERGED") == "" and github.asked == []


@pytest.mark.parametrize("bad", [{"t": "어제"}, {"t": None}, {"pr": 12}, {"pr": ["12"]}, {"pr": ""}, {"upto": "1"}, {"upto": None}, {"state": None}])
def test_a_broken_waiting_line_is_passed_over(github, bad):
    """기록 한 줄이 이상해도 다른 병합은 적는다."""
    in_background("gh pr merge 13")
    keep.append_line(keep.log_file(), {**log_rows("merge")[0], "pr": "12", **bad})
    github.merged |= {"12", "13"}
    assert bash("cat out.txt", "MERGED").startswith("운영에 올라갔습니다(#13).")
    assert promoted() == [("13", 0, True)] and github.asked == ["13"]


def test_asking_stops_after_six_seconds_in_all(env, monkeypatch):
    """한 번에 5초, 모두 합쳐 6초까지만 묻는다. 마지막에 시킨 것부터 묻고, 시간이 다 되면 다음번으로 미룬다."""
    now, seen = [100.0], []

    def slow(pr: str, seconds: float) -> str:
        seen.append((pr, seconds))
        now[0] += seconds
        return ""

    monkeypatch.setattr(merge_note, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(merge_note, "state_on_github", slow)
    for pr in (14, 12, 13, 14):
        in_background(f"gh pr merge {pr} --merge")
    seen.clear()
    assert bash("cat out.txt", "MERGED") == "" and seen == [("14", 5), ("13", 1)]


@pytest.mark.parametrize("made, want", [
    ({"stdout": '{"baseRefName":"production","state":"MERGED"}', "returncode": 0}, "MERGED"),
    ({"stdout": '{"baseRefName":"production","state":"OPEN"}', "returncode": 0}, "OPEN"),
    ({"stdout": '{"baseRefName":"deploy","state":"MERGED"}', "returncode": 0}, merge_note.OTHER),
    ({"stdout": '{"baseRefName":"production","state":"MERGED"}', "returncode": 1}, ""), ({"stdout": '{"state":"MERGED"}', "returncode": 0}, ""),
    ({"stdout": "", "returncode": 0}, ""), ({"stdout": "[]", "returncode": 0}, ""),
    (subprocess.TimeoutExpired("gh", 5), ""), (FileNotFoundError("gh"), ""), (PermissionError("gh"), "")])
def test_how_github_is_asked(env, monkeypatch, made, want):
    """읽기만 하는 명령 하나를 정한 시간까지만 돌린다. 로그인하라고 물어도 기다리지 않는다. 답이 늦거나 이상하면 답이 없는 것으로 본다."""
    seen = []

    def run(args, **more):
        seen.append((args, more["timeout"], more["cwd"], more["stdin"]))
        if isinstance(made, Exception):
            raise made
        return SimpleNamespace(**made)

    monkeypatch.setattr(subprocess, "run", run)
    assert ask_github("12", 4.5) == want
    assert seen == [(["gh", "pr", "view", "12", "--json", "state,baseRefName"], 4.5, env.main, subprocess.DEVNULL)]


# ---------------------------------------------------------------- 병합 명령 알아보기

@pytest.mark.parametrize("command", [
    "gh pr merge 12 --merge", "gh pr merge --merge 12", "gh pr merge '#12'", "gh pr merge https://github.com/o/r/pull/12 --merge",
    "cd /c/tmp/x && gh pr merge 12 --merge 2>&1 | tail -3", "gh.exe pr merge 12", "( gh pr merge 12 )", "timeout 60 gh pr merge 12 --merge",
    "[ $rc = 0 ] && gh pr merge 12 --merge", "if gh pr merge 12; then echo ok; fi", "out=$(gh pr merge 12 --merge)", 'bash -c "gh pr merge 12"',
    "GH_TOKEN=x gh pr merge 12", 'PR=12; gh pr merge "$PR" --merge', "PR=12\ngh pr merge ${PR}", "for n in 12; do gh pr merge $n --merge; done",
    "gh pr merge \\\r\n  12 --merge",
    # 저장소를 앞이나 가운데에 적은 꼴
    "gh -R o/r pr merge 12", "gh pr -R o/r merge 12", "gh pr merge 12 --repo=o/r", "gh pr merge -Ro/r 12", "gh pr merge --repo o/r 12",
    "gh -Ro/r pr merge 12", "gh --repo=o/r pr merge 12",
    # 붙임글을 잘못 걷어 내면 놓치는 꼴 다섯
    "cat <<<word\ngh pr merge 12 --merge", "grep x <<<abc\ngh pr merge 12 --merge", "echo $((1<<N))\ngh pr merge 12 --merge\nN",
    "cat > b.md <<'EOF'\n본문\nEOF \ngh pr merge 12 --merge", "cat <<EOF | bash\ngh pr merge 12 --merge\nEOF",
])
def test_every_way_to_write_a_merge(command):
    assert merge_note.merge_targets(command) == ["12"]


@pytest.mark.parametrize("command", [
    "gh pr view 12 --json state", "gh pr create --title 'gh pr merge 12'", 'echo "gh pr merge 12"', "grep -rn 'gh pr merge 12' docs",
    "cat > b.md <<'EOF'\ngh pr merge 12 --merge\nEOF", "git merge origin/deploy", "# gh pr merge 12", "gh pr checks 12 # merge",
    "hub pr merge 12 # gh", ""])
def test_what_is_not_a_merge(command):
    assert merge_note.merge_targets(command) == []


@pytest.mark.parametrize("command, want", [
    ("gh pr merge --merge 2>&1", [""]), ("gh pr merge feature-12 --merge", [""]), ("gh pr merge 12-fix --merge", [""]), ("gh pr merge $PR", [""]),
    ("gh pr merge 12; gh pr merge 13; gh pr merge 12", ["12", "13"])])
def test_which_number_is_read(command, want):
    """번호가 아닌 것을 번호로 읽지 않는다. 같은 번호는 하나로 친다."""
    assert merge_note.merge_targets(command) == want


# ---------------------------------------------------------------- 넣을 글

def test_only_the_latest_words_come_along(env):
    """최근 말씀 열둘만 보이고, 더 있으면 장부 자리를 적는다. 긴 말씀이 많아도 글이 길어지지 않는다."""
    for i in range(1, 16):
        say(f"{i}번째 말씀")
    out = bash(MERGE, "MERGED")
    assert [line.split("  ")[-1] for line in out.split("\n") if line.startswith("[")] == [f"{i}번째 말씀" for i in range(4, 16)]
    assert f"앞의 숫자가 번호입니다. 그보다 앞선 말씀은 {words.owner_file(SID).as_posix()} 에 있습니다.\n[4] " in out
    for i in range(12):
        say(f"{i}번째 " + "긴 말씀 " * 300)
    assert 2_000 < len(bash("gh pr merge 13", "MERGED")) < 3_500


def test_without_any_word_it_says_so(env):
    """허락 말씀이 적힌 데가 없어도 할 일은 알린다."""
    out = bash(MERGE, "MERGED")
    assert out.startswith("운영에 올라갔습니다(#12).") and out.endswith("\n\n이 창의 장부에는 적힌 말씀이 없습니다.")


def test_other_commands_do_not_even_open_the_ledger(env, monkeypatch):
    """셸 명령마다 도는 훅이다. 할 일이 없으면 명령을 풀어 읽지도, 장부를 열지도 않는다."""
    monkeypatch.setattr(merge_note, "simple_commands", lambda command: 1 / 0)       # 불렀으면 고장으로 남는다
    monkeypatch.setattr(words, "load", lambda sid: 1 / 0)
    assert bash("ls -la", "app.py") == bash("git push origin deploy", "ok") == bash("gh pr view 12", "OPEN") == ""


def test_switched_off_it_does_nothing(github, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "words,judge")
    assert bash(MERGE, "MERGED") == in_background("gh pr merge 13") == ""
    assert promoted() == [] and log_rows("merge") == [] and github.asked == []
