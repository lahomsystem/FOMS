"""빠짐 막기: 파일을 서버로 보내는 스크립트는 화면 시험이 화면째 몰아 보거나, 아래 EXEMPT 표에 까닭이 있어야 한다.

static/js 전부(vendor · .min.js 빼고), 템플릿 인라인 <script>, 새 화면 코드 frontend/**/*.ts 를 훑는다. 화면 시험은
test_upload_screens_construction_real_browser.py · test_upload_screens_other_real_browser.py(도우미 _upload_screen_harness.py)다.
새 화면이 사진을 보내기 시작하면 이 시험이 깨진다. 크롬 없이 글만 읽으므로 어디서나 돈다.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.domains._upload_new_code import new_ts_sources

ROOT = Path(__file__).resolve().parents[2]
TPL = ROOT / "templates"
_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)

_SENDS_FILE = re.compile("|".join("(?:%s)" % p for p in (
    r"""\.append\(\s*['"](?:file|files|photo|photos|image|images|upload|attachment|attachments|logo|pdf|drawing)['"]""",
    r"""\.append\(\s*[\w.]+\s*,\s*(?:file|f|blob|photo|item\.file|entry\.file|it\.file|item\.blob|shrunk|out)\s*[,)]""",
    r"fomsUploadOrderAttachmentsBatch|fomsPrepareUploadFiles|compressImageFile|PartnerShrink",
    r"shrinkFile\(|shrinkForm\(|uploadPhotos\(",
    r"\.send\(\s*(?:file|blob|f|entry\.file|item\.file|fd|formData|form|body)\s*\)",
    r"body:\s*(?:file|blob|f|entry\.file|item\.file|it\.file|uploadFile|fileToUpload)\b",
    r"new FormData\(\s*[a-zA-Z]",
)))

# 사진을 줄이지 않고 보내도 되는 곳 — 까닭은 코드에서 확인한 것만 적는다. 사진 · 동영상은 증거로 쓰더라도 줄인다(AGENTS.md §코딩 규약).
EXEMPT = {
    "static/js/admin/notices-images.js": "공지 그림은 서버가 다시 그린다(foms/services/notices/images.py 가 긴 변 맞춰 LANCZOS 로 줄임)",
    "static/js/admin/partner-price-list.js": "협력사 단가표 HTML 파일만 받는다(accept .html)",
    "static/js/drawing/wizard.js": "도면 마법사가 그린 시트 PNG · 그림 조각이다(가는 선을 지키려고 줄이지 않는다)",
    "static/js/drawing/workbench-as-files.js": "AS 도면(그림 · PDF)이다. 가는 치수선이 흐려지지 않게 원본 그대로 보낸다(설계서 2026-12-24)",
    "static/js/orders/estimate-preview.js": "견적서 화면을 갈무리한 PNG 한 장이다(서버도 image/png 만 받는다)",
    "static/js/shipment/orderer-logos.js": "발주사 로고 파일이다(서버가 2MB 넘으면 거절한다)",
    "static/js/runtime/erp-shell.js": "검색 폼 값을 주소 뒤에 붙일 뿐 파일을 보내지 않는다",
    "static/js/runtime/save-image.js": "화면을 갈무리한 PNG 한 장을 10분 맡겼다 그대로 내려받는다(줄이면 저장한 그림이 흐려진다, 서버도 PNG 만 받는다)",
    "static/js/runtime/upload-progress.js": "줄이기를 맡은 공용 스크립트 자신이다(화면 시험마다 함께 싣는다)",
    "static/js/partner/partner-upload-shrink.js": "협력사 화면의 줄이기 스크립트 자신이다(협력사 화면 시험에 함께 싣는다)",
    "frontend/notice_board/admin/images.ts": "공지 그림은 서버가 다시 그린다(foms/areas/notice_board/service/images.py 가 긴 변 맞춰 LANCZOS 로 줄임)",
    "frontend/construction_home/gate/signature.ts": "손님 서명을 그린 PNG 한 장이다(사진이 아니고 획이 흐려지지 않게 그대로 보낸다)",
    "frontend/drawing_detail/cards/as-files.ts": "AS 도면(그림 · PDF)이다. 가는 치수선이 흐려지지 않게 원본 그대로 보낸다",
    "frontend/drawing_wizard/core/sheet-png.ts": "도면 마법사가 그린 시트 PNG 다(가는 선을 지키려고 줄이지 않는다)",
    "frontend/partner_admin/price-list/import.ts": "협력사 단가표 HTML 파일만 받는다(accept .html)",
    "frontend/production_floor/board/inspect-upload-cells.ts": "사진 고르는 칸을 그리기만 한다(보내는 일은 inspect-upload.ts)",
    "frontend/ship_setup/logos.ts": "발주사 로고 파일이다(서버가 2MB 넘으면 거절한다)",
    "frontend/production_floor/lib/shrink.ts": "생산 새 화면의 줄이기 조각 자신이다(부르는 곳은 SHRUNK_NOT_DRIVEN 에 있다)",
    "frontend/partner_portal/upload/shrink.ts": "협력사 새 화면의 줄이기 조각 자신이다(부르는 곳은 SHRUNK_NOT_DRIVEN 에 있다)",
    "frontend/frame/files/save-image.ts": "화면을 갈무리한 PNG 한 장이다(static/js/runtime/save-image.js 를 옮긴 것이라 까닭이 같다)",
    "frontend/frame/shell/anchors.ts": "검색 폼 값을 주소 뒤에 붙일 뿐 파일을 보내지 않는다(static/js/runtime/erp-shell.js 를 옮긴 것)",
    "frontend/shell/bridges/photos.ts": "공용 올리기 스크립트로 넘기는 다리라 줄이기는 그 스크립트가 한다",
    "frontend/order_edit/estimate/send.ts": "견적서 화면을 갈무리한 PNG 한 장이다(서버도 image/png 만 받는다)",
}

