"""AS 탭 기준 일정 매칭이 출고 [넣기]와 같은 길을 타는지 — 방문일 · 담당 · 출고 쪽 추천 기록 · 되돌리기.

test_as_schedule_link_api.py 가 길이 한도(500줄)를 넘어 이 구역만 떼어 냈다. 도우미는 원래 파일 것을 그대로 쓴다.
"""
import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.domains.test_as_schedule_link_api import (  # noqa: F401
    _create_as_order,
    _create_order,
    _link,
    _login_as_admin,
    _post,
    _schedule_visit,
    _ship_recs,
    _visit_date,
)

# ---------------------------------------------------------------------------
# 출고 [넣기] 와 같은 길 — 방문일 · 담당 · 출고 쪽 추천 기록 · 되돌리기
# ---------------------------------------------------------------------------


def _ship_with_crew(names: list[str], date_str: str = "2026-08-05") -> int:
    """시공일 + 활성 시공자를 가진 기준(출고) 주문."""
    from tests.support.ship_assign_paths import assign_worker
    from models import InstallationWorker

    ref_id = _create_order(status="CONSTRUCTION", construction_date=date_str)
    for i, name in enumerate(names):
        worker = InstallationWorker(external_worker_id=f"LK{ref_id}-{i}", display_name=name, is_active=True)
        db_session.add(worker)
        db_session.commit()
        assign_worker(db_session, order_id=ref_id, worker_id=worker.id)
    db_session.commit()
    return ref_id


def _active_crew(order_id: int) -> list:
    from tests.support.ship_assign_paths import active_worker_ids

    db_session.expire_all()
    return active_worker_ids(db_session, order_id)


def test_link_copies_visit_date_and_crew_and_records_ship_snapshot(client):
    """AS 탭 매칭 = 출고 [넣기]: 방문일 · 담당 복사 + 출고 쪽 추천 기록 + 연결 출처 shipment_asrec."""
    as_id = _create_as_order(_login_as_admin(client, "link-apply-admin"))
    ref_id = _ship_with_crew(["철수", "영희"])

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id})

    assert res.status_code == 200, res.get_data(as_text=True)
    assert _visit_date(as_id) == "2026-08-05"
    assert _active_crew(as_id) == _active_crew(ref_id) != []
    recs = _ship_recs(ref_id)
    assert len(recs) == 1 and recs[0]["as_order_id"] == as_id  # 출고 탭이 같은 기준 주문에 묶어 보여 준다
    assert _link(as_id)["source"] == "shipment_asrec"


def test_link_with_different_visit_date_needs_force(client):
    """다른 방문일이 이미 있으면 409 AS_VISIT_CONFLICT(두 날짜 포함), force=true 로만 덮는다."""
    user_id = _login_as_admin(client, "link-conflict-admin")
    as_id = _create_as_order(user_id, visit_date="2099-12-31")
    ref_id = _ship_with_crew(["철수"])

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id})
    body = res.get_json()
    assert res.status_code == 409 and body["code"] == "AS_VISIT_CONFLICT"
    assert body["existing_visit_date"] == "2099-12-31" and body["ref_date"] == "2026-08-05"
    assert _link(as_id) is None and _ship_recs(ref_id) == [] and _visit_date(as_id) == "2099-12-31"

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id, "force": True})
    assert res.status_code == 200, res.get_data(as_text=True)
    assert _visit_date(as_id) == "2026-08-05" and _link(as_id)["ref_order_id"] == ref_id


def test_link_without_open_as_cycle_returns_korean_error(client):
    """열린 AS 회차가 없으면 쉬운 한글 안내 — 연결도 출고 기록도 남기지 않는다."""
    as_id = _create_order()  # AS_RECEIVED 이지만 회차 없음
    _login_as_admin(client, "link-nocycle-admin")
    ref_id = _create_order(status="CONSTRUCTION", construction_date="2026-08-05")

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id})
    body = res.get_json()

    assert res.status_code == 409 and body["success"] is False and body["code"] == "NO_AS_CYCLE"
    assert "AS" in body["message"] and "매칭할 수 없습니다" in body["message"]
    assert _link(as_id) is None and _ship_recs(ref_id) == []


def test_link_to_as_status_ref_returns_korean_error(client):
    """기준 주문이 AS 건이면 출고 [넣기] 와 같이 거절하고 안내한다."""
    as_id = _create_as_order(_login_as_admin(client, "link-asref-admin"))
    ref_id = _create_order(status="AS_RECEIVED", construction_date="2026-08-05")

    res = _post(client, as_id, {"action": "link", "ref_order_id": ref_id})
    body = res.get_json()

    assert res.status_code == 409 and body["code"] == "INVALID_SHIPMENT"
    assert "매칭할 수 없습니다" in body["message"]
    assert _link(as_id) is None


