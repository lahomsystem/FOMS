"""현황판 날씨가 옛 코드와 같은 답을 내고, 같은 것을 저장하는지.

두 코드에 같은 예보를 넣어 답 · 저장된 줄(값과 판 번호) · 커밋한 횟수 · 기상청에 보낸 물음 · 남긴 기록을 견준다.
기상청에는 묻지 않는다. 무작위 자료는 씨앗을 고정해 늘 같은 것이 나온다.
"""

from __future__ import annotations

import datetime
import json
import logging
import random
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
import requests
from sqlalchemy import event
from sqlalchemy.orm import Query, Session

from db import db_session
from foms.areas.board.queries import weather as new_store
from foms.areas.board.schemas import weather as new_rules
from foms.areas.board.service import calendar_photos, weather_classify, weather_merge, weather_refresh
from foms.services.integrations.kma import seoul_daily_weather as old
from foms.services.integrations.kma import weather_classify as old_classify
from foms.services.orders import calendar_month_photos as old_photos
from models import SystemSetting

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime(2026, 10, 14, 17, 30, 12, 345, tzinfo=KST)
TODAY = NOW.date()
#: 부를 때 넘기는 `NOW` 와 다른 시각. 넘긴 시각 대신 시계를 보면 드러난다.
CLOCK = NOW + datetime.timedelta(days=1, hours=3)
RAIN = ["강수없음", "1mm 미만", "1.0mm", "3.0mm", "6.9mm", "7.0mm", "15.0mm", "30.0~50.0mm", "", None]
SNOW = ["적설없음", "1cm 미만", "1.0cm", "2.9cm", "5.0cm 이상", "", None]
#: 하루의 강수 형태. 섞이면 늘 눈으로만 판정되므로 비만 · 눈만 · 맑은 날을 따로 둔다.
PRECIPITATION = [["0"], ["0", "1"], ["0", "4"], ["0", "2"], ["0", "3"], ["0", "1", "2", "3", "4", "", None]]
TEXTS = ["맑음", "구름많음", "흐림", "흐리고 비", "흐리고 비/눈", "소나기", "눈", "", None]


@pytest.fixture(autouse=True)
def _frozen(app, monkeypatch):
    """저장하는 시각을 고정하고, 앞 시험이 남긴 날씨를 지운다."""
    for module in (old, weather_merge, weather_refresh):
        monkeypatch.setattr(module, "now_kst", lambda: CLOCK)
    _put(None)
    yield
    _put(None)


def _same_text(value: Any) -> str:
    """열쇠의 차례까지 견주는 글."""
    return json.dumps(value, ensure_ascii=False)


def _put(value: Any, version: int = 1) -> None:
    db_session.rollback()
    db_session.query(SystemSetting).filter(SystemSetting.setting_key == old.WEATHER_KEY).delete()
    if value is not None:
        db_session.add(SystemSetting(setting_key=old.WEATHER_KEY, setting_value=value, version=version, description="먼저 있던 글"))
    db_session.commit()


def _stored() -> tuple[str, int]:
    """커밋된 줄의 (값과 설명, 판 번호). 커밋하지 않은 것은 되돌린 뒤 읽고, 줄이 없으면 0판이다."""
    db_session.rollback()
    row = db_session.get(SystemSetting, old.WEATHER_KEY, populate_existing=True)
    return _same_text(row and [row.setting_value, row.description]), row.version if row else 0


def _both(before: Any, call: Callable[[Any], Any], version: int = 1) -> tuple[Any, Any]:
    """같은 저장값에서 시작해 옛것과 새것을 부르고 (답 · 저장된 줄 · 커밋 횟수)를 하나씩 돌려준다.

    판 번호만 일부러 다르다. 옛것은 그대로 두고, 새것은 저장할 때마다 하나 올린다.
    """
    seen = []
    for code in (old, SimpleNamespace(refresh_short=weather_refresh.refresh_short, refresh_mid=weather_refresh.refresh_mid,
                                      _merge=weather_merge.merge_days)):
        _put(before, version)
        commits: list[int] = []

        def note(session: Any, commits: list[int] = commits) -> None:
            if not session.in_nested_transaction():  # 줄을 새로 만들 때 안에서 한 번 더 감싼 것은 세지 않는다.
                commits.append(1)

        session = db_session()
        event.listen(session, "after_commit", note)
        try:
            answer = call(code)
        finally:
            event.remove(session, "after_commit", note)
        line, now_version = _stored()
        first = version if before is not None else int(line != "null")  # 없던 줄을 만들면 1판이다.
        assert now_version == first + (len(commits) if code is not old and before is not None else 0)
        seen.append((_same_text(answer), line, len(commits)))
    return seen[0], seen[1]