# 화면째 모는 시험이 없는 화면이 있다. 대신 줄이기를 맡긴 글자를 (파일, 글자 모양)으로 붙든다.
SHRUNK_NOT_DRIVEN = {
    # 줄이기는 두 파일이 부르는 공용 올리기 스크립트가 한다.
    "frontend/as_board/outside.ts": ("frontend/as_board/outside.ts", r"=> ask\('fomsUploadOrderAttachmentsBatch'\)"),
    "frontend/as_board/reintake-submit.ts": ("frontend/as_board/reintake-submit.ts", r"const result = await upload\(\{"),
    "static/js/cs-agent/edit-detail.js": ("static/js/cs-agent/edit-detail.js", r"var blob = await shrink\(files\[i\]\)"),
    "frontend/as_installer/verdict-save.ts": ("frontend/as_installer/verdict-save.ts", r"await uploadPhotos\(\{"),
    "frontend/assistant/send/edit_save.ts": ("frontend/assistant/send/edit_detail.ts", r"const blob = await shrink\(files\[i\]"),
    "frontend/completion/lib/photo-upload.ts": ("frontend/completion/lib/photo-upload.ts", r"window\.fomsUploadOrderAttachmentsBatch\?\.\("),
    "frontend/measure_form/photos.ts": ("frontend/measure_form/photos.ts", r"await shrinkOne\(file, plan\.category\)"),
    "frontend/construction_home/gate/photos.ts": ("frontend/construction_home/gate/photos.ts", r"await uploadPhotos\(options\)"),
    "frontend/construction_home/site/as-photos.ts": ("frontend/construction_home/site/as-photos.ts", r"await uploadPhotos\(\{"),
    "frontend/construction_home/work/upload.ts": ("frontend/construction_home/work/upload.ts", r"await uploadPhotos\(\{"),
    "frontend/drawing_detail/cards/as-start.ts": ("frontend/drawing_detail/cards/as-start.ts", r"const small = await shrink\(photo\)"),
    "frontend/drawing_detail/screen/upload-drawings.ts": ("frontend/drawing_detail/screen/upload-drawings.ts", r"const prepared = await prepare\(Array\.from\(files\)"),
    "frontend/drawing_detail/screen/upload-references.ts": ("frontend/drawing_detail/screen/upload-references.ts", r"const prepared = await prepare\(Array\.from\(files\)"),
    "frontend/drawing_detail/screen/upload.ts": ("frontend/drawing_detail/screen/upload.ts", r"ask<Prepare>\('fomsPrepareUploadFiles'\)"),
    "frontend/my_tasks/actions/call.ts": ("frontend/my_tasks/actions/upload.ts", r"await uploadOne\(orderId, folder, file,"),
    "frontend/my_tasks/actions/upload.ts": ("frontend/my_tasks/actions/upload.ts", r"const shrink = window\.fomsPrepareUploadFiles;"),
    "frontend/production_floor/actions/defect-report-send.ts": ("frontend/production_floor/actions/defect-report-send.ts", r"await uploadPhotos\(\{"),
    "frontend/production_floor/board/inspect-upload.ts": ("frontend/production_floor/board/inspect-upload.ts", r"const file = await shrink\(photo\.file\)"),
    "frontend/production_floor/pen/request-photos.ts": ("frontend/production_floor/pen/request-photos.ts", r"const file = await shrink\(original\)"),
    "frontend/remake/report/photos.ts": ("frontend/remake/report/photos.ts", r"await uploadPhotos\(\{"),
    "frontend/partner_portal/order/as-receive-send.ts": ("frontend/partner_portal/order/as-receive-send.ts", r"await shrinkFile\(file\)"),
    "frontend/partner_portal/order/forms.ts": ("frontend/partner_portal/order/forms.ts", r"await shrinkForm\(form\)"),
    "frontend/partner_portal/upload/send.ts": ("frontend/partner_portal/upload/send.ts", r"await shrinkFile\(original,"),
}

