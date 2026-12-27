"""알림톡에 들어가는 글과 실측 일정 · 번호 읽기가 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import pytest

from foms.areas.alimtalk.schemas import template as new
from foms.services import kakao_alimtalk as old

WARDROBE = {"product_name": "붙박이장", "internal": "선반 3", "color": "흰색", "option_detail": "거울", "option": "옛 옵션",
            "handle": "긴 손잡이", "misc": "층고 확인"}


def _order(**more: object) -> dict:
    return {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}, "orderer": {"name": "라홈"}},
            "site": {"address_full": "서울 중구 1", "address_main": "서울"},
            "schedule": {"measurement": {"date": "2026-08-14", "time": "10시"}, "construction": {"date": "2026-08-20"}}, **more}


ITEMS = [
    None, "글", [], {}, [WARDROBE], [WARDROBE, {"product_name": "신발장"}], ["글", WARDROBE, None], ["글"], [{}],
    [{**WARDROBE, "option_detail": ""}], [{**WARDROBE, "option_detail": "  ", "option": " 조명 "}], [{**WARDROBE, "option_detail": None, "option": None}],
    [{"product_name": 7, "color": 0}], [WARDROBE, {**WARDROBE, "status": "cancelled"}, {**WARDROBE, "cancelled": True}],
    # 글이 너무 길어 품목을 줄이거나 자르는 자리
    [{**WARDROBE, "misc": "가" * 40}] * 30, ["글", *[WARDROBE] * 60], [{**WARDROBE, "misc": "가" * 3000}], [{**WARDROBE, "misc": "가" * 3000}] * 3,
]


@pytest.mark.parametrize("items", ITEMS)
def test_text_with_items_same(items):
    sd = _order(items=items)
    assert new.build_variables(sd) == old.build_variables(sd)
    assert new.render_preview(sd) == old.render_preview(sd)


def test_items_are_really_in_the_text():
    text = new.render_preview(_order(items=["글", {**WARDROBE, "option_detail": ""}]))
    for word in ("제품명 : 붙박이장", "옵 션 : 옛 옵션", "손잡이 : 긴 손잡이"):
        assert word in text


@pytest.mark.parametrize("length", range(0, 1001, 50))
def test_long_values_are_cut_same(length):
    """이름과 주소가 길 때 어느 값을 얼마나 자르는지."""
    sd = _order(items=[WARDROBE])
    sd["parties"]["customer"]["name"] = "가" * length
    sd["site"] = {"address_main": "나" * (1000 - length)}
    after = new.build_variables(sd)
    assert after == old.build_variables(sd)
    assert len(new.render_preview(sd)) <= new.ALIMTALK_MAX_BODY_LEN


DATES = [None, "", "2026-08-14", "2026-08-14,2026-08-15", "2026-08-15, 2026-08-14", "2026-08-14, 2026-08-14", "2026-13-40", "글, 2026-08-14",
         ["2026-08-14", "2026-08-15"], ["2026-08-14", None, "글"], "2026-08-14 10:00", 20260814, {"날": 1}]


@pytest.mark.parametrize("time", [None, "", " 10시 ", "종일", 9])
@pytest.mark.parametrize("dates", DATES)
def test_schedule_same(dates, time):
    sd = _order()
    sd["schedule"]["measurement"] = {"date": dates, "time": time}
    for name in ("normalize_measure_schedule", "build_draft_schedule_signature", "build_variables"):
        assert getattr(new, name)(sd) == getattr(old, name)(sd)
    assert new.build_dedupe_key(7, sd) == old.build_dedupe_key(7, sd)


@pytest.mark.parametrize("sd", [None, "글", {}, {"schedule": None}, {"schedule": "글"}, {"schedule": {"measurement": []}}])
def test_no_schedule_same(sd):
    assert new.build_draft_schedule_signature(sd) is None
    assert old.build_draft_schedule_signature(sd) is None
    assert new.build_dedupe_key(7, sd) == old.build_dedupe_key(7, sd)


@pytest.mark.parametrize("phone, found", [
    ("010-0000-0000", "01000000000"), ("0110000000", "0110000000"), ("010000000", None), ("010000000000", None),
    ("0200000000", None), ("02-000-0000 / 010-0000-0001", "01000000001"), ("010-0000-0001, 010-0000-0002", "01000000001"),
    ("", None), (None, None), ("글", None)])
def test_phone_same(phone, found):
    sd = {"parties": {"customer": {"phone": phone}}}
    assert new.extract_valid_phone(sd) == old.extract_valid_phone(sd) == found


def test_draft_key_same():
    """누를 때마다 새 열쇠가 나오고, 앞부분은 옛것과 같다."""
    keys = [home.build_draft_dedupe_key("d1") for home in (old, old, new, new)]
    assert len(set(keys)) == 4
    assert {(key.rpartition(":")[0], len(key)) for key in keys} == {("alimtalk:measure:draft:d1:manual", len(keys[0]))}
