"""저절로 옛 코드로 돌아가는 장치의 시험이 함께 쓰는 것. 완료 구역을 DB 의 스위치로 켜고 진짜 요청을 실패시킨다."""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from pathlib import Path

from db import db_session
from foms.areas.completion.routes import api
from foms.platform import area_job, area_return, area_switch
from models import Notification, SystemSetting

LIST = "/api/orders/completion"
ROOT = Path(__file__).resolve().parents[2]


def start_deaf(monkeypatch) -> Iterator[None]:
    """아직 아무것도 듣지 않는 프로세스에서 시작하고, 끝나면 귀를 뗀다."""
    monkeypatch.setattr(area_switch, "_is_listening", False)
    monkeypatch.setattr(area_job, "_job", area_job._Job())
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    logging.getLogger().removeHandler(area_return._ear)
    yield
    logging.getLogger().removeHandler(area_return._ear)


def store(key: str, value: dict) -> None:
    db_session.merge(SystemSetting(setting_key=key, setting_value=value))
    db_session.commit()


def stored(key: str) -> dict:
    db_session.expire_all()
    row = db_session.get(SystemSetting, key)
    return row.setting_value if row else {}


def failures(area: str = "completion") -> list[dict]:
    """아직 되돌리지 않은 채 세어 둔 오류."""
    return stored(area_switch.FAILURES_KEY).get(area, {}).get("recent", [])


def switch_on(monkeypatch, modes: dict[str, str]) -> None:
    """DB 에 적고, 서버가 막 떠서 아직 읽지 않은 때로 돌린다."""
    store(area_switch.SETTING_KEY, modes)
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))


def break_list(monkeypatch, make_error: Callable[[], BaseException]) -> list[str]:
    """새 완료 목록이 이 오류로 실패하게 한다. 새 코드를 부를 때마다 한 줄 늘어난다."""
    calls: list[str] = []

    def broken(*_args: object, **_kwargs: object) -> None:
        calls.append("새 코드")
        raise make_error()

    monkeypatch.setattr(api, "completion_rows", broken)
    return calls


def alerts() -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(notification_type=area_return.NOTIFICATION_TYPE).all()


def fail_in_completion() -> None:
    """새 완료 구역의 코드를 지나다 실패하는 잡. 진짜 워커가 이름으로 찾아 부른다."""
    assert area_switch.uses_new("completion")
    raise blow_up("foms/areas/completion/queries.py")


def blow_up(*files: str) -> Exception:
    """이 파일들을 차례로 지나온 오류. 맨 앞이 가장 바깥이고, 저장소 안의 자리는 저장소에서부터 적는다."""
    call: Callable[[], None] = lambda: {}["없는 칸"]
    for file in reversed(files):
        names = {"inner": call}
        exec(compile("def outer(): inner()", str(ROOT / file), "exec"), names)  # noqa: S102 — 오류가 지나온 파일 이름을 마음대로 적는다
        call = names["outer"]
    try:
        call()
    except KeyError as error:
        return error
    raise AssertionError("오류가 나야 한다")
