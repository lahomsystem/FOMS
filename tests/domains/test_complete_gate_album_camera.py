"""시공 완료 준비 창 사진 칸 — 글 없는 카메라 그림 단추 하나(갤러리 · 동영상, 고르는 창 안에 카메라)(사장님 12-11 · 12-12 · 12-13).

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


def test_사진_칸마다_글_없는_카메라_그림_단추_하나():
    """사장님 12-13 '앨범 누르면 카메라가 있으니 찍기 아이콘을 삭제' · '앨범 텍스트를 없애. 아이콘만'."""
    for kind in ("after", "before"):
        (album,) = _inputs(kind)  # 칸마다 하나뿐 — 찍기 칸 없음
        assert 'accept="image/*,video/*"' in album and "multiple" in album and "data-foms-cgate-album" in album
        assert "data-foms-no-capture" in album and "capture=" not in album  # 대조: 카메라만 열리지 않는다
    assert 'capture="environment"' not in TPL
    assert "> 앨범" not in TPL and "> 찍기" not in TPL and "> 갤러리" not in TPL
    assert TPL.count('aria-label="사진 올리기"') == 2
    assert TPL.count('<i class="fas fa-camera" aria-hidden="true"></i>\n') == 2


def test_다시_올리기_창도_같은_카메라_그림_단추():
    """사장님 12-13 '다시올리기도 앨범 파일 형식으로' — 파일 이름 칸 대신 카메라 그림 단추 + 고른 장수."""
    modals = (ROOT / "templates/construction/partials/modals.html").read_text(encoding="utf-8")
    m = re.search(r'<input type="file" id="erp-cons-reupload-input"[^>]*>', modals)
    assert m and "data-foms-no-capture" in m.group(0) and "capture=" not in m.group(0) and "hidden" in m.group(0)
    assert "form-control" not in m.group(0)  # 대조: 예전 '파일 선택 / 선택된 파일 없음' 칸이 아니다
    assert 'class="foms-cons-reupload-pick__btn" role="button" aria-label="사진 올리기"' in modals
    dash = (ROOT / "static/js/construction/dashboard.js").read_text(encoding="utf-8")
    assert "'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*'" in dash
    assert "n + '장을 골랐습니다.'" in dash


def test_완료_준비_창은_아래로_쓸어내려_닫힌다():
    """사장님 12-13 '시공완료준비 drawer가 아래로 스와이프 다운이 안돼'. 서명 칸에서 시작한 손짓은 제외."""
    open_body = JS.split("function openSheet(", 1)[1].split("window.openCompleteGate", 1)[0]
    close_body = JS.split("function closeSheet(", 1)[1].split("SWIPE_CLOSE_PX", 1)[0]
    assert "document.addEventListener('touchmove', onSwipeMove, { passive: false });" in open_body
    assert "document.removeEventListener('touchmove', onSwipeMove, { passive: false });" in close_body
    # 대조(사장님 12-14 '위아래 스크롤 안됨'): 창이 닫혀 있을 때 화면 전체 손짓을 붙잡는 touchmove 를 늘 걸어 두지 않는다.
    assert JS.count("addEventListener('touchmove'") == 1
    assert "s.dy >= SWIPE_CLOSE_PX || fast" in JS and "closeSheet();" in JS
    assert "panel.scrollTop > 0" in JS  # 창 안을 올려 둔 채면 스크롤에 맡긴다
    assert "[data-foms-cgate-canvas], textarea, input, select" in JS  # 대조: 서명 중엔 닫히지 않는다
    css = (ROOT / "static/css/components/foms-complete-gate.css").read_text(encoding="utf-8")
    assert "transform: translateY(var(--foms-cgate-drag, 0px));" in css


def test_동영상은_저장소로_바로_올리고_미리보기는_video():
    # 사진 · 동영상 모두 공용 올리기로 — 저장소 직접 올리기(/api/upload/session → PUT → complete)는 그 안에 있다(2026-12-16).
    assert "useDirectUpload: directUploadOn()" in JS and "'foms-construction-config'" in JS
    upload = (ROOT / "static/js/runtime/upload-progress.js").read_text(encoding="utf-8")
    assert "/api/upload/session" in upload and "/attachments/complete" in upload
    assert "createElement(opts.video ? 'video' : 'img')" in THUMBS_JS


def test_안드로이드_앨범은_협력사처럼_기기_앱_고르기():
    """사장님 12-12 '협력사처럼 다시 돌아가자': 안드로이드만 [앨범] 칸에 가짜 형식을 섞는다(삼성 갤러리 앨범까지 보이게).
    아이폰 · PC 는 사진 · 동영상만 — 협력사 photo_zone 과 같은 나눔."""
    assert "var ALBUM_ACCEPT = ANDROID ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*';" in JS
    assert "querySelectorAll('[data-foms-cgate-album]')" in JS and "el.setAttribute('accept', ALBUM_ACCEPT)" in JS
    partner = (ROOT / "templates/partner/partials/photo_zone.html").read_text(encoding="utf-8")
    assert "image/*,video/*,application/x-foms-gallery" in partner  # 대조: 협력사 칸과 같은 형식


def test_AS_접수_창도_갤러리가_열린다():
    """사장님 12-15 '아이폰 > 시공 완료 후 AS접수 시 > 갤러리가 열리지 않고, 카메라가 열리는 문제'."""
    modals = (ROOT / "templates/construction/partials/modals.html").read_text(encoding="utf-8")
    m = re.search(r'<input type="file" id="erp-cons-as-input"[^>]*>', modals)
    assert m and "data-foms-no-capture" in m.group(0) and "capture=" not in m.group(0)
    assert "multiple" in m.group(0)
    dash = (ROOT / "static/js/construction/dashboard.js").read_text(encoding="utf-8")
    assert dash.count("prepAsPhotoInput(document.getElementById('erp-cons-as-input'));") == 2  # 접수 · 다시 올리기 둘 다
    shared = (ROOT / "static/js/foms/as-photo-input.js").read_text(encoding="utf-8")  # 공용 준비 함수(폰 AS 탭도 씀)
    assert "fileInput.removeAttribute('capture');" in shared and "window.fomsPrepAsPhotoInput" in shared
