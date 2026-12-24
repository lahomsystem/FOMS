"""출고 탭 엑셀 저장(사장님 2026-12-21) — 칸 · 기본 대리점 · 화면 줄 그대로."""
import io
import zipfile
from datetime import date, timedelta
from functools import partial
from types import SimpleNamespace

from db import db_session
from models import Order, OrderScheduleDate
from foms.services.shipment.ship_list_download import HEAD, build_shipment_xlsx, day_label, export_file_names
from tests.support.session_login import login_admin_user

_login = partial(login_admin_user, username="ship_xlsx_admin", name="Ship Xlsx Admin")


def _sheet_xml(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        return zf.read("xl/worksheets/sheet1.xml").decode("utf-8")


def test_day_label_and_file_names():
    assert day_label("2026-12-02") == "12월 02일"
    assert export_file_names("2026-12-22")[0] == "출고_2026-12-22.xlsx"
    assert export_file_names("2026-12-22", "2026-12-24")[1] == "shipment-2026-12-22_2026-12-24.xlsx"


def test_columns_default_orderer_and_contact():
    rows = [
        SimpleNamespace(id=1, customer_name="고영숙", phone="01028711970", address="인천 미추홀구", orderer_name=""),
        SimpleNamespace(id=2, customer_name="김민태", phone="010-9878-7375", address="구리시", orderer_name="짓다인테리어"),
        SimpleNamespace(id=1, customer_name="고영숙", phone="01028711970", address="인천 미추홀구", orderer_name=""),
    ]
    xml = _sheet_xml(build_shipment_xlsx(rows, lambda _o: "2026-12-22"))
    for head in HEAD:
        assert head in xml
    assert "비고" not in xml and "금액" not in xml and "구분" not in xml
    assert "라홈" in xml and "짓다인테리어" in xml
    assert "고영숙\n2871-1970" in xml
    assert xml.count("고영숙") == 1  # 같은 주문은 한 줄
    assert "12월 22일" in xml


def test_route_returns_xlsx_with_screen_rows(client):
    _login(client)
    day = (date.today() + timedelta(days=2)).strftime("%Y-%m-%d")
    order = Order(
        received_date=date.today().strftime("%Y-%m-%d"), customer_name="엑셀 출고 손님", phone="010-1234-5678",
        address="서울 마포구 엑셀로 1", product="수납장", status="IN_CONSTRUCTION", manager_name="Bob",
        is_erp_order=True, scheduled_date=day,
        structured_data={"items": [{"product_name": "하부장", "spec_width": "900", "quantity": 1}], "shipment": {},
                         "parties": {"orderer": {"name": "하우드"}}},
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.commit()

    page = client.get(f"/erp/shipment?date={day}").get_data(as_text=True)
    assert 'id="btn-export-xlsx"' in page and "export=xlsx" in page

    resp = client.get(f"/erp/shipment?date={day}&export=xlsx")
    assert resp.status_code == 200
    assert resp.mimetype.endswith("spreadsheetml.sheet")
    assert "attachment" in resp.headers["Content-Disposition"]
    xml = _sheet_xml(resp.get_data())
    assert "엑셀 출고 손님" in xml and "하우드" in xml and "서울 마포구 엑셀로 1" in xml
