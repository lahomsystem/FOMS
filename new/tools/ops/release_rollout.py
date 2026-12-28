"""네 서비스가 새 커밋으로 바뀔 때까지 지켜보면서, 그동안 화면이 끊기는지 5초마다 호출해 본다."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from tools.ops.railway_api import IN_FLIGHT, LIVE, RailwayError, commit_of, is_rollback
from tools.ops.railway_service_settings import SETTINGS
from tools.ops.release_common import SITES, Service, fetch, list_services, recent

PAGES = ("/healthz", "/login")
CALL_EVERY_SECONDS = 5
LOOK_EVERY_SECONDS = 15
SLOW_SECONDS = 3
#: 한 서비스가 실패하면 나머지는 이만큼만 더 지켜본다. 실패를 늦게 알리지 않으려는 것이다.
AFTER_FAILURE_SECONDS = 180
#: 새 web 이 켜진 뒤 옛 web 이 받아 둔 요청을 마치고 꺼지기까지의 시간. 이때도 끊길 수 있어 계속 호출해 본다.
OLD_WEB_LEAVES_SECONDS = SETTINGS["web"]["drainingSeconds"]
NOT_YET = "아직 없음"


def say(text: str) -> None:
    print(time.strftime("%H:%M:%S"), text)


@dataclass
class Traffic:
    """지켜보는 동안 화면을 호출한 결과."""

    good: int = 0
    bad: list[str] = field(default_factory=list)
    slow: list[str] = field(default_factory=list)
    serving: str = ""  # /healthz 가 마지막으로 알려 준 커밋

    def call(self, site: str) -> None:
        """화면을 한 번씩 호출하고 결과를 센다."""
        for page in PAGES:
            answer = fetch(site + page)
            seen = f"{time.strftime('%H:%M:%S')} {page} {answer.status} {answer.seconds:.1f}초"
            if answer.status == 200:
                self.good += 1
            else:
                self.bad.append(seen)
                print(f"{seen} — 나쁜 응답")
            if answer.seconds > SLOW_SECONDS:
                self.slow.append(seen)
            if page == "/healthz" and answer.status == 200:
                self._note_commit(answer.body)

    def _note_commit(self, body: bytes) -> None:
        try:
            commit = json.loads(body).get("commit") or ""
        except (ValueError, AttributeError):  # 응답 모양이 달라도 지켜보기는 계속한다
            commit = ""
        if commit != self.serving:
            say(f"/healthz 커밋 {self.serving[:9] or '없음'} → {commit[:9] or '없음'}")
            self.serving = commit


@dataclass
class Rollout:
    """네 서비스가 그 커밋을 어디까지 배포했는지."""

    commit: str
    states: dict[str, str] = field(default_factory=dict)  # 서비스 이름 → 배포 상태
    tells_commit: bool = True  # 되돌린 web 의 /healthz 에는 커밋이 비어 있다
    failed_since: float | None = None
    quiet_until: float = 0.0

    @property
    def waiting(self) -> list[str]:
        """아직 끝나지 않은 서비스."""
        return [name for name, state in self.states.items() if state == NOT_YET or state in IN_FLIGHT]

    @property
    def failed(self) -> list[str]:
        """끝났지만 그 커밋으로 돌고 있지 않은 서비스."""
        return [name for name, state in self.states.items() if name not in self.waiting and state not in LIVE]

    def look(self, target: str, services: list[Service]) -> None:
        """서비스마다 그 커밋의 배포 상태를 새로 조회하고, 달라진 것만 보여 준다."""
        for service in services:
            before = self.states.setdefault(service.name, NOT_YET)
            try:
                rows = recent(target, service, 5, tries=1, timeout=15)
            except RailwayError as exc:
                say(f"{service.name:<10} 상태를 조회하지 못했다. 잠시 뒤 다시 조회한다: {exc}")
                continue
            mine = next((row for row in rows if commit_of(row).startswith(self.commit)), None)
            state = mine["status"] if mine else NOT_YET
            if state == before:
                continue
            newest = "" if rows[0] is mine else f" (가장 최근 배포는 {commit_of(rows[0])[:9]} {rows[0]['status']})"
            say(f"{service.name:<10} {self.commit[:9]} {state}{newest}")
            self.states[service.name] = state
            if service.key == "web" and state in LIVE:
                self.tells_commit = not is_rollback(mine)
                # 새 web 이 켜져도 옛 web 은 완전히 꺼질 때까지 SUCCESS 로 함께 남아 있다(2026-12-24 스테이징에서 확인).
                if any(row["status"] in LIVE for row in rows if row is not mine):
                    self.quiet_until = time.monotonic() + OLD_WEB_LEAVES_SECONDS

    def finished(self) -> bool:
        """더 볼 것이 없으면 참."""
        now = time.monotonic()
        if not self.failed:
            self.failed_since = None
            return not self.waiting and now >= self.quiet_until
        self.failed_since = self.failed_since or now
        return not self.waiting or now - self.failed_since >= AFTER_FAILURE_SECONDS


def watch(target: str, commit: str, minutes: float) -> int:
    """네 서비스가 그 커밋으로 바뀔 때까지 지켜본다. 모두 바뀌고 나쁜 응답이 없으면 0, 문제가 있으면 1, 시간이 지나면 4."""
    services, rollout, traffic = list_services(target), Rollout(commit), Traffic()
    say(f"{target} 의 네 서비스가 {commit[:9]} 로 바뀌는지 지켜본다. 길어야 {minutes:g}분")
    end, next_look = time.monotonic() + minutes * 60, 0.0
    while True:
        traffic.call(SITES[target])
        if time.monotonic() >= next_look:
            rollout.look(target, services)
            next_look = time.monotonic() + LOOK_EVERY_SECONDS
        if rollout.finished() or time.monotonic() >= end:
            break
        time.sleep(CALL_EVERY_SECONDS)
    traffic.call(SITES[target])
    return _conclude(rollout, traffic)


def _conclude(rollout: Rollout, traffic: Traffic) -> int:
    """마지막 상태와 센 결과를 보여 주고 종료 코드를 정한다."""
    say("끝: " + " · ".join(f"{name} {state}" for name, state in rollout.states.items()))
    print(f"화면 호출: 정상 {traffic.good}번 · 나쁨 {len(traffic.bad)}번 · {SLOW_SECONDS}초 넘음 {len(traffic.slow)}번")
    for seen in dict.fromkeys(traffic.bad[:10] + traffic.slow[:10]):
        print(f"  {seen}")
    if rollout.failed:
        print(f"실패: {rollout.commit[:9]} 로 돌고 있지 않은 서비스가 있다 — {', '.join(rollout.failed)}")
        return 1
    if rollout.waiting:
        print(f"시간이 다 됐는데 아직 끝나지 않은 서비스가 있다 — {', '.join(rollout.waiting)}")
        return 1 if traffic.bad else 4
    if rollout.tells_commit and not traffic.serving.startswith(rollout.commit):
        print(f"실패: 배포는 끝났는데 /healthz 가 알려 주는 커밋이 다르다 — {traffic.serving[:9] or '없음'}")
        return 1
    if traffic.bad:
        print("실패: 배포는 끝났지만 그동안 나쁜 응답이 있었다.")
        return 1
    print("성공: 네 서비스가 모두 바뀌었고 나쁜 응답이 없었다.")
    return 0
