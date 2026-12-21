"""배포 전에 서비스마다 꼭 있어야 할 환경변수가 있는지 본다.

빠진 키 이름만 찍고 exit 1 — 값은 절대 찍지 않는다. Railway 밖(Railway 환경변수 셋 모두 없음 —
판정은 foms/services/railway_env.py)이면 검사하지 않고 exit 0. 사용: python tools/ops/preflight_env.py <web|worker|sidefx|cron>
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Mapping, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from foms.services.railway_env import is_railway  # noqa: E402

R2_KEYS = ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME")
# storage.py 는 R2_ENDPOINT 가 없으면 R2_ACCOUNT_ID 로 주소를 만든다 — 둘 중 하나면 된다.
R2_ENDPOINT_ALTERNATIVES = ("R2_ENDPOINT", "R2_ACCOUNT_ID")
CHANNEL_ROOM_KEYS = (
    "CHANNEL_GROUP_MEASUREMENT",
    "CHANNEL_GROUP_DRAWING",
    "CHANNEL_GROUP_ESTIMATE",
    "CHANNEL_GROUP_AS",
    "CHANNEL_GROUP_MEASURE_ROOM",
    "CHANNEL_GROUP_DRAWING_ROOM",
)
# 당일 실측 긴급방은 SIDEFX 만 쓴다(measure_same_day_delivery). 키는 있어야 하지만 빈 값은
# "채널톡 길을 일부러 끈 것"(channel_policy)이라 허용한다.
ALLOW_EMPTY_KEYS = ("CHANNEL_GROUP_URGENT_MEASURE",)
_BASE = R2_KEYS + ("FOMS_BASE_URL",)
REQUIRED_BY_SERVICE: dict[str, tuple[str, ...]] = {
    "web": _BASE + CHANNEL_ROOM_KEYS,
    "worker": _BASE + CHANNEL_ROOM_KEYS,
    "sidefx": _BASE + ALLOW_EMPTY_KEYS,
    "cron": _BASE,
}


def missing_keys(service: str, env: Mapping[str, str]) -> list[str]:
    """서비스에 필요한데 비어 있는 키 이름 목록."""
    missing = []
    for k in REQUIRED_BY_SERVICE[service]:
        if k in ALLOW_EMPTY_KEYS:
            # 키 자체가 없을 때만 빠진 것 — 빈 값은 일부러 끈 것으로 본다.
            if k not in env:
                missing.append(k)
        elif not (env.get(k) or "").strip():
            missing.append(k)
    if not any((env.get(k) or "").strip() for k in R2_ENDPOINT_ALTERNATIVES):
        missing.append("R2_ENDPOINT (또는 R2_ACCOUNT_ID)")
    return missing


def main(argv: Optional[list[str]] = None, env: Optional[Mapping[str, str]] = None) -> int:
    """명령줄 진입점. 빠진 키가 있으면 1."""
    args = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    if len(args) != 1 or args[0] not in REQUIRED_BY_SERVICE:
        print(f"사용법: preflight_env.py <{'|'.join(REQUIRED_BY_SERVICE)}>")
        return 2
    if not is_railway(env):
        print("[preflight_env] Railway 밖 — 검사하지 않음")
        return 0
    missing = missing_keys(args[0], env)
    if missing:
        print(f"[preflight_env] {args[0]} 서비스에 빠진 환경변수: {', '.join(missing)}")
        return 1
    print(f"[preflight_env] {args[0]} 환경변수 확인 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
