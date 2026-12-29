"""시공 완료 준비 창 — 사진 여러 장을 한꺼번에 골라도 모두 올라간다(2026-12-16 사장님 '여러 장 고르면 안 올라간다').

예전에는 고른 사진을 전부 동시에 15초 쓰기 길(fomsMutationFetch → /attachments)로 보냈다. 대역폭을 나눠 쓰니
뒤쪽 사진이 15초를 넘겨 '요청 시간이 초과되었습니다'로 사라졌다(운영: 6장 중 6장 미등록 · 7장 중 1장 미등록).
이제 공용 올리기(fomsUploadOrderAttachmentsBatch — 한 장씩 줄이고, 몇 장씩만, 긴 제한 시간)로 올리고
올린 결과마다 차례로 증빙에 등록한다. JS 흐름은 Node 가짜 DOM 에서 돌린다
(``tests/support/complete_gate_multi_upload_node_checks.js``).
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATE_JS = (ROOT / "static/js/construction/foms-complete-gate.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    body = GATE_JS.split(f"function {name}(", 1)[1]
    return body[: body.index("\n  }\n")]


def test_사진은_공용_올리기로_보내고_15초_쓰기_길을_쓰지_않는다() -> None:
    fn = _fn("handlePhotoUpload")
    assert "window.fomsUploadOrderAttachmentsBatch" in fn
    assert "category: 'construction'" in fn
    assert "uploadAttachment(" not in fn and "uploadMedia(" not in fn
    # 사진 길 전체에서 파일을 mutationFetch 로 보내는 곳이 없어야 한다(서명 한 장 · 증빙 · 완료만 남는다).
    assert "function uploadMedia" not in GATE_JS and "function uploadDirect" not in GATE_JS
    change = GATE_JS.split("document.addEventListener('change'", 1)[1].split("});", 1)[0]
    assert "forEach" not in change, "고른 사진을 한 장씩 따로 동시에 올리지 않는다"
    assert "handlePhotoUpload(sheet, kind, files, " in change


def test_공용_올리기_스크립트가_시공_화면마다_실린다() -> None:
    scripts = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(encoding="utf-8")
    layout = (ROOT / "templates/construction/layout.html").read_text(encoding="utf-8")
    assert "js/runtime/upload-progress.js" in scripts
    assert "partials/shared/layout_scripts.html" in layout


def test_여러_장_고르기_흐름_node() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not on PATH")
    proc = subprocess.run([node, str(ROOT / "tests/support/complete_gate_multi_upload_node_checks.js")],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