# ── 판정 ────────────────────────────────────────────────────────


def _day_rows(rng: random.Random, day: str = "20261015") -> list[dict[str, Any]]:
    """하루치 단기예보. 시간 간격 · 빠진 칸 · 엉뚱한 값이 섞인다."""
    hours = rng.choice([range(24), range(0, 24, 3), range(18, 24), range(9, 19), [0, 1], range(3, 22, 3), range(0, 24, 4), [], range(12)])
    kinds = rng.choice(PRECIPITATION)
    sky = rng.choice([["1"], ["1", "3"], ["3", "4"], ["4"], ["1", "4", "", None]])
    rain, snow = rng.sample(RAIN, 2), rng.sample(SNOW, 2)
    rows = []
    for hour in hours:
        told = {"TMP": rng.choice(["-3", "0", "18", "21.5", "글"]), "PTY": rng.choice(kinds), "PCP": rng.choice(rain),
                "SNO": rng.choice(snow), "SKY": rng.choice(sky), "POP": rng.choice(["0", "30", "60", "100", None]),
                "WSD": rng.choice(["0.5", "4.0", "13.2", None]), "REH": "80"}
        rows += [{"fcstDate": day, "fcstTime": f"{hour:02d}00", "category": name, "fcstValue": value}
                 for name, value in told.items() if rng.random() > 0.1]
    for name in ("TMX", "TMN"):
        rows += [{"fcstDate": day, "fcstTime": "1500", "category": name, "fcstValue": value}
                 for value in rng.choice([[], ["25.0"], ["0"], ["3", "7"], ["7", None]])]
    if rng.random() < 0.2:
        rows += [{"category": None, "fcstValue": "3"}, {"category": "SKY", "fcstValue": "4"}, {"fcstTime": "글", "category": "TMP"}, {}]
    rng.shuffle(rows)
    return rows


def test_short_forecast_is_judged_the_same() -> None:
    """단기예보 하루치의 날씨 종류 · 기온 · 확률 · 네 칸이 같다."""
    rng = random.Random(20261225)
    kinds, slots, whole = set(), set(), set()
    for _ in range(3000):
        rows = _day_rows(rng)
        got = weather_classify.classify_short(iter(rows))
        assert _same_text(got) == _same_text(old.classify_short(iter(rows))), rows
        hours = rng.sample(range(24), 5)
        assert weather_classify.classify_short(rows, sky_hours=iter(hours)) == old.classify_short(rows, sky_hours=iter(hours)), rows
        assert _same_text(weather_classify.classify_slot_detail(rows)) == _same_text(old.classify_slot_detail(rows)), rows
        assert weather_classify.classify_slots(rows) == old.classify_slots(rows), rows
        assert weather_classify.covers_day(rows) == old._covers_day(rows), rows
        kinds.add(got["kind"])
        whole.add(weather_classify.covers_day(rows))
        slots |= {cell["k"] for cell in weather_classify.classify_slot_detail(rows) if cell}
    assert kinds == {"sun", "cloud", "drizzle", "heavy", "flurry", "snow"}
    assert slots == set(new_rules.KINDS) and whole == {True, False}


def _one_kind(code: Any, pty: str, amount: str, texts: list[str]) -> str:
    rows = [{"category": "PTY", "fcstTime": "0900", "fcstValue": pty}]
    rows += [{"category": amount, "fcstTime": "0900", "fcstValue": text} for text in texts]
    return code.classify_short(rows)["kind"]


