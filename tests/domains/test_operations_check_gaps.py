"""운영 점검: 주문 자료 점검과 워커 심박의 끝값 · 빈 값 · 순서를 옛것과 새것에 똑같이 확인한다."""
from __future__ import annotations

import datetime

import pytest

import foms.api.ops_drift as old_drift
import foms.api.ops_worker_heartbeat as old_heartbeat
import foms.areas.operations.service.backup as new_backup
import foms.areas.operations.service.drift as new_drift
import foms.areas.operations.service.worker_heartbeats as new_heartbeat
import foms.services.backup_status as old_backup
from foms.services.orders.erp_flat_audit import AMBIGUOUS, SAFE, AuditReport, FlatColumnAudit
from foms.services.sidefx_worker import (
    NIGHTLY_PHASE_RUNNING,
    NIGHTLY_RUNNING_LIMIT_SECONDS,
    WORKER_KIND_NIGHTLY_CRON,
    WORKER_KINDS,
)

FLAT = pytest.mark.parametrize(
    ("module", "summary"), [(old_drift, "_erp_flat_summary"), (new_drift, "erp_flat_summary")], ids=["옛것", "새것"])
HEARTBEATS = pytest.mark.parametrize("module", [old_heartbeat, new_heartbeat], ids=["옛것", "새것"])


def flat_answer(monkeypatch, module, summary, safe=0, reasons=()):
    """바로 고칠 주문 `safe` 건과, 까닭이 `reasons` 인 주문들이 있을 때의 요약."""
    report = AuditReport(total=safe + len(reasons))
    report.safe_audits = [FlatColumnAudit(n, SAFE, ("status",)) for n in range(safe)]
    report.ambiguous_audits = [FlatColumnAudit(100 + n, AMBIGUOUS, (), reason) for n, reason in enumerate(reasons)]
    report.counts.update({SAFE: safe, AMBIGUOUS: len(reasons)})
    monkeypatch.setattr(module, "audit_orders", lambda session: report)
    return getattr(module, summary)(None)


@FLAT
def test_only_twenty_orders_are_shown_and_fixable_ones_come_first(monkeypatch, module, summary):
    answer = flat_answer(monkeypatch, module, summary, safe=18, reasons=["MALFORMED"] * 5)
    assert [one["order_id"] for one in answer["samples"]] == [*range(18), 100, 101]
    assert answer["drift"] == 23


@FLAT
def test_reasons_are_counted_in_name_order_and_a_missing_one_is_named(monkeypatch, module, summary):
    answer = flat_answer(monkeypatch, module, summary, reasons=["PAYMENT_DRIFT", None, "MALFORMED", "PAYMENT_DRIFT"])
    assert list(answer["ambiguous_reasons"].items()) == [("MALFORMED", 1), ("PAYMENT_DRIFT", 2), ("UNKNOWN", 1)]


def nightly(**more) -> dict:
    return {"heartbeats": {WORKER_KIND_NIGHTLY_CRON: {"age_seconds": 10, **more}}}


def checks(answer: dict) -> list[str]:
    return [one["check"] for one in answer["failures"] if one["check"].startswith("nightly_")]


@HEARTBEATS
@pytest.mark.parametrize(("age", "too_long"), [
    (NIGHTLY_RUNNING_LIMIT_SECONDS - 1, False), (NIGHTLY_RUNNING_LIMIT_SECONDS, True),
    (NIGHTLY_RUNNING_LIMIT_SECONDS - 0.5, False),
])
def test_nightly_work_is_late_from_the_exact_limit(module, age, too_long):
    answer = module.summarize_heartbeats(nightly(age_seconds=age, metadata={"phase": NIGHTLY_PHASE_RUNNING}))
    assert ("nightly_running_too_long" in checks(answer)) is too_long
    assert answer["kinds"][WORKER_KIND_NIGHTLY_CRON]["age_seconds"] == int(age)


@HEARTBEATS
def test_empty_heartbeat_values_are_read_as_nothing(module):
    """덧붙인 값 · 실패한 단계 · 죽은 일의 수가 비어 있어도 멈추지 않는다."""
    answer = module.summarize_heartbeats(nightly(age_seconds=0, metadata=None))
    judged = answer["kinds"][WORKER_KIND_NIGHTLY_CRON]
    assert (judged["age_seconds"], judged["ready"], judged["failed_steps"]) == (0, True, [])
    assert checks(answer) == [] and answer["dead_count"] == 0
    assert checks(module.summarize_heartbeats(nightly(metadata={"failed_steps": None}))) == []


@HEARTBEATS
def test_without_any_heartbeat_every_kind_is_missing_in_name_order(module):
    answer = module.summarize_heartbeats({"heartbeats": {}})
    assert answer["not_ready"] == sorted({*WORKER_KINDS, WORKER_KIND_NIGHTLY_CRON})


@HEARTBEATS
def test_unknown_kinds_are_listed_in_name_order(module):
    answer = module.summarize_heartbeats({"heartbeats": {name: {"age_seconds": 1} for name in ("다", "가", "나")}})
    assert answer["unknown_kinds"] == ["가", "나", "다"]


@HEARTBEATS
def test_dead_count_is_answered_as_a_whole_number(module):
    answer = module.summarize_heartbeats({"heartbeats": {}, "dead_count": 2.0})
    assert type(answer["dead_count"]) is int


@pytest.mark.parametrize("module", [old_backup, new_backup], ids=["옛것", "새것"])
def test_backup_time_with_a_trailing_z_is_read_as_it_is_written(module):
    now = datetime.datetime(2026, 1, 10, 12)
    answer = module.evaluate_backup_status({"received_at": "2026-01-10T11:00:00Z"}, now=now)
    assert answer["age_hours"] == 1
