"""OPS-HEARTBEAT-02 계약: ``/api/foms/ops/worker-heartbeats`` (admin 전용 조회).

``worker-heartbeat-daily`` 워크플로가 매일 이 엔드포인트 하나만 본다. 잠글 것:

1. 미인증 **401**(JSON 계약 — 로그인 리다이렉트 금지)
2. 로그인했지만 ``role != ADMIN`` → **403**
3. ADMIN → 200 + 워크플로가 읽는 키 전부 존재
4. **양성/음성 대조군** — 살아 있는 하트비트는 ready, 예산을 넘긴 하트비트는 not-ready.
   양성만 보면 "언제나 ready" 인 판정도 통과한다.
5. 필수 kind 누락은 fail-closed, 등록부에 없는 kind 는 조용히 지나가지 않는다.

판정 규약은 ``foms/api/ops_worker_heartbeat.py`` 모듈 docstring 이 정본이고, 이 파일은 그
규약이 실제 응답으로 재현되는지만 본다.
"""

from __future__ import annotations

import datetime as dt
import types
from typing import Any

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services import sidefx_worker
from foms.services.sidefx_worker import (
    WORKER_KIND_DELIVERY,
    WORKER_KIND_EXPIRY_SCAN,
    WORKER_KIND_GEOCODE_SWEEP,
    WORKER_KIND_NAVER_ORDER_SYNC,
    WORKER_KIND_NIGHTLY_CRON,
    WORKER_KIND_RETENTION,
    WORKER_KINDS,
)
from models import User
from tests.support.operations_paths import summarize_heartbeats

HEARTBEAT_URL = "/api/foms/ops/worker-heartbeats"


def _obs(**heartbeats: Any) -> dict[str, Any]:
    """관측치 dict 를 만든다(kind → {age_seconds, interval_seconds})."""
    return {"heartbeats": dict(heartbeats), "oldest_pending_lag": None, "dead_count": 0}


def _healthy_outbox() -> dict[str, Any]:
    """outbox 3종과 밤 작업이 모두 신선한 관측치 조각(밤 작업은 어젯밤에 깨끗이 끝남)."""
    hb: dict[str, Any] = {k: {"age_seconds": 5, "oldest_lag_seconds": 1} for k in WORKER_KINDS}
    hb[WORKER_KIND_NIGHTLY_CRON] = _nightly()
    return hb


def _nightly(age: int = 3600, **meta: Any) -> dict[str, Any]:
    """밤 작업 관측치 한 줄. 기본은 1시간 전에 실패 없이 끝남."""
    payload = {"phase": "done", "failed_steps": [], "step_count": 7, "duration_seconds": 400}
    payload.update(meta)
    return {"age_seconds": age, "oldest_lag_seconds": None, "metadata": payload}


# --------------------------------------------------------------------------- #
# 1. 인가
# --------------------------------------------------------------------------- #
def test_unauthenticated_401(client):
    """미인증 요청은 401 JSON — 로그인 페이지로 리다이렉트하지 않는다."""
    resp = client.get(HEARTBEAT_URL)
    assert resp.status_code == 401
    assert resp.get_json()["success"] is False


def test_non_admin_403(app):
    """로그인했어도 ADMIN 이 아니면 403(운영 워커 상태는 전사 통계다)."""
    if not db_session.query(User).filter_by(username="hb_viewer").first():
        db_session.add(User(username="hb_viewer", password=generate_password_hash("pw"),
                            role="MEASURE", name="Viewer"))
        db_session.commit()
    client = app.test_client()
    client.post("/login", data={"username": "hb_viewer", "password": "pw"},
                follow_redirects=True)

    resp = client.get(HEARTBEAT_URL)
    assert resp.status_code == 403
    assert resp.get_json()["success"] is False


# --------------------------------------------------------------------------- #
# 2. 응답 계약
# --------------------------------------------------------------------------- #
def test_admin_returns_required_keys(auth_client):
    """ADMIN 200 + 워크플로·조회 도구가 읽는 키가 전부 있다."""
    resp = auth_client.get(HEARTBEAT_URL)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["success"] is True
    data = body["data"]
    for key in ("kinds", "not_ready", "not_ready_count", "unknown_kinds", "elapsed_ms"):
        assert key in data, key


def test_missing_outbox_kind_is_not_ready(auth_client):
    """하트비트 표가 비어 있으면 outbox 3종이 전부 not-ready 다(fail-closed).

    소비 프로세스가 안 도는 상태를 초록으로 보면 이 배선은 존재 이유가 없다.
    """
    resp = auth_client.get(HEARTBEAT_URL)
    data = resp.get_json()["data"]
    for kind in WORKER_KINDS:
        entry = data["kinds"][kind]
        assert entry["required"] is True
        assert entry["ready"] is False and entry["reason"] == "missing"
    assert set(WORKER_KINDS) <= set(data["not_ready"])


