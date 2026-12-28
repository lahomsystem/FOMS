"""시험이 이 컴퓨터 밖으로 나가려 하면 막고, 어느 시험이 어디로 몇 번 나가려 했는지 끝에 표로 보여 준다.

가짜가 빠진 시험 하나가 진짜 알림톡이나 채널톡 글을 보내는 일을 막는다. 보내는 코드가 오류를 삼켜도 시험은 실패한다.
`FOMS_OUTBOUND_WATCH=count` 를 주면 막고 세기만 하고, 그 때문에 시험을 실패로 만들지는 않는다.
"""
from __future__ import annotations

import os
from collections import Counter
from collections.abc import Iterator
from typing import Any

import pytest

from tools.qa.outbound_guard import block_outbound

MODE_ENV = "FOMS_OUTBOUND_WATCH"
COUNT_ONLY = "count"
NO_TEST = "(시험 밖: 파일을 읽거나 마무리하는 동안)"


class OutboundWatch:
    """한 pytest 프로세스에서 나가려 한 것의 장부이자, 그것을 시험 결과에 잇는 pytest 플러그인."""

    def __init__(self, count_only: bool) -> None:
        self.count_only = count_only
        self.test = NO_TEST
        self.tries: list[tuple[str, str]] = []
        self.told = 0

    def note(self, _kind: str, target: str) -> str:
        """나가려 한 것을 적고, 막힌 코드가 받을 오류 글을 돌려준다."""
        self.tries.append((self.test, target))
        return f"이 컴퓨터 밖으로 나가려 해서 막았습니다. 시험: {self.test} · 갈 곳: {target}"

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item: pytest.Item) -> Iterator[None]:
        self.test = item.nodeid
        yield
        self.test = NO_TEST

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self) -> Iterator[None]:
        outcome: Any = yield
        new, self.told = self.tries[self.told:], len(self.tries)
        if new and not self.count_only:
            _fail(outcome.get_result(), new)

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """xdist 일꾼이면 장부를 모으는 쪽에 넘긴다."""
        if hasattr(session.config, "workeroutput"):
            session.config.workeroutput["outbound_tries"] = self.tries

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node: Any) -> None:
        self.tries += getattr(node, "workeroutput", {}).get("outbound_tries", [])

    def pytest_terminal_summary(self, terminalreporter: Any) -> None:
        if not self.tries and not self.count_only:
            return
        terminalreporter.section("이 컴퓨터 밖으로 나가려 한 시험")
        for (test, target), times in sorted(Counter(map(tuple, self.tries)).items()):
            terminalreporter.write_line(f"{times:>4}번  {target}  {test}")
        terminalreporter.write_line(f"모두 {len(self.tries)}번")


def _fail(report: Any, tries: list[tuple[str, str]]) -> None:
    lines = [f"  시험: {test} · 갈 곳: {target} · {times}번" for (test, target), times in Counter(tries).items()]
    message = "\n".join(["이 컴퓨터 밖으로 나가려 해서 막았습니다. 보내는 자리에 가짜를 끼워 주세요.", *lines])
    if report.failed:
        report.sections.append(("바깥으로 나가려 한 것", message))
        return
    report.outcome, report.longrepr = "failed", message


def start() -> OutboundWatch:
    """막기를 켠다. 앱을 읽는 동안 나가려는 것도 걸리도록 앱보다 먼저 부른다."""
    watch = OutboundWatch(os.environ.get(MODE_ENV) == COUNT_ONLY)
    block_outbound(watch.note)
    return watch
