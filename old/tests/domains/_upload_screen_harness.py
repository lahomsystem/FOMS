"""화면 사진 올리기 시험이 같이 쓰는 도우미 — 사진 꺼내기 · 화질 재기 · 화면 꾸리기 · 크롬 fixture.

이름이 test_ 로 시작하지 않아 pytest 가 시험으로 모으지 않는다. 시험 파일은
test_upload_screens_construction_real_browser.py · test_upload_screens_other_real_browser.py 이고,
빠짐 막기 목록 시험은 test_upload_screens_coverage.py 다.

화면마다 사람처럼 사진을 골라 올렸을 때, 서버(또는 R2)로 실제로 나간 사진이 작아졌는지 진짜 크롬으로 잰다.

test_upload_shrink_real_browser.py 는 공용 올리기 함수(upload-progress.js)를 직접 불러 잰다. 이 파일은 한 걸음 더 들어가
화면 스크립트 실물(static/js/... · 템플릿 인라인 스크립트)을 그대로 싣고 단추 · 사진 칸을 사람처럼 몬다
(실제 단추를 눌러 뜬 파일 고르기 창에 넣기 · set_input_files · click).
폰 원본 크기(약 5MB) 사진을 세 장(한 장만 받는 칸이면 한 장) 넣고, 페이지가 내보낸 요청 몸을 모두 가로채 JPEG · PNG 를 꺼낸다.
나간 장수가 고른 장수와 같아야 하고, 하나하나 900KB 아래 · 긴 변 1920px 이하 · 같은 크기로 줄인 원본과 견준 화질 29.2dB 이상이어야 한다.
R2 로 바로 올리는 길과 R2 가 꺼져 폼으로 보내는 길을 둘 다 몬다.

화면 틀(DOM)은 실제 템플릿에서 필요한 만큼만 옮기고, 서버 답은 foms/api 의 실제 꼴대로 흉내 낸다.
음성 대조: 줄이기를 건너뛰는 샛길(한 장 · 여러 장일 때 원본 보내기, 재시공 접수 원본 보내기 등)을 스크립트 글에
끼워 넣으면 이 시험이 실패해야 한다.
빠짐 막기: static/js 전부와 템플릿 인라인 스크립트를 훑어, 파일을 서버로 보내는 스크립트는 이 파일이 화면째 몰았거나
EXEMPT 표에 까닭이 있어야 한다. 새 화면이 사진을 보내기 시작하면 그 시험이 깨진다.
"""
from __future__ import annotations

import io
import json
import math
import re
import time
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
sync_api = pytest.importorskip("playwright.sync_api")
jinja2 = pytest.importorskip("jinja2")

from tests.domains.test_upload_shrink_real_browser import _encode, _natural_photo  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js"
TPL = ROOT / "templates"
ORIGIN = "http://probe.local"
LIMIT_BYTES = 900 * 1024
LIMIT_SIDE = 1920

# ── 사진 꺼내기 ─────────────────────────────────────────────────────────
_JPEG_SOI = b"\xff\xd8\xff"
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_ENTROPY_END = re.compile(rb"\xff(?!\x00)(?![\xd0-\xd7])")


def _jpeg_end(buf: bytes, start: int):
    j = start + 2
    n = len(buf)
    while j + 1 < n:
        if buf[j] != 0xFF:
            return None
        m = buf[j + 1]
        if m == 0xFF:
            j += 1
            continue
        if m == 0xD9:
            return j + 2
        if m == 0x01 or 0xD0 <= m <= 0xD7:
            j += 2
            continue
        if j + 4 > n:
            return None
        seg = int.from_bytes(buf[j + 2:j + 4], "big")
        if m == 0xDA:
            hit = _ENTROPY_END.search(buf, j + 2 + seg)
            if not hit:
                return None
            j = hit.start()
            continue
        j += 2 + seg
    return None


