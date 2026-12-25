"""휴대폰 현황판의 달력 · 그날 목록 · 날씨 띠 · 금액 색이 옛 코드와 같은 답을 내는지.

값과 함께 DB 에 보낸 SQL 도 견준다. 무작위 자료는 씨앗을 고정해 늘 같은 것이 나온다.
"""

from __future__ import annotations

import datetime
import json
import random
import re
from collections.abc import Callable
from itertools import product
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.board.schemas import calendar_colors as new_color_names
from foms.areas.board.service import calendar_colors as new_colors
from foms.areas.board.service import field_ops, tower_calendar, weather_band
from foms.services.orders import calendar_amount_colors as old_colors
from foms.services.orders import calendar_weather_timeline as old_band
from foms.services.orders import dashboard_control_tower as old_tower
from models import Order, OrderScheduleDate, SystemSetting

TODAY = datetime.date(2026, 6, 30)
DAYS = ["2026-06-29", "2026-06-30", "2026-07-01", "2026-07-02"]
#: 끝난 지 60일을 재는 기준 시각. 부를 때마다 달라 날짜만 남긴다.
CLOCK = re.compile(r"(\d{4}-\d\d-\d\d) \d\d:\d\d:\d\d\.\d{6}")
KEY = old_colors.CALENDAR_COLORS_KEY


def _with_sql(call: Callable[[], Any]) -> tuple[Any, list[tuple[str, str]]]:
    """부른 답과 그동안 DB 에 보낸 SQL."""
    sent: list[tuple[str, str]] = []

    def note(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any) -> None:
        if "FROM system_settings" in statement:  # 새 코드는 바탕의 설정 읽기를 써서 글만 다르고 읽는 줄은 같다.
            sent.append(("설정 한 줄", ""))
            return
        sent.append((statement, CLOCK.sub(r"\1", repr(values))))

    db_session.expire_all()
    event.listen(engine, "before_cursor_execute", note)
    try:
        return call(), sent
    finally:
        event.remove(engine, "before_cursor_execute", note)


def _same_text(value: Any) -> str:
    """열쇠의 차례까지 견주는 글."""
    return json.dumps(value, ensure_ascii=False, default=str)


@pytest.fixture()
def orders(app) -> list[int]:
    """실측 · 시공 · AS 가 한 날에 겹치고, 여러 날 시공하고, 돈과 시각이 여러 꼴로 적힌 주문."""
    plans = [("measurement",), ("construction",), ("as_visit",), ("construction", "as_visit"), ("measurement", "construction")]
    stages = ["MEASURE", "CONSTRUCTION", "AS_RECEIVED", "PRODUCTION", "COMPLETED"]
    made = []
    for number, (kinds, stage, span) in enumerate(product(plans, stages, (1, 3))):
        day = DAYS[number % 2]
        schedule = {k: {"date": day, "time": ["", "09:30", "오후 2시", None][number % 4]} for k in kinds}
        document = {
            "parties": {"customer": {"name": f"가짜{number}"}, "manager": {"name": "맡은사람" if number % 3 else ""}},
            "site": {"address_full": "가짜시 1"}, "schedule": schedule,
            "items": [{"product_name": "가짜장", "price": [1_000_000, "2,500,000", 0, None][number % 4]}] * (number % 3),
            "payment": {"deposit": 300_000 * (number % 2)},
        }
        order = Order(received_date="2026-06-01", customer_name=f"가짜{number}", phone="010-0000-0000", address="가짜시 1",
                      product="가짜장", status=stage, erp_stage_code=stage, is_erp_order=True, structured_data=document)
        db_session.add(order)
        db_session.flush()
        first = DAYS.index(day)
        for kind in kinds:
            for step in range(span if kind == "construction" else 1):
                db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=DAYS[min(first + step, 3)],
                                                 source=f"beta_schedule_{step}"))
        made.append(order.id)
    db_session.commit()
    return made


