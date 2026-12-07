"""날짜 확답 검사의 요일 말 — 요일 조건 · 달 범위 · 공휴일 규칙 안내 · 문장 부호 뒤 요일(test_cs_checks.py 에서 500줄 한도로 나눔)."""
from __future__ import annotations

import pytest

from foms.services.cs_agent.checks import CheckResult, check_draft
from foms.services.cs_agent.checks_rules import _date_promise_count

KAKAO = "appKakao"


def run(text: str, brand: str = "LAHOM", medium=KAKAO, **kw) -> CheckResult:
    return check_draft(text, brand=brand, medium=medium, **kw)


# ── 요일 조건 · 달 범위 답은 날짜 약속이 아니다(손님 '12월~2월 중 주말 가능?' 답) ──
@pytest.mark.parametrize("good", [
    "토요일이라면 12월~2월 중 가능합니다.", "토요일이면 설치 가능합니다", "12월 ~ 2월 중 가능합니다", "3-5월 중 가능합니다",
])
def test_weekday_condition_and_month_range_are_not_date_promise(good):
    assert "date_promise" not in run(good).codes


@pytest.mark.parametrize("bad", [
    "12월 중 설치 가능합니다", "토요일에 설치 가능합니다", "12월 13일 토요일 가능합니다", "2월 중 가능합니다",
])
def test_single_month_or_named_day_still_blocked_as_date_promise(bad):
    assert "date_promise" in run(bad).codes


# ── 요일 규칙 안내(같은 문장에 '공휴일') 는 날짜 약속이 아니다(2026-12-06 사장님 "토요일은 공휴일 제외 설치 가능 해") ──
@pytest.mark.parametrize("good", [
    "토요일 설치는 가능하지만 일요일과 공휴일은 어렵습니다.", "공휴일 제외 토요일 설치 가능합니다",
    "토요일은 공휴일만 아니면 설치 가능합니다",
])
def test_weekday_rule_with_holiday_is_not_date_promise(good):
    assert "date_promise" not in run(good).codes


@pytest.mark.parametrize("bad", [
    "이번 주 토요일 공휴일 아니라서 설치 가능합니다", "12월 13일 토요일 가능합니다", "토요일에 설치 가능합니다",
    "다음 주 토요일 설치 가능합니다",
])
def test_pinned_day_with_holiday_or_plain_weekday_still_blocked(bad):
    assert "date_promise" in run(bad).codes


# ── 공휴일 안내 바로 다음 문장의 요일 말도 규칙 안내다(2026-12-06 사장님 두 번째 답 "둘 다 고치기", 운영 시험 18 차례 3143) ──
def test_weekday_right_after_holiday_rule_sentence_is_not_date_promise():
    good = ("고객님, 시공은 토요일까지 가능하고 일요일과 공휴일은 어렵습니다.\n\n그래서 주말 중 토요일 시공은 가능합니다.\n\n"
            "다만 구체적인 시공 날짜는 확인 후 안내드리겠습니다.")
    assert "date_promise" not in run(good).codes


@pytest.mark.parametrize("bad", [
    "시공은 토요일까지 가능하고 일요일과 공휴일은 어렵습니다. 이번 주 토요일 시공 가능합니다.",
    "일요일과 공휴일은 어렵습니다. 확인 후 안내드리겠습니다. 그러면 토요일 시공 가능합니다.",
    "토요일 시공 가능합니다.",
])
def test_weekday_not_next_to_holiday_rule_sentence_still_blocked(bad):
    assert "date_promise" in run(bad).codes


# ── 문장 부호 뒤 요일도 센다 — 범위 · 나열 기호 뒤만 뺀다(2026-12-07) ──
@pytest.mark.parametrize("bad", [
    "고객님, 토요일 시공 가능합니다.", "네.\n토요일 시공 가능합니다.", "토요일 시공 가능합니다.",
])
def test_weekday_after_sentence_punctuation_is_counted(bad):
    assert _date_promise_count(bad, ()) == 1


@pytest.mark.parametrize("good", [
    "월~토요일 시공 가능합니다", "월·수·토요일 가능합니다", "월, 수, 토요일 가능합니다", "(토요일) 가능",
    "고객님, 토요일은 시공 가능합니다",
    "시공은 토요일까지 가능하고 일요일과 공휴일은 어렵습니다.\n\n그래서 주말 중 토요일 시공은 가능합니다.",
])
def test_weekday_range_list_or_always_true_is_not_counted(good):
    assert _date_promise_count(good, ()) == 0