def _png_end(buf: bytes, start: int):
    j = start + len(_PNG_SIG)
    n = len(buf)
    while j + 12 <= n:
        size = int.from_bytes(buf[j:j + 4], "big")
        kind = buf[j + 4:j + 8]
        j += 12 + size
        if kind == b"IEND":
            return j if j <= n else None
    return None


def _photos_in(body: bytes):
    """요청 몸 하나에서 사진(JPEG · PNG)을 모두 꺼내 (바이트 수, 가로, 세로, 바이트) 로 돌려준다."""
    out = []
    i = 0
    while True:
        a = body.find(_JPEG_SOI, i)
        b = body.find(_PNG_SIG, i)
        cands = [x for x in (a, b) if x >= 0]
        if not cands:
            return out
        k = min(cands)
        end = _jpeg_end(body, k) if k == a else _png_end(body, k)
        if end is None:
            i = k + 2
            continue
        try:
            w, h = Image.open(io.BytesIO(body[k:end])).size
        except Exception:
            i = k + 2
            continue
        out.append((end - k, w, h, body[k:end]))
        i = end


_SRC = {}
_REF = {}
PSNR_MIN = 29.2  # test_upload_shrink_real_browser.py 와 같은 기준(크롬 실측 품질 0.8 은 29.7dB, 0.6 은 28.6dB)


