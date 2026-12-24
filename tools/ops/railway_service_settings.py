"""Railway 서비스 설정 정본 표와, 실제 설정이 표와 같은지 보는 도구.

Railway 는 2027-01-01 부터 ``railway*.toml`` 을 읽지 않는다. 그래서 시작 명령 · 배포 전 명령 · 드레인 시간은
서비스 설정에 직접 넣어 두고, 넣어야 할 값은 아래 ``SETTINGS`` 표에 적는다. 표를 고친 것만으로는 아무것도
바뀌지 않는다 — ``--apply`` 로 넣고, 그 다음 배포부터 새 값으로 돈다.

    python tools/ops/railway_service_settings.py --target production            # 보기만 한다. 다르면 exit 1
    python tools/ops/railway_service_settings.py --target staging --apply       # 표의 값을 넣는다(다시 배포하지 않는다)
    python tools/ops/railway_service_settings.py --target staging --service cron
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

GRAPHQL_URL = "https://backboard.railway.com/graphql/v2"

#: (프로젝트, 환경, 서비스 → Railway 에 적힌 이름)
TARGETS: dict[str, tuple[str, str, dict[str, str]]] = {
    "production": (
        "cbe0af66-875b-460c-88f6-780dd705f45c", "57587e48-dc52-42f7-9991-e70895a0ee50",
        {"web": "web", "worker": "WORKER", "cron": "FOMS-cron", "sidefx": "SIDEFX"},
    ),
    "staging": (
        "65ffbdc5-9bdf-4c17-a8d7-b1bc3615143a", "d7156ab5-8d7d-4a55-99ed-1054d0a02f7d",
        {"web": "FOMS", "worker": "worker", "cron": "FOMS-cron", "sidefx": "SIDEFX"},
    ),
}

#: 빌드는 네 서비스 모두 루트 Dockerfile 이다(Railway 가 스스로 찾는다). Dockerfile 서비스의 startCommand 는
#: 셸 없이 실행되므로 ``&&`` 같은 셸 문법을 쓰면 첫 명령만 돈다(2026-09-29).
SETTINGS: dict[str, dict[str, object]] = {
    "web": {
        "startCommand": "sh start.sh",
        # 마이그레이션은 배포마다 여기서 한 번만 돈다. 나머지 서비스는 'wait' 로 스키마를 기다리기만 한다.
        "preDeployCommand": ["sh predeploy.sh"],
        # SIGTERM 뒤 SIGKILL 까지의 시간(초). Railway 기본은 0초라 올리던 파일 · 저장 요청이 502 로 끊겼다.
        # start.sh 의 --graceful-timeout 보다 길게 둔다. 100초는 넘기지 않는다: 드레인 중에도 헬스체크가 돌아
        # 세 번 실패(약 100초)하면 옛 컨테이너가 다시 켜지며 요청이 끊긴다(스테이징 실측 2026-12-21).
        "drainingSeconds": 70,
        "healthcheckPath": "/healthz",  # web 에만 둔다. 나머지는 포트를 열지 않는다.
    },
    "worker": {
        # rq 를 직접 부르지 않는다 — start.sh 를 거쳐야 감독자와 하트비트가 붙는다(2026-09-08 운영 사고).
        "startCommand": "sh start.sh",
        "preDeployCommand": ["sh predeploy.sh wait worker"],
        "drainingSeconds": 70,
    },
    "cron": {
        # 단계 목록은 tools/cron/nightly.py 의 NIGHTLY_STEPS 가 정본이다.
        "startCommand": "python tools/cron/nightly.py",
        "preDeployCommand": ["sh predeploy.sh wait cron"],
        "cronSchedule": "0 17 * * *",  # UTC 17:00 = KST 02:00
        "restartPolicyType": "NEVER",
    },
    "sidefx": {
        "startCommand": (
            "python tools/ops/run_domain_side_effect_outbox.py --loop --interval 5 "
            "--expiry-scan-interval 300 --retention-scan-interval 86400"
        ),
        "preDeployCommand": ["sh predeploy.sh wait sidefx"],
    },
}

_INSTANCES = """
query($project: String!) { project(id: $project) { services { edges { node { id name
  serviceInstances { edges { node { environmentId startCommand preDeployCommand drainingSeconds healthcheckPath
    cronSchedule restartPolicyType railwayConfigFile latestDeployment { status meta } } } } } } } } }
"""
_UPDATE = """
mutation($service: String!, $environment: String!, $input: ServiceInstanceUpdateInput!) {
  serviceInstanceUpdate(serviceId: $service, environmentId: $environment, input: $input) }
