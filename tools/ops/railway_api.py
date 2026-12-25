"""Railway API 를 호출하는 곳. 프로젝트 · 환경 · 서비스 표도 여기 한 벌만 둔다.

railway_service_settings.py · check_deploy_drift.py · release_watch.py · release_rollback.py 가 함께 쓴다.
``railway link`` 대신 표에 적힌 번호로 조회하므로, 지금 어느 프로젝트에 연결돼 있든 엉뚱한 서버를 보지 않는다.
"""

from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import NamedTuple

GRAPHQL_URL = "https://backboard.railway.com/graphql/v2"
USER_AGENT = "railwayapp/4.0.0"  # 없으면 토큰이 맞아도 403 이다(2026-09-11 실측).
RETRY_WAIT_SECONDS = 3

#: 배포가 아직 끝나지 않은 상태. 여기에도 LIVE 에도 없는 상태(FAILED · CRASHED · REMOVED 등)면 돌고 있지 않은 것이다.
IN_FLIGHT = frozenset({"BUILDING", "DEPLOYING", "INITIALIZING", "QUEUED", "WAITING", "NEEDS_APPROVAL"})
LIVE = frozenset({"SUCCESS"})


class Target(NamedTuple):
    """환경 하나. 서비스는 Railway 에 적힌 이름만 두고, 번호는 ``service_ids`` 로 조회한다."""

    project: str
    environment: str
    services: dict[str, str]


TARGETS: dict[str, Target] = {
    "production": Target(
        "cbe0af66-875b-460c-88f6-780dd705f45c", "57587e48-dc52-42f7-9991-e70895a0ee50",
        {"web": "web", "worker": "WORKER", "cron": "FOMS-cron", "sidefx": "SIDEFX"},
    ),
    "staging": Target(
        "65ffbdc5-9bdf-4c17-a8d7-b1bc3615143a", "d7156ab5-8d7d-4a55-99ed-1054d0a02f7d",
        {"web": "FOMS", "worker": "worker", "cron": "FOMS-cron", "sidefx": "SIDEFX"},
    ),
}

_SERVICES = "query($project: String!) { project(id: $project) { services { edges { node { id name } } } } }"
_DEPLOYMENT = """
query($id: String!) { deployment(id: $id) { id status canRollback createdAt environmentId serviceId meta } }
"""
_DEPLOYMENTS = """
query($input: DeploymentListInput!, $count: Int!) { deployments(input: $input, first: $count) { edges { node {
  id status canRollback createdAt meta } } } }
"""


class RailwayError(RuntimeError):
    """Railway 를 호출하지 못했거나 오류 응답을 받았다."""


def read_token() -> str:
    """RAILWAY_TOKEN 값. 없으면 로컬 Railway CLI 로그인에서 읽는다. 어디에도 출력하지 않는다."""
    token = os.environ.get("RAILWAY_TOKEN")
    if token:
        return token
    try:
        config = json.loads((Path.home() / ".railway" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RailwayError(f"Railway 로그인 정보를 읽지 못했다({type(exc).__name__}). railway login 을 먼저 한다.") from None
    user = config.get("user") or {}
    token = user.get("accessToken") or user.get("token")
    if not token:
        raise RailwayError("Railway 에 로그인돼 있지 않다. railway login 을 먼저 한다.")
    return token


def _refusal(error: urllib.error.HTTPError) -> str:
    """HTTP 오류와 함께 온 이유. GraphQL 은 요청이 잘못됐을 때도 이유를 적어 보낸다."""
    try:
        return f"HTTP {error.code} · {json.loads(error.read())['errors'][0]['message']}"
    except (OSError, ValueError, LookupError, TypeError, http.client.HTTPException):
        return f"HTTP {error.code}"


def graphql(
    query: str, variables: dict[str, object] | None = None, *,
    token: str | None = None, tries: int = 1, timeout: float = 60,
) -> dict:
    """요청을 보내고 응답의 ``data`` 를 돌려준다.

    ``tries`` 는 조회할 때만 쓴다. 바꾸는 명령은 응답을 못 받았어도 이미 실행됐을 수 있어서 늘 한 번만 보낸다.
    """
    request = urllib.request.Request(
        GRAPHQL_URL, data=json.dumps({"query": query, "variables": variables or {}}).encode("utf-8"), method="POST",
        headers={
            "Authorization": f"Bearer {token or read_token()}", "Content-Type": "application/json", "User-Agent": USER_AGENT,
        },
    )
    left = 1 if query.lstrip().startswith("mutation") else tries
    while True:
        left -= 1
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                answer = json.loads(response.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or left < 1:
                raise RailwayError(f"Railway 가 요청을 거절했다: {_refusal(exc)}") from exc
        except (OSError, ValueError, http.client.HTTPException) as exc:
            if left < 1:
                raise RailwayError(f"Railway 의 응답을 받지 못했다: {type(exc).__name__} {exc}") from exc
        time.sleep(RETRY_WAIT_SECONDS)
    if answer.get("errors"):
        raise RailwayError("Railway 오류: " + " · ".join(str(error.get("message")) for error in answer["errors"]))
    return answer["data"]


def service_ids(project: str, **options) -> dict[str, str]:
    """Railway 에 적힌 서비스 이름 → 번호. ``options`` 는 graphql 로 넘긴다."""
    edges = graphql(_SERVICES, {"project": project}, **options)["project"]["services"]["edges"]
    return {edge["node"]["name"]: edge["node"]["id"] for edge in edges}


def deployments(project: str, environment: str, service: str, count: int, **options) -> list[dict]:
    """한 서비스의 최근 배포 ``count`` 개. 새것부터. ``options`` 는 graphql 로 넘긴다."""
    place = {"projectId": project, "environmentId": environment, "serviceId": service}
    edges = graphql(_DEPLOYMENTS, {"input": place, "count": count}, **options)["deployments"]["edges"]
    return [edge["node"] for edge in edges]


def deployment(number: str, **options) -> dict:
    """배포 하나를 번호로 조회한다. 어느 환경의 어느 서비스 배포인지도 들어 있다."""
    return graphql(_DEPLOYMENT, {"id": number}, **options)["deployment"]


def commit_of(deployment: dict) -> str:
    """배포한 커밋 번호. 적혀 있지 않으면 빈 문자열."""
    return (deployment.get("meta") or {}).get("commitHash") or ""


def is_rollback(deployment: dict) -> bool:
    """되돌리기로 생긴 배포인가. 되돌리면 Railway 가 같은 커밋으로 새 배포를 만든다."""
    return (deployment.get("meta") or {}).get("reason") == "rollback"
