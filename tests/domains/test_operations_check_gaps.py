"""운영 점검: 주문 자료 점검과 워커 심박의 끝값 · 빈 값 · 순서를 옛것과 새것에 똑같이 확인한다."""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

import foms.api.ops_drift as old_drift
import foms.api.ops_worker_heartbeat as old_heartbeat
import foms.areas.operations.service.backup as new_backup
import foms.areas.operations.service.drift as new_drift
import foms.areas.operations.service.worker_heartbeats as new_heartbeat
import foms.services.backup_status as old_backup
from foms.core.clock import now_utc_naive
from foms.services.orders.erp_flat_audit import AMBIGUOUS, SAFE, AuditReport, FlatColumnAudit
from foms.services.sidefx_worker import (
    NIGHTLY_PHASE_RUNNING,
    NIGHTLY_RUNNING_LIMIT_SECONDS,
    WORKER_KIND_NIGHTLY_CRON,
    WORKER_KIND_SPECS,
    WORKER_KINDS,
    ReadinessThresholds,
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
    assert answer["samples"][0] == {
        "order_id": 0, "classification": SAFE, "drift_columns": ["status"], "reason": None}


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


NIGHTLY_VALUES = [
    None,
    {"age_seconds": 10},
    {"age_seconds": 0.5, "metadata": None},
    {"age_seconds": 10, "interval_seconds": 60, "metadata": {
        "phase": "done", "failed_steps": [], "step_count": 7, "duration_seconds": 31}},
    {"age_seconds": 10, "metadata": {"failed_steps": ["정리", 3]}},
    {"age_seconds": NIGHTLY_RUNNING_LIMIT_SECONDS, "metadata": {"phase": NIGHTLY_PHASE_RUNNING}},
    {"age_seconds": 0, "metadata": {"phase": NIGHTLY_PHASE_RUNNING}},
    {"age_seconds": 10_000_000, "metadata": {"failed_steps": ["정리"], "phase": NIGHTLY_PHASE_RUNNING}},
]


@pytest.mark.parametrize("nightly_value", NIGHTLY_VALUES)
@pytest.mark.parametrize("ages", ["제때", "한계 바로 앞", "한계", "없음"])
@pytest.mark.parametrize("own_limits", [False, True])
def test_the_whole_heartbeat_answer_is_the_same_as_the_old_one(nightly_value, ages, own_limits):
    """워커마다 심박이 제때 온 때 · 한계에 걸린 때 · 없는 때에 대답 전체가 옛것과 같다."""
    limits = ReadinessThresholds(max_dead=5) if own_limits else ReadinessThresholds()
    heartbeats = {}
    for kind in WORKER_KIND_SPECS:
        limit = limits.heartbeat_age_limit(kind, 60)
        age = {"제때": 1, "한계 바로 앞": limit - 1, "한계": limit}.get(ages)
        if age is not None:
            heartbeats[kind] = {"age_seconds": age, "interval_seconds": 60, "oldest_lag_seconds": 1}
    heartbeats.pop(WORKER_KIND_NIGHTLY_CRON, None)
    if nightly_value is not None:
        heartbeats[WORKER_KIND_NIGHTLY_CRON] = nightly_value
    seen = {"heartbeats": heartbeats, "oldest_pending_lag": 3, "dead_count": 2}
    given = (seen, limits) if own_limits else (seen,)

    old, new = (module.summarize_heartbeats(*given) for module in (old_heartbeat, new_heartbeat))

    assert new == old
    assert list(new["kinds"]) == list(old["kinds"])
    assert new["not_ready"] == sorted(new["not_ready"])


NOW = datetime.datetime(2026, 1, 10, 12)


@pytest.mark.parametrize("heartbeat", [
    None,
    {},
    {"received_at": "2026-01-10T11:00:00"},
    {"received_at": "2026-01-10T11:00:00+09:00"},
    {"received_at": "2026-01-10T11:00:00", "finished_at": "2026-01-01T00:00:00"},
    {"finished_at": "2026-01-10T10:00:00", "size": 3},
    {"received_at": "읽지 못하는 글", "finished_at": "2026-01-10T10:00:00"},
    {"received_at": 20260110, "finished_at": ""},
    {"received_at": "2026-01-09T06:00:00"},
    {"received_at": "2026-01-09T05:59:59"},
    {"received_at": "2026-01-09T05:00:00"},
])
def test_the_whole_backup_answer_is_the_same_as_the_old_one(heartbeat):
    old, new = (module.evaluate_backup_status(heartbeat, now=NOW) for module in (old_backup, new_backup))
    assert new == old


def test_backup_is_judged_at_this_moment_when_no_time_is_given():
    answer = new_backup.evaluate_backup_status({"received_at": now_utc_naive().isoformat()})
    assert answer["state"] == "ok" and abs(answer["age_hours"]) < 1


@pytest.mark.parametrize(("saved", "read"), [({"finished_at": "가"}, {"finished_at": "가"}), ("글자", None), (None, None)])
def test_only_a_backup_record_shaped_as_an_object_is_read(monkeypatch, saved, read):
    monkeypatch.setattr(new_backup, "saved_setting", lambda session, key: SimpleNamespace(value=saved))
    assert new_backup.load_heartbeat(None) == read