@pytest.mark.parametrize("field_type", ["all", "measure", "construction", "as", "모르는종류"])
@pytest.mark.parametrize("day", [*DAYS, "날짜아님"])
def test_field_list_is_the_same(orders, field_type: str, day: str) -> None:
    """그날 목록의 값과 SQL 이 같다."""
    def run(module: Any) -> Any:
        return _with_sql(lambda: module.build_field_ops_for_day(db_session, None, day, field_type=field_type, today=TODAY))

    (old, old_sql), (new, new_sql) = run(old_tower), run(field_ops)
    assert _same_text(new) == _same_text(old)
    assert new_sql == old_sql
    if field_type == "all" and day == DAYS[1]:
        assert {row["type_code"] for row in old["rows"]} == {"measure", "construction", "as"}
        assert any(row.get("amount_split_label") for row in old["rows"])


@pytest.mark.parametrize("month", [None, "2026-06", "2026-07", "2027-02", "글"])
def test_month_calendar_is_the_same(orders, month: str | None) -> None:
    """DB 에서 센 달력의 값과 SQL 이 같다."""
    def run(module: Any) -> Any:
        return _with_sql(lambda: module.build_month_calendar(db_session, None, month, today=TODAY))

    (old, old_sql), (new, new_sql) = run(old_tower), run(tower_calendar)
    assert _same_text(new) == _same_text(old)
    assert new_sql == old_sql


def _some_weather(rng: random.Random) -> Any:
    """하루 날씨. 빠진 값과 엉뚱한 꼴이 섞인다."""
    kinds = [*old_band.KINDS, "", None, "모르는날씨"]
    slot = {"k": rng.choice(kinds), "lv": rng.choice([None, 0, 1, 2, 3]), "pop": rng.choice([None, 0, 40, 100, "글"]),
            "wind": rng.choice([None, 2, 5.5, 12, "글"])}
    return rng.choice([None, "글", {}, *[{
        "kind": rng.choice(kinds), "t_max": rng.choice([None, 0, 31]), "t_min": rng.choice([None, -3, 0]),
        "slots": rng.choice([None, ["sun"] * 3, [rng.choice(kinds) for _ in range(4)]]),
        "slot_detail": rng.choice([None, [slot, None, slot, slot], [slot]]),
    } for _ in range(6)]])


@pytest.mark.parametrize("seed", range(40))
def test_month_calendar_with_any_numbers_is_the_same(app, monkeypatch, seed: int) -> None:
    """건수 · 금액 · 회사 숫자 · 날씨가 무엇이든 달력 칸이 같다."""
    rng = random.Random(seed)
    first = datetime.date(2026, rng.randint(1, 12), 1)
    today = first + datetime.timedelta(days=rng.randint(-40, 40))
    days = [(first + datetime.timedelta(days=n)).isoformat() for n in range(-7, 38)]

    def numbers(*values: Any) -> dict[str, Any]:
        return {d: rng.choice(values) for d in days if rng.random() < .7}

    counted = tuple(numbers(None, 0, 1, 7) for _ in range(3))
    unshipped = numbers(0, 2)
    money = (numbers(0, 12_340_000), 5, numbers(None, 0, 24_996_000, 31_000_000, 250_000_000), rng.choice([0, 88_000_000]))
    company = rng.choice([None, {}, {d: rng.choice([{}, {
        "count": rng.randint(0, 9), "left": rng.choice([None, 0, 14, 15, 40, 41]), "workers": rng.choice([None, 0, 2, 3, 6, 7]),
    }]) for d in days}])
    weather = rng.choice([None, {}, {"days": None}, *[{"days": {d: _some_weather(rng) for d in days}}] * 4])
    colors = rng.choice([None, {"enabled": True, "yellow_from": None, "pink_from": 3000}, {"enabled": False}])
    for module in (old_tower, tower_calendar):
        monkeypatch.setattr(module, "_day_counts", lambda *_: counted)
        monkeypatch.setattr(module, "_unshipped_construction_by", lambda *_: unshipped)
        monkeypatch.setattr(module, "_construction_amount_parts", lambda *_: money)
    old, new = (m._month_calendar(None, today, first, colors, weather, company) for m in (old_tower, tower_calendar))
    assert _same_text(new) == _same_text(old)


