"""알림톡 벤더에 보내고 묻는 일과 브랜드 · 문구 고르기가 옛 코드와 새 코드에서 같은지 본다. 실제 문자는 보내지 않는다."""

from __future__ import annotations

from types import SimpleNamespace as Box

import pytest
import solapi

from foms.areas.alimtalk.schemas import template as new_template
from foms.areas.alimtalk.service import construction as new_construction
from foms.areas.alimtalk.service import provider as new
from foms.areas.alimtalk.service import send as new_send
from foms.services import kakao_alimtalk as old
from foms.services import kakao_alimtalk_construction as old_construction
from foms.services.outbound_msg_guard import ALLOWLIST_ENV, BLOCKED_ERROR_CODE, OutboundMessageBlocked

PHONE = "01000000000"
KAKAO = {"to": PHONE, "from_": "0200000000", "pf_id": "PF", "template_id": "TPL", "variables": {"#{고객명}": "홍길동"}}
TEXT = {"to": PHONE, "from_": "0200000000", "text": "안내 글"}

SENT = [
    Box(message_list=[Box(message_id="M1"), Box(message_id="M2")], group_info=Box(group_id="G4V1")),
    Box(message_list=[Box(message_id=None), Box(message_id=77)], group_info=None),
    Box(message_list=[Box(message_id="")], group_info=Box(group_id="G4V2")),
    Box(message_list=None, group_info=Box(group_id=None)),
    Box(message_list=[], group_info=None),
    Box(),
    TimeoutError("늦음"),
]
FOUND = [
    Box(message_list={"a": Box(type="ata", status_code="4000"), "b": Box(type="SMS", status_code="3000")}),
    Box(message_list={"a": Box(type=None, status_code=None), "b": Box(type="lms", status_code=2000)}),
    Box(message_list={"a": Box()}),
    Box(message_list={}),
    Box(message_list=None),
    Box(),
    ValueError("거절"),
]


@pytest.fixture
def vendor(monkeypatch):
    """벤더를 가짜로 바꾼다. 만든 열쇠 · 보낸 것 · 물은 것을 차례대로 적는다."""
    box = Box(log=[], answer=None)

    class Fake:
        def __init__(self, *keys):
            box.log.append(("열쇠", keys))

        def _reply(self, what, request):
            box.log.append((what, request.model_dump()))
            if isinstance(box.answer, Exception):
                raise box.answer
            return box.answer

        def send(self, request):
            return self._reply("보냄", request)

        def get_messages(self, request):
            return self._reply("물음", request)

    monkeypatch.setattr(solapi, "SolapiMessageService", Fake)
    monkeypatch.setenv("SOLAPI_API_KEY", " key ")
    monkeypatch.setenv("SOLAPI_API_SECRET", "secret")
    monkeypatch.delenv(ALLOWLIST_ENV, raising=False)
    return box


