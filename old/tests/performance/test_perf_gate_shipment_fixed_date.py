"""성능 게이트가 출고 화면의 바이트만 고정 날짜로 재는 계약 — 네트워크 없는 단위 테스트.

설계서 docs/specs/2026-12-22-perf-gate-shipment-fixed-date_SPEC.md
"""
from __future__ import annotations

import pytest

from tools.perf import staging_perf_gate as gate

BUDGET_KEY = "/erp/shipment?view=fragment"
FIXED_URL = gate.SHIPMENT_FIXED_PATH
ROW = b'<tr id="shipment-row-4025"></tr>'


class _Resp:
    status_code = 200

    def __init__(self, url: str, body: bytes) -> None:
        self.url, self.content, self.text = url, body, body.decode()
        dur = 999 if "date=" + gate.SHIPMENT_FIXED_DATE in url else 10
        self.headers = {"Content-Length": str(len(body)), "ETag": '"x"', "Server-Timing": f"app;dur={dur}"}


@pytest.fixture
def fake_staging(monkeypatch):
    """가짜 스테이징 — 고정 날짜만 ``body`` · ``status`` 를 따르고 느리다(dur 999). 오늘 출고는 주문이 많은 날이다."""
    state = {"urls": [], "body": ROW, "status": 200}

    def _get(session, url, headers):
        state["urls"].append(url)
        fixed = url.endswith(FIXED_URL)
        resp = _Resp(url, state["body"] if fixed else ROW * 2000 if url.endswith(BUDGET_KEY) else b"x")
        if fixed:
            resp.status_code = state["status"]
        if "If-None-Match" in headers:
            resp.status_code = 304
        return resp

    monkeypatch.setattr(gate, "_get_with_retry", _get)
    monkeypatch.setattr(gate, "fetch_session_cookie", lambda *a: ("session=x", None))
    monkeypatch.setattr(gate, "measure_healthz_base", lambda *a, **k: 0)
    monkeypatch.setattr(gate, "measure_cpu_calib", lambda *a, **k: None)
    monkeypatch.setattr(gate.time, "sleep", lambda s: None)
    return state


def _assert_only_shipment_is_pinned(urls: list[str]) -> None:
    paths = {u.removeprefix("http://s") for u in urls}
    assert set(gate.FRAGMENT_PATHS) <= paths  # 속도 · 304 는 모든 화면을 원래 주소로 잰다
    assert paths - set(gate.FRAGMENT_PATHS) == {FIXED_URL}


def test_budget_key_is_a_measured_path():
    assert gate.SHIPMENT_FRAGMENT_PATH == BUDGET_KEY
    assert BUDGET_KEY in gate.FRAGMENT_PATHS


def test_gate_coarse_and_seed_all_use_the_fixed_date(fake_staging):
    budgets = gate.load_budgets()
    result = gate.run_gate("http://s", "u", "p", budgets)
    _assert_only_shipment_is_pinned(fake_staging["urls"])
    row = next(r for r in result["rows"] if r["path"] == BUDGET_KEY)
    assert row["budget_bytes"] == budgets["paths"][BUDGET_KEY]["body_bytes_max"]
    assert row["median_wire_bytes"] == len(ROW)  # 바이트 = 고정 날짜(오늘 출고는 6만 바이트가 넘는다)
    assert row["min_server_ms"] == 10  # 속도 = 오늘 화면(고정 날짜는 999)
    assert result["ok"] is True

    fake_staging["urls"].clear()
    coarse = gate.run_coarse_pass("http://s", "session=x", budgets)
    _assert_only_shipment_is_pinned(fake_staging["urls"])
    assert next(r for r in coarse if r["path"] == BUDGET_KEY)["wire_bytes"] == len(ROW)

    fake_staging["urls"].clear()
    seeded = gate.run_seed("http://s", "u", "p", budgets)
    _assert_only_shipment_is_pinned(fake_staging["urls"])
    assert BUDGET_KEY in seeded["paths"] and BUDGET_KEY in seeded["coarse_paths"]
    assert FIXED_URL not in seeded["paths"]


def test_empty_fixed_date_warns_without_failing(fake_staging):
    budgets = gate.load_budgets()
    assert gate.run_gate("http://s", "u", "p", budgets)["warnings"] == []

    fake_staging["body"] = b"<table></table>"
    result = gate.run_gate("http://s", "u", "p", budgets)
    assert len(result["warnings"]) == 1 and gate.SHIPMENT_FIXED_DATE in result["warnings"][0]
    assert result["ok"] is True


def test_invalid_fixed_date_response_is_not_passed(fake_staging):
    fake_staging["status"] = 500
    result = gate.run_gate("http://s", "u", "p", gate.load_budgets())
    assert [r["path"] for r in result["rows"] if not r["passed"]] == [BUDGET_KEY]
    assert result["warnings"] == []
