"""잡아서 넘긴 오류를 기록한다."""

from __future__ import annotations

import logging
import re
from typing import Any

from flask import has_request_context, request

_logger = logging.getLogger("foms.error")
_FILTER_NAME = "foms_redaction"

# 로그에서 가릴 비밀 값의 꼴. 주소 속 비밀번호를 먼저 가려야 뒤의 규칙이 주소를 엉뚱하게 자르지 않는다.
_REDACTIONS: tuple[tuple[str, "re.Pattern[str]", str], ...] = (
    # scheme://user:password@host  ->  scheme://***:***@host
    ("uri_credentials", re.compile(r"://[^/\s:@]+:[^/\s@]+@"), "://***:***@"),
    # password=..., "token": "...", authorization: Bearer ...
    (
        "credential_kv",
        re.compile(
            r"(?i)(password|passwd|pwd|secret|secret[_-]?key|token|api[_-]?key|"
            r"authorization|bearer|access[_-]?key|aws[_-]?secret)"
            r"([\"'\s:=]+)([^\s,'\"}]+)"
        ),
        r"\1\2***",
    ),
    # AWS 접근 키
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "***"),
    # 40자가 넘는 긴 열쇠. 32자인 uuid 는 가리지 않는다.
    ("long_token", re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "***"),
)


class RedactionFilter(logging.Filter):
    """로그 글에서 비밀번호 · 열쇠처럼 보이는 자리를 가린다. 오류가 지나온 줄(``exc_info``)은 건드리지 않는다."""

    def __init__(self) -> None:
        super().__init__()
        self.name = _FILTER_NAME

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except (TypeError, ValueError, KeyError, IndexError):
            # 글을 만들지 못한 로그도 버리지 않고 그대로 보낸다.
            return True
        redacted = message
        for _name, pattern, replacement in _REDACTIONS:
            redacted = pattern.sub(replacement, redacted)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def install_protected_logging(app: Any) -> None:
    """앱 · 맨 위 · 오류 · gunicorn 로거에 비밀을 가리는 거르개를 단다. 여러 번 불러도 한 번만 붙는다.

    gunicorn 의 두 로거는 맨 위 로거로 올라가지 않아 따로 달아야 주소에 든 열쇠가 접속 로그에 남지 않는다.
    """

    def _ensure(logger: logging.Logger) -> None:
        if not any(getattr(f, "name", "") == _FILTER_NAME for f in logger.filters):
            logger.addFilter(RedactionFilter())

    _ensure(app.logger)
    _ensure(logging.getLogger())
    _ensure(_logger)
    _ensure(logging.getLogger("gunicorn.access"))
    _ensure(logging.getLogger("gunicorn.error"))


def log_handled_exception(context: str = "") -> None:
    """``except`` 안에서 불러, 잡아서 넘긴 오류를 지나온 줄까지 서버 로그에 남긴다.

    ``context`` 는 어디서 잡았는지 알아볼 짧은 이름이다.
    """
    endpoint = request.path if has_request_context() else ""
    _logger.error("handled exception endpoint=%s %s", endpoint, context, exc_info=True)
