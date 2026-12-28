from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.domains._upload_new_code import new_ts_sources
from tests.support.as_board_paths import files as as_files

ROOT = Path(__file__).resolve().parents[2]


UPLOAD_SURFACES = [
    ROOT / "static/js/orders/erp-order-shared.js",
    *as_files("static/js/cs/as-dashboard.js"),
    ROOT / "templates/construction/partials/scripts.html",
    ROOT / "templates/drawing/partials/workbench_detail_body.html",
    ROOT / "static/js/orders/dashboard/erp-dashboard-drawing.js",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _scripts():
    """옛 static/js 와 새 frontend 화면 코드의 (저장소 기준 길, 글)."""
    for path in sorted((ROOT / "static/js").rglob("*.js")):
        if not path.name.endswith(".min.js"):
            yield path.relative_to(ROOT).as_posix(), _read(path)
    yield from new_ts_sources()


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
    assert "(mimeType === 'image/png' && options.pngToJpeg) ? fomsTransparentShare(ctx, width, height) : 1;" in text
    assert "if (clearShare < 0.01) {" in text  # 가장자리만 반투명한 붙여넣은 사진도 JPG 로(2026-12-18)
    assert "pngToJpeg: fomsIsPhotoCategory(options.category, options.asKind)" in text
    assert "window.fomsIsPhotoCategory = fomsIsPhotoCategory" in text
    # 기본값('낮음')으로 줄이면 결이 고운 사진에 바둑판 무늬(2026-12-18). 크기 · 화질 실측은 test_upload_shrink_real_browser.py
    assert "ctx.imageSmoothingQuality = 'high';" in text


def test_order_screen_and_tablet_measure_uploads_shrink_photos() -> None:
    """공용 올리기를 안 거치던 두 길도 사진을 줄여 올린다(태블릿 실측 · AS 접수 예비 길)."""
    shared = _read(ROOT / "static/js/orders/erp-order-shared.js")
    assert "pngToJpeg: receiveAsKind !== 'drawing'" in shared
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


# 사진이 아니라 원본 그대로 올리는 게 맞는 길(단가표 · 도면 · 로고). 사진 · 동영상은 증거로 쓰더라도 줄인다(AGENTS.md §코딩 규약).
# 새 길이 생기면 줄이기를 붙인다. 이 목록에 더하려면 사장님께 먼저 여쭙는다.
_RAW_UPLOAD_ALLOWED = {
    "static/js/admin/partner-price-list.js",  # 협력사 단가표 파일
    "static/js/drawing/wizard.js",  # 도면(가는 선 보존)
    "static/js/drawing/workbench-as-files.js",  # AS 도면 파일(가는 선 보존 · PDF, 2026-12-24)
    "static/js/shipment/orderer-logos.js",  # 발주처 로고
    "frontend/order_edit/page/blueprint-send.ts",  # 예전 방식 주문의 도면(가는 선 보존)
    "frontend/drawing_detail/cards/as-files.ts",  # AS 도면 파일(위 workbench-as-files.js 를 옮긴 것)
    "frontend/drawing_wizard/core/sheet-png.ts",  # 도면 마법사가 그린 시트(위 wizard.js 를 옮긴 것)
    "frontend/partner_admin/price-list/import.ts",  # 협력사 단가표 파일
    "frontend/ship_setup/logos.ts",  # 발주처 로고
    "frontend/construction_home/gate/signature.ts",  # 손님 서명 그림(PNG, 사진 아님)
}
# 줄이기 글자가 제 파일에 없는 조각 -> 줄이기를 맡은 파일(부르는 쪽이거나 함께 쓰는 조각)
_SHRUNK_BY_CALLER = {
    "frontend/my_tasks/actions/call.ts": "frontend/my_tasks/actions/upload.ts",
    "frontend/drawing_detail/screen/upload-drawings.ts": "frontend/drawing_detail/screen/upload.ts",
    "frontend/drawing_detail/screen/upload-references.ts": "frontend/drawing_detail/screen/upload.ts",
    "frontend/production_floor/board/inspect-upload.ts": "frontend/production_floor/lib/shrink.ts",
    "frontend/production_floor/pen/request-photos.ts": "frontend/production_floor/lib/shrink.ts",
}
_SHRINK_TOKENS = ("compressImageFile", "PartnerShrink", "fomsPrepareUploadFiles", "fomsUploadOrderAttachmentsBatch",
                  "shrinkFile(", "shrinkForm(")


def test_every_file_upload_script_shrinks_or_is_listed_as_non_photo() -> None:
    import re

    pattern = re.compile(r"append\((['\"])file\1")
    found = set()
    unlisted = []
    texts = dict(_scripts())
    for rel, text in texts.items():
        if not pattern.search(text):
            continue
        found.add(rel)
        if rel in _RAW_UPLOAD_ALLOWED:
            continue
        if not any(token in texts[_SHRUNK_BY_CALLER.get(rel, rel)] for token in _SHRINK_TOKENS):
            unlisted.append(rel)
    assert not unlisted, f"사진을 줄이지 않고 올리는 길: {unlisted}"
    # 음성 대조군: 허용 목록의 파일이 실제로 훑기에 걸려야 이 시험이 헛돌지 않는다
    assert _RAW_UPLOAD_ALLOWED <= found, _RAW_UPLOAD_ALLOWED - found
    assert "static/js/foms/wizard-attachments.js" in found


# 그림을 같은 크기로 옮기기만 하는 곳(줄이지 않으니 무늬가 안 생김)
_OWN_CANVAS_NO_SHRINK = {
    "static/js/construction/foms-complete-gate.js",  # 서명 그림을 흰 바탕에 그대로 옮김
    "frontend/construction_home/gate/signature.ts",  # 같은 일을 하는 새 화면 코드
    "static/js/drawing/image-crop.js",  # 도면을 같은 크기로 잘라 냄
    "static/js/drawing/wizard.js",  # 도면 내보내기(사진 아님)
    "frontend/drawing_wizard/core/sheet-png.ts",  # 위 wizard.js 의 내보내기를 옮긴 것
    "frontend/drawing_wizard/image/crop.ts",  # 위 image-crop.js 를 옮긴 것
}


def test_own_canvas_photo_shrinkers_use_high_smoothing() -> None:
    """자기 손으로 그림을 줄여 파일로 만드는 JS(drawImage + toBlob)는 '높음'으로 그린다(2026-12-18 판정: 상담 화면 고친 까닭 사진)."""
    seen = set()
    missing = []
    for rel, text in _scripts():
        if "toBlob" not in text or "drawImage" not in text:
            continue
        seen.add(rel)
        if rel in _OWN_CANVAS_NO_SHRINK:
            continue
        if "imageSmoothingQuality = 'high'" not in text:
            missing.append(rel)
    assert not missing, f"'높음' 없이 사진을 줄이는 곳: {missing}"
    assert {"static/js/runtime/upload-progress.js", "static/js/cs-agent/edit-detail.js", "frontend/assistant/send/edit_detail.ts"} <= seen
    assert _OWN_CANVAS_NO_SHRINK <= seen, _OWN_CANVAS_NO_SHRINK - seen


# ── 줄인 사진을 실제로 보내는가(2026-12-18 판정: 줄이기는 부르고 보낼 때 원본(raw · f)을 넣어도 시험이 통과했다) ──
# 파일마다: 사진을 보내는 줄(append('file', X) · PUT body: X)에 쓸 수 있는 이름, 그 이름이 줄인 결과에서 온다는 글자.
# 새로 보내는 줄이 생기면 여기서 깨진다 — 그 이름이 줄인 결과인지 보고 표에 더한다.
_SEND = re.compile(r"""\.append\(\s*['"]file['"]\s*,\s*([\w.\[\]]+)|\bbody:\s*([A-Za-z_][\w.\[\]]*)\s*(?=[,}\n\r)])""")
_FORM_HOLDERS = {"body", "fd", "form", "formData", "text",  # 폼 · 글 통째(사진 아님)
                 "object", "Fields"}  # 새 화면의 함수 머리에 적은 타입 이름
_SENDS_SHRUNK = {
    "static/js/foms/wizard-attachments.js": ({"file"}, [r"compressImageFile\(raw,", r"shrink\s*\.then\(function \(file\)"]),
    "static/js/orders/erp-order-shared.js": ({"upFile"}, [r"upFile = await window\.compressImageFile\(files\[i\]"]),
    "static/js/production/foms-production-drawing-request.js": ({"file"}, [r"return shrink\(original\)\.then\(function \(file\)"]),
    "static/js/production/foms-production-inspect-upload.js": ({"file"}, [r"return shrink\(item\.file\)\.then\(function \(file\)"]),
    "frontend/production_floor/board/inspect-upload.ts": ({"file"}, [r"const file = await shrink\(photo\.file\)", r"import \{ shrink \} from '\.\./lib/shrink'"]),
    "frontend/production_floor/pen/request-photos.ts": ({"file"}, [r"const file = await shrink\(original\)", r"import \{ shrink \} from '\.\./lib/shrink'"]),
    "static/js/partner/partner-as-receive.js": ({"small"}, [r"var small = window\.PartnerShrink \? await window\.PartnerShrink\.file\(f\)"]),
    "static/js/partner/partner-portal.js": ({"file"}, [r"file = await window\.PartnerShrink\.file\(file"]),
    "static/js/orders/dashboard/erp-dashboard-drawing.js": ({"file"}, [r"let file = entry\.file;", r"fallbackFormData\(entry\.file\)|fallbackFormData\(file\)"]),
    "static/js/drawing/workbench-as.js": ({"file"}, [r"file = await window\.compressImageFile\(file,"]),
    "static/js/foms/tablet-measure-form.js": ({"file"}, [r"shrinkOne\(i\)\s*\.then\(function \(file\)"]),
    "static/js/runtime/upload-progress.js": ({"entry.file"}, [r"var preparedFile = await compressImageFile\(entry\.originalFile"]),
    "frontend/drawing_detail/cards/as-start.ts": ({"small"}, [r"const small = await shrink\(photo\)", r"ask<Shrink>\('compressImageFile'\)"]),
    "frontend/my_tasks/actions/upload.ts": ({"file"}, [r"const entries = await prepare\(left, tell\)", r"await uploadOne\(orderId, folder, file,"]),
    "frontend/my_tasks/actions/call.ts": ({"file"}, [r"export function sendFile\(url: string, file: File\)"]),
    "frontend/partner_portal/upload/send.ts": ({"file"}, [r"const file = await shrinkFile\(original,"]),
    "frontend/partner_portal/order/as-receive-send.ts": ({"small"}, [r"const small = await shrinkFile\(file\)"]),
}


def _send_names(text: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for m in _SEND.finditer(text):
        name = m.group(1) or m.group(2)
        if name not in _FORM_HOLDERS:
            out.setdefault(name, []).append(text.count("\n", 0, m.start()) + 1)
    return out


@pytest.mark.parametrize("rel", sorted(_SENDS_SHRUNK))
def test_photo_send_lines_use_the_shrunk_file(rel: str) -> None:
    allowed, sources = _SENDS_SHRUNK[rel]
    text = _read(ROOT / rel)
    names = _send_names(text)
    assert names, f"{rel}: 사진을 보내는 줄을 못 찾음(찾기가 헛돎)"
    bad = {n: lines for n, lines in names.items() if n not in allowed}
    assert not bad, f"{rel}: 줄인 결과가 아닌 것을 보냄 {bad}"
    for src in sources:
        assert re.search(src, text), f"{rel}: 보내는 이름이 줄인 결과에서 온다는 글자가 없음 — {src}"


def test_send_line_check_catches_raw_original() -> None:
    # 음성 대조: 판정 일꾼이 만든 반례 두 가지가 실제로 걸리는지
    wiz = _read(ROOT / "static/js/foms/wizard-attachments.js").replace('body.append("file", file, file.name)', 'body.append("file", raw, raw.name)')
    assert "raw" in _send_names(wiz)
    partner = _read(ROOT / "static/js/partner/partner-as-receive.js").replace("body.append('file', small, small.name || f.name)", "body.append('file', f, f.name)")
    assert "f" in _send_names(partner)
    up = _read(ROOT / "static/js/runtime/upload-progress.js").replace("body: entry.file", "body: entry.originalFile")
    assert "entry.originalFile" in _send_names(up)