def test_weather_band_is_the_same() -> None:
    """무작위 날씨로 그린 띠 그림이 글자까지 같다."""
    rng = random.Random(7)
    seen = ""
    for number in range(1500):
        cells = []
        for _ in range(rng.randint(1, 7)):
            day = _some_weather(rng)
            day = day if isinstance(day, dict) else {}
            cells.append({"wx": day.get("kind"), "wx_slots": day.get("slots"), "wx_detail": day.get("slot_detail")})
        options = {"uid": f"w{number}", "now_index": rng.choice([None, 0, 1.5, 7, 9, -1]), "still": rng.random() < .3,
                   "past_days": rng.randint(0, 8)}
        old = old_band.week_band_svg(cells, **options)
        assert weather_band.week_band_svg(cells, **options) == old
        seen += old
    for part in ("tl-flash", "tlFlakeB", "up-blow", "tl-splash", "tl-past is-part", 'class="tl-past"', "tl-now", "is-still"):
        assert part in seen


@pytest.mark.parametrize("legend", [[], [["sun", "맑음"]], [["cloud", ""]], [["rain", ""]], [["drizzle", ""]], [["snow", ""]]])
def test_weather_drawings_are_the_same(legend: list[Any]) -> None:
    """달력에 한 번 싣는 그림 정의가 같다."""
    assert weather_band.timeline_defs(legend) == old_band.timeline_defs(legend)


@pytest.fixture()
def no_colors(app):
    """금액 색을 저장한 적이 없는 상태."""
    def clear() -> None:
        db_session.rollback()
        db_session.query(SystemSetting).filter(SystemSetting.setting_key == KEY).delete()
        db_session.commit()
        db_session.expire_all()

    clear()
    yield clear
    clear()


def _saved(module: Any, conflict: type[Exception], error: type[Exception], value: Any, version: Any) -> tuple[Any, ...]:
    """저장한 답이나 오류와, DB 에 남은 값 · 판 번호."""
    try:
        answer: Any = module.save_colors(db_session, value=value, if_match_version=version)
        db_session.commit()
    except conflict as exc:
        db_session.rollback()
        answer = ("먼저 바꿈", str(exc), exc.current_version)
    except error as exc:
        db_session.rollback()
        answer = ("잘못된 값", str(exc))
    db_session.expire_all()
    row = db_session.get(SystemSetting, KEY)
    # 거절한 저장이 시험 DB(SQLite)에는 빈 0판 줄을 남긴다. 저장한 적이 없는 것과 똑같이 읽힌다.
    left = (row.setting_value, row.version, row.description) if row is not None and row.version else None
    return answer, left, module.load_colors(db_session), module.colors_version(db_session)


COLOR_STEPS = [
    ({"yellow_from": 100, "pink_from": 200}, None), ({"yellow_from": 100, "pink_from": 200}, 3),
    ({"yellow_from": 100, "pink_from": 200}, 0), ({"yellow_from": "1,500", "pink_from": ""}, 1),
    ({"enabled": False}, 1), ({"enabled": False}, 2), ({"yellow_from": 5, "pink_from": 5}, 3), ({"yellow_from": -1}, 3),
    ("글", 3), ({"yellow_from": True}, 3), ({"pink_from": 100_001}, 3), ({"pink_from": 100_000}, 3),
]


def test_saving_colors_is_the_same(no_colors) -> None:
    """차례로 저장할 때마다 답 · 오류 · 남은 값 · 판 번호가 같다."""
    def run(module: Any, names: Any) -> list[Any]:
        no_colors()
        return [_saved(module, names.CalendarColorsConflict, names.CalendarColorsError, *step) for step in COLOR_STEPS]

    old = run(old_colors, old_colors)
    assert run(new_colors, new_color_names) == old
    assert [step[0][0] for step in old[:2]] == ["먼저 바꿈"] * 2


@pytest.mark.parametrize("stored", ["글", [1], {"yellow_from": "글"}, {"yellow_from": 9, "pink_from": 3}, {"enabled": 0}, {}, None])
def test_broken_saved_colors_read_the_same(no_colors, stored: Any) -> None:
    """손으로 넣어 깨진 값도 옛 코드와 똑같이 읽는다."""
    db_session.add(SystemSetting(setting_key=KEY, setting_value=stored, version=4))
    db_session.commit()
    for name in ("load_colors", "colors_version"):
        assert getattr(new_colors, name)(db_session) == getattr(old_colors, name)(db_session)