@pytest.mark.parametrize(("pty", "amount", "texts", "kind"), [
    ("1", "PCP", ["6.9mm"] * 2, "drizzle"), ("1", "PCP", ["7.0mm"], "heavy"), ("4", "PCP", ["5.0mm"] * 4, "heavy"),
    ("4", "PCP", ["5.0mm"] * 3 + ["4.9mm"], "drizzle"), ("3", "SNO", ["1cm 미만"] * 5, "flurry"), ("3", "SNO", ["1cm 미만"] * 6, "snow"),
    ("3", "SNO", ["1.0cm"], "snow"), ("2", "SNO", ["5.0cm"], "flurry"),
])
def test_amounts_at_the_edge(pty: str, amount: str, texts: list[str], kind: str) -> None:
    """장대비와 함박눈을 가르는 바로 그 값에서도 같다."""
    assert _one_kind(weather_classify, pty, amount, texts) == _one_kind(old, pty, amount, texts) == kind


@pytest.mark.parametrize("first", TEXTS)
@pytest.mark.parametrize("second", TEXTS)
def test_mid_forecast_text_is_the_same(first: str | None, second: str | None) -> None:
    """중기예보 글의 판정이 같다."""
    assert weather_classify.classify_mid_text(first, second) == old.classify_mid_text(first, second)


def test_words_and_the_worst_of_the_day_are_the_same() -> None:
    """강수량 글 읽기와 하루 대표 날씨 고르기가 같다."""
    for text in [*RAIN, *SNOW, "-1.5", 3, 0, "글"]:
        assert new_rules.parse_pcp_mm(text) == old.parse_pcp_mm(text)
        assert new_rules.parse_sno_cm(text) == old_classify.parse_sno_cm(text)
        assert new_rules.int_or_none(text) == old_classify._int_or_none(text)
    rng = random.Random(7)
    names = [*old.KINDS, None, "모르는날씨"]
    for _ in range(2000):
        detail = [rng.choice([None, {}, {"k": rng.choice(names), "lv": rng.choice([None, 0, 1, 2])}, "글"]) for _ in range(rng.randrange(6))]
        slots = [rng.choice(names) for _ in range(rng.randrange(6))]
        assert new_rules.day_kind(detail, slots, "cloud") == old.day_kind(detail, slots, "cloud"), (detail, slots)
        assert new_rules.worst_kind(slots, "partly") == old.worst_kind(slots, "partly")


def test_forecast_times_are_the_same() -> None:
    """하루의 어느 분에 물어도 같은 발표를 고른다."""
    for minute in range(0, 24 * 60, 5):
        now = datetime.datetime(2027, 1, 1, tzinfo=KST) + datetime.timedelta(minutes=minute)
        assert weather_refresh.short_base_time(now) == old.short_base_time(now)
        assert weather_refresh.mid_tm_fc(now) == old.mid_tm_fc(now)


# ── 합쳐 저장하기 ───────────────────────────────────────────────


def _iso(offset: int) -> str:
    return (TODAY + datetime.timedelta(days=offset)).isoformat()


def _some_day(rng: random.Random) -> dict[str, Any]:
    """날씨 하루. 옛날에 저장한 꼴처럼 열쇠가 빠지거나 값이 엉뚱한 것도 섞인다."""
    slot = [rng.choice([None, "sun", "rain", "drizzle", "snow"]) for _ in range(rng.choice([2, 4, 4]))]
    day = {
        "kind": rng.choice([*old.KINDS, *old.KINDS, "모르는날씨", None]), "t_min": rng.choice([None, 0, 5, 12]), "t_max": rng.choice([None, 0, 9, 20]),
        "src": rng.choice(["short", "short", "mid", None]), "hours": rng.choice([None, 0, 8, 11, 12, 24]), "full": rng.choice([True, False, None]),
        "slots": rng.choice([slot, slot, slot, None, "글"]),
        "slot_detail": rng.choice([None, "글", *[[k and {"k": k, "lv": rng.choice([None, 0, 2])} or rng.choice([None, {}]) for k in slot]] * 3]),
    }
    return {name: value for name, value in day.items() if name == "kind" or rng.random() > 0.15}


