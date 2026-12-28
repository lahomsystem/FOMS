"""방으로 나가는 글과 방 번호가 옛 코드와 글자까지 같은지 견준다."""

from __future__ import annotations

import random
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.channel_push.service import as_message as new_as
from foms.areas.channel_push.service import measure_message as new_measure
from foms.areas.channel_push.service import policy as new_policy
from foms.services import channel_as_message as old_as
from foms.services import channel_measure_message as old_measure
from foms.services import channel_policy as old_policy

ROOMS = {"drawing": "CHANNEL_GROUP_DRAWING", "estimate": "CHANNEL_GROUP_ESTIMATE", "as": "CHANNEL_GROUP_AS",
         "measure_room": "CHANNEL_GROUP_MEASURE_ROOM", "drawing_room": "CHANNEL_GROUP_DRAWING_ROOM",
         "urgent_measure": "CHANNEL_GROUP_URGENT_MEASURE", "measurement": "CHANNEL_GROUP_MEASUREMENT",
         "처음 보는 종류": "CHANNEL_GROUP_MEASUREMENT", None: "CHANNEL_GROUP_MEASUREMENT"}


def _outcome(function: Any, *args: Any, **named: Any) -> tuple:
    """답이나, 낸 오류의 이름 · 글 · 칸."""
    try:
        return "답", function(*args, **named)
    except Exception as error:  # noqa: BLE001 — 낸 오류도 견줄 거리다
        return "오류", type(error).__name__, str(error), vars(error)


def _same(old: Any, new: Any, *args: Any, **named: Any) -> Any:
    before, after = _outcome(old, *args, **named), _outcome(new, *args, **named)
    assert after == before and repr(after) == repr(before)
    return after[1]


def _order(sd: Any, **flat: Any) -> SimpleNamespace:
    return SimpleNamespace(**{"customer_name": "", "phone": "", "address": "", "erp_construction_date": "",
                              "structured_data": sd, **flat})


def _entry(number: int, kind: Any, text: str, **more: Any) -> dict:
    return {"id": f"al_{number}", "type": kind, "text": text, "ts": f"2026-08-{number:02d}T16:00:00", "round": 1, **more}


# --- AS 방

def test_AS_글이_통째로_같다() -> None:
    sd = {
        "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}, "orderer": {"name": "숨고"}},
        "site": {"address_full": "서울시 강남구"},
        "schedule": {"construction": {"date": "2026-08-14,2026-08-15"}},
        "as_lifecycle": {"current_cycle_id": "c-1"},
        "shipment": {
            "as_content": "낡은 글", "construction_workers": ["김철수", {"name": "이영희"}],
            "as_billing": {"type": "paid", "amount": 140000},
            "as_log": [
                _entry(1, "reception", "<p>문짝 처짐</p><p>다시 봐 주세요</p>", cycle_id="c-1"),
                _entry(3, "call", "오후만 <b>가능</b>"), _entry(2, "plan", "자재 발주"),
                _entry(4, "memo", "지운 글", deleted=True), _entry(5, "system", "상태 바뀜"),
            ],
        },
    }
    assert _same(old_as.build_as_push_text, new_as.build_as_push_text, _order(sd)) == (
        "고객명 : 홍길동\n발주사 : 숨고\n시공일 : 8월 14일, 8월 15일\n주  소 : 서울시 강남구\n연락처 : 010-0000-0000\n"
        "\n시공자 - 김철수, 이영희\n\n비용 : 유상 (140,000원)\n내용 : 문짝 처짐\n다시 봐 주세요\n"
        "\n[1차 기록]\n- 8/3 방안: 자재 발주\n- 8/4 통화: 오후만 가능")


def test_빈칸이_많은_주문도_주문_표의_칸으로_채운_글이_같다() -> None:
    order = _order({"shipment": {"as_content": " 경첩 소음 "}}, customer_name="홍길동", phone="010-0000-0000",
                   address="서울시 강남구", erp_construction_date="2026-09-01")
    assert _same(old_as.build_as_push_text, new_as.build_as_push_text, order) == (
        "고객명 : 홍길동\n발주사 : 라홈\n시공일 : 9월 1일\n주  소 : 서울시 강남구\n연락처 : 010-0000-0000\n\n내용 : 경첩 소음")


@pytest.mark.parametrize("sd", [None, "글자", [], {}, {"shipment": "글자"}, {"shipment": {"as_content": "  "}},
                                {"parties": {"customer": {"name": "홍길동"}}}])
