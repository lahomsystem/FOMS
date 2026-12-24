"""빠짐 막기: 파일을 서버로 보내는 스크립트는 화면 시험이 화면째 몰아 보거나, 아래 EXEMPT 표에 까닭이 있어야 한다.

static/js 전부(vendor · .min.js 빼고)와 템플릿 인라인 <script> 를 훑는다. 화면 시험은
test_upload_screens_construction_real_browser.py · test_upload_screens_other_real_browser.py(도우미 _upload_screen_harness.py)다.
새 화면이 사진을 보내기 시작하면 이 시험이 깨진다. 크롬 없이 글만 읽으므로 어디서나 돈다.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TPL = ROOT / "templates"
_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)

_SENDS_FILE = re.compile("|".join("(?:%s)" % p for p in (
    r"""\.append\(\s*['"](?:file|files|photo|photos|image|images|upload|attachment|attachments|logo|pdf|drawing)['"]""",
    r"""\.append\(\s*[\w.]+\s*,\s*(?:file|f|blob|photo|item\.file|entry\.file|it\.file|shrunk|out)\s*[,)]""",
    r"fomsUploadOrderAttachmentsBatch|fomsPrepareUploadFiles|compressImageFile|PartnerShrink",
    r"\.send\(\s*(?:file|blob|f|entry\.file|item\.file|fd|formData|form|body)\s*\)",
    r"body:\s*(?:file|blob|f|entry\.file|item\.file|it\.file|uploadFile|fileToUpload)\b",
    r"new FormData\(\s*[a-zA-Z]",
)))

# 사진을 줄이지 않고 보내도 되는 곳 — 까닭은 코드에서 확인한 것만 적는다.
EXEMPT = {
    "static/js/admin/notices-images.js": "공지 그림은 서버가 다시 그린다(foms/services/notices/images.py 가 긴 변 맞춰 LANCZOS 로 줄임)",
    "static/js/admin/partner-price-list.js": "협력사 단가표 HTML 파일만 받는다(accept .html)",
    "static/js/drawing/wizard.js": "도면 마법사가 그린 시트 PNG · 그림 조각이다(가는 선을 지키려고 줄이지 않는다)",
    "static/js/drawing/workbench-as-files.js": "AS 도면(그림 · PDF)이다. 가는 치수선이 흐려지지 않게 원본 그대로 보낸다(설계서 2026-12-24)",
    "static/js/orders/estimate-preview.js": "견적서 화면을 갈무리한 PNG 한 장이다(서버도 image/png 만 받는다)",
    "static/js/production/foms-production-inspect-upload.js": "최종 검수 사진은 하자 다툼 때 보는 증거라 줄이지 않고 원본을 보낸다(설계서 2026-12-23)",
    "static/js/shipment/orderer-logos.js": "발주사 로고 파일이다(서버가 2MB 넘으면 거절한다)",
    "static/js/runtime/erp-shell.js": "검색 폼 값을 주소 뒤에 붙일 뿐 파일을 보내지 않는다",
    "static/js/runtime/save-image.js": "화면을 갈무리한 PNG 한 장을 10분 맡겼다 그대로 내려받는다(줄이면 저장한 그림이 흐려진다, 서버도 PNG 만 받는다)",
    "static/js/runtime/upload-progress.js": "줄이기를 맡은 공용 스크립트 자신이다(화면 시험마다 함께 싣는다)",
    "static/js/partner/partner-upload-shrink.js": "협력사 화면의 줄이기 스크립트 자신이다(협력사 화면 시험에 함께 싣는다)",
}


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
    return sorted(name for name, text in texts if _SENDS_FILE.search(text) and name not in driven and name not in EXEMPT)


def test_every_file_sending_script_is_driven_or_exempt() -> None:
    missing = _uncovered(_upload_texts())
    assert not missing, f"파일을 서버로 보내는데 화면 시험도 없고 EXEMPT 까닭도 없는 스크립트: {missing}"
    stale = sorted(n for n in EXEMPT if not (ROOT / n).exists())
    assert not stale, f"EXEMPT 에 없어진 파일이 있다: {stale}"


def test_negative_new_upload_script_is_caught() -> None:
    fake = ("static/js/fake/new-upload.js", "var fd = new FormData();\nfd.append('file', f);\nfetch('/x', {method: 'POST', body: fd});")
    assert _uncovered([fake]) == ["static/js/fake/new-upload.js"]
    fake2 = ("static/js/fake/put-upload.js", "xhr.open('PUT', url); xhr.send(file);")
    assert _uncovered([fake2]) == ["static/js/fake/put-upload.js"]