def _some_box(rng: random.Random) -> Any:
    days: Any = {_iso(n): rng.choice([_some_day(rng), _some_day(rng), _some_day(rng), None, "글"]) for n in range(-2, 6) if rng.random() > 0.2}
    days |= {_iso(n): {"kind": "sun"} for n in (-61, -62, -63)}
    return rng.choice([*[{"updated_at": "2026-10-14T08:00:00+09:00", "days": days, "남은 열쇠": 1}] * 12, None, {}, {"days": []}, [1], "글"])


def test_new_days_are_merged_and_stored_the_same() -> None:
    """합친 값 · 설명 · 커밋 횟수가 같고, 받은 값은 고치지 않는다."""
    rng = random.Random(1014)
    for number in range(500):
        before = _some_box(rng)
        fresh = {_iso(n): _some_day(rng) for n in range(-1, 6)}
        kept = _same_text(fresh)
        partial = [_iso(n) for n in rng.sample(range(-1, 7), 3)]
        options = {"today": TODAY, "keep_short": bool(number % 2), "drop_partial": partial}
        was, now = _both(before, lambda code: code._merge(db_session, fresh, **options), version=1 + number % 3)
        assert now == was, (before, fresh, options)
        assert was[2] == 1 and _same_text(fresh) == kept


def test_storing_locks_the_row(monkeypatch) -> None:
    """둘이 함께 저장해도 하나씩 하도록 줄을 잠그고 읽는다."""
    locked: list[str] = []
    query_lock, get = Query.with_for_update, Session.get

    def lock(query: Any, **options: Any) -> Any:
        locked.append("옛것")
        return query_lock(query, **options)

    def locked_get(session: Any, *words: Any, **options: Any) -> Any:
        if options.get("with_for_update"):
            locked.append("새것")
        return get(session, *words, **options)

    monkeypatch.setattr(Query, "with_for_update", lock)
    monkeypatch.setattr(Session, "get", locked_get)
    for merge in (old._merge, weather_merge.merge_days):
        merge(db_session, {}, today=TODAY, keep_short=False)
    assert locked == ["옛것", "새것", "새것"]  # 새것은 읽을 때와 쓸 때 한 번씩


def test_only_the_weather_line_is_touched() -> None:
    """설정 표의 다른 줄은 읽지도 고치지도 않는다."""
    other = SystemSetting(setting_key="aaa_weather_neighbor", setting_value={"updated_at": "남", "days": {_iso(0): {"kind": "snow"}}}, version=1)
    db_session.add(other)
    db_session.commit()
    try:
        fresh = {_iso(1): {"kind": "sun"}}
        was, now = _both(None, lambda code: code._merge(db_session, fresh, today=TODAY, keep_short=False))
        assert now == was
        assert list(json.loads(was[1])[0]["days"]) == [_iso(1)]
        assert db_session.get(SystemSetting, "aaa_weather_neighbor", populate_existing=True).setting_value["updated_at"] == "남"
    finally:
        db_session.delete(other)
        db_session.commit()


def test_storing_the_same_weather_still_marks_the_time() -> None:
    """받은 값이 저장된 것과 똑같아도 줄이 바뀐 시각은 새로 적힌다."""
    long_ago = datetime.datetime(2020, 1, 1)
    for merge in (old._merge, weather_merge.merge_days):
        _put({"updated_at": CLOCK.replace(microsecond=0).isoformat(), "days": {}})
        db_session.query(SystemSetting).filter(SystemSetting.setting_key == old.WEATHER_KEY).update({"updated_at": long_ago})
        db_session.commit()
        merge(db_session, {}, today=TODAY, keep_short=False)
        row = db_session.get(SystemSetting, old.WEATHER_KEY, populate_existing=True)
        assert row.updated_at > long_ago


# ── 받아 오기 ───────────────────────────────────────────────────