def test_AS_내용이_없으면_똑같이_빈_글이다(sd) -> None:
    _same(old_as.build_as_push_text, new_as.build_as_push_text, _order(sd))


@pytest.mark.parametrize(("count", "length", "omitted"), [
    (10, 5, 0), (11, 5, 1), (14, 5, 4), (4, 199, 0), (6, 200, None), (6, 201, None), (3, 900, None)])
def test_기록이_많거나_길면_똑같이_자른다(count, length, omitted) -> None:
    log = [_entry(number, "memo", f"{number:02d}" + "가" * (length - 2)) for number in range(1, count + 1)]
    text = _same(old_as.build_as_push_text, new_as.build_as_push_text, _order({"shipment": {"as_content": "소음", "as_log": log}}))
    assert f"{count:02d}가" in text
    if omitted is not None:
        assert ("- 외 " in text) is bool(omitted) and (not omitted or f"- 외 {omitted}건" in text)


def test_글자_한도에_딱_맞거나_하나_넘을_때도_같다() -> None:
    texts = set()
    for last in range(1, 200):
        log = [_entry(number, "memo", "가" * size) for number, size in enumerate([last, 180, 180, 180, 180, 180], start=1)]
        texts.add("- 외 1건" in _same(old_as.build_as_push_text, new_as.build_as_push_text,
                                       _order({"shipment": {"as_content": "소음", "as_log": log}})))
    assert texts == {True, False}


def test_시각이_같거나_없는_기록과_다른_회차도_같다() -> None:
    log = [_entry(2, "memo", "나중"), _entry(2, "memo", "둘째"), {"type": "memo", "text": "시각 없음"},
           {"type": "memo", "text": "회차 이상", "round": "둘", "ts": "엉뚱한 시각"}, "기록이 아님",
           _entry(1, "verdict", "", verdict="unresolved"), _entry(3, "call", "2회차 통화", round=2),
           _entry(4, "completion", "", round=2, visit_verdict="unresolved"), _entry(5, "memo", "옛 기록", round=2, legacy=True)]
    text = _same(old_as.build_as_push_text, new_as.build_as_push_text, _order({"shipment": {"as_content": "소음", "as_log": log}}))
    assert text.endswith("[2차 기록]\n- 8/4 통화: 2회차 통화\n- 8/5 AS 방문")
    first = [entry for entry in log if not isinstance(entry, dict) or entry.get("type") != "verdict"]
    text = _same(old_as.build_as_push_text, new_as.build_as_push_text, _order({"shipment": {"as_content": "소음", "as_log": first}}))
    assert text.index("시각 없음") < text.index("나중") < text.index("둘째")


def _any_order(dice: random.Random) -> SimpleNamespace:
    """칸마다 멀쩡한 값과 이상한 값을 섞은 주문."""
    pick = dice.choice
    words = ["", " ", None, "홍길동", " 김철수 ", "첫 줄\r\n\r\n 둘째 줄 ", 0, 12]
    dates = ["", None, "미정", "2026-08-14", " 2026-12-01 , ,2027-01-02", ",", "2026-8-4"]
    log = [pick(["글자", None, {
        "type": pick(["reception", "memo", "call", "verdict", "system", "plan", "모름", None]),
        "text": pick(["", None, "<p>가</p><p>나</p>", "W<1500 & 문", "가" * dice.randrange(400)]),
        "ts": pick([None, "", "엉뚱함", f"2026-08-{dice.randrange(1, 29):02d}T{dice.randrange(24):02d}:00:00"]),
        "round": pick([1, 1, 2, 0, None, "1", True]), "deleted": pick([False, False, None, True]),
        "legacy": pick([False, False, True]), "verdict": pick(["resolved", "unresolved"]), "cycle_id": pick(["c-1", None]),
    }]) for _ in range(dice.randrange(16))]
    sd = {
        "parties": pick([None, "글자", {"customer": pick([None, {"name": pick(words), "phone": pick(words)}]),
                                      "orderer": pick(["글자", {"name": pick(words)}])}]),
        "site": pick([None, {"address_full": pick(words), "address_main": pick(words)}]),
        "schedule": pick([None, {"construction": pick([None, {"date": pick(dates)}])}]),
        "as_lifecycle": pick([None, {"current_cycle_id": "c-1"}]),
        "shipment": {"as_content": pick(["", "소음", "여러\n\n줄", 5]), "as_log": pick([None, log, log, log]),
                     "construction_workers": pick([None, [], "홍길동,김철수\n홍길동", ["이영희", {"text": "김철수"}, None, "이영희"], 3]),
                     "as_billing": pick([None, {"type": "free"}, {"type": "paid", "amount": pick([None, 0, True, 5000, "5000"])}])},
    }
    return _order(sd, customer_name=pick(words), phone=pick(words), address=pick(words), erp_construction_date=pick(dates))