def _quality(data: bytes) -> float:
    """나간 사진을 같은 크기로 줄인 원본과 견준 화질 점수(dB)."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if img.size not in _REF:
        if "src" not in _SRC:
            _SRC["src"] = _natural_photo()
        _REF[img.size] = np.asarray(Image.fromarray(_SRC["src"]).resize(img.size, Image.LANCZOS)).astype(float)
    got = np.asarray(img).astype(float)
    return 10 * math.log10(255 ** 2 / np.mean((got - _REF[img.size]) ** 2))


def _check(sent, expect: int = 3):
    """나간 사진이 고른 장수(expect)와 같고, 하나하나 900KB 아래 · 긴 변 1920px 이하 · 화질 29.2dB 이상인지 본다."""
    photos = [p for _url, body in sent for p in _photos_in(body)]
    where = sorted({url for url, body in sent if _photos_in(body)})
    for size, w, h, _data in photos:
        assert size < LIMIT_BYTES, f"{size // 1024}KB 사진이 그대로 나갔다({w}x{h}, {where})"
        assert max(w, h) <= LIMIT_SIDE, f"긴 변 {max(w, h)}px 사진이 나갔다({size // 1024}KB, {where})"
    assert len(photos) == expect, f"사진이 {len(photos)}장 나갔다(고른 것 {expect}장). 요청: {[u for u, _ in sent]}"
    scores = []
    for size, w, h, data in photos:
        assert abs(w / h - 4 / 3) < 0.01, f"사진 비율이 바뀌었다({w}x{h}, {where})"
        db = _quality(data)
        scores.append(round(db, 1))
        assert db >= PSNR_MIN, f"화질 {db:.1f}dB 사진이 나갔다({size // 1024}KB, {w}x{h}, {where})"
    print(f"\n  나간 사진: {[(s // 1024, max(w, h)) for s, w, h, _d in photos]} (KB, 긴 변) 화질 {scores}dB → {where}")
    return photos


# ── 화면 꾸리기 ─────────────────────────────────────────────────────────
_STUBS = """
(function () {
  var inst = new WeakMap();
  function Modal(el) { this._el = el; inst.set(el, this); }
  Modal.prototype.show = function () { this._el.classList.add('show'); };
  Modal.prototype.hide = function () { this._el.classList.remove('show'); };
  Modal.prototype.dispose = function () {};
  Modal.getInstance = function (el) { return inst.get(el) || null; };
  Modal.getOrCreateInstance = function (el) { return inst.get(el) || new Modal(el); };
  window.bootstrap = { Modal: Modal, Offcanvas: Modal, Toast: Modal, Tooltip: Modal, Popover: Modal };
  window.safeJsonParse = window.safeJsonParse || function (s, d) { try { return JSON.parse(s); } catch (e) { return d; } };
  window.escapeHtml = window.escapeHtml || function (t) {
    var div = document.createElement('div'); div.textContent = t == null ? '' : String(t); return div.innerHTML;
  };
})();
"""


def _read(rel: str) -> str:
    """static/js 아래 파일 글. 'templates/x.html::표지' 면 그 템플릿의 인라인 <script> 가운데 표지 글이 든 것."""
    if rel.startswith("templates/"):
        path, mark = rel.split("::", 1)
        blocks = _INLINE_SCRIPT.findall((ROOT / path).read_text(encoding="utf-8"))
        hits = [b for b in blocks if mark in b]
        assert len(hits) == 1, f"{path} 에서 '{mark}' 가 든 인라인 스크립트를 하나로 못 찾음({len(hits)}개)"
        assert "{{" not in hits[0] and "{%" not in hits[0], f"{path} 인라인 스크립트에 jinja 글이 있다"
        return hits[0]
    if rel.startswith("dist/"):
        built = ROOT / "static" / rel
        if not built.exists():
            pytest.skip("npm run build 를 먼저 해야 있는 파일입니다.")
        return built.read_text(encoding="utf-8")
    return (JS / rel).read_text(encoding="utf-8")


_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)


def _inline(src: str) -> str:
    return "<script>" + src.replace("</script", "<\\/script") + "</script>"


def _render(rel: str, new_area: str = "", **ctx) -> str:
    """템플릿을 그린다. new_area 를 주면 그 구역은 새 화면으로 그린다."""
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TPL)), undefined=jinja2.ChainableUndefined)
    env.globals.update(
        url_for=lambda *a, **k: "/x",
        asset_url=lambda p, *a, **k: "/static/" + p,
        csrf_token=lambda: "t",
        T=lambda s, *a, **k: s,
        no_tr=lambda *a, **k: "",
        area_is_new=lambda name: name == new_area,
    )
    html = env.get_template(rel).render(**ctx)
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S)
    return re.sub(r"<link\b[^>]*>", "", html)


def _strip_jinja_comment(text: str) -> str:
    return re.sub(r"\{#.*?#\}", "", text, flags=re.S)


def _json(obj) -> dict:
    return {"body": json.dumps(obj), "content_type": "application/json"}


_ATT = {"id": 7, "url": "/x.jpg", "thumbnail_url": "/x.jpg", "filename": "a.jpg", "file_type": "image", "category": "construction"}


# 화면 CSS 는 싣지 않는다 — 그림 글자(아이콘)만 든 단추가 크기 0 이 되어 누를 수 없으니 그만큼만 크기를 준다.
_BASE_CSS = "<style>span[role=button]{display:inline-block;min-width:32px;min-height:32px}[hidden]{display:none!important}</style>"


def _run_screen(browser, body_html, scripts, drive, api=(), r2=True, replacements=(), expect=3, wait_s=45, pre_js=""):
    """화면을 싣고 drive(page) 로 사람처럼 몬 뒤, 사진을 담은 요청 몸 목록 [(url, body)] 를 돌려준다.

    scripts: [(static/js 아래 경로, 바꿀 것 여부)] — replacements 는 True 로 표시한 스크립트에만 적용한다.
    api: [(방법, 주소 정규식, 답)] — 위에서부터 먼저 맞는 것으로 답한다. 답이 {"__html": 글} 이면 HTML 조각으로 준다.
    pre_js: 화면 스크립트보다 먼저 도는 글(실제 페이지가 앞서 깔아 두는 전역값 · 다른 파일 함수 흉내).
    """
    parts = [_inline(_STUBS + pre_js)]
    for rel, patch in scripts:
        src = _read(rel)
        if patch:
            for old, new in replacements:
                assert old in src, f"바꿀 글을 못 찾음: {rel}: {old!r}"
                src = src.replace(old, new, 1)
        parts.append(_inline(src))
    html = ("<!doctype html><html><head><meta charset='utf-8'>" + _BASE_CSS + "</head><body>" + body_html + "".join(parts) + "</body></html>")

    sent: list[tuple[str, bytes]] = []
    seen = {"last": 0.0, "photos": 0}
    errors: list[str] = []
    ctx = browser.new_context()
    page = ctx.new_page()

    def _serve(route):
        req = route.request
        url = req.url
        path = url.split("?", 1)[0][len(ORIGIN):]
        body = req.post_data_buffer or b""
        if body:
            sent.append((path, body))
            seen["photos"] += len(_photos_in(body))
        seen["last"] = time.monotonic()
        if req.method == "GET" and (path == "/screen" or req.resource_type == "document"):
            return route.fulfill(body=html, content_type="text/html; charset=utf-8")
        for method, pattern, answer in api:
            if req.method == method and re.search(pattern, path):
                ans = answer(req) if callable(answer) else answer
                if isinstance(ans, dict) and "__html" in ans:
                    return route.fulfill(body=ans["__html"], content_type="text/html; charset=utf-8")
                return route.fulfill(**_json(ans))
        if path.endswith("/api/upload/session/batch"):
            if not r2:
                return route.fulfill(**_json({"success": False, "error": "R2 꺼짐"}))
            files = json.loads(req.post_data)["files"]
            sessions = [{"client_id": f["client_id"], "upload_url": ORIGIN + "/r2put", "key": "k" + str(i)} for i, f in enumerate(files)]
            return route.fulfill(**_json({"success": True, "sessions": sessions}))
        if path.endswith("/api/upload/session"):
            if not r2:
                return route.fulfill(**_json({"success": False, "error": "R2 꺼짐"}))
            return route.fulfill(**_json({"success": True, "upload_url": ORIGIN + "/r2put", "key": "k"}))
        if path == "/r2put":
            return route.fulfill(status=200, body="")
        if path.endswith("/attachments/complete") or (req.method == "POST" and path.endswith("/attachments")):
            return route.fulfill(**_json({"success": True, "attachment": _ATT, "data": {"attachment": _ATT}}))
        if req.method == "GET" and re.search(r"/attachments$", path):
            return route.fulfill(**_json({"success": True, "attachments": []}))
        if path.startswith("/static/") or path.endswith((".css", ".png", ".jpg", ".svg", ".ico", ".woff2")):
            return route.fulfill(status=404, body="")
        return route.fulfill(**_json({"success": True, "data": {}}))

    try:
        ctx.route("**/*", _serve)
        page.on("dialog", lambda d: d.accept())
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(ORIGIN + "/screen")
        drive(page)
        deadline = time.monotonic() + wait_s
        while time.monotonic() < deadline:
            page.wait_for_timeout(300)
            if seen["photos"] >= expect and time.monotonic() - seen["last"] > 1.5:
                break
    finally:
        ctx.close()
    if not [1 for _u, b in sent if _photos_in(b)]:
        print("  화면 오류:", errors)
    return sent


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def photos():
    """폰으로 찍은 원본 크기(약 5MB) 사진 세 장."""
    data = _encode(_natural_photo(), "JPEG", quality=95)
    assert len(data) > 3 * 1024 * 1024
    return [{"name": f"big{i}.jpg", "mimeType": "image/jpeg", "buffer": data} for i in (1, 2, 3)]


def _pick(page, button, files):
    """실제 단추를 눌러 파일 고르기 창이 뜨면 거기에 사진을 넣는다(사람이 앨범에서 고르는 것과 같다)."""
    with page.expect_file_chooser(timeout=10000) as fc:
        page.click(button)
    fc.value.set_files(files)


_UP = ("runtime/upload-progress.js", False)
_DIRECT = [True, False]
_DIRECT_IDS = ["r2-direct", "form-fallback"]
_R2 = [True, False]
_R2_IDS = ["r2-direct", "r2-off-fallback"]


def _cfg(direct) -> str:
    return f'<div id="foms-construction-config" hidden data-foms-direct-upload="{"true" if direct else "false"}"></div>'
