"""사장님 2026-12-14 '위아래 스크롤 안됨' — 폰 스크롤 멈춤 순간 기록(STUCK) 받기."""

import logging
from pathlib import Path

import pytest

from tests.domains.test_rum_ingest import RUM_URL, _valid_payload, rum_client  # noqa: F401
from tests.support.operations_paths import patch_target

ROOT = Path(__file__).resolve().parents[2]


def _stuck(**overrides):
    stuck = {"html": "foms-notice-open", "body": "erp-construction-mobile-v2", "hov": "hidden", "bov": "visible",
             "ov": ["div#foms-notice-popup.foms-notice-popup"], "under": "a.fld-week__day", "y": 0, "max": 800, "dy": -300}
    stuck.update(overrides)
    return _valid_payload(metric="STUCK", value=1500, viewport="411x806", mobile_v2=None, stuck=stuck)


def test_stuck_record_logged_but_not_aggregated(rum_client, caplog, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(*patch_target("record_metric"), lambda *a: calls.append(a) or False)
    with caplog.at_level(logging.INFO, logger="foms.rum"):
        resp = rum_client.post(RUM_URL, json=_stuck())
    assert resp.status_code == 200
    line = [r.getMessage() for r in caplog.records if r.name == "foms.rum"][-1]
    assert '"metric": "STUCK"' in line and '"html": "foms-notice-open"' in line and '"hov": "hidden"' in line
    assert calls == [("STUCK", 1500.0)]  # 집계 함수는 STUCK 을 화이트리스트 밖이라 버린다


@pytest.mark.parametrize("payload", [
    _valid_payload(metric="STUCK"),                    # stuck 묶음 없음
    _valid_payload(metric="LCP", stuck={}),           # 다른 지표에 stuck
    _stuck(html="<script>"),                          # 이상한 글자
    _stuck(hov="weird"),                              # overflow 값 아님
    _stuck(ov=["a"] * 6),                             # 창 이름 6개
    _stuck(y=1.5),                                    # 정수만
    _stuck(extra=1),                                  # 모르는 키
])
def test_bad_stuck_rejected(rum_client, payload):  # noqa: F811
    assert rum_client.post(RUM_URL, json=payload).status_code == 400


def test_probe_loaded_on_every_screen_and_reports_lock_state():
    tpl = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(encoding="utf-8")
    assert "js/foms/scroll-stuck-probe.js" in tpl
    js = (ROOT / "static/js/foms/scroll-stuck-probe.js").read_text(encoding="utf-8")
    assert "metric: 'STUCK'" in js and "SESSION_MAX = 3" in js
    assert "document.documentElement.className" in js and "document.body.className" in js