# 화면 시험이 vitest 에 있는 새 화면: 파일 → (줄이기를 맡기는 파일, 글자 모양, 그 파일을 모는 vitest 파일, 싣는 글)
_EDIT, _NEW = "tests/frontend/order_edit/", "tests/frontend/order_new/"
_BLUEPRINT = ("frontend/order_edit/page/blueprint.ts", r"ask<Shrink>\('compressImageFile'\)\?\.\(file,",
              _EDIT + "e2h-b.test.ts", "order_edit/page/blueprint'")
VITEST_DRIVEN = {
    "frontend/order_detail/panel/drawing-upload.ts": (
        "frontend/order_detail/panel/drawing-upload.ts", r"await prepare\(files\)",
        "tests/frontend/order_detail/d3b-drawing.test.ts", "drawing-gateway-upload"),
    "frontend/order_edit/page/blueprint.ts": _BLUEPRINT,
    "frontend/order_edit/page/blueprint-send.ts": _BLUEPRINT,  # 부르는 blueprint.ts 가 줄여서 넘긴다
    "frontend/order_edit/shared/as-receive-upload.ts": (
        "frontend/order_edit/shared/as-receive-upload.ts", r"await shrink\(file, \{ quality: 0\.8",
        _EDIT + "e3-5-both.ts", "order_edit/shared/as-receive'"),
    "frontend/order_edit/shared/attachment-pending.ts": (
        "frontend/order_edit/shared/attachment-pending.ts", r"ask<UploadScript>\('fomsUploadOrderAttachmentsBatch'\)",
        _EDIT + "e3-7-both.ts", "order_edit/shared/attachment-upload'"),
    "frontend/order_new/send/attachments.ts": (
        "frontend/order_new/send/attachments.ts", r"compress\(raw, \{ quality: 0\.8",
        _NEW + "n5b-run.ts", "order_new/send/attachments'"),
}
SHRUNK_NOT_DRIVEN.update({name: row[:2] for name, row in VITEST_DRIVEN.items()})


