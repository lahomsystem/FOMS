from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


UPLOAD_SURFACES = [
    ROOT / "static/js/orders/erp-order-shared.js",
    ROOT / "static/js/cs/as-dashboard.js",
    ROOT / "templates/construction/partials/scripts.html",
    ROOT / "templates/drawing/partials/workbench_detail_body.html",
    ROOT / "static/js/orders/dashboard/erp-dashboard-drawing.js",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_mobile_safe_upload_surfaces_do_not_use_legacy_filename_session_mapping() -> None:
    """Migrated upload surfaces must not map presigned sessions by filename."""
    for path in UPLOAD_SURFACES:
        text = _read(path)
        assert "sessionMap[file.name]" not in text, path
        assert "sessionMap[f.name]" not in text, path
        assert "sessionMap[s.filename]" not in text, path


def test_mobile_safe_upload_surfaces_do_not_use_legacy_ten_way_upload_batches() -> None:
    """File upload paths must use bounded runtime queue policy, not hard-coded 10-way batches."""
    for path in UPLOAD_SURFACES:
        text = _read(path)
        assert "CONCURRENCY = 10" not in text, path
        assert "Promise.all(uploadPromises)" not in text, path
        assert "uploadPromises = fileList.map" not in text, path
        assert "Promise.all(fileList.map" not in text, path
        assert "Promise.all(chunk.map(f => uploadOne" not in text, path


def test_shared_upload_runtime_exposes_mobile_safe_helpers() -> None:
    text = _read(ROOT / "static/js/runtime/upload-progress.js")
    for token in (
        "window.fomsGetUploadQueuePolicy",
        "window.fomsPrepareUploadFiles",
        "window.fomsRunLimitedQueue",
        "window.fomsRequestUploadSessions",
        "window.fomsUploadOrderAttachmentsBatch",
        "window.fomsEnsureAsUploadAnchor",
        "image/jpeg",
        "image/png",
        "image/webp",
        "blob.type !== outType",
        "bitmap.close()",
    ):
        assert token in text


def test_batch_session_payloads_use_client_ids_after_prepare() -> None:
    for path in UPLOAD_SURFACES:
        text = _read(path)
        if "/api/upload/session/batch" not in text:
            continue
        assert "client_id" in text, path
        assert "entry.clientId" in text or "clientId" in text, path


def test_pasted_photo_png_becomes_jpeg_only_for_photo_categories() -> None:
    """붙여넣은 사진(PNG)은 PNG 로는 거의 안 줄어든다(2026-12-17 운영: AS 1.5MB 넘는 741장 대부분) — 사진 종류만 JPG 로 바꾼다.

    도면(category 'drawing' · AS 도면)과 투명한 PNG 는 그대로 둔다(가는 선 · 투명 바탕 보존).
    """
    text = _read(ROOT / "static/js/runtime/upload-progress.js")
    assert "['construction', 'as', 'measurement']" in text
    assert "asKind !== 'drawing'" in text
    assert "options.pngToJpeg && !fomsHasTransparency(" in text
    assert "pngToJpeg: fomsIsPhotoCategory(options.category, options.asKind)" in text
    assert "window.fomsIsPhotoCategory = fomsIsPhotoCategory" in text
    # 기본값('낮음')으로 줄이면 결이 고운 사진에 바둑판 무늬(2026-12-18). 크기 · 화질 실측은 test_upload_shrink_real_browser.py
    assert "ctx.imageSmoothingQuality = 'high';" in text


def test_order_screen_and_tablet_measure_uploads_shrink_photos() -> None:
    """공용 올리기를 안 거치던 두 길도 사진을 줄여 올린다(태블릿 실측 · AS 접수 예비 길)."""
    shared = _read(ROOT / "static/js/orders/erp-order-shared.js")
    assert "pngToJpeg: receiveAsKind !== 'drawing'" in shared
    assert "window.fomsIsPhotoCategory(category || 'measurement')" in shared
    tablet = _read(ROOT / "static/js/foms/tablet-measure-form.js")
    assert "window.compressImageFile(files[i], { quality: 0.8, pngToJpeg: photo })" in tablet
    assert 'fd.append("file", file);' in tablet


def test_remaining_photo_upload_paths_shrink_photos() -> None:
    """원본 그대로 올리던 사진 길 넷도 같은 규칙으로 줄인다(2026-12-18, 사장님 "네 곳 모두 고치기").

    휴대폰 새 주문 마법사 · 도면팀 AS 시작 창 · 생산 도면 수정 요청 · 협력사(도면 초안은 PNG 그대로).
    """
    wizard = _read(ROOT / "static/js/foms/wizard-attachments.js")
    assert "window.compressImageFile(raw, { quality: 0.8, pngToJpeg: true })" in wizard
    workbench_as = _read(ROOT / "static/js/drawing/workbench-as.js")
    assert "window.compressImageFile(file, { quality: 0.8, pngToJpeg: true })" in workbench_as
    assert "fd.append('file', files[i])" not in workbench_as
    production = _read(ROOT / "static/js/production/foms-production-drawing-request.js")
    assert "window.compressImageFile(file, { quality: 0.8, pngToJpeg: true })" in production
    assert "return shrink(original).then(" in production
    partner = _read(ROOT / "static/js/partner/partner-upload-shrink.js")
    assert "pngToJpeg: photo" in partner
    portal = _read(ROOT / "static/js/partner/partner-portal.js")
    assert "window.PartnerShrink.file(file, { photo: kind === 'photo' })" in portal


# 사진이 아니라 원본 그대로 올리는 게 맞는 길(단가표 · 도면 · 로고). 새 길이 생기면 줄이기를 붙이거나 여기 까닭을 적는다.
_RAW_UPLOAD_ALLOWED = {
    "static/js/admin/partner-price-list.js",  # 협력사 단가표 파일
    "static/js/drawing/wizard.js",  # 도면(가는 선 보존)
    "static/js/shipment/orderer-logos.js",  # 발주처 로고
}
_SHRINK_TOKENS = ("compressImageFile", "PartnerShrink", "fomsPrepareUploadFiles", "fomsUploadOrderAttachmentsBatch")


def test_every_file_upload_script_shrinks_or_is_listed_as_non_photo() -> None:
    import re

    pattern = re.compile(r"append\((['\"])file\1")
    found = set()
    unlisted = []
    for path in sorted((ROOT / "static/js").rglob("*.js")):
        if path.name.endswith(".min.js"):
            continue
        text = _read(path)
        if not pattern.search(text):
            continue
        rel = path.relative_to(ROOT).as_posix()
        found.add(rel)
        if rel in _RAW_UPLOAD_ALLOWED:
            continue
        if not any(token in text for token in _SHRINK_TOKENS):
            unlisted.append(rel)
    assert not unlisted, f"사진을 줄이지 않고 올리는 길: {unlisted}"
    # 음성 대조군: 허용 목록의 파일이 실제로 훑기에 걸려야 이 시험이 헛돌지 않는다
    assert _RAW_UPLOAD_ALLOWED <= found, _RAW_UPLOAD_ALLOWED - found
    assert "static/js/foms/wizard-attachments.js" in found


# 그림을 같은 크기로 옮기기만 하는 곳(줄이지 않으니 무늬가 안 생김)
_OWN_CANVAS_NO_SHRINK = {
    "static/js/construction/foms-complete-gate.js",  # 서명 그림을 흰 바탕에 그대로 옮김
    "static/js/drawing/image-crop.js",  # 도면을 같은 크기로 잘라 냄
    "static/js/drawing/wizard.js",  # 도면 내보내기(사진 아님)
}


def test_own_canvas_photo_shrinkers_use_high_smoothing() -> None:
    """자기 손으로 그림을 줄여 파일로 만드는 JS(drawImage + toBlob)는 '높음'으로 그린다(2026-12-18 판정: 상담 화면 고친 까닭 사진)."""
    seen = set()
    missing = []
    for path in sorted((ROOT / "static/js").rglob("*.js")):
        if path.name.endswith(".min.js"):
            continue
        text = _read(path)
        if "toBlob" not in text or "drawImage" not in text:
            continue
        rel = path.relative_to(ROOT).as_posix()
        seen.add(rel)
        if rel in _OWN_CANVAS_NO_SHRINK:
            continue
        if "imageSmoothingQuality = 'high'" not in text:
            missing.append(rel)
    assert not missing, f"'높음' 없이 사진을 줄이는 곳: {missing}"
    assert {"static/js/runtime/upload-progress.js", "static/js/cs-agent/edit-detail.js"} <= seen
    assert _OWN_CANVAS_NO_SHRINK <= seen, _OWN_CANVAS_NO_SHRINK - seen
