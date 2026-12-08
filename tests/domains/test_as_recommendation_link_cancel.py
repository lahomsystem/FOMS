"""출고 줄의 AS [×](추천 취소) 단추 재료 — 기준 일정 링크로 만든 연결도 보이고, 수동 변경 뒤에는 연결만 풀린다.

도우미는 test_as_schedule_link_api.py · test_as_schedule_link_apply_api.py 것을 그대로 쓴다.
"""
import copy
from types import SimpleNamespace

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order

from foms.services.shipment_dashboard_display import enrich_shipment_rows
from tests.domains.test_as_schedule_link_api import (  # noqa: F401
    _create_as_order,
    _link,
    _login_as_admin,
    _post,
    _sd,
    _schedule_visit,
    _ship_recs,
    _visit_date,
)
from tests.domains.test_as_schedule_link_apply_api import _ship_with_crew  # noqa: F401


def _as_row(link: dict | None) -> SimpleNamespace:
    """기준 일정 링크(또는 없음)만 가진 AS 줄."""
    av: dict = {"date": "2026-08-05"}
    if link is not None:
        av["schedule_link"] = link
    return SimpleNamespace(id=77, status="AS", structured_data={"schedule": {"as_visit": av}})


def test_schedule_link_from_shipment_gives_recommendation_link():
    """출고 [넣기] · AS 탭 매칭이 남긴 링크(shipment_asrec)만 있어도 × 단추 재료가 생긴다."""
    row = _as_row({"ref_order_id": 12, "source": "shipment_asrec"})

    enrich_shipment_rows([row])

    assert row.shipment_as_recommendation_link == {
        "shipment_order_id": 12, "as_order_id": 77, "as_info_id": None,
        "applied_date": "2026-08-05",
    }


def test_nearby_modal_link_gives_no_recommendation_link():
    """가까운 일정 모달 링크(as_nearby_modal)는 출고 기록이 없으니 × 단추 재료가 없다."""
    row = _as_row({"ref_order_id": 12, "source": "as_nearby_modal"})

    enrich_shipment_rows([row])

    assert row.shipment_as_recommendation_link is None


def test_cancel_api_after_manual_visit_change_detaches_only(client):
    """매칭 뒤 방문일을 직접 바꾸면 출고 [×]는 200 · restored false 로 연결과 출고 기록만 지운다."""
    user_id = _login_as_admin(client, "ship-cancel-manual-admin")
    as_id = _create_as_order(user_id)
    ref_id = _ship_with_crew(["철수"])
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id}).status_code == 200
    _schedule_visit(as_id, user_id, "2099-06-01")  # 사람이 직접 바꿈

    res = client.post("/api/erp/shipment/as-recommendations/cancel",
                      json={"shipment_order_id": ref_id, "as_order_id": as_id})
    body = res.get_json()

    assert res.status_code == 200, res.get_data(as_text=True)
    assert body["success"] is True and body["restored"] is False
    assert "그대로 두고 연결만 풀었습니다" in body["message"]
    assert _visit_date(as_id) == "2099-06-01"
    assert _link(as_id) is None and _ship_recs(ref_id) == []


def test_cancel_api_without_manual_change_restores(client):
    """손댄 것이 없으면 예전처럼 복원하고 restored true — 기준 일정 링크도 같이 지워진다."""
    user_id = _login_as_admin(client, "ship-cancel-restore-admin")
    as_id = _create_as_order(user_id, visit_date="2099-12-31")
    ref_id = _ship_with_crew(["철수"])
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id, "force": True}).status_code == 200

    res = client.post("/api/erp/shipment/as-recommendations/cancel",
                      json={"shipment_order_id": ref_id, "as_order_id": as_id})

    assert res.status_code == 200, res.get_data(as_text=True)
    assert res.get_json()["restored"] is True
    assert _visit_date(as_id) == "2099-12-31"
    assert _link(as_id) is None and _ship_recs(ref_id) == []


def test_cancel_api_after_as_table_date_edit_detaches_only(client):
    """AS 표 날짜 칸(update_order_field)으로 방문일을 바꾸면 회차는 그대로여도 [×]는 연결만 푼다."""
    user_id = _login_as_admin(client, "ship-cancel-field-admin")
    as_id = _create_as_order(user_id)
    ref_id = _ship_with_crew(["철수"])
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id}).status_code == 200
    order = db_session.get(Order, as_id)
    sd = copy.deepcopy(order.structured_data or {})
    sd["schedule"]["as_visit"]["date"] = "2099-07-07"  # 회차는 그대로, 화면 값만 바뀜
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()

    res = client.post("/api/erp/shipment/as-recommendations/cancel",
                      json={"shipment_order_id": ref_id, "as_order_id": as_id})

    assert res.status_code == 200, res.get_data(as_text=True)
    assert res.get_json()["restored"] is False
    assert _sd(as_id)["schedule"]["as_visit"]["date"] == "2099-07-07"
    assert _link(as_id) is None and _ship_recs(ref_id) == []


def test_cancel_restores_screen_date_set_before_match(client):
    """매칭 전에 AS 표 날짜 칸으로 넣은 날짜(회차는 옛 값)가 있으면, 풀 때 그 날짜로 돌아간다."""
    user_id = _login_as_admin(client, "ship-cancel-prematch-admin")
    as_id = _create_as_order(user_id, visit_date="2099-01-01")  # 회차 · 화면 모두 01-01
    ref_id = _ship_with_crew(["철수"])
    order = db_session.get(Order, as_id)
    sd = copy.deepcopy(order.structured_data or {})
    sd["schedule"]["as_visit"]["date"] = "2099-03-03"  # AS 표 날짜 칸 — 회차는 01-01 그대로
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id})
    assert res.status_code == 409 and res.get_json()["existing_visit_date"] == "2099-03-03"
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id, "force": True}).status_code == 200

    res = client.post("/api/erp/shipment/as-recommendations/cancel",
                      json={"shipment_order_id": ref_id, "as_order_id": as_id})

    assert res.status_code == 200, res.get_data(as_text=True)
    assert res.get_json()["restored"] is True
    assert _visit_date(as_id) == "2099-03-03"
    assert _link(as_id) is None and _ship_recs(ref_id) == []