@pytest.mark.parametrize("name", sorted(VITEST_DRIVEN))
def test_vitest_driven_screen_keeps_its_test(name: str) -> None:
    test_file, loads = VITEST_DRIVEN[name][2:]
    assert loads in (ROOT / test_file).read_text(encoding="utf-8"), f"{name}: 이 파일을 몰던 vitest 시험이 없어졌다 — {test_file}"


def _upload_texts():
    js = ROOT / "static/js"
    for p in sorted(js.rglob("*.js")):
        if "vendor" in p.parts or p.name.endswith(".min.js"):
            continue
        yield p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="replace")
    for p in sorted(TPL.rglob("*.html")):
        inline = "\n".join(_INLINE_SCRIPT.findall(p.read_text(encoding="utf-8", errors="replace")))
        if inline:
            yield p.relative_to(ROOT).as_posix(), inline
    yield from new_ts_sources()


def _screen_test_files() -> list:
    """화면 시험 파일 전부 — 도우미 모듈과 test_upload_screens_*_real_browser.py(시험을 더 나눠도 저절로 들어온다)."""
    here = Path(__file__).resolve().parent
    files = [here / "_upload_screen_harness.py"] + sorted(here.glob("test_upload_screens_*_real_browser.py"))
    assert len(files) >= 3 and all(f.exists() for f in files), f"화면 시험 파일을 못 찾음: {files}"
    return files


def _driven_files() -> set:
    """화면 시험이 화면째 실어 몬 스크립트 — 화면 시험 파일 글의 (경로, True|False) 짝에서 뽑는다."""
    out = set()
    text = "\n".join(f.read_text(encoding="utf-8") for f in _screen_test_files())
    for rel in re.findall(r'\(\s*"([^"]+\.(?:js|html)[^"]*)"\s*,\s*(?:True|False)\s*\)', text):
        rel = rel.split("::", 1)[0]
        out.add(rel if rel.startswith("templates/") else "static/js/" + rel)
    return out


def _uncovered(texts) -> list:
    driven = _driven_files()
    return sorted(name for name, text in texts if _SENDS_FILE.search(text) and name not in driven | EXEMPT.keys() | SHRUNK_NOT_DRIVEN.keys())


def test_every_file_sending_script_is_driven_or_exempt() -> None:
    missing = _uncovered(_upload_texts())
    assert not missing, f"파일을 서버로 보내는데 화면 시험도 없고 EXEMPT 까닭도 없는 스크립트: {missing}"
    stale = sorted(n for n in EXEMPT.keys() | SHRUNK_NOT_DRIVEN.keys() if not (ROOT / n).exists())
    assert not stale, f"EXEMPT 에 없어진 파일이 있다: {stale}"


@pytest.mark.parametrize("name", sorted(SHRUNK_NOT_DRIVEN))
def test_new_screen_without_browser_test_still_shrinks(name: str) -> None:
    witness, shape = SHRUNK_NOT_DRIVEN[name]
    assert re.search(shape, (ROOT / witness).read_text(encoding="utf-8")), f"{witness}: 줄이기를 맡기는 글자가 없어졌다 — {shape}"


def test_negative_new_upload_script_is_caught() -> None:
    fake = ("static/js/fake/new-upload.js", "var fd = new FormData();\nfd.append('file', f);\nfetch('/x', {method: 'POST', body: fd});")
    assert _uncovered([fake]) == ["static/js/fake/new-upload.js"]
    fake2 = ("static/js/fake/put-upload.js", "xhr.open('PUT', url); xhr.send(file);")
    assert _uncovered([fake2]) == ["static/js/fake/put-upload.js"]
    fake3 = ("frontend/fake/send.ts", "const small = await shrinkFile(file); form.append('photo', small);")
    assert _uncovered([fake3]) == ["frontend/fake/send.ts"]
