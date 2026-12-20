# smoke-select: repo-guard
"""`tools/harness/feature_map.py` 계약: 기능 낱말 하나로 라우트 · 템플릿 · 시험이 한 장에 나온다(2026-12-06)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("feature_map", REPO_ROOT / "tools/harness/feature_map.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_shipment_map_covers_route_template_and_test() -> None:
    hits = {p.relative_to(REPO_ROOT).as_posix() for p in _load().find(["shipment"])}
    assert "foms/web/shipment/dashboard.py" in hits
    assert any(h.startswith("templates/shipment/") for h in hits)
    assert any(h.startswith("tests/") for h in hits)


def test_unknown_word_returns_exit_1(capsys) -> None:
    assert _load().main(["zz-no-such-feature-zz"]) == 1
    assert "0개 파일" in capsys.readouterr().out