# --------------------------------------------------------------------------- #
# 3. 판정 규약 (순수 함수 — 양성/음성 대조군)
# --------------------------------------------------------------------------- #
def test_fresh_heartbeats_are_ready():
    """양성 대조군 — 전부 신선하면 not_ready 가 비어 있다."""
    summary = summarize_heartbeats(_obs(**_healthy_outbox()))
    assert summary["not_ready"] == []
    assert summary["not_ready_count"] == 0


def test_stale_heartbeat_is_caught():
    """음성 대조군 — 예산을 넘긴 kind 하나가 정확히 잡힌다."""
    hb = _healthy_outbox()
    hb[WORKER_KIND_DELIVERY] = {"age_seconds": 999, "oldest_lag_seconds": 1}
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["not_ready"] == [WORKER_KIND_DELIVERY]
    assert summary["kinds"][WORKER_KIND_DELIVERY]["reason"] == "stale"


def test_observed_optional_kind_is_judged():
    """표에 있는 loop kind 는 필수가 아니어도 신선도를 본다."""
    hb = _healthy_outbox()
    hb[WORKER_KIND_GEOCODE_SWEEP] = {"age_seconds": 9999, "interval_seconds": 60}
    summary = summarize_heartbeats(_obs(**hb))
    assert WORKER_KIND_GEOCODE_SWEEP in summary["not_ready"]
    assert summary["kinds"][WORKER_KIND_GEOCODE_SWEEP]["required"] is False


def test_absent_optional_kind_is_not_judged():
    """음성 대조군 — 표에 없는 선택 kind 는 판정 대상이 아니다.

    스테이징처럼 그 루프를 안 켠 환경에서 매일 빨간불이 되면, 오늘 걷어낸 그 문제
    (빨간불이 일상이 되어 아무도 안 본다)가 그대로 되살아난다.
    """
    summary = summarize_heartbeats(_obs(**_healthy_outbox()))
    assert WORKER_KIND_GEOCODE_SWEEP not in summary["kinds"]


def test_declared_interval_widens_the_budget():
    """루프가 신고한 간격이 예산을 넓힌다 — env 로 간격을 바꿔도 오판하지 않는다."""
    hb = _healthy_outbox()
    hb[WORKER_KIND_NAVER_ORDER_SYNC] = {"age_seconds": 2000, "interval_seconds": 1800}
    summary = summarize_heartbeats(_obs(**hb))
    entry = summary["kinds"][WORKER_KIND_NAVER_ORDER_SYNC]
    assert entry["ready"] is True and entry["limit_seconds"] == 5400


def test_unknown_kind_is_reported_not_swallowed():
    """등록부에 없는 kind 는 판정 불가라고 말한다 — 조용히 지나가면 안 읽는 것과 같다."""
    hb = _healthy_outbox()
    hb["SOME_NEW_LOOP"] = {"age_seconds": 5}
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["unknown_kinds"] == ["SOME_NEW_LOOP"]
    assert "SOME_NEW_LOOP" not in summary["kinds"]


def test_expiry_and_retention_are_required_too():
    """필수 kind 는 delivery 하나가 아니다 — 세 개 전부가 fail-closed 대상이다."""
    hb = {WORKER_KIND_DELIVERY: {"age_seconds": 5, "oldest_lag_seconds": 1},
          WORKER_KIND_NIGHTLY_CRON: _nightly()}
    summary = summarize_heartbeats(_obs(**hb))
    assert set(summary["not_ready"]) == {WORKER_KIND_EXPIRY_SCAN, WORKER_KIND_RETENTION}


# --------------------------------------------------------------------------- #
# 4. 결론은 CLI 와 같은 네 축이다 (2026-09-09 — 반쪽 판정 종결)
#
# 이 조회는 하트비트 유무·신선도 두 축만 봤다. 그래서 소비 프로세스는 살아 있는데 잡이
# 밀리거나 DEAD 로 쌓이는 상태(운영 DEAD 1,344건이 실재했다)에서 CLI 는 not-ready 인데
# 매일 자동 점검은 "전부 신선" 이라 말할 수 있었다.
# --------------------------------------------------------------------------- #
def test_dead_jobs_make_the_verdict_not_ready_even_when_every_heartbeat_is_fresh():
    """DEAD 가 쌓이면 결론이 not-ready 다 — 하트비트 표는 여전히 전부 초록이다."""
    obs = _obs(**_healthy_outbox())
    obs["dead_count"] = 3
    summary = summarize_heartbeats(obs)

    assert summary["not_ready"] == [], "하트비트 축은 멀쩡하다(이 축만 보면 초록이었다)"
    assert summary["ready"] is False, "DEAD 3건인데 준비됐다고 말했다"
    assert summary["dead_count"] == 3
    assert any(f["check"] == "dead_count" for f in summary["failures"])


