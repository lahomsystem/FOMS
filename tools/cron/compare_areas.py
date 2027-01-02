"""새벽에 옛 화면과 새 화면을 진짜 자료로 한 번씩 만들어 보고, 서로 다른 것이 몇 개인지만 적는다.

    FOMS_NIGHT_COMPARE=completion python tools/cron/compare_areas.py

밤 작업의 맨 끝 단계다. 환경값에 적힌 구역마다 옛 코드와 새 코드로 같은 읽기 주소를 열고, 답이 다르면 옛 코드로 한 번 더 연다.
셋은 서로 다른 프로세스라 기억해 둔 값이 섞이지 않는다. 앱을 띄우는 데만 십몇 초가 들어, 한 번 띄워 여러 구역을 이어서 본다.
저장하지 않고 밖으로 보내지 않으며 스위치 값도 바꾸지 않는다(`compare_areas_child.py`).
로그에는 수와, 값을 가린 모양만 적는다. 받은 답은 임시 폴더에 두었다가 견준 뒤 지운다.
설계서 `docs/specs/2026-12-25-night-compare_SPEC.md`.

종료 코드: 0 끝까지 견줌(다른 것이 있어도) · 1 견주지 못한 구역이 있음.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.cron.compare_areas_text import changed_lines, masked, shape, words_of  # noqa: E402
from tools.qa.area_profiles import area_names  # noqa: E402

AREAS_ENV = "FOMS_NIGHT_COMPARE"
#: 이것을 적으면 이름을 적지 않은 구역도 모두 본다. 구역이 늘어도 환경값을 고치지 않는다.
EVERY_AREA = "all"
#: 이름을 적지 않은 구역이 하룻밤에 여는 (역할, 주소) 수. 나머지는 다음 밤에 이어서 본다. 일흔몇 구역을 밤마다 다 열면 날이 샌다.
A_NIGHT = 40
#: 모든 구역을 더해 쓰는 시간(초). 밤 작업의 이 단계는 두 시간에 끊긴다(`nightly.py`).
BUDGET = 6000.0
#: 멈출 때가 지나도 안 끝나는 프로세스를 이만큼 더 기다렸다가 끊는다(초).
GRACE = 20.0
#: 앱을 한 번 띄워 이어서 보는 구역 수. 프로세스가 갑자기 죽으면 이만큼을 못 보고, 받은 답도 이만큼씩 지운다.
BUNDLE = 13
CHILD = ROOT / "tools/cron/compare_areas_child.py"
SIDES = ("old", "new", "again")
#: 다른 주소와 줄은 이만큼까지만 적는다.
MOST_PLACES, MOST_LINES = 10, 3
#: 웹 서버의 값이 이 프로세스에 새지 않게 지운다. Redis 와 Sentry 로는 어차피 못 나가고, 연결 상한은 PGOPTIONS 를 덮는다.
DROPPED = ("REDIS_URL", "SENTRY_DSN", "FOMS_DB_STATEMENT_TIMEOUT_MS", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS", "FOMS_NEW_AREAS")
#: 웹 서버의 값은 이 앞머리를 달고 온다. 같은 이름으로 두면 다른 밤 작업이 읽어 하는 일이 달라진다.
WEB_PREFIX = "WEB__"
#: 웹 서버에서 받는 것은 기능 스위치뿐이다. 주소 · 비밀번호 · 열쇠는 이 꼴에 들지 않아 이 프로세스의 것을 덮지 못한다.
SWITCH = re.compile(r"(?!.*(?:SECRET|TOKEN|KEY|URL|PASSWORD))(?:(?:FOMS|ERP|REV|USE)_\w+|CHANNEL_\w+_ENABLED)", re.ASCII)
#: 없으면 앱이 뜨지 않는 값들. 채널톡 넷은 웹 서버에서 받은 스위치가 켜져 있을 때 있어야 한다.
NEEDED_TO_START = ("SECRET_KEY", "CHANNEL_FUNCTION_SIGNING_KEY", "CHANNEL_FUNCTION_CHANNEL_ID", "CHANNEL_SIGNING_KEY",
                   "CHANNEL_WEBHOOK_ENVELOPE_KEY")
#: 진짜 열쇠 대신 넣는 값. 견주는 프로세스는 바깥과 주고받지 못하므로, 이 값으로 열리는 것은 없다.
SPARE_KEY = secrets.token_hex(32)


class Broken(RuntimeError):
    """견주는 장치가 고장 나서 이 구역을 보지 못했다."""


class Seen(NamedTuple):
    """주소 하나를 연 답. 옛 코드와 새 코드의 답이 같으면 옛 코드로 다시 열지 않는다(`again` 이 없다)."""

    role: str
    path: str
    old: dict[str, Any]
    new: dict[str, Any]
    again: dict[str, Any] | None = None

    @property
    def differs(self) -> bool:
        return self.new not in (self.old, self.again)


def outcome(answer: dict[str, Any]) -> str:
    """주소 하나를 연 결과를 세는 말. 파일은 보관함의 주소로 보내 주는 것이 연 것이다."""
    if answer["code"] < 300 or answer["to"].startswith("http"):
        return "열림"
    return "오류" if answer["code"] >= 500 else "막힘"


@dataclass
class Tally:
    """한 구역을 견준 결과. 답에는 손님 자료가 들어 있어, 로그에 모양을 적을 몇 개만 남긴다."""

    whole: bool = True
    seen: int = 0
    missed: int = 0
    moved: int = 0
    wrong: int = 0
    saving: int = 0
    shown: list[Seen] = field(default_factory=list)
    saved_at: set[str] = field(default_factory=set)
    roles: dict[str, Counter[str]] = field(default_factory=dict)

    def add(self, one: Seen) -> None:
        self.seen += 1
        self.roles.setdefault(one.role, Counter())[outcome(one.old)] += 1
        if one.old["wrote"] or one.new["wrote"]:
            self.saving += 1
            self.saved_at.add(masked(one.path))
        if one.differs:
            self.wrong += 1
            self.shown += [one][:MOST_PLACES - len(self.shown)]
        elif one.old != one.new:
            self.moved += 1

    @property
    def kind(self) -> str:
        """맨 끝의 모음에서 쓰는 말."""
        if self.wrong or self.missed:
            return "다름" if self.wrong else "다 못 봄"
        if not any(count["열림"] for count in self.roles.values()):
            return "열린 것 없음"  # 거절끼리 같은 것이라 견준 화면이 없다
        return "같음" if self.whole else "본 만큼 같음"


def web_switches() -> dict[str, str]:
    """웹 서버의 기능 스위치. 이어 둔 곳이 틀리면 빈 값이 오므로, 빈 값은 받지 못한 것으로 친다."""
    sent = {name.removeprefix(WEB_PREFIX): value for name, value in os.environ.items() if name.startswith(WEB_PREFIX)}
    return {name: value for name, value in sent.items() if value and name not in DROPPED and SWITCH.fullmatch(name)}


def child_env() -> dict[str, str]:
    """자식이 쓸 환경. SQLAlchemy 를 거치지 않는 연결까지 읽기 전용이 되게 PGOPTIONS 도 준다."""
    own = {name: value for name, value in os.environ.items() if name not in DROPPED and not name.startswith(WEB_PREFIX)}
    return {**dict.fromkeys(NEEDED_TO_START, SPARE_KEY), **own, **web_switches(),
            "PGOPTIONS": "-c default_transaction_read_only=on -c statement_timeout=60000",
            "FOMS_SKIP_TEMPLATE_WARM": "1", "PYTHONUTF8": "1"}


def open_sides(folder: Path, areas: list[str], most: int, seconds: float, env: dict[str, str]) -> str:
    """세 쪽을 함께 띄우고 기다린다. 하나가 오류로 끝나면 나머지도 바로 끊고 그 까닭을 준다.

    시간을 넘겨 끊긴 것은 고장이 아니다. 그때까지 둔 답을 쓴다.
    """
    ends = time.time() + seconds
    # 자식이 찍는 글에는 손님 자료가 섞일 수 있어 모두 버린다.
    running = [subprocess.Popen([sys.executable, str(CHILD), str(folder), side, ",".join(areas), str(ends), str(most)], cwd=ROOT,
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for side in SIDES]
    try:
        while None in (codes := [child.poll() for child in running]) and not any(codes) and time.time() < ends + GRACE:
            time.sleep(0.1)
    finally:
        for child in running:
            child.kill()
            child.wait()
    for side, code in zip(SIDES, codes, strict=True):
        if code:
            why = folder / f"{side}.error"
            return why.read_text(encoding="utf-8") if why.exists() else f"종료 코드 {code}"
    return ""


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.with_suffix(".written").exists() else None


def collect(place: Path, why: str = "") -> Tally:
    """한 구역의 답을 견준다. `why` 는 프로세스가 오류로 끝난 까닭이다.

    Raises:
        Broken: 견주지 못했다. 그 구역에서 오류가 났거나, 끝까지 보기 전에 프로세스가 죽었거나, 열 주소가 하나도 없었다.
    """
    for side in SIDES:
        if (error := place / f"{side}.error").exists():
            raise Broken(error.read_text(encoding="utf-8"))
    if why and not (place / f"{SIDES[-1]}.done.json").exists():
        raise Broken(why)
    plan = _read(place / "plan.json")
    if not plan or not plan["visits"]:
        raise Broken("열 주소를 고르지 못함")
    tally = Tally(whole=plan["whole"])
    for number, (role, path) in enumerate(plan["visits"]):
        old, new, again = (_read(place / f"{side}_{number}.json") for side in SIDES)
        if new is None or new != old and again is None:
            tally.missed += 1
        else:
            tally.add(Seen(role, path, old, new, again))
    return tally


def tell_differences(area: str, wrong: list[Seen]) -> None:
    """다른 주소의 모양과 달라진 줄의 모양."""
    known = words_of(area) if wrong else set()
    for one in wrong:
        rows = changed_lines(one.old["body"], one.new["body"])
        saving = " · 한쪽만 저장하려 함" if one.old["wrote"] != one.new["wrote"] else ""
        changed = f"{len(rows)}줄" if rows or one.old["body"] == one.new["body"] else "줄 차례"
        print(f"  다름 {one.role} {one.old['code']} -> {one.new['code']} · {changed}{saving} · {masked(one.path)}", flush=True)
        for row in rows[:MOST_LINES]:
            print(f"      {shape(row, known)}", flush=True)


def tell(area: str, place: Path, why: str) -> Tally:
    """견준 결과를 적는다. 거의 막힌 역할은 견준 것이 없는 셈이라, 역할마다 화면이 얼마나 열리는지도 적는다.

    Raises:
        Broken: 견주지 못했다.
    """
    found = collect(place, why)
    print(f"미리 견주기 {area}: 비교 {found.seen} · 다름 {found.wrong} · 그사이 바뀜 {found.moved} · 못 봄 {found.missed}"
          f" · 저장하려 함 {found.saving}", flush=True)
    told = (f"{role} {count['열림']}/{count['막힘']}/{count['오류']}" for role, count in found.roles.items())
    print(f"  열림/막힘/오류: {' · '.join(told)}", flush=True)
    tell_differences(area, found.shown)
    if found.wrong > MOST_PLACES:
        print(f"  다른 주소가 {found.wrong - MOST_PLACES}개 더 있음", flush=True)
    for path in sorted(found.saved_at)[:MOST_PLACES]:
        print(f"  저장하려다 거절됨: {path}", flush=True)
    if stopped := sum(_read(place / f"{side}.done.json") or 0 for side in SIDES):
        print(f"  밖으로 나가려다 막힘: {stopped}번", flush=True)
    return found


def tell_switches() -> None:
    """직원이 보는 화면과 같은 조건으로 견주는지. 스위치의 이름과 값은 적지 않는다."""
    count = len(web_switches())
    print(f"웹 서버의 기능 스위치 {count}개를 함께 씀" if count
          else "웹 서버의 기능 스위치를 받지 못해, 꺼진 화면끼리 견줌", flush=True)


def compare(areas: list[str], most: int, seconds: float) -> dict[str, Tally | None]:
    """구역 몇 개를 이어서 견주고 결과를 적는다. 견주지 못한 구역은 None. 어떻게 끝나든 받은 답을 지운다."""
    told: dict[str, Tally | None] = {}
    with tempfile.TemporaryDirectory(prefix="foms-night-", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        for area in areas:
            (folder / area).mkdir()
        why = open_sides(folder, areas, most, max(1.0, seconds), child_env())
        for area in areas:
            try:
                told[area] = tell(area, folder / area, why)
            except Broken as broken:
                told[area] = None
                print(f"미리 견주기 {area}: 견주지 못함 ({broken})", flush=True)
    return told


def tell_all(told: dict[str, Tally | None]) -> None:
    """맨 끝 한 줄. `release_watch.py night-areas` 가 이 줄로 구역마다 며칠 밤 내리 0 이었는지 센다.

    웹 서버의 기능 스위치를 받지 못한 밤은 꺼진 화면끼리 견준 것이라, 세지 않게 다른 말로 적는다.
    """
    kinds: dict[str, list[str]] = {"같음": [], "본 만큼 같음": [], "열린 것 없음": [], "다름": [], "다 못 봄": [], "견주지 못함": []}
    for area, found in told.items():
        kinds[found.kind if found else "견주지 못함"].append(area)
    counted = sum(found.seen for found in told.values() if found)
    rows = " · ".join(f"{kind} {len(areas)}({','.join(areas)})" for kind, areas in kinds.items())
    print(f"미리 견주기 {'모음' if web_switches() else '모음(스위치 없이)'}: 비교 {counted} · {rows}", flush=True)


def chosen_areas() -> tuple[list[str], list[str]]:
    """환경값에 이름이 적힌 구역과, `all` 이 있을 때 함께 볼 나머지 구역."""
    named = list(dict.fromkeys(filter(None, re.split(r"[,\s]+", os.environ.get(AREAS_ENV, "")))))
    rest = [area for area in area_names() if area not in named] if EVERY_AREA in named else []
    return [area for area in named if area != EVERY_AREA], rest


def bundled(areas: list[str]) -> list[list[str]]:
    """앱을 한 번 띄워 이어서 볼 묶음들. 이웃한 구역은 자료가 비슷해 무겁기도 비슷하므로 섞어 담는다."""
    count = -(-len(areas) // BUNDLE)
    return [areas[first::count] for first in range(count)]


def main(budget: float = BUDGET) -> int:
    named, rest = chosen_areas()
    if not named and not rest:
        print(f"미리 견주기: {AREAS_ENV} 가 비어 있어 아무것도 하지 않음", flush=True)
        return 0
    tell_switches()
    print(f"모두 볼 구역 {len(named)}개 · 하룻밤에 {A_NIGHT}번씩 나눠 볼 구역 {len(rest)}개", flush=True)
    ends, told = time.monotonic() + budget, {}
    for areas, most in ((named, 0), (rest, A_NIGHT)):  # 이름을 적은 구역이 먼저 시간을 다 쓸 수 있다
        left = len(areas)
        for bundle in bundled(areas):
            told |= compare(bundle, most, (ends - time.monotonic()) * len(bundle) / left)
            left -= len(bundle)
    tell_all(told)
    return int(None in told.values())


if __name__ == "__main__":
    raise SystemExit(main())
