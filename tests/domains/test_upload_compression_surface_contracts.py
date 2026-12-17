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


def test_order_screen_and_tablet_measure_uploads_shrink_photos() -> None:
    """공용 올리기를 안 거치던 두 길도 사진을 줄여 올린다(태블릿 실측 · AS 접수 예비 길)."""
    shared = _read(ROOT / "static/js/orders/erp-order-shared.js")
    assert "pngToJpeg: receiveAsKind !== 'drawing'" in shared
    assert "window.fomsIsPhotoCategory(category || 'measurement')" in shared
    tablet = _read(ROOT / "static/js/foms/tablet-measure-form.js")
    assert "window.compressImageFile(files[i], { quality: 0.8, pngToJpeg: photo })" in tablet
    assert 'fd.append("file", file);' in tablet
