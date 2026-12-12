"""시공 완료 준비 창 사진 칸 — [앨범](갤러리 · 동영상) + [찍기](카메라) 두 단추(사장님 2026-12-11 '협력사 사진 첨부처럼').

카메라만 열리던 까닭: 공용 photo-capture.js 가 accept 에 image 가 든 칸마다 capture 를 붙인다 — 앨범 칸은 data-foms-no-capture.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TPL = (ROOT / "templates/construction/partials/complete_gate_sheet.html").read_text(encoding="utf-8")
JS = (ROOT / "static/js/construction/foms-complete-gate.js").read_text(encoding="utf-8")
THUMBS_JS = (ROOT / "static/js/construction/foms-cgate-thumbs.js").read_text(encoding="utf-8")


def _inputs(kind: str) -> list[str]:
    return re.findall(r'<input type="file"[^>]*data-foms-cgate-input="%s"[^>]*>' % kind, TPL)


def test_사진_칸마다_앨범과_찍기_두_칸():
    for kind in ("after", "before"):
        album, camera = _inputs(kind)
        assert 'accept="image/*,video/*"' in album and "multiple" in album
        assert "data-foms-no-capture" in album and "capture=" not in album  # 대조: 앨범은 카메라로 돌지 않는다
        assert 'capture="environment"' in camera and "data-foms-no-capture" not in camera
    assert TPL.count("> 앨범") == 2 and TPL.count("> 찍기") == 2 and "사진 추가" not in TPL


def test_동영상은_저장소로_바로_올리고_미리보기는_video():
    assert "/api/upload/session" in JS and "/attachments/complete" in JS
    assert "createElement(opts.video ? 'video' : 'img')" in THUMBS_JS


def test_앨범은_카메라_캠코더_고르기_없이_사진_선택기로():
    """사장님 12-12: 안드로이드에서 [앨범]에 카메라 · 캠코더 고르기가 뜰 까닭이 없다 — 가짜 형식을 섞지 않는다."""
    assert "application/x-foms-gallery" not in JS and "ALBUM_ACCEPT_ANDROID" not in JS
    assert "application/x-foms-gallery" not in TPL
