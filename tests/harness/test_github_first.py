"""모든 화면에 닿는 파일을 고친 푸시를 GitHub 에서 먼저 통과시키는 도구.

설계서 docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2 · §6. git 과 gh 는 모두 가짜다(github_first_support.py).
deploy_push 와 잇는 자리는 test_deploy_push_github.py 가 본다.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from github_first_support import (
    BASE,
    CI,
    HARNESS_CI,
    NEW_TEST,
    NOW,
    OLD_TEST,
    OLDER,
    PG,
    SHA,
    SID,
    FakeGitHub,
    Result,
    broke,
    checks,
    docs_only,
    first,
    job,
    log_line,
)

MINE = f"deploy-check/1224-1030-{SHA[:8]}-{SID[:8]}"


@pytest.fixture()
def hub() -> FakeGitHub:
    return FakeGitHub()


def go(hub: FakeGitHub, pc_tests: Any = None, green: list[str] | None = None) -> int | None:
    return first.run("저장소", SHA, BASE, SID, hub.outside(), pc_tests=pc_tests, on_green=(green if green is not None else []).append)


# --- 판정 ----------------------------------------------------------------------------------------
def test_셋이_모두_통과하면_올린다(hub: FakeGitHub) -> None:
    green: list[str] = []
    assert go(hub, green=green) == 0
    assert green == [SHA] and hub.cancelled == []


@pytest.mark.parametrize("missing", [CI, HARNESS_CI, PG])
def test_검사가_하나라도_나타나지_않으면_통과가_아니다(hub: FakeGitHub, missing: str) -> None:
    green: list[str] = []
    hub.never = {missing}
    assert go(hub, green=green) is None
    assert green == [] and "PC 에서 전부 돌립니다" in hub.text and hub.t >= first.START_LIMIT_S


@pytest.mark.parametrize("conclusion", ["cancelled", "timed_out", "skipped", "startup_failure"])
def test_끝까지_돌지_못한_검사는_통과가_아니다(hub: FakeGitHub, conclusion: str) -> None:
    green: list[str] = []
    hub.results[PG] = Result(conclusion)
    assert go(hub, green=green) == 1
    assert green == []


def test_하나가_먼저_깨져도_셋이_끝날_때까지_기다려_한꺼번에_알린다(hub: FakeGitHub) -> None:
    hub.results[CI], hub.results[PG] = broke(NEW_TEST), broke("tests/postgres/test_p.py::test_p")
    assert go(hub) == 1
    assert NEW_TEST in hub.text and "tests/postgres/test_p.py::test_p" in hub.text


def test_물려받은_실패뿐이면_이름을_알리고_올린다(hub: FakeGitHub) -> None:
    green: list[str] = []
    hub.results[CI], hub.base[CI] = broke(OLD_TEST), [(BASE, "completed", broke(OLD_TEST))]
    assert go(hub, green=green) == 0
    assert OLD_TEST in hub.text and "앞 커밋부터" in hub.text
    assert green == []  # 셋이 모두 초록은 아니므로 올린 뒤 CI 를 계속 본다


def test_새_실패가_하나라도_있으면_올리지_않는다(hub: FakeGitHub) -> None:
    hub.results[CI], hub.base[CI] = broke(OLD_TEST, NEW_TEST), [(BASE, "completed", broke(OLD_TEST))]
    assert go(hub) == 1
    new, old = hub.text.split("앞 커밋부터 깨져 있던 것")
    assert NEW_TEST in new and OLD_TEST not in new and OLD_TEST in old


def test_뒤_단계에서_새로_깨진_것이_물려받은_실패에_가려지지_않는다(hub: FakeGitHub) -> None:
    """본 시험은 앞 커밋부터 깨져 있고, 그 뒤에 도는 Redis 단계에서 새로 깨졌다."""
    redis, ui = checks.OTHER_STEPS[CI]
    log = log_line("test (1)", "Run tests", f"FAILED {OLD_TEST} - x") + log_line("test (1)", redis, f"FAILED {NEW_TEST} - y")
    hub.base[CI] = [(BASE, "completed", broke(OLD_TEST))]
    hub.results[CI] = Result("failure", jobs=[job("test (1)", {"Run tests": "failure", redis: "failure", ui: "success"})], log=log)
    assert go(hub) == 1
    new, old = hub.text.split("앞 커밋부터 깨져 있던 것")
    assert NEW_TEST in new and OLD_TEST not in new and OLD_TEST in old


@pytest.mark.parametrize("rows", [
    [(BASE, "completed", Result("cancelled"))], [(BASE, "in_progress", Result())], [(BASE, "completed", docs_only(CI))],
], ids=["바탕이 취소됨", "바탕이 끝나지 않음", "바탕이 시험을 안 돌림"])
def test_새로_깨진_것인지_못_가르면_올리지_않는다(hub: FakeGitHub, rows: Any) -> None:
    hub.results[CI], hub.base[CI] = broke(OLD_TEST), rows
    assert go(hub) == 1
    assert "가릴 수 없" in hub.text


def test_시험이_돌기_전에_멈췄으면_바탕도_그렇더라도_올리지_않는다(hub: FakeGitHub) -> None:
    stopped = Result("failure", jobs=[job("job", {"설치": "failure", "Run tests": "skipped"})])
    hub.results[CI], hub.base[CI] = stopped, [(BASE, "completed", stopped)]
    assert go(hub) == 1


def test_바탕_검사가_도는_중이면_끝나기를_기다렸다가_견준다(hub: FakeGitHub) -> None:
    hub.results[CI], hub.base[CI] = broke(OLD_TEST), [(BASE, "in_progress", Result()), (OLDER, "completed", Result())]

    def finish() -> None:
        if hub.t > 200:
            hub.base[CI] = [(BASE, "completed", broke(OLD_TEST))]

    hub.on_sleep = finish
    assert go(hub) == 0
    assert hub.t > 200


# --- 시간과 연결 ---------------------------------------------------------------------------------
def test_한도가_지났어도_이미_통과했으면_통과다(hub: FakeGitHub) -> None:
    def long_pc_tests() -> int:
        hub.t += first.TOTAL_LIMIT_S + 1
        return 0

    assert go(hub, pc_tests=long_pc_tests) == 0


def test_한도가_지나도_끝나지_않으면_검사를_멈추고_PC_로_간다(hub: FakeGitHub) -> None:
    hub.takes = first.TOTAL_LIMIT_S * 2
    assert go(hub) is None
    assert len(hub.cancelled) == 3 and hub.remote == {}


@pytest.mark.parametrize("late, answer", [(first.START_LIMIT_S - 30, 0), (first.START_LIMIT_S + 60, None)])
def test_검사가_늦게_시작해도_2분까지는_기다린다(hub: FakeGitHub, late: float, answer: int | None) -> None:
    hub.starts, hub.takes = {HARNESS_CI: late}, 400
    assert go(hub) == answer


def test_로그인이_안_되어_있으면_아무것도_올리지_않고_PC_로_간다(hub: FakeGitHub) -> None:
    hub.ready_answer = (False, "gh 로그인이 풀렸습니다")
    assert go(hub) is None
    assert hub.writes == [] and "gh 로그인이 풀렸습니다" in hub.text


def test_기다리다가_로그인이_풀리면_PC_로_간다(hub: FakeGitHub) -> None:
    def log_out() -> None:
        hub.list_fails, hub.ready_answer = True, (False, "gh 로그인이 풀렸습니다")

    hub.on_sleep = log_out
    assert go(hub) is None
    assert hub.remote == {} and hub.t < first.START_LIMIT_S


def test_조회가_잠깐_끊긴_것은_참고_기다린다(hub: FakeGitHub) -> None:
    hub.on_sleep = lambda: setattr(hub, "list_fails", hub.t < 60)
    assert go(hub) == 0


def test_처음부터_조회가_안_되면_2분_안에_까닭을_알리고_PC_로_간다(hub: FakeGitHub) -> None:
    hub.list_fails = True
    assert go(hub) is None
    assert hub.t <= first.START_LIMIT_S and "Bad credentials" in hub.text and hub.remote == {}


def test_PC_시험을_마치고_첫_조회가_끊겨도_기다린다(hub: FakeGitHub) -> None:
    """PC 시험이 2분 넘게 걸리면 첫 조회가 이미 한도를 지난 때다. 한 번 끊겼다고 PC 로 돌아가면 안 된다."""
    hub.list_fails = True
    hub.on_sleep = lambda: setattr(hub, "list_fails", hub.t < 190)
    assert go(hub, pc_tests=lambda: setattr(hub, "t", 150.0) or 0) == 0


def test_검사가_도는_것을_본_뒤에는_오래_끊겨도_기다린다(hub: FakeGitHub) -> None:
    """이미 돌고 있는 검사를 버리고 PC 에서 처음부터 다시 돌리면 더 늦는다. 15분 한도까지는 다시 이어지기를 기다린다."""
    hub.takes = 400
    hub.on_sleep = lambda: setattr(hub, "list_fails", 30 < hub.t < 330)
    assert go(hub) == 0
    assert hub.t > 330


def test_임시_브랜치를_못_올리면_PC_로_간다(hub: FakeGitHub) -> None:
    hub.push_fails = True
    assert go(hub, pc_tests=lambda: pytest.fail("올리지도 못했는데 시험을 돌렸다")) is None
    assert "Empty reply" in hub.text


# --- 뒷정리 --------------------------------------------------------------------------------------
def _interrupt() -> None:
    raise KeyboardInterrupt


@pytest.mark.parametrize("how", ["통과", "깨짐", "PC 시험이 깨짐", "기다리다 끊음", "PC 시험을 돌리다 끊음"])
def test_어떻게_끝나든_임시_브랜치를_지운다(hub: FakeGitHub, how: str) -> None:
    pc_tests: Any = None
    if how == "깨짐":
        hub.results[CI] = broke(NEW_TEST)
    elif how == "PC 시험이 깨짐":
        pc_tests = lambda: 1  # noqa: E731
    elif how == "기다리다 끊음":
        hub.on_sleep = lambda: _interrupt() if len(hub.deleted) == 0 else None
    elif how == "PC 시험을 돌리다 끊음":
        pc_tests = _interrupt
    if "끊음" in how:
        with pytest.raises(KeyboardInterrupt):
            go(hub, pc_tests)
    else:
        assert go(hub, pc_tests) == (0 if how == "통과" else 1)
    assert hub.deleted == [MINE] and hub.remote == {}
    # 통과했거나 이미 다 끝났으면 취소할 것이 없고, 도는 중에 멈췄으면 셋 다 취소한다
    assert len(hub.cancelled) == (0 if how in ("통과", "깨짐") else 3)


def test_PC_시험이_깨지면_GitHub_를_기다리지_않는다(hub: FakeGitHub) -> None:
    assert go(hub, pc_tests=lambda: 3) == 3
    assert hub.t < hub.takes


def test_남의_임시_브랜치는_하루가_지난_것만_치운다(hub: FakeGitHub) -> None:
    def name(ago: timedelta) -> str:
        return first.branch_name("d" * 40, "someone1", NOW - ago)

    old, young, odd = name(timedelta(days=1, minutes=1)), name(timedelta(hours=23)), "deploy-check/손으로-만든-것"
    hub.remote = {old: 0.0, young: 0.0, odd: 0.0}
    assert go(hub) == 0
    assert hub.deleted == [old, MINE] and set(hub.remote) == {young, odd}
    assert all(args[-1].startswith((f"refs/heads/{first.PREFIX}", f"{SHA}:refs/heads/{first.PREFIX}")) for args in hub.writes)


@pytest.mark.parametrize("ago, stale", [
    (timedelta(days=1, minutes=1), True), (timedelta(hours=23), False), (timedelta(minutes=-20), False), (timedelta(days=200), True),
])
def test_이름에_적힌_때로_하루가_지났는지_본다(ago: timedelta, stale: bool) -> None:
    assert first.is_stale(first.branch_name(SHA, SID, NOW - ago), NOW) is stale


def test_해가_바뀐_직후에도_어제_것을_한_해_전_것으로_읽지_않는다() -> None:
    new_year = NOW.replace(year=2027, month=1, day=1, hour=0)
    assert not first.is_stale(first.branch_name(SHA, SID, new_year - timedelta(hours=3)), new_year)
    assert first.is_stale(first.branch_name(SHA, SID, new_year - timedelta(days=2)), new_year)


def test_이름은_부를_때마다_다르다(hub: FakeGitHub) -> None:
    assert go(hub) == 0
    assert go(hub) == 0  # 같은 분, 같은 커밋, 같은 세션
    assert hub.deleted == [MINE, f"{MINE}-2"] and len(hub.used) == 2
    assert first.branch_name(SHA, None, NOW).endswith("-nosession")