class _Kma:
    """정해 둔 답을 주고, 받은 물음을 적어 둔다."""

    def __init__(self, answers: dict[str, tuple[int, Any]]) -> None:
        self.answers, self.asked = answers, []

    def __call__(self, url: str, **options: Any) -> Any:
        self.asked.append((url, options))
        status, body = self.answers[url.rsplit("/", 1)[1]]

        def read() -> Any:
            if isinstance(body, Exception):
                raise body
            return body

        return SimpleNamespace(status_code=status, json=read)


def _told(items: Any, code: str = "00") -> tuple[int, Any]:
    return 200, {"response": {"header": {"resultCode": code, "resultMsg": "글"}, "body": {"items": {"item": items}}}}


def _mid_answers(rng: random.Random) -> dict[str, tuple[int, Any]]:
    land: dict[str, Any] = {}
    for n in range(3, 11):
        for part in rng.choice([("Am", "Pm"), ("",), ("Am",), ("Pm",), ("Am", "Pm", ""), ()]):
            land[f"wf{n}{part}"] = rng.choice(TEXTS)
            land[f"rnSt{n}{part}"] = rng.choice([0, 30, "70", None])
    warm = {f"ta{side}{n}": rng.choice([0, 5, "12", None]) for n in range(3, 11) for side in ("Min", "Max")}
    return {"getMidLandFcst": _told([land]), "getMidTa": rng.choice([_told([warm]), _told([]), _told([], "03")])}


def _refresh_both(name: str, before: Any, answers: dict[str, tuple[int, Any]]) -> tuple[Any, Any]:
    asked = []

    def call(code: Any) -> Any:
        kma = _Kma(answers)
        asked.append(kma.asked)
        return getattr(code, name)(db_session, now=NOW, transport=kma, key=" 가짜열쇠 ")

    was, now = _both(before, call)
    assert asked[1] == asked[0] and asked[0]
    return was, now


def test_short_forecast_is_fetched_and_stored_the_same() -> None:
    """단기예보를 받아 저장한 것과 기상청에 보낸 물음이 같다."""
    rng = random.Random(31)
    for _ in range(80):
        items = [row for n in range(-1, 5) for row in _day_rows(rng, _iso(n).replace("-", ""))] + [{"fcstDate": "2026"}, {}]
        was, now = _refresh_both("refresh_short", _some_box(rng), {"getVilageFcst": _told(items)})
        assert now == was
        assert "stored" in was[0]


def test_mid_forecast_is_fetched_and_stored_the_same() -> None:
    """중기예보를 받아 저장한 것과 기상청에 보낸 물음이 같다."""
    rng = random.Random(32)
    for _ in range(120):
        was, now = _refresh_both("refresh_mid", _some_box(rng), _mid_answers(rng))
        assert now == was
        assert "stored" in was[0]


