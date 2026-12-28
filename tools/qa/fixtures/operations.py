"""운영 점검 화면과 주소의 비교용 준비물.

승인 요청은 상태마다 하나씩 있고 번호 끝자리로 가른다(`APPROVALS`). 상황판은 백업 심박을 하나만 보여 주므로
`FOMS_FIXTURE_BACKUP` 으로 고른다(`BACKUP_AGES`, 기본 now). 손님 이름 · 전화 · 주소는 모두 지어낸 것이다.
실행: python -m tools.qa.fixtures.operations --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
import importlib
import itertools
import os
from types import SimpleNamespace
from typing import Any

from tools.qa.fixtures import people, serve, there

LOGINS = people.LOGINS
ENV = {"FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local", "FOMS_BACKUP_HEARTBEAT_SECRET": "fixture-only"}
BACKUP_ENV = "FOMS_FIXTURE_BACKUP"
#: 심박을 받은 지 몇 시간 되었는지. none 은 심박이 한 번도 오지 않은 것이다.
BACKUP_AGES = {"none": None, "now": 0.5, "late": 40}


def approval_id(number: int) -> str:
    return f"00000000-0000-4000-8000-{number:012}"


#: 번호 → (상태, 남은 시간(분)). 1 · 2 는 PC 에서, 9 · 10 은 폰에서 승인해 볼 것, 3 은 기한이 지난 것이다.
APPROVALS = {
    1: ("PENDING", 10), 2: ("PENDING", 10), 3: ("PENDING", -1), 4: ("APPROVED", 10),
    5: ("RESERVED", 10), 6: ("CONSUMED", 10), 7: ("EXPIRED", -60), 8: ("REVOKED", 10),
    9: ("PENDING", 10), 10: ("PENDING", 10),
}


def _add_approvals(ctx: Any, now: datetime.datetime) -> None:
    from models import OpsApprovalRequest, SecurityPrincipalVersion

    db, admin = ctx.db_session, ctx.user
    if db.get(SecurityPrincipalVersion, admin.id) is None:
        db.add(SecurityPrincipalVersion(user_id=admin.id, version=1))
    for number, (state, minutes) in APPROVALS.items():
        done = state in ("APPROVED", "RESERVED", "CONSUMED")
        db.add(OpsApprovalRequest(
            id=approval_id(number), operation_type="LOCAL_TEST", state=state,
            scope_sha256=f"{number:08x}" + "a" * 56, artifact_sha256=None if number == 2 else f"{number:08x}" + "b" * 56,
            expected_version=None if number == 2 else number, expected_generation=0,
            nonce_hash=f"{number:064x}", operator_identity_hash="0" * 64,
            created_at=now, expires_at=now + datetime.timedelta(minutes=minutes),
            approved_by_user_id=admin.id if done else None, approved_principal_version=1 if done else None,
            approved_at=now if done else None,
        ))


def _add_backup(ctx: Any, now: datetime.datetime) -> None:
    from foms.services.backup_status import HEARTBEAT_SETTING_KEY
    from models import SystemSetting

    age = BACKUP_AGES[os.environ.get(BACKUP_ENV, "now")]
    if age is None:
        return
    received = (now - datetime.timedelta(hours=age)).isoformat(timespec="seconds")
    ctx.db_session.add(SystemSetting(setting_key=HEARTBEAT_SETTING_KEY, setting_value={
        "finished_at": f"{received}Z", "received_at": received, "key": "db/2026/12/fixture.dump.age",
        "size_bytes": 5_600_000, "sha256": "c" * 64, "toc_entries": 929,
    }))


#: 이름 → 맞춰 넣은 뒤 일부러 바꿀 주문 줄의 칸. 비어 있으면 맞는 주문이다.
ORDERS: dict[str, dict[str, Any]] = {
    "시험손님맞음": {},
    "시험손님단계": {"erp_stage_code": "DRAWING"},
    "시험손님방문": {"as_axis_status": "COMPLETED"},
    "시험손님금액": {"payment_amount": 111},
}


def _add_orders(ctx: Any) -> None:
    from foms.services.erp_sync_columns import sync_erp_flat_columns
    from models import Order

    for name, wrong in ORDERS.items():
        order = Order(
            received_date="2026-12-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
            product="붙박이장", status="MEASURE", is_erp_order=True, structured_data={"workflow": {"stage": "MEASURE"}},
        )
        ctx.db_session.add(order)
        ctx.db_session.flush()
        sync_erp_flat_columns(order, order.structured_data)
        for column, value in wrong.items():
            setattr(order, column, value)


def _add_workers(ctx: Any, now: datetime.datetime) -> None:
    """첫 워커는 멈췄고 나머지는 살아 있다. 표에 없는 이름의 워커도 하나 둔다."""
    from foms.services.sidefx_worker import WORKER_KINDS
    from models import SideEffectWorkerHeartbeat

    for index, kind in enumerate((*WORKER_KINDS, "UNKNOWN_KIND")):
        ctx.db_session.add(SideEffectWorkerHeartbeat(
            worker_kind=kind, last_heartbeat_at=now - datetime.timedelta(days=0 if index else 30), oldest_lag_seconds=index,
        ))


def _steady_stopwatch() -> None:
    """확인하는 데 걸린 시간(`elapsed_ms`)이 돌릴 때마다 달라지지 않게, 잴 때마다 0.25초씩 가는 시계를 준다."""
    import foms.api.ops_drift
    import foms.api.ops_worker_heartbeat

    new = "foms.areas.operations.routes.checks"
    newer = [importlib.import_module(new)] if there(new) else []
    for module in (foms.api.ops_drift, foms.api.ops_worker_heartbeat, *newer):
        ticks = itertools.count()
        module.time = SimpleNamespace(perf_counter=lambda ticks=ticks: next(ticks) * 0.25)


def seed(ctx: Any) -> None:
    """승인 요청 · 백업 심박 · 주문 · 워커를 넣는다."""
    from foms.services.datetime_kst import now_utc_naive

    people.finish(ctx)
    _steady_stopwatch()
    now = now_utc_naive()
    _add_approvals(ctx, now)
    _add_backup(ctx, now)
    _add_orders(ctx)
    _add_workers(ctx, now)
    ctx.db_session.commit()


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
