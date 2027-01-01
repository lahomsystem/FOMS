"""새 코드에서 오류가 이어지면 그 구역을 저절로 옛 코드로 되돌린다.

새 코드를 한 번이라도 고른 프로세스만 오류 기록을 듣는다. 모두 옛 코드로 돌면 이 파일은 아무 일도 하지 않는다.
실패한 요청의 답은 바꾸지 않는다. 요청에서 난 오류는 적어만 두었다가, 그 요청이 DB 연결을 돌려준 뒤에 센다.
이 파일의 일이 실패해도 부른 쪽은 그대로 간다. 기록 한 줄만 남기고 다음 오류 때 다시 센다.
"""
from __future__ import annotations

import datetime
import logging
import os
import re
import sys
from collections.abc import Callable, Iterator
from threading import Lock, local
from typing import Any
from urllib.parse import urlsplit

from flask import Response, after_this_request, current_app, g, has_request_context, request
from sqlalchemy import Connection, insert, select, text, update
from sqlalchemy.orm import Session
from werkzeug.exceptions import HTTPException

import db
from foms.core.own_words import SpokenError, own_words
from foms.platform import area_job, area_switch
from foms.platform.area_blame import chain, is_outside
from foms.platform.new_areas import area_names, title_of
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.security_log_writer import record_security_log
from models import Notification, SystemSetting

logger = logging.getLogger(__name__)

#: 이 시간 안에 이만큼 나면 되돌린다.
WITHIN = datetime.timedelta(hours=1)
LIMIT = 3
NOTIFICATION_TYPE = "AREA_RETURNED"

#: 이 프로세스는 오류를 한 번에 하나씩만 센다. 실패가 몰릴 때 저마다 DB 연결을 쥐고 기다리면 멀쩡한 요청이 쓸 연결이 없다.
_one_at_a_time = Lock()
#: 앞 오류를 세는 동안 이만큼(초) 기다린다. 더 기다려야 하면 이번 오류는 세지 않는다.
_WAIT_FOR_TURN = 1.0
#: DB 의 줄을 이보다 오래 기다려야 하면 이번 일을 그만둔다.
_WAIT_FOR_LOCK = text("SET LOCAL lock_timeout = '1s'")
_OURS = os.path.normcase(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))) + os.sep
#: 길을 볼 때 없는 셈 치는 파일. 저장소 안에 깔린 남의 꾸러미와, 옛 코드와 새 코드가 함께 쓰는 도구다.
_PASSING = re.compile(r"site-packages[\\/]|^foms[\\/]core[\\/]")
_IN_AREA = re.compile(r"^(?:foms[\\/]areas|templates)[\\/](\w+)[\\/]")
_BLANK_IN_ADDRESS = re.compile(r"<(?:(\w+)(?:\([^)]*\))?:)?\w+>")
_NOTED = "foms.area_failures"


class _Counting(local):
    """지금 이 스레드가 오류를 세는 중인가. 세다가 난 오류까지 세면 끝나지 않는다."""

    on = False


_counting = _Counting()


class _Ear(logging.Handler):
    """오류 기록을 듣는다. 기록에 예외가 안 딸렸으면 그때 처리하던 예외를 본다."""

    def handle(self, record: logging.LogRecord) -> bool:
        """자물쇠를 잡지 않는다. 잡으면 여기서 DB 를 기다리는 동안 다른 요청이 오류 기록을 남기지 못한다."""
        error = (record.exc_info or sys.exc_info())[1]
        if isinstance(error, Exception):
            note(error)
        return True


_ear = _Ear(logging.ERROR)


def listen() -> None:
    """이 프로세스의 오류 기록을 듣기 시작한다. 여러 번 불러도 한 번만 달린다."""
    logging.getLogger().addHandler(_ear)


def note(error: Exception) -> None:
    """새 코드에서 난 오류인지 가려서 센다. 요청 안이면 적어만 두고 :func:`count_noted` 가 센다."""
    _quietly(_note, error)


def note_on_screen(area: str, kind: str) -> None:
    """이 구역의 화면 스크립트가 오류를 냈다고 브라우저가 알려 온 것을 적는다. :func:`count_noted` 가 센다."""
    rule = _rule_of_screen()
    why = f"화면에서 {kind}, {_shape(rule)}" if rule else f"화면에서 {kind}"
    g.setdefault(_NOTED, {})[request._get_current_object(), area] = why


def count_noted(_error: BaseException | None = None) -> None:
    """요청에서 적어 둔 오류를 센다. 앱 정리 함수로 달며, DB 연결을 돌려준 뒤에 돌아야 한다."""
    if noted := g.pop(_NOTED, None):
        for (_request, area), why in noted.items():
            _quietly(_count, area, why)


