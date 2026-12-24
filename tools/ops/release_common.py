"""release_watch.py 와 release_rollback.py 가 함께 쓰는 것: 서비스 목록 · 최근 배포 · 화면 호출 · 시각 · 출력."""

from __future__ import annotations

import http.client
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from tools.ops.railway_api import TARGETS, RailwayError, deployments, service_ids

SITES = {
    "production": "https://lahom-production.up.railway.app",
    "staging": "https://lahom-dev.up.railway.app",
}
#: 조회는 Railway 가 잠깐 응답하지 않아도 이만큼까지 다시 시도한다.
TRIES = 4
KST = timezone(timedelta(hours=9))


class Service(NamedTuple):
    """서비스 하나."""

    key: str  # web · worker · cron · sidefx
    name: str  # Railway 에 적힌 이름
    id: str


class Answer(NamedTuple):
    """주소를 한 번 호출해 받은 응답."""

    status: int | str  # HTTP 상태 번호. 응답을 못 받았으면 오류 이름
    seconds: float
    kind: str
    body: bytes


def list_services(target: str) -> list[Service]:
    """그 환경의 네 서비스."""
    project, _environment, names = TARGETS[target]
    ids = service_ids(project, tries=TRIES)
    missing = [name for name in names.values() if name not in ids]
    if missing:
        raise RailwayError(f"{target} 에서 서비스를 찾지 못했다: {', '.join(missing)}")
    return [Service(key, name, ids[name]) for key, name in names.items()]


def recent(target: str, service: Service, count: int, *, tries: int = TRIES, timeout: float = 60) -> list[dict]:
    """그 서비스의 최근 배포 ``count`` 개. 새것부터."""
    project, environment, _names = TARGETS[target]
    return deployments(project, environment, service.id, count, tries=tries, timeout=timeout)


def fetch(url: str) -> Answer:
    """주소를 한 번 호출한다. 끊긴 횟수를 세야 하므로, 응답을 못 받아도 예외를 내지 않고 오류 이름을 돌려준다."""
    started = time.monotonic()
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 foms-release-watch"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status, kind, body = response.status, response.headers.get("Content-Type") or "", response.read()
    except urllib.error.HTTPError as exc:
        status, kind, body = exc.code, "", b""
    except (OSError, http.client.HTTPException) as exc:
        status, kind, body = type(exc).__name__, "", b""
    return Answer(status, time.monotonic() - started, kind, body)


def korean_time(utc: str) -> datetime:
    """Railway 가 주는 UTC 시각('2026-12-24T13:26:36.841Z')을 한국 시각으로 바꾼다."""
    return datetime.fromisoformat(utc[:19] + "+00:00").astimezone(KST)


def print_korean() -> None:
    """Windows 에서도 한글이 깨지지 않게 하고, 출력을 파일로 받을 때도 한 줄씩 바로 나오게 한다."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", line_buffering=True)
