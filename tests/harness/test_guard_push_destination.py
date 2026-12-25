"""가드가 푸시를 적힌 글자가 아니라 실제로 올라가는 곳으로 판정하는가(DECISIONS 2026-12-25).

메인 폴더(`deploy`)의 `git push origin HEAD` 와 `( … deploy) > 파일` 을 묻지 않고 지나쳤다.
임시 저장소와 도우미는 `test_guard_wrapper_shapes` 것을 쓴다. 진짜 push 는 하지 않는다.
"""
from __future__ import annotations

import pytest

from tests.harness.test_guard_wrapper_shapes import GUARD, _verdict, foreign, own  # noqa: F401


@pytest.mark.parametrize(
    "command,decision",
    [
        ("git push origin HEAD", "ask"),
        ("git push -u origin @", "ask"),
        ("git push origin HEAD:heads/deploy", "ask"),
        ("git push origin >| log HEAD:deploy", "ask"),
        ("echo \\>| git push origin HEAD:production", "ask"),
        ("git push -uf origin HEAD", "deny"),
        ("(git clean -fd) > log", "deny"),
        ("(railway up) > log", "ask"),
    ],
)
def test_push_from_deploy_checkout_is_judged_by_where_it_lands(command: str, decision: str, foreign) -> None:
    assert _verdict(command, foreign)[0] == decision, command


@pytest.mark.parametrize(
    "command,decision",
    [
        ("git push --all origin", "ask"),
        ("git push --prune origin HEAD:clean/x", "ask"),
        ("git push origin 'refs/heads/*'", "ask"),
        ("git push origin :", "ask"),
        ("echo deploy | xargs git push origin", "ask"),
        ("xargs git push < list", "ask"),
        ("git push --mirror origin", "deny"),
        ("git push origin --delete deploy", "deny"),
        ("git push -qd origin production", "deny"),
        ("git push origin :deploy", "deny"),
    ],
)
def test_push_that_reaches_many_or_deletes_is_stopped_even_for_own_commits(command: str, decision: str, own) -> None:
    assert _verdict(command, own)[0] == decision, command


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin HEAD",
        "(git push -q origin HEAD) > $D/log 2>&1",
        "git push -q origin --delete deploy-check/clean-1",
        "git push origin :clean/x",
        "git push origin HEAD:clean/x >| production",
        "git push -o ci.skip origin HEAD:clean/x",
    ],
)
def test_work_branch_push_and_cleanup_still_pass(command: str, foreign, monkeypatch) -> None:
    monkeypatch.setattr(GUARD, "_current_branch", lambda root: "promote/own-1")
    assert _verdict(command, foreign) == ("allow", ""), command


def test_find_push_segments_reads_subshell_written_to_file() -> None:
    found = GUARD.find_push_segments("(cd x && git push origin HEAD:deploy) > $D/log 2>&1")
    assert [f["targets"] for f in found] == [["deploy"]], found