def test_link_invalidates_shipment_caches(client, monkeypatch):
    """매칭은 출고 탭이 옛 값을 보지 않게 출고 대시보드 · 추천 캐시를 비운다."""
    import foms.services.common.dashboard_cache as dc
    import foms.services.shipment_as_recommendation_cache as asrec

    calls: dict = {"families": [], "asrec": []}
    monkeypatch.setattr(dc, "invalidate_dashboard_families",
                        lambda *a, **k: calls["families"].append(a))
    monkeypatch.setattr(asrec, "invalidate_shipment_as_recommendation_cache",
                        lambda *a, **k: calls["asrec"].append(k))
    as_id = _create_as_order(_login_as_admin(client, "link-cache-admin"))
    ref_id = _ship_with_crew(["철수"])

    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id}).status_code == 200

    assert calls["families"] and calls["asrec"]


def test_relink_to_other_ship_removes_old_ship_snapshot(client):
    """다른 시공 주문으로 매칭을 옮기면 옛 출고 주문의 넣기 기록이 지워지고 새 주문에만 묶인다."""
    as_id = _create_as_order(_login_as_admin(client, "link-move-admin"))
    old_ref = _ship_with_crew(["철수"], "2026-08-05")
    new_ref = _ship_with_crew(["영희"], "2026-08-12")
    assert _post(client, as_id, {"action": "link", "ref_order_id": old_ref}).status_code == 200

    res = _post(client, as_id, {"action": "link", "ref_order_id": new_ref, "force": True})

    assert res.status_code == 200, res.get_data(as_text=True)
    assert _ship_recs(old_ref) == []
    assert [r["as_order_id"] for r in _ship_recs(new_ref)] == [as_id]
    assert _link(as_id)["ref_order_id"] == new_ref
    assert _visit_date(as_id) == "2026-08-12"


def test_unlink_after_apply_restores_previous_visit_date_and_removes_snapshot(client):
    """출고 [넣기] 길로 만든 연결은 해제 때 방문일 · 담당을 매칭 전으로 되돌리고 출고 기록을 지운다."""
    user_id = _login_as_admin(client, "unlink-restore-admin")
    as_id = _create_as_order(user_id, visit_date="2099-12-31")
    ref_id = _ship_with_crew(["철수"])
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id, "force": True}).status_code == 200
    assert _visit_date(as_id) == "2026-08-05"

    res = _post(client, as_id, {"action": "unlink"})
    body = res.get_json()

    assert res.status_code == 200, res.get_data(as_text=True)
    assert body["cleared"] is True and body["restored"] is True and body["link"] is None
    assert _visit_date(as_id) == "2099-12-31"
    assert _link(as_id) is None and _ship_recs(ref_id) == []
    assert _active_crew(as_id) == []


def test_unlink_after_manual_visit_change_clears_only_the_link(client):
    """매칭 뒤 방문일을 직접 바꿨으면(409 사정) 방문일은 두고 연결 · 출고 기록만 풀며 안내 문구를 준다."""
    user_id = _login_as_admin(client, "unlink-manual-admin")
    as_id = _create_as_order(user_id)
    ref_id = _ship_with_crew(["철수"])
    assert _post(client, as_id, {"action": "link", "ref_order_id": ref_id}).status_code == 200
    _schedule_visit(as_id, user_id, "2099-06-01")  # 사람이 직접 바꿈

    res = _post(client, as_id, {"action": "unlink"})
    body = res.get_json()

    assert res.status_code == 200, res.get_data(as_text=True)
    assert body["cleared"] is True and body["restored"] is False
    assert "그대로 두고 연결만 풀었습니다" in body["message"]
    assert _visit_date(as_id) == "2099-06-01"  # 직접 바꾼 날짜는 지키다
    assert _link(as_id) is None and _ship_recs(ref_id) == []


def test_unlink_old_nearby_link_only_clears_link(client):
    """출고 기록이 없는 옛 가까운 일정 연결은 예전처럼 연결만 푼다(방문일 유지)."""
    from foms.services.datetime_kst import now_utc_naive
    from foms.services.orders.as_schedule_link import SOURCE_NEARBY, write_link

    user_id = _login_as_admin(client, "unlink-nearby-admin")
    as_id = _create_as_order(user_id, visit_date="2026-08-05")
    ref_id = _create_order(status="CONSTRUCTION", construction_date="2026-08-05")
    order = db_session.get(Order, as_id)
    sd = copy.deepcopy(order.structured_data)
    write_link(sd, ref_order_id=ref_id, ref_date="2026-08-05", source=SOURCE_NEARBY,
               user_id=user_id, user_name="", now=now_utc_naive())
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()

    res = _post(client, as_id, {"action": "unlink"})
    body = res.get_json()

    assert res.status_code == 200, res.get_data(as_text=True)
    assert body["cleared"] is True and body["restored"] is False
    assert _link(as_id) is None and _visit_date(as_id) == "2026-08-05"