def returned() -> dict[str, str]:
    """저절로 되돌아간 구역 → 언제 왜 돌아갔는지. 사람이 다시 켠 구역은 없다."""
    with db.engine.connect() as connection:
        failures = _read(connection, area_switch.FAILURES_KEY)
    return {area: _in_words(seen["returned"]) for area, seen in failures.items() if "returned" in seen}


def _quietly(work: Callable[..., None], *args: Any) -> None:
    """무슨 일이 있어도 부른 쪽으로 오류를 내지 않는다."""
    if _counting.on:
        return
    _counting.on = True
    try:
        work(*args)
    except Exception:  # noqa: BLE001 — 세지 못했다고 직원의 요청까지 실패하면 안 된다
        logger.warning("새 코드에서 난 오류를 세지 못했습니다", exc_info=True)
    finally:
        _counting.on = False


def _note(error: Exception) -> None:
    if any(_NOTED in vars(link) for link in chain(error)):
        return  # 같은 오류를 여러 곳에서 기록해도 한 번만 센다
    area = _whose(error)
    if area is None or not area_switch.is_watched(area) or _is_expected(error):
        return
    vars(error)[_NOTED] = True
    why = f"{type(error).__name__}, {_address()}"
    if has_request_context():
        # 앱 정리 함수가 돌 때는 요청이 이미 사라져 g 에만 둘 수 있다. g 는 요청 여럿이 함께 쓰기도 해서 요청까지 열쇠로 삼는다
        noted, key = g.setdefault(_NOTED, {}), (request._get_current_object(), area)
        noted.setdefault(key, why)

        @after_this_request
        def forget_if_refused(response: Response) -> Response:
            """400번대로 답했으면 잘못 넣은 값을 거절한 것이지 고장이 아니다."""
            if 400 <= response.status_code < 500:
                noted.pop(key, None)
            return response
    else:
        _count(area, why)


def _is_expected(error: Exception) -> bool:
    """우리가 쓴 거절 글이거나, 옛 코드로 돌아가도 똑같이 실패할 바깥 탓인가."""
    return isinstance(error, (SpokenError, HTTPException)) or bool(own_words(error, "")) or is_outside(error)


def _whose(error: BaseException) -> str | None:
    """끄면 낫는 구역. 이 작업에서 새 코드로 들어간 자리 가운데 가장 안쪽이다.

    들어간 자리는 구역 밖의 우리 파일에서 구역 안으로 간 곳이다. 거기서 스위치가 새 코드를 골랐다. 구역에서 구역으로 바로
    간 곳은 아니다. 안쪽 구역을 꺼도 바깥 구역의 새 코드가 그대로 부른다.
    """
    sides = area_job.sides_when_it_failed(area_switch.REMEMBER_SECONDS * 20)
    if True not in sides.values():
        return None
    areas, blamed, before = area_names(), None, None
    for path in _paths(error):
        found = _IN_AREA.search(path)
        area = found[1] if found and found[1] in areas else None
        if area and not before and sides.get(area):
            blamed = area
        before = area
    return blamed


def _paths(error: BaseException) -> Iterator[str]:
    """처음 까닭이 된 오류까지 지나온 우리 파일. 바깥쪽부터, 저장소 안의 자리로 적는다."""
    for link in chain(error):
        if link is error.__cause__ and link.__traceback__ is not None:
            error = link
    step = error.__traceback__
    callers, frame = [], step and step.tb_frame.f_back
    while frame is not None:
        callers.append(frame.f_code.co_filename)
        frame = frame.f_back
    passed = []
    while step is not None:
        passed.append(step.tb_frame.f_code.co_filename)
        step = step.tb_next
    for path in map(os.path.normcase, [*reversed(callers), *passed]):
        if path.startswith(_OURS) and not _PASSING.search(path := path.removeprefix(_OURS)):
            yield path


def _address() -> str:
    """주소의 모양. 주문 번호나 이름은 남기지 않는다."""
    if not has_request_context() or request.url_rule is None:
        return "저절로 도는 일"
    return _shape(request.url_rule.rule)


def _shape(rule: str) -> str:
    return _BLANK_IN_ADDRESS.sub(lambda blank: "<번호>" if blank[1] == "int" else "<값>", rule)


def _rule_of_screen() -> str | None:
    """요청을 보낸 화면의 주소를 우리 주소표에서 찾는다. 브라우저가 적어 준 주소는 그대로 남기지 않는다."""
    try:
        screen = urlsplit(request.referrer or "")
        if screen.netloc != request.host:
            return None
        rule, _values = current_app.url_map.bind(request.host).match(screen.path, method="GET", return_rule=True)
    except (ValueError, HTTPException):
        return None  # 주소가 깨졌거나 우리 주소표에 없다
    return rule.rule


