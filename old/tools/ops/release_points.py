"""네 서비스에서 지금 돌고 있는 배포를 보여 주고, 나중에 되돌릴 수 있게 파일로 저장한다."""

from __future__ import annotations

import json
from pathlib import Path

from tools.ops.railway_api import LIVE, commit_of
from tools.ops.release_common import korean_time, list_services, recent


def points(target: str, save: Path | None) -> int:
    """지금 돌고 있는 배포를 보여 준다. ``save`` 가 있으면 그 파일에 저장한다. 네 서비스 모두 되돌릴 수 있으면 0."""
    spots: dict[str, dict[str, str]] = {}
    ready = True
    print(f"지금 돌고 있는 배포 ({target})")
    for service in list_services(target):
        rows = recent(target, service, 20)
        live = next((row for row in rows if row["status"] in LIVE), None)
        if live is None:
            print(f"  {service.name:<10} 돌고 있는 배포를 찾지 못했다")
            ready = False
            continue
        commit = commit_of(live)[:9]
        ready = ready and bool(live["canRollback"])
        print(f"  {service.name:<10} {commit}  {'되돌릴 수 있음' if live['canRollback'] else '되돌릴 수 없음'}"
              f"  {korean_time(live['createdAt']):%m-%d %H:%M}  {live['id']}")
        if rows[0] is not live:
            print(f"    알림: 더 나중에 올린 배포가 있다 — {commit_of(rows[0])[:9]} {rows[0]['status']}")
        spots[service.name] = {"service": service.id, "deployment": live["id"], "commit": commit}
    if len({spot["commit"] for spot in spots.values()}) > 1:
        print("  알림: 서비스마다 커밋이 다르다. 배포하는 중이라면 끝난 뒤에 다시 저장한다.")
    if save:
        save.parent.mkdir(parents=True, exist_ok=True)
        save.write_text(json.dumps(spots, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"저장한 파일: {save.resolve()}")
    return 0 if ready else 1
