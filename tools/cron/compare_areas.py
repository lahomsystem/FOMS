"""새벽에 옛 화면과 새 화면을 진짜 자료로 한 번씩 만들어 보고, 서로 다른 것이 몇 개인지만 적는다.

    FOMS_NIGHT_COMPARE=completion python tools/cron/compare_areas.py

밤 작업의 맨 끝 단계다. 환경값에 적힌 구역마다 옛 코드 → 새 코드 → 옛 코드로 같은 읽기 주소를 연다. 셋은 서로 다른 프로세스라
기억해 둔 값이 섞이지 않는다. 저장하지 않고 밖으로 보내지 않으며 스위치 값도 바꾸지 않는다(`compare_areas_child.py`).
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
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.cron.compare_areas_text import changed_lines, left_after, masked, shape, words_of  # noqa: E402
from tools.qa.area_profiles import area_names, profile_of  # noqa: E402

AREAS_ENV = "FOMS_NIGHT_COMPARE"
#: 구역 이름 대신 이것을 적으면 견줄 목록이 있는 구역을 모두 본다. 구역이 늘어도 환경값을 고치지 않는다.
EVERY_AREA = "all"
#: 모든 구역을 더해 쓰는 시간(초). 밤 작업의 이 단계는 두 시간에 끊긴다(`nightly.py`).
BUDGET = 6000.0
#: 멈출 때가 지나도 안 끝나는 프로세스를 이만큼 더 기다렸다가 끊는다(초).
GRACE = 20.0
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
    """주소 하나를 세 번 연 답."""

    role: str
    path: str
    old: dict[str, Any]
    new: dict[str, Any]
    again: dict[str, Any]

    @property
    def differs(self) -> bool:
        return self.new not in (self.old, self.again)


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


def open_side(folder: Path, side: str, area: str, seconds: float, env: dict[str, str]) -> None:
    """한쪽 코드로 여는 프로세스를 띄우고 기다린다. 시간을 넘겨 끊긴 것은 고장이 아니다. 그때까지 둔 답을 쓴다.

    Raises:
        Broken: 자식이 오류로 끝났다.
    """
    command = [sys.executable, str(CHILD), str(folder), side, area, str(time.time() + seconds)]
    try:
        # 자식이 찍는 글에는 손님 자료가 섞일 수 있어 모두 버린다.
        ended = subprocess.run(command, cwd=ROOT, env=env, timeout=seconds + GRACE, check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return
    if ended.returncode:
        why = folder / f"{side}.error"
        raise Broken(why.read_text(encoding="utf-8") if why.exists() else f"종료 코드 {ended.returncode}")


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def collect(folder: Path, without: tuple[str, ...] = ()) -> tuple[list[Seen], int]:
    """세 번 다 연 주소와, 못 본 주소의 수. `without` 에 맞는 줄은 답에서 지운다.

    Raises:
        Broken: 열 주소를 하나도 고르지 못했다.
    """
    visits = (_read(folder / "plan.json") or {}).get("visits")
    if not visits:
        raise Broken("열 주소를 고르지 못함")
    seen = []
    for number, (role, path) in enumerate(visits):
        answers = [_read(folder / f"{side}_{number}.json") for side in SIDES]
        if None not in answers:
            seen.append(Seen(role, path, *({**one, "body": left_after(one["body"], without)} for one in answers)))
    return seen, len(visits) - len(seen)


def tell_roles(seen: list[Seen]) -> None:
    """역할마다 화면이 얼마나 열리는지. 거의 막힌 역할은 견줄 것이 없는 셈이다."""
    kinds: dict[str, Counter[str]] = {}
    for one in seen:
        code = one.old["code"]
        kinds.setdefault(one.role, Counter())["열림" if code < 300 else "오류" if code >= 500 else "막힘"] += 1
    for role, count in kinds.items():
        print(f"  {role}: 열림 {count['열림']} · 막힘 {count['막힘']} · 오류 {count['오류']}", flush=True)


def tell_differences(area: str, wrong: list[Seen]) -> None:
    """다른 주소의 모양과 달라진 줄의 모양."""
    known = words_of(area) if wrong else set()
    for one in wrong[:MOST_PLACES]:
        rows = changed_lines(one.old["body"], one.new["body"])
        saving = " · 한쪽만 저장하려 함" if one.old["wrote"] != one.new["wrote"] else ""
        print(f"  다름 {one.role} {one.old['code']} -> {one.new['code']} · {len(rows)}줄{saving} · {masked(one.path)}", flush=True)
        for row in rows[:MOST_LINES]:
            print(f"      {shape(row, known)}", flush=True)
    if len(wrong) > MOST_PLACES:
        print(f"  다른 주소가 {len(wrong) - MOST_PLACES}개 더 있음", flush=True)


def tell(area: str, folder: Path) -> None:
    """견준 결과를 적는다."""
    seen, missed = collect(folder, profile_of(area).without_text)
    wrong = [one for one in seen if one.differs]
    moved = sum(one.old != one.again for one in seen)
    saving = [one for one in seen if one.old["wrote"] or one.new["wrote"]]
    print(f"미리 견주기 {area}: 비교 {len(seen)} · 다름 {len(wrong)} · 그사이 바뀜 {moved} · 못 봄 {missed}"
          f" · 저장하려 함 {len(saving)}", flush=True)
    tell_roles(seen)
    tell_differences(area, wrong)
    for path in sorted({masked(one.path) for one in saving})[:MOST_PLACES]:
        print(f"  저장하려다 거절됨: {path}", flush=True)
    if stopped := sum(_read(folder / f"{side}.stopped.json") or 0 for side in SIDES):
        print(f"  밖으로 나가려다 막힘: {stopped}번", flush=True)


def tell_switches() -> None:
    """직원이 보는 화면과 같은 조건으로 견주는지. 스위치의 이름과 값은 적지 않는다."""
    count = len(web_switches())
    print(f"웹 서버의 기능 스위치 {count}개를 함께 씀" if count
          else "웹 서버의 기능 스위치를 받지 못해, 꺼진 화면끼리 견줌", flush=True)


def compare(area: str, seconds: float) -> None:
    """한 구역을 세 번 열고 결과를 적는다. 어떻게 끝나든 받은 답을 지운다.

    Raises:
        Broken: 견주지 못했다.
    """
    ends, env = time.monotonic() + seconds, child_env()
    with tempfile.TemporaryDirectory(prefix="foms-night-", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        for left, side in zip((3, 2, 1), SIDES, strict=True):
            open_side(folder, side, area, max(1.0, (ends - time.monotonic()) / left), env)
        tell(area, folder)


def chosen_areas() -> list[str]:
    """환경값에 적힌 구역을 적힌 차례로. `all` 이 있으면 견줄 목록이 있는 구역 모두."""
    named = list(dict.fromkeys(filter(None, re.split(r"[,\s]+", os.environ.get(AREAS_ENV, "")))))
    return area_names() if EVERY_AREA in named else named


def main(budget: float = BUDGET) -> int:
    areas = chosen_areas()
    if not areas:
        print(f"미리 견주기: {AREAS_ENV} 가 비어 있어 아무것도 하지 않음", flush=True)
        return 0
    tell_switches()
    ends, broken = time.monotonic() + budget, 0
    for done, area in enumerate(areas):
        try:
            compare(area, (ends - time.monotonic()) / (len(areas) - done))
        except Broken as why:
            broken += 1
            print(f"미리 견주기 {area}: 견주지 못함 ({why})", flush=True)
    return int(broken > 0)


if __name__ == "__main__":
    raise SystemExit(main())