def test_아무렇게나_섞은_주문_이천_건의_AS_글이_같다() -> None:
    dice = random.Random(20)
    texts = [_same(old_as.build_as_push_text, new_as.build_as_push_text, _any_order(dice)) for _ in range(2000)]
    assert len(set(texts)) > 1000 and "" in texts


# --- 실측방 · 영발방 · 발주방

def test_실측방_글과_영발방에_보내려고_줄인_글이_통째로_같다() -> None:
    sd = {
        "flags": {"factory2": True}, "notes": {"measurement_note": "벽 확인", "address_note": "지하", "phone_note": "문자"},
        "schedule": {"measurement": {"date": "2026-08-01", "time": "10시"}, "construction": {"date": "2026-08-14"}},
        "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}, "manager": {"name": "김철수"}},
        "site": {"address_main": "서울시 강남구"},
        "items": [{"product_name": "붙박이장", "spec_rows": [{"spec_width": 2400, "spec_height": 2300}], "price": "1,200,000원"},
                  {}, {"product_name": "신발장", "extra_input": "첫 줄\n둘째 줄"}],
        "payment": {"free_input": "배송비:50000\n현장 협의", "deposit": 100000, "cash_receipt": "010-0000-0000"},
    }
    text = _same(old_measure.build_measure_push_text, new_measure.build_measure_push_text, sd, load_date="2026-08-13")
    assert text.startswith("★★\n실측일 : 8월 1일\n") and "\n상차일 : 8월 13일\n" in text and "\n2.\n제품명 : 신발장\n" in text
    short = _same(old_measure.slice_for_channel_push, new_measure.slice_for_channel_push, text)
    assert short.startswith("★★\n고객명 : 홍길동") and "실측일" not in short and "주소 특이사항" not in short


@pytest.mark.parametrize("sd", [None, {}, {"notes": "글자"}, {"items": "글자"}])
def test_빈_주문의_실측방_글이_같다(sd) -> None:
    assert _same(old_measure.build_measure_push_text, new_measure.build_measure_push_text, sd) == "발주사 : 라홈\n시공일 : 상담"


# --- 방 번호

@pytest.mark.parametrize("value", [None, "", "  ", " 111 ", "111", " 554075 "])
@pytest.mark.parametrize("kind", ROOMS)
def test_방_번호를_똑같이_고른다(monkeypatch, kind, value) -> None:
    for name in set(ROOMS.values()):
        monkeypatch.setenv(name, "다른 방")
    if value is None:
        monkeypatch.delenv(ROOMS[kind])
    else:
        monkeypatch.setenv(ROOMS[kind], value)
    ask = ("manual", {"push_kind": kind} if kind else None)
    before, after = _outcome(old_policy.get_routing_group_id, *ask), _outcome(new_policy.get_routing_group_id, *ask)
    assert after == before
    empty = ("답", "") if kind == "urgent_measure" else ("오류", "ChannelGroupUnconfiguredError")
    wanted = {"111": ("답", "111"), "554075": ("오류", "ChannelGroupRetiredError"), "": empty}
    assert after[:2] == wanted[(value or "").strip()]


@pytest.mark.parametrize("home", ["", "https://foms.example.com"])
@pytest.mark.parametrize("data", [
    {"order_id": 7, "text": "고객명 : 홍길동\n\n\n폭 W<1500 & 문\n  \n끝 "},
    {"order_id": 7, "text": "본문", "is_retry": True, "change_note": " 날짜 바뀜\n시간 바뀜 "},
    {"order_id": 7, "text": "본문", "is_retry": False, "change_note": "쓰지 않는 글"},
    {"order_id": "일곱", "text": ""}, {"text": None}, {"order_id": 7, "detail_url": "https://foms.example.com/?a=1&b=\"2\""},
])
def test_채널톡_덩어리와_글이_같다(monkeypatch, home, data) -> None:
    monkeypatch.setenv("FOMS_BASE_URL", home)
    for name in ("build_message_blocks", "build_message_template"):
        _same(getattr(old_policy, name), getattr(new_policy, name), "manual", data)
        _same(getattr(old_policy, name), getattr(new_policy, name), "auto", data)