def _count(area: str, why: str) -> None:
    """오류 하나를 더한다. 이번이 세 번째면 되돌리고 관리자에게 알린다."""
    if not _one_at_a_time.acquire(timeout=_WAIT_FOR_TURN):
        raise TimeoutError("다른 오류를 세는 중이라 이번 것은 세지 않습니다")
    try:
        if not area_switch.is_watched(area):
            return  # 적어 둔 사이 이미 돌아갔다
        with db.engine.begin() as connection:
            before, modes, is_returned = _count_locked(connection, area, why)
        area_switch.remember(modes)
    finally:
        _one_at_a_time.release()
    if is_returned:
        _tell_admins(area, before)


def _count_locked(connection: Connection, area: str, why: str) -> tuple[str, dict[str, str], bool]:
    """스위치 줄을 잠근 채 센다. 서버 여럿이 함께 세어도 되돌리는 것은 한 번이다.

    Returns:
        세기 전 값, 지금 스위치 값들, 이번에 되돌렸는가.
    """
    _wait_briefly(connection)
    modes = _read(connection, area_switch.SETTING_KEY, lock=True)
    before = modes.get(area, "old")
    if before not in area_switch.NEW_MODES:
        return before, modes, False
    now = now_kst()
    failures = _read(connection, area_switch.FAILURES_KEY)
    recent = [seen for seen in failures.get(area, {}).get("recent", [])
              if datetime.datetime.fromisoformat(seen["at"]) > now - WITHIN]
    recent.append({"at": now.isoformat(), "why": why})
    is_returned = len(recent) >= LIMIT
    if is_returned:
        modes = {**modes, area: "old"}
        _write(connection, area_switch.SETTING_KEY, modes)
        whys = " · ".join(dict.fromkeys(seen["why"] for seen in recent))
        failures[area] = {"returned": {"at": now.isoformat(), "why": whys, "times": len(recent)}}
    else:
        failures[area] = {"recent": recent}
    _write(connection, area_switch.FAILURES_KEY, failures)
    return before, modes, is_returned


def _wait_briefly(connection: Connection) -> None:
    """이 트랜잭션이 잠긴 줄을 오래 기다리지 않게 한다."""
    if connection.dialect.name == "postgresql":
        connection.execute(_WAIT_FOR_LOCK)


def _read(connection: Connection, key: str, *, lock: bool = False) -> dict[str, Any]:
    query = select(SystemSetting.setting_value).filter_by(setting_key=key)
    value = connection.execute(query.with_for_update() if lock else query).scalar()
    return value if isinstance(value, dict) else {}


def _write(connection: Connection, key: str, value: dict[str, Any]) -> None:
    table = SystemSetting.__table__
    if not connection.execute(update(table).filter_by(setting_key=key).values(setting_value=value)).rowcount:
        connection.execute(insert(table).values(setting_key=key, setting_value=value, description="구역마다 새 코드에서 난 오류와 저절로 되돌아간 때"))


def _tell_admins(area: str, before: str) -> None:
    """관리자 모두에게 한 번 알린다. 알림 구역이 고장 나 되돌린 것이어도, 새로 정하면 옛 코드로 나간다."""
    title = title_of(area)
    screen = title if title.endswith("화면") else f"{title} 화면"
    with area_job.one_job(anew=True), Session(db.engine) as session:
        modes = area_switch.MODES
        record_security_log(f"구역 스위치 {area}: {modes[before]} → {modes['old']} (오류가 이어져 저절로)", db=session)
        _wait_briefly(session.connection())  # 보안 기록은 적으면서 바로 저장한다. 그 앞에 정하면 여기서는 이미 풀려 있다
        notice = Notification(
            order_id=None, notification_type=NOTIFICATION_TYPE, target_type="ROLE", target_role="ADMIN", is_urgent=False,
            title="옛 화면으로 되돌렸습니다",
            message=f"{screen}의 새 코드에서 1시간 안에 오류가 {LIMIT}번 나서 옛 코드로 되돌렸습니다. 쓰시던 일은 그대로 하시면 됩니다.",
            is_read=False, created_at=now_utc_naive())
        session.add(notice)
        session.flush()
        notice_id = notice.id  # 저장한 뒤에 읽으면 트랜잭션이 다시 열려, Redis 를 부르는 동안 DB 연결을 쥔다
        fan_out_new_notification(session, notice, actor_user_id=None)
        session.commit()
        enqueue_push_for_notification(notice_id, db=session)


def _in_words(seen: dict[str, Any]) -> str:
    at = datetime.datetime.fromisoformat(seen["at"])
    minute = f" {at.minute}분" if at.minute else ""
    return (f"{at.month}월 {at.day}일 {'오전' if at.hour < 12 else '오후'} {at.hour % 12 or 12}시{minute}에 저절로 옛 코드로 돌아갔습니다. "
            f"까닭: {seen['why']} (1시간에 {seen['times']}번)")
