"""로거 수준을 잠깐 DEBUG 로 올리는 시험 도우미(복사본을 모았다)."""

from __future__ import annotations

import contextlib
import logging


@contextlib.contextmanager
def debug_on(name):
    log = logging.getLogger(name)
    old = log.level
    log.setLevel(logging.DEBUG)
    try:
        yield
    finally:
        log.setLevel(old)
