"""여러 구역의 읽기 주소를 옛 코드나 새 코드 한쪽으로만 열어 답을 파일에 둔다. `compare_areas.py` 가 셋을 함께 띄운다.

    python tools/cron/compare_areas_child.py <임시 폴더> <old|new|again> <구역,구역,…> <멈출 때(유닉스 초)> <한 구역이 여는 수, 0 이면 모두>

`old` 가 앞서 가고 `new` 가 바로 뒤따라 같은 주소를 연다. 둘의 답이 다르면 `again` 이 옛 코드로 한 번 더 열어, 그사이 자료가
바뀐 것인지 가린다. 셋은 서로 기다리는 일 말고는 주고받지 않는다.

진짜 자료를 읽는다. 그래서 앱을 부르기 전에 이 프로세스의 DB 연결을 읽기 전용으로 만들고, 밖으로 나가는 길과 다른 프로그램을
띄우는 길을 막는다. 셋 다 프로그램이 끝날 때까지 풀리지 않는다.
"""
from __future__ import annotations

import io
import json
import os
import sys
import time
import traceback
import zipfile
from collections import Counter
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

BASE = "https://localhost"
#: 답이 저장하려 했는지에 넣지 않는 표. 보안 기록은 저장하지 못해도 화면이 그대로 나간다.
SIDE_RECORDS = ("security_logs",)
#: 마지막 접속 시각으로 적어 둘 먼 앞날(유닉스 초). 화면을 열 때마다 하는 접속 기록을 건너뛰게 한다.
FAR_FUTURE = 4_102_444_800
#: 하룻밤에 목록에서 건너뛰는 주문 수. 주소를 고르는 쪽이 앞의 14건을 본다.
ORDERS_A_NIGHT = 14
#: 멈춘 까닭을 몇 번까지 거슬러 적을지.
MOST_REASONS = 4
#: 누가 먼저 연 것을 뒤따라 여는지. 여기 없는 `old` 가 맨 앞이다.
AHEAD = {"new": "old", "again": "new"}
#: 앞선 쪽의 답을 기다리며 쉬는 시간(초).
PAUSE = 0.02

#: 주소를 고르며 이미 연 답. 구역마다 같은 주문 목록을 보므로 다시 열지 않는다.
_answers: dict[str, tuple[int, str]] = {}
_refused: list[str] = []
_stopped: Counter[str] = Counter()


def lock_database() -> None:
    """모든 엔진의 새 연결을 읽기 전용으로 만들고, DB 가 거절한 저장을 적는다."""
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    from foms.services.db_url_resolver import pg_error_code

    def read_only(connection: Any, _record: Any) -> None:
        cursor = connection.cursor()
        if hasattr(connection, "pgconn"):
            cursor.execute("SET default_transaction_read_only = on")
            connection.commit()
        else:
            cursor.execute("PRAGMA query_only = ON")
        cursor.close()

    def refused(context: Any) -> None:
        error = context.original_exception
        denied = pg_error_code(error) == "25006" or "readonly database" in str(error)
        if denied and not any(table in (context.statement or "") for table in SIDE_RECORDS):
            _refused.append(type(error).__name__)

    event.listen(Engine, "connect", read_only)
    event.listen(Engine, "handle_error", refused)


def database_names() -> frozenset[str]:
    """DB 서버의 이름. PostgreSQL 엔진은 접속 정보를 따로 들고 있어 `engine.url` 에는 이름이 없다."""
    import db
    import wdcalculator_db

    urls = (str(url) for url in (db.DB_URL, wdcalculator_db.WD_CALCULATOR_DB_URL))
    return frozenset(filter(None, (urlsplit(url).hostname for url in urls)))


def lock_the_doors() -> None:
    """DB 말고는 밖으로 나가지 못하게 하고, 다른 프로그램을 띄우지 못하게 한다."""
    from tools.qa.outbound_guard import block_outbound

    def on_try(kind: str, _target: str) -> str:
        _stopped[kind] += 1
        return "새벽 견주기에서는 밖으로 나가지 않는다"

    def no_program(event: str, _args: tuple[Any, ...]) -> None:
        if event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"):
            _stopped["PROGRAM"] += 1
            raise PermissionError("새벽 견주기에서는 다른 프로그램을 띄우지 않는다")

    block_outbound(on_try, database_names())
    sys.addaudithook(no_program)