def test_a_backed_up_queue_makes_the_verdict_not_ready():
    """가장 오래 밀린 잡이 한도를 넘으면 not-ready — 큐가 돈다는 말과 다르다."""
    obs = _obs(**_healthy_outbox())
    obs["oldest_pending_lag"] = 600
    summary = summarize_heartbeats(obs)

    assert summary["not_ready"] == []
    assert summary["ready"] is False, "10분 밀린 큐를 준비됐다고 말했다"
    assert summary["oldest_pending_lag"] == 600


def test_a_stalled_expiry_scan_makes_the_verdict_not_ready():
    """scan lag 축도 결론에 들어온다(하트비트는 신선한데 스캔만 멎은 상태)."""
    hb = _healthy_outbox()
    hb[WORKER_KIND_EXPIRY_SCAN] = {"age_seconds": 5, "oldest_lag_seconds": 99999}
    summary = summarize_heartbeats(_obs(**hb))

    assert summary["not_ready"] == []
    assert summary["ready"] is False, "만료 스캔이 멎었는데 준비됐다고 말했다"


def test_a_clean_system_is_ready():
    """양성 대조군 — 네 축이 모두 깨끗하면 준비됐다고 말한다(항상 빨간불이면 아무도 안 본다)."""
    summary = summarize_heartbeats(_obs(**_healthy_outbox()))

    assert summary["ready"] is True
    assert summary["failures"] == []
    assert summary["dead_count"] == 0


def test_an_unjudgeable_kind_blocks_the_verdict():
    """등록부에 없는 kind 가 있으면 결론도 준비 안 됨이다 — 판정 불가는 초록이 아니다."""
    hb = _healthy_outbox()
    hb["SOME_NEW_LOOP"] = {"age_seconds": 5}
    summary = summarize_heartbeats(_obs(**hb))

    assert summary["unknown_kinds"] == ["SOME_NEW_LOOP"]
    assert summary["ready"] is False, "판정할 수 없는 신호를 초록으로 넘겼다"


# --------------------------------------------------------------------------- #
# 5. 밤 작업 축 (설계서 2026-12-21 1.6)
# --------------------------------------------------------------------------- #
def _without_nightly() -> dict[str, Any]:
    hb = _healthy_outbox()
    del hb[WORKER_KIND_NIGHTLY_CRON]
    return hb


def test_nightly_missing_row_is_not_ready():
    """밤 작업 행이 없으면 not-ready — 안 돈 날을 잡는다."""
    summary = summarize_heartbeats(_obs(**_without_nightly()))
    assert summary["ready"] is False
    assert WORKER_KIND_NIGHTLY_CRON in summary["not_ready"]
    assert any(f["kind"] == WORKER_KIND_NIGHTLY_CRON for f in summary["failures"])


def test_nightly_silent_over_25_hours_is_not_ready():
    hb = _healthy_outbox()
    hb[WORKER_KIND_NIGHTLY_CRON] = _nightly(age=25 * 3600 + 1)
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["ready"] is False
    assert summary["kinds"][WORKER_KIND_NIGHTLY_CRON]["reason"] == "stale"
    assert any(f["check"] == "heartbeat_fresh" and f["kind"] == WORKER_KIND_NIGHTLY_CRON
               for f in summary["failures"])


def test_nightly_failed_step_is_not_ready_and_named():
    hb = _healthy_outbox()
    hb[WORKER_KIND_NIGHTLY_CRON] = _nightly(failed_steps=["purge_cs_edit_photos"])
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["ready"] is False
    assert WORKER_KIND_NIGHTLY_CRON in summary["not_ready"]
    assert any("purge_cs_edit_photos" in str(f["detail"]) for f in summary["failures"])


def test_nightly_running_over_90_minutes_is_not_ready():
    hb = _healthy_outbox()
    hb[WORKER_KIND_NIGHTLY_CRON] = _nightly(age=90 * 60 + 1, phase="running",
                                            duration_seconds=None)
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["ready"] is False
    assert any(f["check"] == "nightly_running_too_long" for f in summary["failures"])


def test_nightly_running_under_90_minutes_is_still_ready():
    """음성 대조군 — 돌기 시작한 지 얼마 안 됐으면 빨갛지 않다."""
    hb = _healthy_outbox()
    hb[WORKER_KIND_NIGHTLY_CRON] = _nightly(age=600, phase="running", duration_seconds=None)
    summary = summarize_heartbeats(_obs(**hb))
    assert summary["ready"] is True
    assert summary["failures"] == []


