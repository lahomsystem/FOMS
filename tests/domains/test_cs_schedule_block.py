"""출고 스케줄 보고 긴급 시공 안내하기(설계서 2026-12-06-cs-shipment-schedule-read — 새 관리 칸 처음 끔).

완료 기준: 빠른 시공 말이 없으면 읽지 않음 · 지역 가르기(수도권 · 뺄 지역 · 다른 시 · 도 · 모름) · 여유 = 남은 자수 40자 이상(39자는
아님 · 시공팀 수는 안 봄) · 일요일 · 공휴일은 어느 쪽에도 없음 · 가장 빠른 날 = 다음 영업일 + 영업일 3일 · 두뇌에 가는 줄에 남은 자수가 없음(직원 참고에만) ·
검사는 '가능해 보입니다'만 통과('가능합니다' · 목록 밖 날 · 달 없는 날은 막음) · 칸 처음 끔. 합성 값만.
"""

from __future__ import annotations

import datetime

import pytest

from foms.services.common.business_calendar import add_business_days
from foms.services.cs_agent import schedule_block as sb
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.checks import check_draft
from foms.services.cs_agent.onto_settings import SCHEDULE_FIELD, schedule_on
from tests.domains.test_cs_drafting import FakeBrain, channel, customer, result, run, turn  # noqa: F401
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

TODAY = datetime.date(2026, 12, 7)  # 월요일(합성 기준일)
FIRST = add_business_days(add_business_days(TODAY, 1), sb.URGENT_BUSINESS_DAYS)


@pytest.mark.parametrize("text, region", [
    ("김포 장기동 긴급 시공 되나요", sb.REGION_CAPITAL), ("서울 강남인데 최대한 빨리 시공", sb.REGION_CAPITAL),
    ("가평인데 긴급 시공", sb.REGION_OUTSIDE), ("포천 급해요", sb.REGION_OUTSIDE), ("평택인데 빨리 시공", sb.REGION_OUTSIDE),
    ("여주 긴급", sb.REGION_OUTSIDE), ("안성 급한데요", sb.REGION_OUTSIDE), ("부산 긴급 시공", sb.REGION_OUTSIDE),
    ("긴급 시공 되나요", sb.REGION_UNKNOWN)])
def test_region_is_read_from_what_the_customer_wrote(text, region):
    assert sb.region_of([text]) == region and sb.asks_fast([text])


def _fake_left(units_by_offset):
    def left(_session, first, last, settings=None):
        out = {}
        for offset in range((last - first).days + 1):
            day = first + datetime.timedelta(days=offset)
            out[day.isoformat()] = {"left": units_by_offset.get(offset, 999), "workers": 0}
        return out
    return left


def test_a_day_is_free_only_with_forty_units_left_and_sundays_are_left_out(monkeypatch):
    assert not sb.asks_fast(["합성 견적 문의드립니다"]) and sb.read_urgent(None, ["합성 견적 문의드립니다"], today=TODAY) is None
    monkeypatch.setattr(sb, "remaining_units_by_day", _fake_left({0: sb.MIN_UNITS_LEFT - 1, 1: sb.MIN_UNITS_LEFT}))
    free, full, units = sb.free_days(None, TODAY)
    assert FIRST == datetime.date(2026, 12, 11) and full == [FIRST] and free[0] == FIRST + datetime.timedelta(days=1)
    assert all(day.weekday() != 6 for day in (*free, *full)) and all(day >= FIRST for day in free)
    assert units[FIRST.isoformat()] == sb.MIN_UNITS_LEFT - 1  # 남은 팀이 0 이어도 자수로만 가른다
    read = sb.read_urgent(None, ["김포인데 긴급 시공 되나요"], today=TODAY)
    text = "\n".join(read.lines)
    assert read.days == tuple(free) and "12월 12일(토)" in text and "출고 여유가 없는 날: 12월 11일(금)" in text
    assert "39" not in text and "999" not in text  # 남은 자수 숫자는 두뇌에 주지 않는다
    assert "39자" in read.note and "가능해 보입니다" in text
    assert sb.read_urgent(None, ["가평인데 긴급 시공 되나요"], today=TODAY).days == ()
    assert "지역" in "\n".join(sb.read_urgent(None, ["긴급 시공 되나요"], today=TODAY).lines)
    monkeypatch.setattr(sb, "remaining_units_by_day", lambda *_a, **_k: {})
    assert sb.read_urgent(None, ["김포인데 긴급 시공 되나요"], today=TODAY).days == ()  # 출고 설정이 비면 날짜를 짚지 않는다


def test_only_the_soft_wording_passes_on_a_free_day():
    assert st.DEFAULTS[SCHEDULE_FIELD] is False and not schedule_on({}) and schedule_on({SCHEDULE_FIELD: True})
    free = datetime.date(2026, 12, 12)

    def codes(text, days=(free,)):
        return check_draft(text, brand="LAHOM", medium="native", schedule_dates=days).codes

    soft = "고객님 현재 출고 일정상 12월 12일 시공은 가능해 보입니다. 정확한 일정은 실측 당일 담당 플래너가 확인 후 안내드립니다."
    assert not {"date_promise", "date_not_confirmed"} & set(codes(soft))
    assert "date_promise" in codes(soft, days=())  # 대조군 — 칸이 없으면 예전 그대로 막는다
    assert "date_promise" in codes("고객님 12월 12일 시공 가능합니다.")  # 확답은 막는다
    assert {"date_promise", "date_not_confirmed"} & set(codes("고객님 12월 11일 시공은 가능해 보입니다."))  # 목록 밖 날
    assert "date_promise" in codes("고객님 12일에 시공은 가능해 보입니다.")  # 달 없는 날


def test_the_draft_gets_the_block_only_when_the_switch_is_on(channel, monkeypatch):
    from db import db_session
    from models import SystemSetting

    monkeypatch.setattr(sb, "remaining_units_by_day", _fake_left({}))

    def settings(**values):
        db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, version=1, setting_value={**st.DEFAULTS, **values}))
        db_session.commit()

    def draft(chat, text):
        customer(channel, chat, text=text)
        brain_fn = FakeBrain(result())
        run(channel, brain_fn=brain_fn)
        (request,) = brain_fn.requests
        return request

    ask = "김포인데 긴급 시공 되나요"
    assert draft("uc-1", ask).onto_lines == ()  # 칸 끔(처음 값) — 그대로
    settings(**{SCHEDULE_FIELD: True})
    on = draft("uc-2", ask).onto_lines
    assert on[0] == sb.SCHEDULE_HEAD and any(line.startswith("출고 여유가 있는 날: ") for line in on)
    assert draft("uc-3", "합성 견적 문의드립니다").onto_lines == ()  # 빠른 시공 말이 없으면 읽지 않는다
    settings(**{SCHEDULE_FIELD: False})
    assert draft("uc-4", ask).onto_lines == ()  # 끈 뒤 — 그대로