def pick_people() -> dict[str, dict[str, Any]]:
    """역할마다 가장 최근에 들어온 계정 하나의 로그인 세션. 직원이 아닌 측정 · 로봇 계정은 뺀다."""
    from foms.core.access import TEAMS
    from foms.services.brain.metrics import MEASURE_USER
    from foms.services.notifications.drawing_deadline_plan import MEASURE_BOT_USERNAME
    from foms.services.security.session_guard import pin_session
    from foms.services.user_activity import _SESSION_KEY
    from models import PARTNER_ROLE, User

    roles = {"관리자": User.role == "ADMIN", "매니저": User.role == "MANAGER",
             **{team: (User.role == "STAFF") & (User.team == code) for code, team in TEAMS.items()},
             "뷰어": User.role == "VIEWER", "협력사": User.role == PARTNER_ROLE, "AS 기사": User.as_installer.is_(True)}
    people = User.query.filter(User.is_active.is_(True), User.approval_status == "ACTIVE",
                               User.username.notin_([MEASURE_USER, MEASURE_BOT_USERNAME]))
    found = {}
    for role, fits in roles.items():
        user = people.filter(fits).order_by(User.last_login.desc().nulls_last(), User.id).first()
        if user:
            found[role] = {"user_id": user.id, "username": user.username, "role": user.role, _SESSION_KEY: FAR_FUTURE}
            pin_session(found[role], user)
    return found


def turned(body: str, by: int) -> str:
    """JSON 의 목록들을 `by` 칸 돌린다. 주소를 고르는 쪽은 앞쪽 몇 건만 보므로, 밤마다 다른 주문을 보게 된다.

    화면에서 번호를 찾는 구역도 있다. JSON 이 아닌 답은 그대로 둔다.
    """
    if not body.lstrip().startswith("{"):
        return body
    found = json.loads(body)
    return json.dumps({key: value[by % len(value):] + value[:by % len(value)] if value and isinstance(value, list) else value
                       for key, value in found.items()}, ensure_ascii=False)