def test_nightly_clean_run_is_ready():
    """정상 대조군 — 어젯밤 깨끗이 끝났으면 ready."""
    summary = summarize_heartbeats(_obs(**_healthy_outbox()))
    assert summary["ready"] is True
    assert summary["kinds"][WORKER_KIND_NIGHTLY_CRON]["failed_steps"] == []


# --------------------------------------------------------------------------- #
# 6. 밤 작업 신선도는 시작 시각(started_at)부터 잰다
#
# 끝(done) 하트비트를 쓴 시각으로 재면, 전날 50분 넘게 걸린 작업이 오늘 안 돌아도 03:50 점검
# (UTC 18:50)에 90000초 안이라 초록으로 나왔다.
# --------------------------------------------------------------------------- #
_CHECK_AT = dt.datetime(2026, 12, 21, 18, 50)  # 점검 시각(UTC naive)


def _observe_nightly(monkeypatch, *, last_heartbeat_at, metadata):
    """DB 없이 collect_readiness_observations 를 돌려 밤 작업 한 줄을 판정한다."""
    row = types.SimpleNamespace(worker_kind=WORKER_KIND_NIGHTLY_CRON, last_heartbeat_at=last_heartbeat_at,
                                oldest_lag_seconds=None, metadata_json=metadata)

    class _Session:
        def query(self, *_a):
            return types.SimpleNamespace(all=lambda: [row])

    monkeypatch.setattr(sidefx_worker, "oldest_pending_lag_seconds", lambda *_a, **_k: None)
    monkeypatch.setattr(sidefx_worker, "dead_count", lambda *_a, **_k: 0)
    obs = sidefx_worker.collect_readiness_observations(_Session(), now=_CHECK_AT)
    return summarize_heartbeats(obs)["kinds"][WORKER_KIND_NIGHTLY_CRON], obs


def _payload(started_at):
    payload = {"phase": "done", "failed_steps": [], "step_count": 7, "duration_seconds": 3600}
    if started_at is not None:
        payload["started_at"] = started_at
    return payload


def test_nightly_took_60_minutes_yesterday_and_did_not_run_today_is_red(monkeypatch):
    """전날 02:00 KST 에 시작해 60분 걸려 끝났고 오늘은 안 돌았다 — 점검 시각에 빨강이어야 한다."""
    started = dt.datetime(2026, 12, 20, 17, 0)
    done = started + dt.timedelta(minutes=60)
    entry, _ = _observe_nightly(monkeypatch, last_heartbeat_at=done,
                                metadata=_payload(started.replace(tzinfo=dt.timezone.utc).isoformat()))
    assert entry["age_seconds"] == 25 * 3600 + 50 * 60
    assert entry["ready"] is False and entry["reason"] == "stale"


def test_same_row_without_started_at_still_judged_from_last_heartbeat(monkeypatch):
    """대조군 — started_at 이 없는 옛 행은 예전대로 끝 하트비트부터 잰다(지금까지의 동작 그대로)."""
    done = dt.datetime(2026, 12, 20, 18, 0)
    entry, _ = _observe_nightly(monkeypatch, last_heartbeat_at=done, metadata=_payload(None))
    assert entry["age_seconds"] == 24 * 3600 + 50 * 60
    assert entry["ready"] is True


def test_nightly_that_ran_today_is_green_with_started_at(monkeypatch):
    """음성 대조군 — 오늘 02:00 KST 에 시작해 끝났으면 started_at 이 있어도 초록이다."""
    started = dt.datetime(2026, 12, 21, 17, 0)
    entry, _ = _observe_nightly(monkeypatch, last_heartbeat_at=started + dt.timedelta(minutes=30),
                                metadata=_payload(started.isoformat() + "Z"))
    assert entry["age_seconds"] == 1 * 3600 + 50 * 60
    assert entry["ready"] is True


def test_nightly_unparseable_or_later_started_at_falls_back_to_last_heartbeat(monkeypatch):
    done = dt.datetime(2026, 12, 21, 18, 0)
    for bad in ("not-a-date", 12345, "2026-12-21T19:00:00+00:00"):
        entry, _ = _observe_nightly(monkeypatch, last_heartbeat_at=done, metadata=_payload(bad))
        assert entry["age_seconds"] == 50 * 60


def test_started_at_is_only_used_for_the_nightly_kind():
    done = dt.datetime(2026, 12, 21, 18, 0)
    meta = {"started_at": "2026-12-01T00:00:00+00:00"}
    assert sidefx_worker.heartbeat_age_seconds(WORKER_KIND_DELIVERY, done, meta, _CHECK_AT) == 50 * 60
