"""기사님 폰 '내 시공비' 화면 자료(``phone_view.build``) — 설계서 2026-12-19-installer-pay-phone-dashboard §3.

라우트 ``/erp/my-installer-pay`` 가 템플릿에 넘긴 ``view`` 를 잡아 칸을 본다(화면 그림은 다음 작업).
- 마감 전 달도 숫자가 나온다(그 달 셈에서 나 한 사람만).
- 공개 수준 ``basic`` 이면 1자 단가 · 나누기 전 자수 · 세금 줄 키가 아예 없다.
- 남의 줄 · 손님 주소와 전화 · 가불 메모 · ``item_ref`` 가 섞이지 않는다.

저장소가 공개라 단가 · 금액은 모두 지어낸 둥근 숫자다.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from flask import template_rendered

from db import db_session
from foms.services.installer_pay import live_cache
from foms.services.datetime_kst import now_utc_naive
from foms.services.installer_pay.inquiries import create_inquiry
from models import InstallerPayInquiry
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처로 쓴다
    DAY,
    MONTH,
    URL,
    _check_all,
    _client,
    _close,
    _order,
    _statements,
    fakes,
    settings_payload,
)

PAGE = "/erp/my-installer-pay"
_MEMO = "비밀가불메모"


@pytest.fixture(autouse=True)
def _fresh_live_cache():
    live_cache.drop()
    yield
    live_cache.drop()


def _setup(app, *, worker="가가", level="all", phone="", pay_day=None):
    """관리자 계정을 ``worker`` 줄에 붙인 설정. 가가 = 세금 없음, 나나 = 3.3%."""
    client, user = _client(app)
    payload = settings_payload()
    for w in payload["workers"]:
        w["user_id"] = user.id if w["name"] == worker else None
    payload.update(phone_level=level, office_phone=phone, pay_day=pay_day)
    resp = client.put(f"{URL}/settings", json={"base_version": 0, "settings": payload})
    assert resp.status_code == 200, resp.get_json()
    return client, user


def _view(app, client, query=f"?month={MONTH}") -> dict:
    caught: list[dict] = []

    def _grab(sender, template, context, **extra):
        caught.append(context)

    live_cache.drop()
    template_rendered.connect(_grab, app)
    try:
        resp = client.get(PAGE + query)
    finally:
        template_rendered.disconnect(_grab, app)
    assert resp.status_code == 200
    return caught[-1]["view"]


def _text(view: dict) -> str:
    return json.dumps(view, ensure_ascii=False)


def _lines(view: dict) -> list[dict]:
    return [ln for d in view["days"] for ln in d["lines"]]


# --------------------------------------------------------------------------
def test_open_month_shows_my_numbers(app, fakes):
    client, _ = _setup(app)
    mine = _order("하나", workers=("가가",))
    view = _view(app, client)
    assert view["state"] == "live" and view["level"] == "all"
    assert view["hero"]["label"] == "3월 받으실 돈" and view["hero"]["badge"]["kind"] in ("wait", "check")   # 오늘은 4월이라 지난 달
    assert view["hero"]["net"] not in ("", "0") and view["hero"]["warn"] == "아직 마감 전이라 숫자가 바뀔 수 있습니다."
    items = [ln for ln in _lines(view) if ln["kind"] == "item"]
    assert items and items[0]["name"] == "붙박이장" and items[0]["order_no"] == f"주문 {mine}"
    assert view["days"][0]["key"] == DAY and view["days"][0]["open"] is True
    assert view["summary"]["rows"][0]["name"] == "시공비" and view["stats"]["days"] == 1
    assert [s["name"] for s in view["steps"]] == ["셈하는 중", "사무실 확인", "마감", "돈 드림"]
    assert view["inquiry_api"] == "/api/installer-pay/my/inquiries" and len(view["reasons"]) == 5


def test_other_workers_lines_and_customer_info_never_mix_in(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    others = [_order("둘", workers=("나나",)), _order("셋", workers=("라라",))]
    text = _text(_view(app, client))
    for secret in ("나나", "라라", "둘", "셋", "서울 어딘가", "010-0000-0000", "item_ref", "uid", "fingerprint",
                   "entry_id", "user_id", *(f"주문 {o}" for o in others)):
        assert secret not in text, secret


@pytest.mark.parametrize("level", ["basic", "all"])
def test_basic_level_has_no_unit_price_split_or_tax_keys(app, fakes, level):
    client, _ = _setup(app, worker="나나", level=level)   # 나나 = 3.3% — all 이면 세금 줄이 생긴다
    _order("하나", workers=("나나", "가가"))
    view = _view(app, client)
    text = _text(view)
    item = next(ln for ln in _lines(view) if ln["kind"] == "item")
    assert item["mates"] == ["가가"]   # 같이 간 분 이름은 두 수준 모두
    hidden = ('"unit_price"', '"split"', '"taxes"', "÷", "소득세")
    if level == "basic":
        for key in hidden:
            assert key not in text, key
    else:   # 대조군 — all 이면 셋 다 있다
        assert item["split"]["n"] == 2 and "unit_price" in item and view["summary"]["taxes"]


def test_unlinked_account_gets_no_numbers(app, fakes):
    """기사님 줄에 붙지 않은 계정(관리자라도)은 숫자가 없다. 협력사 403 은 test_installer_pay_my_statement 가 본다."""
    _setup(app)
    _order("하나", workers=("가가",))
    stranger, _ = _client(app)
    view = _view(app, stranger)
    assert view["state"] == "unlinked" and view["hero"] is None and view["days"] == [] and view["summary"] is None


def test_advance_memo_never_shows(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    resp = client.post(f"{URL}/entries", json={"kind": "ADVANCE", "work_date": DAY, "worker_name": "가가",
                                               "amount": 300, "reason": _MEMO})
    assert resp.status_code in (200, 201), resp.get_json()
    view = _view(app, client)
    assert _MEMO not in _text(view)
    assert view["summary"]["advances"] == [{"name": "가불 · 3/05", "won": "− 300원"}]
    assert view["summary"]["left_label"] == "남은 받으실 돈" and "가불 300원 뺌" in view["hero"]["sub"]


@pytest.mark.parametrize("pay_day,small", [(None, ""), (10, "매달 10일")])
def test_pay_step_text_follows_pay_day(app, fakes, pay_day, small):
    client, _ = _setup(app, pay_day=pay_day)
    _order("하나", workers=("가가",))
    assert _view(app, client)["steps"][3] == {"name": "돈 드림", "small": small, "state": ""}


@pytest.mark.parametrize("phone", ["", "02-123-4567"])
def test_office_phone_only_when_set(app, fakes, phone):
    client, _ = _setup(app, phone=phone)
    assert _view(app, client)["office_phone"] == phone


def test_ask_focuses_my_inquiry_day_only(app, fakes):
    client, me = _setup(app)
    _order("하나", workers=("가가",))
    view = _view(app, client)
    item = next(ln for ln in _lines(view) if ln["kind"] == "item")
    mine = create_inquiry(db_session, user=SimpleNamespace(id=me.id), month=MONTH, line_ref=item["ref"],
                          reason="UNITS", message="자수 확인 부탁")
    db_session.commit()
    mine_id = int(mine.id)
    other_client, other = _client(app)
    payload = settings_payload()
    for w in payload["workers"]:
        w["user_id"] = me.id if w["name"] == "가가" else (other.id if w["name"] == "나나" else None)
    resp = client.put(f"{URL}/settings", json={"base_version": 1, "settings": payload})
    assert resp.status_code == 200, resp.get_json()
    theirs = InstallerPayInquiry(month=MONTH, worker_key="나나", user_id=other.id, line_ref={"day": DAY, "kind": "item"},
                                 reason="OTHER", status="OPEN", created_at=now_utc_naive())   # 남의 문의는 줄 확인 없이 직접
    db_session.add(theirs)
    db_session.commit()
    theirs_id = int(theirs.id)

    view = _view(app, client, f"?month={MONTH}&ask={mine_id}")
    assert view["focus_ask"] == {"id": mine_id, "day": DAY}
    asked = next(ln for ln in _lines(view) if ln["kind"] == "item")["inquiry"]
    assert asked["id"] == mine_id and asked["reason_label"] == "자수가 달라요" and asked["status"]
    assert _view(app, client, f"?month={MONTH}&ask={theirs_id}")["focus_ask"] is None
    assert "item_ref" not in _text(view)


def test_closed_month_uses_snapshot_numbers(app, fakes):
    client, _ = _setup(app, pay_day=10)
    _order("하나", workers=("가가",))
    _order("둘", workers=("나나",))
    _check_all(client)
    assert _close(client).status_code in (200, 201)
    row = _statements()["가가"]
    view = _view(app, client)
    assert view["state"] == "closed" and view["hero"]["badge"] == {"kind": "closed", "text": "3/31 마감"}
    assert view["hero"]["net"] == f"{row.net:,}" and view["summary"]["gross"] == f"{row.gross:,}원"
    assert [s["state"] for s in view["steps"]] == ["done", "done", "now", ""]
    assert view["past"][0]["label"] == "3월" and view["past"][0]["active"] is True
    assert "나나" not in _text(view)
