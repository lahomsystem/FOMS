"""자동 할 일(erp_automation) 시험.

주문을 저장할 때 만드는 자동 할 일은 부른 쪽의 트랜잭션 안에서 ORM 으로만 쓰고,
같은 주문에 같은 ``auto_key`` 의 할 일을 두 번 만들지 않는다.
"""

from db import db_session
from models import Order, OrderTask
from foms.services.orders.erp_automation import apply_auto_tasks, ensure_auto_task


def _create_order(status="RECEIVED"):
    order = Order(
        received_date="2026-04-07",
        customer_name="Task 대상",
        phone="010-1234-5678",
        address="Seoul",
        product="Wardrobe",
        status=status,
        manager_name="Alice",
        is_erp_order=True,
        erp_stage_code=status,
        structured_data={"workflow": {"stage": status}},
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def test_auto_task_upsert_unique_key(client, app):
    """apply_auto_tasks 재적용 시 활성 (order_id, auto_key) 중복 0 (typed upsert)."""
    oid = _create_order()
    sd = {
        "flags": {"urgent": True, "urgent_reason": "hot"},
        "workflow": {"stage": "RECEIVED"},
        "assignments": {"owner_team": "CS"},
    }
    apply_auto_tasks(db_session, oid, sd)
    db_session.commit()
    apply_auto_tasks(db_session, oid, sd)  # 두 번째 적용
    db_session.commit()

    db_session.remove()
    urgent = [
        t for t in db_session.query(OrderTask).filter_by(order_id=oid).all()
        if (t.meta or {}).get("auto_key") == "AUTO_URGENT" and t.status in ("OPEN", "IN_PROGRESS")
    ]
    assert len(urgent) == 1                    # 중복 0
    assert urgent[0].provenance == "AUTO"
    assert urgent[0].task_uuid                  # identity 발급


def test_auto_task_upsert_shares_caller_tx(client, app):
    """auto upsert 는 내부 commit 하지 않는다 — caller rollback 이면 task 미저장(same tx)."""
    oid = _create_order()
    ensure_auto_task(
        db_session, oid, auto_key="AUTO_URGENT", title="긴급",
        owner_team="CS", due_date=None, meta={"auto_key": "AUTO_URGENT"},
    )
    db_session.rollback()  # caller 가 tx 를 무른다

    db_session.remove()
    assert db_session.query(OrderTask).filter_by(order_id=oid).count() == 0


def test_erp_automation_has_no_raw_sql():
    """erp_automation 은 raw SQL(text/execute) 을 쓰지 않는다(typed ORM upsert)."""
    import inspect
    from foms.services.orders import erp_automation

    src = inspect.getsource(erp_automation)
    assert "text(" not in src
    assert ".execute(" not in src
