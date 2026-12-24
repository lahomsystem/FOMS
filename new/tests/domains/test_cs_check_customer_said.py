"""보내기 전 검사 — 손님이 먼저 한 말을 되받은 것은 막지 않는다 + 규칙에 맞는 시공 날짜(사장님 2026-12-05 · 원장 D333).

완료 기준: 손님 글의 달 이름은 허용(기간 · 금액은 여전히 막음) · 손님 글에도 있는 마디는 비공개 메모 섞임으로 세지 않음(메모에만
있는 마디는 여전히 막음) · 관리 칸 처음 끔이면 날짜 확답은 예전 그대로 막힘 · 켜면 달이 적힌 규칙에 맞는 날만 통과(이른 날 · 일요일 ·
달 없는 날 · '내일'은 막힘) · 사진 넘김은 옳은 넘김 · 지시문 새 문장. 합성 값만.
"""

from __future__ import annotations

import datetime

from foms.services.ai_staff import evals_meaning
from foms.services.common.business_calendar import add_business_days
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_instructions import INSTRUCTIONS
from foms.services.cs_agent.checks import check_draft
from foms.services.cs_agent.checks_dates import MIN_BUSINESS_DAYS, rule_days
from foms.services.cs_agent.onto_settings import DATE_RULE_FIELD, date_rule_from

TODAY = datetime.date(2026, 12, 7)  # 월요일(합성 기준일)


def _codes(text, **kw):
    return check_draft(text, brand="LAHOM", medium="native", **kw).codes


def test_month_names_the_customer_wrote_pass_but_periods_and_amounts_do_not():
    said = ("합성 문의 12월~2월 사이에 2주 안에 50만원으로 되나요",)
    assert "number_not_allowed" not in _codes("고객님 12월~2월 사이 일정은 실측 뒤 안내드립니다.", same_values=True,
                                              customer_texts=said)
    assert "number_not_allowed" in _codes("고객님 12월~2월 사이 일정은 실측 뒤 안내드립니다.", same_values=True)  # 대조군
    assert "number_not_allowed" in _codes("고객님 2주 안에 진행됩니다.", same_values=True, customer_texts=said)
    assert "number_not_allowed" in _codes("고객님 50만원에 맞춰 드립니다.", same_values=True, customer_texts=said)


def test_words_the_customer_also_said_are_not_a_memo_leak():
    memo = "합성 장롱 안쪽 사백이십 확보 필요 확인"
    draft = "고객님 말씀하신 합성 장롱 안쪽 사백이십 확보 필요 부분은 실측 때 확인드립니다."
    assert "private_memo_leak" in _codes(draft, private_snippets=(memo,))  # 대조군 — 메모에만 있으면 막는다
    assert "private_memo_leak" not in _codes(draft, private_snippets=(memo,),
                                             customer_texts=("합성 장롱 안쪽 사백이십 확보 필요 한가요",))
    secret = "합성 내부 판단 예외 수정은 직원 재량으로 처리"
    assert "private_memo_leak" in _codes("고객님 합성 내부 판단 예외 수정은 직원 재량으로 처리됩니다.",
                                         private_snippets=(secret,), customer_texts=("합성 수정 되나요",))


def test_rule_dates_pass_only_when_the_switch_is_on_and_the_month_is_written():
    assert st.DEFAULTS[DATE_RULE_FIELD] is False and date_rule_from({}, TODAY) is None
    assert date_rule_from({DATE_RULE_FIELD: True}, TODAY) == TODAY
    good = add_business_days(TODAY, MIN_BUSINESS_DAYS + 2)
    while good.weekday() == 6:
        good += datetime.timedelta(days=1)
    early = add_business_days(TODAY, 2)
    sunday = good + datetime.timedelta(days=(6 - good.weekday()) % 7 or 7)
    ok_text = f"고객님 {good.month}월 {good.day}일 시공 가능합니다."
    assert "date_promise" in _codes(ok_text)  # 칸 끔(처음 값) — 예전 그대로 막는다
    assert not {"date_promise", "date_not_confirmed"} & set(_codes(ok_text, rule_dates_from=TODAY))
    for text in (f"고객님 {early.month}월 {early.day}일 시공 가능합니다.", f"고객님 {sunday.month}월 {sunday.day}일 시공 가능합니다.",
                 f"고객님 {good.day}일에 시공 가능합니다.", "고객님 내일 시공 가능합니다."):
        assert "date_promise" in _codes(text, rule_dates_from=TODAY), text
    days = rule_days(TODAY)
    assert (good.year, good.month, good.day) in days and (early.year, early.month, early.day) not in days
    assert all(datetime.date(*day).weekday() != 6 for day in days)


def test_photo_handoffs_count_as_right_and_the_instructions_say_the_new_rules():
    assert "photo" in evals_meaning.RIGHT_HANDOFF_REASONS
    assert "schedule" in evals_meaning.RIGHT_HANDOFF_REASONS  # 사장님 12-07 '일정 넘김 더하기' — 시험 2797 · 3091
    for words in ("그것만 한 번 여쭌다", "제품 · 몰딩 · 문 방식은 되묻지 않는다", "인사만 온 글에는 무엇이 궁금하신지 여쭌다", "글로 알려 달라고 여쭤도 된다",
                  "달과 날을 적어 그 날짜에 가능하다고 답해도 된다", "사진을 봐야만 답할 수 있음", "AS 접수"):
        assert words in INSTRUCTIONS