"""


def _graphql(query: str, variables: dict[str, object]) -> dict:
    """로컬 Railway CLI 로그인으로 부른다. 토큰은 메모리로만 쓰고 출력하지 않는다."""
    user = json.loads((Path.home() / ".railway" / "config.json").read_text(encoding="utf-8")).get("user") or {}
    token = user.get("accessToken") or user.get("token")
    if not token:
        raise SystemExit("Railway 로그인이 없습니다. railway login 을 먼저 하세요.")
    request = urllib.request.Request(
        GRAPHQL_URL, data=json.dumps({"query": query, "variables": variables}).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "railway-cli/4.0.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Railway API HTTP {exc.code}") from exc
    if body.get("errors"):
        raise SystemExit(f"Railway API 오류: {json.dumps(body['errors'], ensure_ascii=False)}")
    return body["data"]


def differences(expected: dict[str, object], actual: dict[str, object]) -> dict[str, tuple[object, object]]:
    """표와 다른 칸만 {칸: (표의 값, 실제 값)} 으로 돌려준다. 명령은 글자 하나나 목록으로 오므로 맞춰 본다."""
    out = {}
    for key, want in expected.items():
        have = actual.get(key)
        if isinstance(want, list) and isinstance(have, str):
            have = [have]
        if want != have:
            out[key] = (want, have)
    return out


def _instances(target: str) -> dict[str, tuple[str, dict]]:
    """서비스 → (서비스 id, 이 환경의 설정)."""
    project, environment, names = TARGETS[target]
    found = {}
    for edge in _graphql(_INSTANCES, {"project": project})["project"]["services"]["edges"]:
        for instance in edge["node"]["serviceInstances"]["edges"]:
            if instance["node"]["environmentId"] == environment:
                found[edge["node"]["name"]] = (edge["node"]["id"], instance["node"])
    return {service: found[name] for service, name in names.items() if name in found}


def report(service: str, instance: dict) -> bool:
    """한 서비스의 설정과 마지막 배포에 실제로 적용된 값을 찍고, 모두 표와 같으면 True."""
    deployment = instance.get("latestDeployment") or {}
    meta = deployment.get("meta") or {}
    applied = (meta.get("serviceManifest") or {}).get("deploy") or {}
    setting_diff = differences(SETTINGS[service], instance)
    applied_diff = differences(SETTINGS[service], applied)
    from_file = meta.get("fileServiceManifest") or {}
    config_file = instance.get("railwayConfigFile")
    print(f"[{service}] 마지막 배포 {deployment.get('status')} {str(meta.get('commitHash') or '')[:8]}")
    for label, diff in (("서비스 설정", setting_diff), ("배포에 적용된 값", applied_diff)):
        print(f"  {label}: {'표와 같음' if not diff else '다름'}")
        for key, (want, have) in diff.items():
            print(f"    {key}: 표={want!r} 실제={have!r}")
    if config_file or from_file:
        print(f"  아직 설정 파일을 읽음: 경로={config_file!r} 파일에서 온 값={json.dumps(from_file, ensure_ascii=False)}")
    return not (setting_diff or applied_diff or config_file or from_file)


def main(argv: list[str] | None = None) -> int:
    """설정을 보거나(기본) 표의 값을 넣는다."""
    parser = argparse.ArgumentParser(description="Railway 서비스 설정을 정본 표와 맞춰 봅니다.")
    parser.add_argument("--target", choices=sorted(TARGETS), required=True)
    parser.add_argument("--service", choices=sorted(SETTINGS), action="append", help="여러 번 적을 수 있다. 없으면 전부")
    parser.add_argument("--apply", action="store_true", help="표와 다른 칸을 서비스 설정에 넣는다")
    args = parser.parse_args(argv)
    services = args.service or list(SETTINGS)
    instances = _instances(args.target)
    if args.apply:
        for service in services:
            if service not in instances:
                continue
            service_id, instance = instances[service]
            change = {key: want for key, (want, _have) in differences(SETTINGS[service], instance).items()}
            if change:
                _graphql(_UPDATE, {"service": service_id, "environment": TARGETS[args.target][1], "input": change})
                print(f"[{service}] 넣음: {', '.join(change)}")
        instances = _instances(args.target)
    ok = True
    for service in services:
        if service not in instances:
            print(f"[{service}] 서비스를 찾지 못했습니다.")
            ok = False
            continue
        ok = report(service, instances[service][1]) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
