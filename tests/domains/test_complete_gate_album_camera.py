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


def test_사진_칸마다_앨범_갤러리_찍기():
    for kind in ("after", "before"):
        album, gallery, camera = _inputs(kind)
        assert 'accept="image/*,video/*"' in album and "multiple" in album
        assert "data-foms-no-capture" in album and "capture=" not in album  # 대조: 앨범은 카메라로 돌지 않는다
        assert 'accept="image/*,video/*,application/x-foms-gallery"' in gallery and "multiple" in gallery
        assert "data-foms-no-capture" in gallery and "capture=" not in gallery
        assert 'capture="environment"' in camera and "data-foms-no-capture" not in camera
    assert TPL.count("> 앨범") == 2 and TPL.count("> 갤러리") == 2 and TPL.count("> 찍기") == 2
    assert "사진 추가" not in TPL


def test_동영상은_저장소로_바로_올리고_미리보기는_video():
    assert "/api/upload/session" in JS and "/attachments/complete" in JS
    assert "createElement(opts.video ? 'video' : 'img')" in THUMBS_JS


def test_앨범은_사진_선택기_갤러리는_안드로이드만():
    """사장님 12-12: [앨범]엔 카메라 · 캠코더 고르기가 뜨지 않게(가짜 형식은 앨범 칸에 안 섞는다).
    삼성 갤러리 앨범 폴더는 [갤러리] 단추로 — 안드로이드에서만 보인다."""
    assert "ALBUM_ACCEPT_ANDROID" not in JS and "application/x-foms-gallery" not in JS  # 누를 때 바꿔치기 없음
    assert TPL.count("data-foms-cgate-gallery hidden") == 2  # 기본은 숨김(아이폰 · PC)
    assert "el.hidden = !ANDROID" in JS
