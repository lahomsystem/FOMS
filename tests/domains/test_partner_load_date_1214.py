"""협력사 지방주문 상차일 (2026-12-14 사장님 지시).

ERP 주문 화면에서 지방주문 구분 = 협력사면 상차일을 적고, 채널톡 PUSH 에도 싣는다.
칸은 지방 대시보드 상차 예정일과 같은 ``orders.shipping_scheduled_date`` 다.

여기서 고정하는 것.

* PUT 이 ``shipping_scheduled_date`` 를 저장 · 지우고, 원장에 같은 경로로 남긴다. 키가 없으면 그대로 둔다.
* 형식이 틀리면 400 이고 값은 그대로다.
* PUSH 본문은 협력사 지방주문일 때만 ``상차일`` 줄을 시공시간 바로 아래에 싣는다.
* PC 화면(JS)도 같은 자리에 같은 줄을 만든다.
"""
from pathlib import Path
from types import SimpleNamespace

from db import db_session
from foms.services.channel_measure_message import build_measure_push_text, slice_for_channel_push
from foms.services.orders.construction_type import partner_load_date
from models import Order
from tests.support.audit_gap_orders import create_order as _create_order
from tests.support.audit_gap_orders import valid_sd as _valid_sd
from tests.support.order_queries import field_change_ledger as _ledger
from tests.support.session_login import login_new_user as _login

_ROOT = Path(__file__).resolve().parents[2]


def _fresh(oid):
    db_session.expire_all()
    return db_session.get(Order, oid)


def _put(client, oid, **payload):
    body = {"structured_data": _valid_sd()}
    body.update(payload)
    return client.put(f"/api/orders/{oid}/structured", json=body)


# ---------------------------------------------------------------- 저장(PUT)
def test_put_saves_load_date_and_ledger(client):
    oid = _create_order(is_regional=True, construction_type="협력사 시공")
    _login(client, "load-date-set")

    res = _put(client, oid, shipping_scheduled_date="2026-12-19")

    assert res.status_code == 200, res.get_data(as_text=True)
    assert _fresh(oid).shipping_scheduled_date == "2026-12-19"
    rows = _ledger(oid, "shipping_scheduled_date")
    assert len(rows) == 1 and rows[0].op == "add" and rows[0].after_value == "2026-12-19"


def test_put_empty_clears_and_missing_key_keeps(client):
    oid = _create_order(is_regional=True, construction_type="협력사 시공", shipping_scheduled_date="2026-12-19")
    _login(client, "load-date-clear")

    res = _put(client, oid)  # 키 없음 → 그대로
    assert res.status_code == 200, res.get_data(as_text=True)
    assert _fresh(oid).shipping_scheduled_date == "2026-12-19"
    assert _ledger(oid, "shipping_scheduled_date") == []

    res = _put(client, oid, shipping_scheduled_date="")
    assert res.status_code == 200, res.get_data(as_text=True)
    assert _fresh(oid).shipping_scheduled_date is None
    assert [r.op for r in _ledger(oid, "shipping_scheduled_date")] == ["clear"]


def test_put_bad_format_is_400_and_keeps_value(client):
    oid = _create_order(is_regional=True, construction_type="협력사 시공", shipping_scheduled_date="2026-12-19")
    _login(client, "load-date-bad")

    res = _put(client, oid, shipping_scheduled_date="12월 20일")

    assert res.status_code == 400
    assert _fresh(oid).shipping_scheduled_date == "2026-12-19"


# ---------------------------------------------------------------- PUSH 본문
def _order(**kw):
    base = dict(is_regional=True, construction_type="협력사 시공", shipping_scheduled_date="2026-12-19")
    base.update(kw)
    return SimpleNamespace(**base)


def test_partner_load_date_only_for_partner_regional():
    assert partner_load_date(_order()) == "2026-12-19"
    assert partner_load_date(_order(construction_type="하우드 시공")) == ""
    assert partner_load_date(_order(is_regional=False)) == ""
    assert partner_load_date(_order(shipping_scheduled_date=None)) == ""


def test_push_text_puts_load_date_right_under_construction_date():
    """상차일은 시공일 바로 아래 줄(2026-12-18 사장님 지시 — 12-14 첫 자리는 시공시간 아래였다)."""
    sd = {
        "parties": {"customer": {"name": "김수연", "phone": "010-0000-0000"}, "orderer": {"name": "라홈"}},
        "site": {"address_full": "부산시"},
        "schedule": {"construction": {"date": "2026-12-21", "time": "오전 9시"}},
    }
    text = build_measure_push_text(sd, load_date="2026-12-19")
    assert "시공일 : 12월 21일\n상차일 : 12월 19일\n시공시간 : 오전 9시\n주  소 : 부산시" in text
    # 영발 · 발주 PUSH 도 상차일 줄을 지우지 않는다.
    assert "상차일 : 12월 19일" in slice_for_channel_push(text)
    assert "상차일" not in build_measure_push_text(sd)


def test_pc_conversion_text_has_load_date_line_in_same_place():
    js = (_ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    i_date = js.index("text = erpAppendConversionTextLine(text, '시공일', constructionDate);")
    i_load = js.index("text = erpAppendConversionTextLine(text, '상차일',")
    i_note = js.index("text = erpAppendConversionTextLine(text, '시공 특이사항',")
    # 서버 조립기와 같은 자리 — 시공일 바로 다음, 시공 특이사항 앞(2026-12-18)
    assert i_date < i_load < i_note
    assert "erpAppendConversionTextLine" not in js[js.index("\n", i_date):i_load]
    assert "shipping_scheduled_date: partnerLoadDate ?? undefined" in js
    for tpl in ("erp_order_tab.html", "erp_order_tab_mobile.html"):
        html = (_ROOT / "templates/orders/partials" / tpl).read_text(encoding="utf-8")
        assert 'id="erp-partner-load-date"' in html and 'type="date"' in html