def _told(box, function, *args, **kwargs):
    """답이나 오류와, 그동안 벤더에 한 일."""
    box.log.clear()
    try:
        answer = function(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 — 옛 코드와 새 코드가 같은 오류를 내는지 견준다
        answer = (type(error), str(error))
    return answer, list(box.log)


@pytest.mark.parametrize("reply", SENT)
@pytest.mark.parametrize("name, args", [
    ("_solapi_send", KAKAO), ("_solapi_send", {**KAKAO, "disable_sms": True}), ("_solapi_send_text", TEXT)])
def test_send_same(vendor, reply, name, args):
    vendor.answer = reply
    before = _told(vendor, getattr(old, name), **args)
    after = _told(vendor, getattr(new, name), **args)
    assert after == before
    assert [what for what, _ in after[1]] == ["열쇠", "보냄"]


@pytest.mark.parametrize("name, args", [("_solapi_send", KAKAO), ("_solapi_send_text", TEXT)])
def test_blocked_number_never_reaches_vendor_same(vendor, monkeypatch, name, args):
    """허용하지 않은 번호면 벤더에 말도 걸지 않는다."""
    monkeypatch.setenv(ALLOWLIST_ENV, "")
    before = _told(vendor, getattr(old, name), **args)
    after = _told(vendor, getattr(new, name), **args)
    assert after == before and after[1] == []


@pytest.mark.parametrize("reply", FOUND)
@pytest.mark.parametrize("message_id", ["M4V1", "G4V1"])
@pytest.mark.parametrize("name", ["_solapi_lookup_channel", "_solapi_lookup_status"])
def test_lookup_same(vendor, reply, message_id, name):
    vendor.answer = reply
    before = _told(vendor, getattr(old, name), message_id)
    after = _told(vendor, getattr(new, name), message_id)
    assert after == before
    assert [what for what, _ in after[1]] == ["열쇠", "물음"]


@pytest.mark.parametrize("phones", [
    {}, {"SOLAPI_SENDER_PHONE": "02"}, {"SOLAPI_SENDER_PHONE": "  "}, {"SOLAPI_SENDER_PHONE_LAHOM": "02"},
    {"SOLAPI_SENDER_PHONE_HAUD": " 03 "}, {"SOLAPI_SENDER_PHONE_X": "02"},
    {"SOLAPI_SENDER_PHONE": "02", "SOLAPI_API_KEY": " "}, {"SOLAPI_SENDER_PHONE": "02", "ALIMTALK_ENABLED": "0"},
])
def test_settings_same(vendor, monkeypatch, phones):
    for name in ("SOLAPI_SENDER_PHONE", "SOLAPI_SENDER_PHONE_LAHOM", "SOLAPI_SENDER_PHONE_HAUD"):
        monkeypatch.delenv(name, raising=False)
    for name, value in phones.items():
        monkeypatch.setenv(name, value)
    for name in (*phones, "NO_SUCH_NAME"):
        assert new._env(name) == old._env(name)
    for brand in ("LAHOM", "HAUD", None):
        assert new.is_configured(brand) == old.is_configured(brand)


@pytest.mark.parametrize("orderer, brand", [
    ({"name": "라홈시스템"}, "LAHOM"), ({"name": " 새 라홈 "}, "LAHOM"), ({"name": "하우드"}, "HAUD"), ({"name": "홍길동"}, "HAUD"),
    ({"name": ""}, "HAUD"), ({"name": None}, "HAUD"), ({}, "HAUD"), (None, "HAUD"), ("글", "HAUD")])
def test_brand_and_texts_same(orderer, brand):
    """브랜드와, 주문처를 비웠을 때 글에 들어가는 회사 이름."""
    sd = {"parties": {"orderer": orderer, "customer": {"name": "홍길동"}},
          "schedule": {"measurement": {"date": "2026-08-14"}, "construction": {"date": "2026-08-20", "time": "9시"}}}
    assert new.resolve_brand(sd) == old.resolve_brand(sd) == brand
    for one in (sd, {}, {"parties": None}):
        assert new_template.build_variables(one) == old.build_variables(one)
        assert new_template.render_preview(one) == old.render_preview(one)
        assert new_construction.build_construction_variables(one) == old_construction.build_construction_variables(one)


def test_construction_settings_same(vendor, monkeypatch):
    """시공일 안내의 서식 번호와 준비 여부."""
    monkeypatch.setenv("SOLAPI_SENDER_PHONE", "02")
    monkeypatch.setenv("SOLAPI_PF_ID_LAHOM", "PF")
    monkeypatch.setenv(f"{old_construction.TEMPLATE_ENV_PREFIX}LAHOM", "TPL")
    for brand in ("LAHOM", "HAUD"):
        assert new_construction.construction_config(brand) == old_construction.construction_config(brand)
        assert new_construction.readiness_code(brand) == old_construction.readiness_code(brand)


@pytest.mark.parametrize("digits", ["", "123456", "1234567", "01000000000"])
def test_masked_phone_same(digits):
    """기록에 남는 번호. 일곱 자리부터 앞뒤만 보인다."""
    assert new._mask_phone(digits) == old._mask_phone(digits)


@pytest.mark.parametrize("error, code", [
    (OutboundMessageBlocked("막음"), BLOCKED_ERROR_CODE), (OutboundMessageBlocked("network timeout"), BLOCKED_ERROR_CODE),
    (TimeoutError("늦음"), "network"), (ConnectionError(), "network"), (ValueError("모르는 말"), "unknown"), (ValueError(), "unknown")])
def test_error_code_same(error, code):
    assert new._classify_error(error) == old._classify_error(error) == code
    assert new.is_alimtalk_retryable_error(code) == old.is_alimtalk_retryable_error(code)


def test_missing_order_reason_same():
    assert new_send._ineligible_reason(None, {}) == old._ineligible_reason(None, {}) == "order_not_found"


@pytest.mark.parametrize("value", [None, "", 0, "가" * 39, "가" * 40, "가" * 41, "가" * 90, " 가  나\n다 ", 12])
def test_clipped_value_same(value):
    """서식에 넣는 글. 마흔 자까지만 남긴다."""
    cut = new_construction._clip(value)
    assert cut == old_construction._clip(value) and len(cut) <= 40


@pytest.mark.parametrize("day", [None, "", "글", "2026-08-20", "2026-08-21, 2026-08-20", ["2026-08-20"], {"a": 1}])
@pytest.mark.parametrize("wrap", [lambda d: {"schedule": {"construction": {"date": d}}}, lambda d: {"schedule": {"construction": d}}, lambda d: {"schedule": d}])
def test_construction_day_same(day, wrap):
    assert new_construction.construction_day(wrap(day)) == old_construction.construction_day(wrap(day))


@pytest.mark.parametrize("data", [None, "글", [], {"schedule": {}}])
def test_odd_order_data_same(data):
    for order in (Box(structured_data=data), Box()):
        assert new_construction._sd(order) == old_construction._sd(order)
    for sd in (data, {new_construction.HISTORY_KEY: data}, {new_construction.HISTORY_KEY: {"error": None}}):
        assert new_construction.last_record(sd) == old_construction.last_record(sd)
