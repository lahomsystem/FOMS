"""펜 녹화 띠(12-20) 웹 쪽 — 설계서 docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md 4번 · 약속."""
from __future__ import annotations

import re
from pathlib import Path

from tests.support.asset_urls import asset_url_call

ROOT = Path(__file__).resolve().parents[2]
TPL = (ROOT / "templates/production/partials/home_parts_overlays.html").read_text(encoding="utf-8")
JS = ROOT / "static" / "js" / "production"
REC = (JS / "foms-production-pen-rec.js").read_text(encoding="utf-8")
NATIVE = (JS / "foms-production-pen-native.js").read_text(encoding="utf-8")
CSS = (ROOT / "static/css/contexts/production/pen-record.css").read_text(encoding="utf-8")


def test_녹화_JS_는_기록_쓰기_단추_옆에서_받는다():
    assert asset_url_call("js/production/foms-production-pen-rec.js") in TPL and "data-pp-pen-rec=" in TPL
    assert asset_url_call("js/production/foms-production-pen-native.js") in TPL


def test_다리는_rec_글과_ready_의_rec_를_넘기고_300줄_안이다() -> None:
    assert "m.t === 'rec'" in NATIVE and "m.rec" in NATIVE and "FomsPenRec" in NATIVE and "R.recv(m, post)" in NATIVE
    assert len(NATIVE.splitlines()) < 300


def test_띠_글과_다리_약속_글이_있다() -> None:
    for text in ("펜 녹화", "펜 녹화 중", "다음", "멈춤", "보내는 중 ", "다 보냈어요", "못 보냈어요", "다시 보내기",
                 "손날을 완전히 붙이고 가로줄 10줄", "손날을 떼고 짧고 빠르게 10번", "가구 도면"):
        assert text in REC, text
    for frag in ("op: 'start'", "max_s: 120", "op: 'step'", "op: 'stop'", "op: 'pull'", "op: 'drop'", "/api/production/pen-rec/state", "'/api/production/pen-rec'", "dev: 'tablet'", "TRIES = 3"):
        assert frag in REC, frag
    assert "m.rec === 1" in REC  # 상태 응답은 success 를 확인한다
    assert "d.success" in REC


def test_녹화_JS_는_ES5_인라인_스타일_없음_띠_꼴은_CSS_에() -> None:
    assert not re.search(r"\b(const|let)\s|=>|innerHTML|style=\"|\.style\.|jQuery|\$\(", REC)
    for cls in (".pp-rec ", ".pp-rec__badge", ".pp-rec__step", ".pp-rec__sec", ".pp-rec__msg"):
        assert cls in CSS, cls
    for m in re.finditer(r"font-size:\s*([^;]+);", CSS[CSS.index("펜 녹화 띠"):]):
        assert "var(--foms-fs, 1)" in m.group(1), m.group(1)
