"""생산 탭에는 이번 차수의 AS 도면만 나온다(생산-006, 사장님 2027-01-02 "이미 나간 as도면도 같이 뜸").

지난 접수 건 · 같은 건의 지난 방문 도면은 빠지고, 어느 차수 것인지 모르는 도면과 아직 새 도면이 없는 재방문의 도면은 남는다.
"""
from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.services.construction.as_visit_drawings import as_drawing_items
from foms.services.datetime_kst import get_today_kst
from foms.services.production.as_row import as_row_fields
from foms.services.production.as_sheet import as_sheet_fields, as_sheet_items
from foms.services.production.as_shown_drawings import shown_as_drawings, team_as_files
from foms.services.production.revisit_rows import as_drawing, read_revisit_rows
from foms.services.production_sheet_view import build_production_sheet_view
from models import Order, OrderAttachment
from tests.support.production_as_drawings import CASES, TWO, TWO_LOG, at, attachment, order_sd
from tests.support.production_factory_seed import factory_user


@pytest.mark.parametrize("name", CASES)
def test_이번_차수의_도면만_모든_자리에_같게_나온다(name: str) -> None:
    sd, atts, want = CASES[name]
    before, order = copy.deepcopy(sd), SimpleNamespace(status="AS_RECEIVED")
    keys = [f"as/{k}.png" for k in want]
    shown, kept = shown_as_drawings(sd, atts)
    assert [a.storage_key for a in kept] + [f["key"] for f in team_as_files(shown)] == keys
    assert [f["url"] for f in as_drawing(sd, atts)["files"]] == [f"/api/files/view/{k}" for k in keys]  # 첫 화면 AS 줄
    assert [f["key"] for f in as_sheet_items(sd, atts)] == keys  # 작업 시트
    assert as_sheet_fields(order, sd, atts)["as_drawing_count"] == as_row_fields(order, sd, atts)["as_drawing_count"] == len(keys)
    assert sd == before  # 도면 기록은 그대로다


def test_도면팀_차수_번호는_그대로다() -> None:
    sd, _atts, _want = CASES["도면팀 차수 둘"]
    assert [i["title"] for i in as_drawing_items(*shown_as_drawings(sd, []))] == ["2차 AS 도면"]


@pytest.mark.parametrize("sd", [None, "깨진 글", {"as_lifecycle": "x", "shipment": [], "as_drawing": 3},
                                {"as_lifecycle": {"current_cycle_id": "c", "cycles": [None]}, "shipment": {"as_log": [None, {}]}}])
def test_깨진_자료는_도면을_숨기지_않는다(sd: Any) -> None:
    assert len(shown_as_drawings(sd, [attachment("x", 2, "a")])[1]) == 1


def test_저장된_주문에서_첫_화면과_시트가_같다(client) -> None:
    today = get_today_kst()
    visit = (today + datetime.timedelta(days=2)).isoformat()
    user = factory_user("박반장", lead=True)
    order = Order(customer_name="가나다", phone="010-0000-0000", address="서울", product="붙박이장", status="AS_RECEIVED",
                  received_date=today.isoformat(), is_erp_order=True, erp_stage_code="COMPLETED", structured_data={**order_sd(TWO, TWO_LOG), "schedule": {"as_visit": {"date": visit}}})
    db_session.add(order)
    db_session.flush()
    for key, day, lid in (("new", 15, "b"), ("old", 2, "a")):
        db_session.add(OrderAttachment(order_id=order.id, filename=f"{key}.png", file_type="image", file_size=1, category="as", as_kind="drawing",
                                       storage_key=f"as/{key}.png", as_log_id=lid, created_at=datetime.datetime.fromisoformat(at(day))))
    db_session.commit()
    rows = [r for r in read_revisit_rows(db_session, user, today) if r["id"] == order.id]
    assert [[f["url"] for f in r["dw"]["files"]] for r in rows] == [["/api/files/view/as/new.png"]]
    sheet = build_production_sheet_view(db_session, order, user, full=True)
    assert [f["key"] for f in sheet["drawing_files"] if f.get("view_only")] == ["as/new.png"] and sheet["as_drawing_count"] == 1
    assert db_session.query(OrderAttachment).filter_by(order_id=order.id).count() == 2  # 지난 도면 파일은 그대로 있다