@pytest.mark.parametrize("answer", [
    (500, None), (403, {"result": {"status": 403, "message": "활용신청이 필요합니다"}}), (200, []), (200, {}), (403, {"result": {}}),
    _told([], "03"), _told([]), _told(None), _told("글"), (200, {"response": {"header": {"resultCode": "00"}, "body": None}}),
], ids=str)
@pytest.mark.parametrize("name", ["refresh_short", "refresh_mid"])
def test_refusals_leave_the_same_note_and_store_nothing(caplog, name: str, answer: tuple[int, Any]) -> None:
    """기상청이 거절하거나 빈 답을 주면 같은 기록만 남기고 저장하지 않는다."""
    caplog.set_level(logging.DEBUG, logger=old.__name__)
    kept = {"updated_at": "글", "days": {_iso(0): {"kind": "sun"}}}
    was, now = _refresh_both(name, kept, dict.fromkeys(["getVilageFcst", "getMidLandFcst", "getMidTa"], answer))
    assert now == was
    assert was[0] == '{"skipped": "no_data"}' and was[2] == 0
    notes = [(r.name, r.levelname, r.getMessage()) for r in caplog.records if "[weather]" in r.getMessage()]
    assert notes[: len(notes) // 2] == notes[len(notes) // 2:]
    assert "가짜열쇠" not in caplog.text


@pytest.mark.parametrize("name", ["refresh_short", "refresh_mid"])
def test_key_clock_and_network_come_from_the_same_place(monkeypatch, name: str) -> None:
    """아무것도 넘기지 않으면 환경의 열쇠와 지금 시각으로 requests 를 부른다. 열쇠가 없으면 묻지 않는다."""
    monkeypatch.setenv(old.KEY_ENV, "  ")
    was, now = _both(None, lambda code: getattr(code, name)(db_session))
    assert now == was == ('{"skipped": "no_key"}', "null", 0)
    monkeypatch.setenv(old.KEY_ENV, " 환경열쇠 ")
    was, now = _both(None, lambda code: getattr(code, name)(db_session, key=" "))
    assert now == was == ('{"skipped": "no_key"}', "null", 0)
    asked = []
    for module in (old, weather_refresh):
        kma = _Kma({"getVilageFcst": _told(_day_rows(random.Random(5))), **_mid_answers(random.Random(5))})
        monkeypatch.setattr(requests, "get", kma)
        getattr(module, name)(db_session)
        asked.append(kma.asked)
    assert asked[1] == asked[0]
    assert asked[0][0][1]["params"]["authKey"] == "환경열쇠" and asked[0][0][1]["timeout"] == 5


@pytest.mark.parametrize("name", ["refresh_short", "refresh_mid"])
def test_network_failure_is_passed_on(name: str) -> None:
    """연결 오류와 깨진 답은 삼키지 않고 그대로 올린다."""
    def broken(*_args: Any, **_options: Any) -> Any:
        raise requests.ConnectionError("끊김")

    for module in (old, weather_refresh):
        with pytest.raises(requests.ConnectionError):
            getattr(module, name)(db_session, now=NOW, transport=broken, key="가짜열쇠")
        with pytest.raises(ValueError, match="깨짐"):
            unread = _Kma(dict.fromkeys(["getVilageFcst", "getMidLandFcst"], (200, ValueError("깨짐"))))
            getattr(module, name)(db_session, now=NOW, transport=unread, key="가짜열쇠")
    assert _stored() == ("null", 0)


# ── 읽기 · 사진 ─────────────────────────────────────────────────


def test_saved_weather_reads_the_same() -> None:
    """저장값이 비었거나 깨졌어도 같은 날과 같은 지문을 읽는다."""
    rng = random.Random(9)
    first, last = TODAY - datetime.timedelta(days=1), TODAY + datetime.timedelta(days=3)
    boxes = [None, {}, [], "글", {"days": None}, {"updated_at": 3, "days": "글"}, *[_some_box(rng) for _ in range(100)]]
    sizes = set()
    for box in boxes:
        _put(box)
        got = new_store.load_days(db_session, first, last)
        assert _same_text(got) == _same_text(old.load_days(db_session, first, last)), box
        assert new_store.weather_version(db_session) == old.weather_version(db_session)
        sizes.add(len(got["days"]))
    assert {0, 5} <= sizes


def test_fingerprint_sees_a_forecast_stored_meanwhile() -> None:
    """이 세션이 먼저 읽어 둔 줄이 있어도, 그 사이 다른 쪽이 저장한 새 예보를 본다."""
    _put({"updated_at": "앞", "days": {}})
    held = db_session.get(SystemSetting, old.WEATHER_KEY)
    assert held.setting_value["updated_at"] == "앞"
    db_session.query(SystemSetting).filter(SystemSetting.setting_key == old.WEATHER_KEY).update(
        {"setting_value": {"updated_at": "뒤", "days": {}}}, synchronize_session=False)
    assert old.weather_version(db_session) == new_store.weather_version(db_session) == "뒤"


@pytest.mark.parametrize("month", range(14))
def test_month_photo_is_the_same(month: int) -> None:
    """달마다 보일 사진과 출처가 같다."""
    assert calendar_photos.month_photo(month) == old_photos.month_photo(month)
    assert calendar_photos.MONTH_PHOTO_CREDITS == old_photos.MONTH_PHOTO_CREDITS
