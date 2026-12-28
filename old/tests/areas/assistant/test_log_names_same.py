"""운영 기록은 이름으로 찾으므로 새 코드도 옛 이름으로 적는지 본다."""

from __future__ import annotations

import logging
import signal
from typing import Any

import pytest

from foms.areas.assistant.schemas import runner_support as new
from foms.services.cs_agent import runner_support as old


@pytest.mark.parametrize("module", [old, new])
def test_failed_signal_is_logged_under_the_old_name(
    module: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """처리기를 못 달았다는 경고가 옛 이름으로 남는다."""

    def refuse(*_args: object) -> None:
        raise ValueError("signal only works in main thread")

    monkeypatch.setattr(signal, "signal", refuse)
    with caplog.at_level(logging.WARNING):
        module.install_signal_handlers(lambda *_args: None)
    names = {record.name for record in caplog.records}
    assert names == {"foms.services.cs_agent.runner_support"}
    assert len(caplog.records) == 2