def in_turn(paths: list[str], roles: list[str], day: int, most: int) -> list[tuple[str, str]]:
    """오늘 밤 볼 (역할, 주소)의 차례. `most` 가 있으면 그만큼씩 여러 밤에 나눈다. 다 돌면 모든 역할이 모든 주소를 한 번씩 연 것이다.

    한 바퀴를 돌 때마다 4분의 1씩 앞에서 시작해, 지난번 끝에서 못 본 것을 먼저 본다.
    """
    nights = max(1, -(-len(paths) * len(roles) // most)) if most else 1
    visits = [(role, path) for row, path in enumerate(paths) for place, role in enumerate(roles) if (row + place + day) % nights == 0]
    start = -(day // nights) % 4 * len(visits) // 4
    return visits[start:] + visits[:start]


def readable(body: bytes, kind: str) -> str:
    """답을 글로. 내려받는 파일은 조각마다 지문을 낸다. 엑셀에서 만든 시각을 적는 조각은 뺀다."""
    if kind.startswith("text/") or "json" in kind:
        return body.decode("utf-8", "replace")
    if not zipfile.is_zipfile(io.BytesIO(body)):
        return sha256(body).hexdigest()
    with zipfile.ZipFile(io.BytesIO(body)) as packed:
        return "\n".join(f"{name} {sha256(packed.read(name)).hexdigest()}"
                         for name in sorted(packed.namelist()) if name != "docProps/core.xml")


class Browser:
    """로그인한 사람의 눈으로 주소를 연다. 부를 때마다 새 창이라 앞 화면이 남긴 안내가 섞이지 않는다."""

    def __init__(self, app: Any, people: dict[str, dict[str, Any]], without: tuple[str, ...] = ()) -> None:
        self.app, self.people, self.without = app, people, without

    def raw(self, role: str, visit: Any, phone: bool = False) -> tuple[int, str, dict[str, str]]:
        from tools.qa.before_after import PC_UA, PHONE_UA

        client = self.app.test_client()
        with client.session_transaction(base_url=BASE) as login:
            login.update(self.people[role])
            login.permanent = True
        answer = client.open(visit.path, method=visit.method, data=visit.json_body, base_url=BASE,
                             content_type="application/json" if visit.json_body else None,
                             headers={"User-Agent": PHONE_UA if phone else PC_UA})
        return answer.status_code, readable(answer.get_data(), answer.content_type or ""), dict(answer.headers)

    def ask(self, role: str, line: str) -> dict[str, Any]:
        """견줄 답 하나. 상태, 부를 때마다 바뀌는 것을 지운 글, 저장하려 했는지. 화면이면 휴대폰으로 본 글도 잇는다.

        `line` 은 주소 목록의 한 줄이다. 물어볼 글을 함께 보내야 답하는 주소도 있다(`POST /주소 {글}`).
        """
        from tools.cron.compare_areas_text import left_after, seen_text
        from tools.qa.before_after import Visit, clean, is_html

        _refused.clear()
        visit = Visit.parse(line)
        code, body, heads = self.raw(role, visit)
        if is_html(heads, body):
            phone_code, phone_body, phone_heads = self.raw(role, visit, phone=True)
            body = "\n".join((seen_text(body), f"휴대폰 {phone_code} {phone_heads.get('Location', '')}", seen_text(phone_body)))
        return {"code": code, "body": left_after(clean(body, BASE), self.without),
                "to": clean(heads.get("Location", ""), BASE), "wrote": bool(_refused)}


def make_plan(app: Any, area: str, most: int) -> dict[str, Any]:
    """세 번이 똑같이 쓸 것: 다른 구역의 스위치 값, 사람, 열 주소의 차례."""
    from foms.platform import area_switch
    from foms.services.datetime_kst import get_today_kst
    from tools.qa.area_profiles import profile_of
    from tools.qa.before_after import Visit
    from tools.qa.stage_same import listed

    switches = dict(area_switch._read())
    area_switch.pretend({**switches, area: "old"})
    with app.app_context():
        people = pick_people()
    day, profile, browser = get_today_kst().toordinal(), profile_of(area), Browser(app, people)

    def get(path: str) -> tuple[int, str]:
        if path not in _answers:
            code, body, _ = browser.raw("관리자", Visit("", path))
            _answers[path] = code, turned(body, day * ORDERS_A_NIGHT)
        return _answers[path]

    paths = list(dict.fromkeys(profile.stage_addresses(get) if profile.stage_addresses else listed(profile)))
    visits = in_turn(paths, list(people), day, most)
    return {"switches": switches, "people": people, "visits": visits, "whole": len(visits) == len(paths) * len(people)}


def save(path: Path, value: Any) -> None:
    """다 쓴 뒤에 다 썼다는 표시(`.written`)를 곁에 둔다. 쓰다가 끊긴 파일을 답으로 읽지 않게 한다.

    이름을 바꿔 건네지 않는다. 윈도우에서는 이름을 막 받은 파일이 잠깐 열리지 않아 기다리던 쪽이 오류로 끝난다.
    """
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    path.with_suffix(".written").touch()


def ready_app() -> Any:
    """막을 것을 모두 막은 뒤에 띄운 앱."""
    lock_database()
    lock_the_doors()
    from app import app

    for limiter in app.extensions.get("limiter", ()):
        limiter.enabled = False  # 한 사람이 몇 분 안에 수백 번을 열어 요청 수 제한에 걸린다
    app.config["WRITE_GUARD_ENABLED"] = False  # 물어보기만 하는 POST 에는 화면이 받은 표가 없다. 저장은 DB 가 막는다
    return app


def take_side(app: Any, area: str, side: str, switches: dict[str, str]) -> None:
    """이 프로세스에서만 스위치를 한쪽으로 둔다. 다른 구역은 지금 켜진 대로 둔다.

    Raises:
        LookupError: 새 코드를 달지 못했거나 스위치가 듣지 않는다. 그대로 견주면 옛 코드끼리 견주고 '다름 0' 이라고 하게 된다.
    """
    from foms.platform import area_switch
    from foms.platform.new_areas import failures

    if area in failures(app):
        raise LookupError("새 코드를 달지 못한 구역")
    area_switch.pretend({**switches, area: "all" if side == "new" else "old"})
    with app.app_context():
        if area_switch.uses_new(area) != (side == "new"):
            raise LookupError("스위치가 듣지 않는 구역")


def came(wanted: Path, ended: Path, until: float, now: Callable[[], float]) -> bool:
    """앞선 쪽이 `wanted` 를 다 쓰기를 기다린다. 앞선 쪽이 그 구역을 마쳤거나(`ended`) 때가 되면 그만 기다린다."""
    written = wanted.with_suffix(".written")
    while not written.exists():
        if ended.exists() or now() >= until:
            return written.exists()  # 방금 두고 마쳤을 수 있다
        time.sleep(PAUSE)
    return True


def visit(app: Any, place: Path, side: str, most: int, until: float, now: Callable[[], float]) -> None:
    """한 구역의 주소를 차례대로 열어 답을 `place` 에 둔다. 때가 되면 남은 것을 두고 멈춘다."""
    from tools.qa.area_profiles import profile_of

    area, ahead, plan_file = place.name, AHEAD.get(side), place / "plan.json"
    if not ahead:
        save(plan_file, make_plan(app, area, most))
    elif not came(plan_file, place / "old.done.json", until, now):
        return
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    take_side(app, area, side, plan["switches"])
    browser = Browser(app, plan["people"], profile_of(area).without_text)
    for number, (role, path) in enumerate(plan["visits"]):
        before = [place / f"{one}_{number}.json" for one in ("old", "new")]
        if now() >= until or ahead and not came(place / f"{ahead}_{number}.json", place / f"{ahead}.done.json", until, now):
            return
        if side == "again" and before[0].read_bytes() == before[1].read_bytes():
            continue
        save(place / f"{side}_{number}.json", browser.ask(role, path))


def visit_all(folder: Path, side: str, areas: list[str], most: int, until: float, now: Callable[[], float] = time.time) -> None:
    """구역을 차례로 본다. 앞서 가는 쪽은 남은 시간을 남은 구역에 고루 나눈다. 한 구역이 고장 나도 다음 구역으로 간다."""
    app = ready_app()
    for left, area in zip(range(len(areas), 0, -1), areas, strict=True):
        place, stopped = folder / area, sum(_stopped.values())
        ends = until if side in AHEAD else now() + (until - now()) / left
        try:
            visit(app, place, side, most, ends, now)
        except Exception as error:  # noqa: BLE001 — 오류 글에 손님 자료가 섞일 수 있어, 종류와 자리만 남기고 다음 구역으로 간다
            (place / f"{side}.error").write_text(reasons(error), encoding="utf-8")
        save(place / f"{side}.done.json", sum(_stopped.values()) - stopped)


def reasons(error: BaseException | None) -> str:
    """오류의 종류와 자리를, 그 오류를 부른 앞의 오류까지 거슬러 잇는다. 오류 글에는 손님 자료가 섞일 수 있어 적지 않는다."""
    found: list[str] = []
    while error and len(found) < MOST_REASONS:
        places = [f" {Path(row.filename).name}:{row.lineno}" for row in traceback.extract_tb(error.__traceback__)[-1:]]
        found.append(type(error).__name__ + "".join(places))
        error = error.__cause__ or error.__context__
    return " <- ".join(found)


def main(argv: list[str]) -> int:
    folder, side, areas, until, most = Path(argv[0]), argv[1], argv[2].split(","), float(argv[3]), int(argv[4])
    try:
        visit_all(folder, side, areas, most, until)
    except Exception as error:  # noqa: BLE001 — 오류 글에 손님 자료가 섞일 수 있어, 종류와 자리만 남기고 끝낸다
        (folder / f"{side}.error").write_text(reasons(error), encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    status = main(sys.argv[1:])
    os._exit(status)  # 앱이 띄운 뒷일이 남아 있어도 기다리지 않는다
