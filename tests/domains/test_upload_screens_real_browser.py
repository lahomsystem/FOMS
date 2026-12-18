"""화면마다 사람처럼 사진을 골라 올렸을 때, 서버(또는 R2)로 실제로 나간 사진이 작아졌는지 진짜 크롬으로 잰다.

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
    return (JS / rel).read_text(encoding="utf-8")


_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)


def _inline(src: str) -> str:
    return "<script>" + src.replace("</script", "<\\/script") + "</script>"


def _render(rel: str, **ctx) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TPL)), undefined=jinja2.ChainableUndefined)
    env.globals.update(
        url_for=lambda *a, **k: "/x",
        asset_url=lambda p, *a, **k: "/static/" + p,
        csrf_token=lambda: "t",
        T=lambda s, *a, **k: s,
        no_tr=lambda *a, **k: "",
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


# ── ① 시공 완료 준비 시트(complete-gate) — 시공 목록의 [시공 완료] 단추로 연다 ──
_GATE_INSERT = "    window.fomsUploadOrderAttachmentsBatch({\n      orderId: orderId,"


def _gate_screen(browser, files, direct, replacements=()):
    sheet = _strip_jinja_comment((TPL / "construction/partials/complete_gate_sheet.html").read_text(encoding="utf-8"))
    body = (_cfg(direct) + '<button type="button" class="erp-construction-action" id="open-gate" data-order-id="5" '
            'data-action="openCompleteGate">시공 완료</button>' + sheet)

    def drive(page):
        page.click("#open-gate")
        _pick(page, 'label:has([data-foms-cgate-input="after"]) .foms-cgate-upload__btn', files)

    api = [
        ("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {"construction": {"evidence": {}}}}),
        ("POST", r"/construction/evidence$", {"success": True, "data": {"data": {}}}),
    ]
    scripts = [_UP, ("construction/dashboard.js", False), ("construction/foms-complete-gate.js", True)]
    return _run_screen(browser, body, scripts, drive, api=api, replacements=replacements, expect=len(files))


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_complete_gate_sheet(browser, photos, direct) -> None:
    _check(_gate_screen(browser, photos, direct))


# ── ② 시공 대시보드 — 폰 '사진 다시 올리기' · PC 시공 완료 창(executeBatchUpload) ──
def _dashboard_body(direct) -> str:
    lines = (TPL / "construction/partials/modals.html").read_text(encoding="utf-8").splitlines()
    modals = "\n".join(lines[25:96])
    assert "erpConstructionCompleteModal" in modals and "erpConstructionReuploadModal" in modals
    return (_cfg(direct) + '<button type="button" class="erp-construction-action" id="btn-reupload" data-order-id="5" '
            'data-action="reuploadConstructionPhotos">사진 다시 올리기</button>'
            '<button type="button" class="erp-construction-action" id="btn-complete" data-order-id="5" '
            'data-action="completeConstruction">시공 완료</button>' + modals)


_DASH_API = [("POST", r"/construction/complete$", {"success": True, "data": {}})]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_phone_reupload(browser, photos, direct) -> None:
    def drive(page):
        page.click("#btn-reupload")
        page.set_input_files("#erp-cons-reupload-input", photos)
        page.click("#erp-cons-reupload-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_pc_complete_modal(browser, photos, direct) -> None:
    def drive(page):
        page.click("#btn-complete")
        page.set_input_files("#erp-cons-complete-input", photos)
        page.click("#erp-cons-complete-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


# ── ③ 생산 화면 도면 수정 요청 사진(drawing-request) — 크게 보기 아래 [도면 수정 요청] → [사진 올리기] ──
def _drawing_request_screen(browser, files, replacements=()):
    lines = (TPL / "production/partials/home_parts_overlays.html").read_text(encoding="utf-8").splitlines()
    overlay = "\n".join(lines[39:62]).replace("{{ no_tr() }}", "")
    assert "data-pp-rq " in overlay and "data-pp-rq-send" in overlay
    body = ('<div data-foms-prod-home><div data-pp-card data-order-id="5" data-no="1">'
            "<span data-pp-req data-pp-req-opts='[{\"no\":1,\"sheet_id\":1}]'></span></div>"
            '<button type="button" class="pp-vreq" data-pp-v-req>도면 수정 요청</button>' + overlay + "</div>")
    # 크게 보기(parts-board)가 지금 보고 있는 장 카드를 알려 준다 — 그 파일 몫만 흉내 낸다.
    pre = "window.FomsPartsBoard = { current: function () { return document.querySelector('[data-pp-card]'); } };"

    def drive(page):
        page.click("[data-pp-v-req]")
        page.wait_for_selector("[data-pp-rq-add]", state="visible", timeout=10000)
        _pick(page, "[data-pp-rq-add]", files)

    api = [("POST", r"/production/drawing-request/photo$", {"success": True, "data": {"file": {"key": "k", "filename": "a.jpg"}}})]
    return _run_screen(browser, body, [_UP, ("production/foms-production-drawing-request.js", True)], drive, api=api,
                       replacements=replacements, pre_js=pre, expect=len(files))


def test_production_drawing_request_photo(browser, photos) -> None:
    _check(_drawing_request_screen(browser, photos))


# ── ④ 생산 불량 알리기(defect-report) — 사진 칸이 한 장만 받는다 ──────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_production_defect_report_photo(browser, photos, r2) -> None:
    sheet = _render("production/partials/defect_report_sheet.html", defect_reasons=["찍힘"])
    assert "multiple" not in re.search(r"<input[^>]*data-foms-defect-report-file[^>]*>", sheet).group(0)
    body = ('<div data-foms-prod-sheet-page data-order-id="5"><button type="button" id="open" data-foms-defect-open>불량</button></div>'
            + sheet)

    def drive(page):
        page.click("#open")
        page.click("[data-foms-defect-report-reason]")
        page.set_input_files("[data-foms-defect-report-file]", photos[:1])
        page.click("[data-foms-defect-report-send]")

    api = [("POST", r"/production/defect$", {"success": True, "data": {}})]
    _check(_run_screen(browser, body, [_UP, ("production/foms-production-defect-report.js", False)], drive, api=api, r2=r2,
                       expect=1), expect=1)


# ── ⑤ 폰 시공 탭 AS 처리 완료(foms-as-done) ───────────────────────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_construction_as_done_photo(browser, photos, r2) -> None:
    site = {"id": 5, "as_done": {"state": "open", "can_complete": True, "reception": {"text": "", "by": ""}, "done": None}}
    inner = _render("construction/partials/mobile_as_done.html", site=site)
    body = ('<div data-fld-detail>' + inner
            + '<button type="button" id="submit" data-asdone-act="submit" disabled>AS 처리 완료</button></div>')

    def drive(page):
        page.fill("[data-asdone-text]", "경첩 갈았습니다")
        page.set_input_files("[data-asdone-file]", photos)
        page.click("#submit")

    api = [("POST", r"/as/installer-done$", {"success": True, "data": {"log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("construction/foms-as-done.js", False)], drive, api=api, r2=r2))


# ── ⑥ 주문 마법사 실측 사진(wizard-attachments) — 마법사가 열릴 때 칸을 묶는 것만 페이지 몫으로 부른다 ──
def test_order_wizard_attachment_photo(browser, photos) -> None:
    body = ('<div id="wiz"><div data-product-index="0"><input type="file" multiple data-wizard-attachment-input>'
            '<div data-wizard-attachment-preview></div></div></div>')

    def drive(page):
        page.evaluate("window.FomsWizardAttachments.bindAll(document.getElementById('wiz'), 'dk', null)")
        page.set_input_files("[data-wizard-attachment-input]", photos)

    api = [("POST", r"/api/erp/order-draft/attachments$", {"success": True, "data": {"tmp_key": "t", "filename": "a.jpg", "view_url": ""}})]
    _check(_run_screen(browser, body, [_UP, ("foms/wizard-attachments.js", False)], drive, api=api))


# ── ⑦ 태블릿 실측 입력 현장 사진(tablet-measure-form) — 주문을 여는 것만 페이지 몫으로 부른다 ──
def test_tablet_measure_form_scene_photo(browser, photos) -> None:
    body = ('<div class="foms-tablet-measure-detail"><div data-foms-tablet-measure-status></div>'
            '<div data-foms-tablet-measure-detail></div></div>')

    def drive(page):
        page.evaluate("window.FomsTabletMeasureForm.load(5, {})")
        page.wait_for_selector('input[data-tmf-upload="scene"][multiple]', state="attached", timeout=10000)
        page.set_input_files('input[data-tmf-upload="scene"][multiple]', photos)

    api = [("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {
        "items": [{"name": "장"}], "parties": {"orderer": {"name": "가"}}}, "mutation_version": 1})]
    _check(_run_screen(browser, body, [_UP, ("foms/tablet-measure-form.js", False)], drive, api=api))


# ── ⑧ 협력사 화면(partner-portal · partner-as-receive, 줄이기는 partner-upload-shrink) ──
_PARTNER = [_UP, ("partner/partner-upload-shrink.js", False)]


def test_partner_revision_request_photo(browser, photos) -> None:
    body = ('<form data-pp-post-url="/api/partner/orders/5/revision" data-pp-confirm="보낼까요?">'
            '<textarea name="note">고쳐 주세요</textarea><input type="file" name="photos" multiple>'
            '<button type="submit" id="go">보내기</button><p data-pp-status></p></form>')

    def drive(page):
        page.set_input_files('input[name="photos"]', photos)
        page.click("#go")

    _check(_run_screen(browser, body, _PARTNER + [("partner/partner-portal.js", False)], drive))


def test_partner_more_files_photo_zone(browser, photos) -> None:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TPL)), undefined=jinja2.ChainableUndefined)
    zone = env.from_string("{% from 'partner/partials/photo_zone.html' import photo_zone %}"
                           "{{ photo_zone('common', '사진', 'image/*', '아직 없음') }}").render()
    body = ('<p id="ppStatus"></p><form id="ppMoreFiles" data-upload-url="/api/partner/orders/5/files">' + zone
            + '<button type="submit" id="go">올리기</button></form>')

    def drive(page):
        page.set_input_files("[data-pp-photo-input]", photos)
        page.wait_for_timeout(300)
        page.click("#go")

    scripts = _PARTNER + [("partner/partner-photo-stage.js", False), ("partner/partner-portal.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=[("POST", r"/files$", {"success": True})]))


def test_partner_as_receive_photo(browser, photos) -> None:
    modal = _render("partner/partials/as_receive_modal.html")
    body = '<button type="button" id="open" data-pp-as-open="/api/partner/orders/5/as">AS 접수</button>' + modal

    def drive(page):
        page.click("#open")
        page.wait_for_selector("#ppAsContent", state="visible", timeout=10000)
        page.fill("#ppAsContent", "문짝이 처졌어요")
        _pick(page, '[data-pp-asm-capture] [data-action="gallery"]', photos)  # [갤러리에서 선택]
        page.wait_for_timeout(300)
        page.click("[data-pp-asm-submit]")

    api = [
        ("GET", r"/api/partner/orders/5/as$", {"success": True, "data": {
            "mode": "new", "order_id": 5, "customer_name": "", "construction_photos": []}}),
        ("POST", r"/api/partner/orders/5/as/files$", {"success": True, "data": {}}),
        ("POST", r"/api/partner/orders/5/as/push$", {"success": True, "data": {"push_note": ""}}),
        ("POST", r"/api/partner/orders/5/as$", {"success": True, "data": {"reception_log_id": 9}}),
    ]
    scripts = _PARTNER + [("cs/as-attachment-order.js", False), ("partner/partner-as-receive.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑨ 도면 작업실 AS 도면 시작 사진(workbench-as) ─────────────────────
def test_drawing_workbench_as_start_photo(browser, photos) -> None:
    body = ('<div id="dw-as-card" data-order-id="5"><form data-dw-as-start-form>'
            '<textarea data-dw-as-content>AS 접수</textarea><input type="file" multiple data-dw-as-photos>'
            '<button type="submit" id="go">시작</button></form><div data-dw-as-status class="d-none"></div></div>')

    def drive(page):
        page.set_input_files("[data-dw-as-photos]", photos)
        page.click("#go")

    api = [("POST", r"/drawing/as/start$", {"success": True, "data": {"registered_as": True, "reception_log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("drawing/workbench-as.js", False)], drive, api=api))


# ── ⑩ 폰 시공 탭 재시공 접수(remake-report) ─────────────────────────────
_REMAKE_GUARD = "    if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return { ids: [], failed: st.files.length };\n"


def _remake_screen(browser, files, r2=True, replacements=()):
    sheet = _render("construction/partials/remake_report_sheet.html")
    body = '<button type="button" id="open" data-remake-open="5">재시공 접수</button>' + sheet

    def drive(page):
        page.click("#open")
        page.wait_for_selector("[data-remake-item]", state="attached", timeout=10000)
        page.click('[data-remake-reason="make"]')
        _pick(page, ".fld-rm-add__box", files)  # [+] 사진 더하기
        page.check("[data-remake-item]")
        page.click('[data-remake-act="submit"]')

    api = [
        ("GET", r"/api/orders/5/remake/form$", {"success": True, "data": {"items": [{"ref": "r1", "name": "장", "spec": ""}]}}),
        ("POST", r"/api/orders/5/remake$", {"success": True, "data": {}}),
    ]
    return _run_screen(browser, body, [_UP, ("construction/foms-remake-report.js", True)], drive, api=api, r2=r2,
                       replacements=replacements, expect=len(files))


@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_construction_remake_report_photo(browser, photos, r2) -> None:
    _check(_remake_screen(browser, photos, r2))


# ── ⑪ AS 대시보드 폰 재접수 시트(as-reintake-sheet) ───────────────────
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_as_reintake_sheet_photo(browser, photos, r2) -> None:
    sheet = _render("cs/partials/as_reintake_sheet.html")
    body = ('<button type="button" id="open" data-as-reintake-open data-order-id="5" data-as-next-cycle-no="2" '
            'data-as-customer-name="가">AS 접수</button>' + sheet)

    def drive(page):
        page.click("#open")
        page.fill("[data-as-reintake-content]", "문짝이 다시 처졌어요")
        _pick(page, "[data-as-reintake-photo]", photos)
        page.click("[data-as-reintake-submit]")

    api = [("POST", r"/api/orders/5/as/register$", {"success": True, "reception_log_id": 9, "cycle_no": 2})]
    _check(_run_screen(browser, body, [_UP, ("cs/as-reintake-sheet.js", False)], drive, api=api, r2=r2))


# ── ⑫ AS 기사 화면 완결 · 미결 판정(as-installer-verdict) — 목록 줄을 누른 것만 페이지 몫으로 부른다 ──
@pytest.mark.parametrize("r2", _R2, ids=_R2_IDS)
def test_as_installer_verdict_photo(browser, photos, r2) -> None:
    lines = (TPL / "cs/partials/as_installer_body.html").read_text(encoding="utf-8").splitlines()
    vsheet = "\n".join(lines[43:57])
    assert "data-asi-vsheet" in vsheet and "data-v-save" in vsheet
    body = '<div data-asi-root><div class="asi-detail" data-asi-detail hidden></div>' + vsheet + "</div>"
    pane = ('<div class="asi-dpane" data-asi-name="가" data-asi-round="1" data-asi-order="5">'
            '<button type="button" data-asi-verdict="ok">완결</button></div>')

    def drive(page):
        page.evaluate("window.FomsAsInstaller.openDetail(5)")
        page.click('[data-asi-verdict="ok"]')
        _pick(page, "[data-v-photo]", photos)
        page.click("[data-v-save]")

    api = [
        ("GET", r"/erp/as/installer-detail/5$", {"__html": pane}),
        ("POST", r"/api/orders/5/as/installer-verdict$", {"success": True, "data": {"log_id": 9}}),
    ]
    scripts = [_UP, ("cs/as-installer-detail.js", False), ("cs/as-installer-verdict.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api, r2=r2))


# ── ⑬ 완료 화면 카드 [사진 더 올리기](completion-viewer) ───────────────
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_completion_more_photos(browser, photos, direct) -> None:
    body = (f'<div class="erp-completion" data-completion-view="field" data-can-upload="true" '
            f'data-direct-upload="{"true" if direct else "false"}"><div data-cmp-tabs></div><section data-cmp-ring></section>'
            '<div id="erp-completion-list"></div><button data-cmp-more hidden></button></div>')
    order = {"id": 5, "status": "COMPLETED", "completed_at": "2026-12-18T10:00:00", "customer_name": "가",
             "photo_count": 0, "this_week": True}
    api = [("GET", r"/api/orders/completion$", {"success": True, "orders": [order], "as_visits": [], "data": {
        "today": "2026-12-18", "week": {"total": 1, "done": 1, "as": 0, "left": 0, "label": ""}}})]

    def drive(page):
        page.wait_for_selector('[data-cmp-upload="5"]', state="attached", timeout=10000)
        _pick(page, '[data-cmp-upload="5"]', photos)

    scripts = [_UP, ("cs/completion-cards.js", False), ("cs/completion-as-visit.js", False), ("cs/completion-desk.js", False),
               ("cs/completion-viewer.js", False), ("cs/completion-settle.js", False), ("cs/completion-feed.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑭ AS 대시보드 [도면팀 부탁] 팝업(as-dashboard-drawing-request) ─────
def test_as_dashboard_drawing_request_photo(browser, photos) -> None:
    body = ('<div data-order-id="5"><button type="button" id="open" data-as-drawing-request data-as-received="12-01">'
            '도면팀 부탁</button></div><div id="saveToast"><span id="toastMessage"></span></div>')

    def drive(page):
        page.click("#open")
        _pick(page, '.erp-as-drawing-req-pop [data-act="pick"]', photos)
        page.wait_for_timeout(300)
        page.click('.erp-as-drawing-req-pop [data-act="send"]')

    api = [("POST", r"/api/orders/5/drawing/as/request$", {"success": True, "data": {"request_log_id": 9, "state": {"words": []}}})]
    scripts = [_UP, ("cs/as-attachment-order.js", False), ("cs/as-dashboard-drawing-request.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=api))


# ── ⑮ AS 대시보드 본체(as-dashboard.js, 4천 줄) ─────────────────────────
_AS_BODY = ('<div id="saveToast"><span id="toastMessage"></span></div>'
            '<div data-order-id="5"><button type="button" class="as-photos-btn" data-order-id="5">사진</button></div>'
            '<div class="modal" id="asErpAttachmentsCategoryModal"><div id="erp-attachments-category-tabs"></div>'
            '<div id="erp-attachments-category-gallery"></div><button type="button" id="as-modal-upload-btn">올리기</button>'
            '<input type="file" multiple hidden id="as-modal-upload-input"><div id="as-modal-upload-status"></div></div>')
_AS_API = [
    ("POST", r"/api/orders/5/as/upload-anchor$", {"success": True, "as_log_id": 9, "next_sort_order": 0}),
]


def test_as_dashboard_photo_modal_upload(browser, photos) -> None:
    """사진 창 [올리기] — 실제 단추로 몬다."""
    def drive(page):
        page.click(".as-photos-btn")
        page.wait_for_timeout(500)
        _pick(page, "#as-modal-upload-btn", photos)

    _check(_run_screen(browser, _AS_BODY, [_UP, ("cs/as-dashboard.js", True)], drive, api=_AS_API))


_AS_LOG_EXPORT = ("        return result;\n      }\n\n      function dockController(form) {",
                  "        return result;\n      }\n      window.__asUploadAsLogFiles = uploadAsLogFiles;\n\n      function dockController(form) {")


def test_as_dashboard_log_files_upload(browser, photos) -> None:
    """AS 기록 줄에 붙이는 사진(uploadAsLogFiles) — 기록 칸 틀이 무거워 그 함수만 실제 스크립트째 실은 채 꺼내 부른다."""
    def drive(page):
        page.set_input_files("#probe-files", photos)
        page.evaluate("window.__asUploadAsLogFiles('5', 9, Array.from(document.getElementById('probe-files').files), null, {})")

    body = _AS_BODY + '<input type="file" multiple id="probe-files">'
    _check(_run_screen(browser, body, [_UP, ("cs/as-dashboard.js", True)], drive, api=_AS_API, replacements=[_AS_LOG_EXPORT]))


# ── 음성 대조: 줄이기 샛길을 넣으면 위 시험이 잡아야 한다 ─────────────
def test_negative_drawing_request_skip_shrink_is_caught(browser, photos) -> None:
    bad = [("function shrink(file) {", "function shrink(file) { if (file.size < 20000000) { return Promise.resolve(file); }")]
    with pytest.raises(AssertionError, match="그대로 나갔다"):  # 원본(약 5MB)이 나간 것을 잡는다
        _check(_drawing_request_screen(browser, photos, replacements=bad))


def test_negative_complete_gate_single_original_is_caught(browser, photos) -> None:
    bad = [(_GATE_INSERT,
            "    if (files.length === 1) { var fd1 = new FormData(); fd1.append('file', files[0]); "
            "fetch('/api/orders/' + orderId + '/attachments', {method:'POST', body: fd1}); return; }\n" + _GATE_INSERT)]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_gate_screen(browser, photos[:1], True, replacements=bad), expect=1)


def test_negative_complete_gate_many_originals_is_caught(browser, photos) -> None:
    """반례 A: 두 장 이상이면 원본을 폼으로 보내고 끝낸다(완료 창은 두 장 이상이 정상)."""
    bad = [(_GATE_INSERT,
            '    if (files.length >= 2) { files.forEach(function (f) { var fdx = new FormData(); fdx.append("file", f); '
            'fetch("/api/orders/" + orderId + "/attachments", {method: "POST", body: fdx}); }); return; }\n' + _GATE_INSERT)]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_gate_screen(browser, photos, True, replacements=bad))


def test_negative_remake_report_original_is_caught(browser, photos) -> None:
    """반례 B: 재시공 접수 사진을 줄이지 않고 원본 폼으로 보낸다."""
    bad = [(_REMAKE_GUARD, _REMAKE_GUARD
            + '    await Promise.all(st.files.map(function (it) { var fdy = new FormData(); fdy.append("file", it.file); '
            'return fetch("/api/orders/" + orderId + "/attachments", {method: "POST", body: fdy}); }));\n'
            "    return { ids: [], failed: 0 };\n")]
    with pytest.raises(AssertionError, match="그대로 나갔다"):
        _check(_remake_screen(browser, photos, replacements=bad))



# ── ⑯ 주문 화면 제품 줄 [즉시 추가](erp-order-shared.js) ───────────────
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_order_item_attachment_photo(browser, photos, direct) -> None:
    body = (f'<div id="erp-order-config" data-order-id="5" data-erp-order-enabled="true" '
            f'data-use-direct-upload="{"true" if direct else "false"}" data-erp-order-draft-mode="false"></div>'
            '<div id="erp-items"><div class="erp-item-row">'
            '<input type="file" class="d-none erp-item-attachments-input" accept="image/*" multiple data-foms-no-capture '
            'onchange="erpUploadItemAttachmentsPromptless(this)">'
            '<button type="button" id="add" onclick="this.previousElementSibling.click()">즉시 추가</button>'
            '<div class="erp-item-attachments-gallery"></div></div></div>')
    pre = "window.ORDER_ID = 5; window.ERP_ORDER_ENABLED = true;"
    _check(_run_screen(browser, body, [_UP, ("orders/erp-order-shared.js", False)], lambda page: _pick(page, "#add", photos),
                       pre_js=pre))


# ── ⑰ 주문 대시보드 [수정 요청] 창 참고 사진(erp-dashboard-drawing.js) ──
_REVISION_API = [
    ("POST", r"/drawing-gateway/complete$", {"success": True, "file": {"key": "k", "filename": "a.jpg"}}),
    ("POST", r"/drawing-gateway-upload$", {"success": True, "file": {"key": "k", "filename": "a.jpg"}}),
    ("POST", r"/request-revision(/edit)?$", {"success": True, "data": {}}),
]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_order_dashboard_revision_request_photo(browser, photos, direct) -> None:
    lines = (TPL / "orders/partials/dashboard_modals.html").read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if 'id="erpDrawingRevisionModal"' in ln)
    end = next(i for i in range(start, len(lines)) if "Drawing Transfer Modal" in lines[i])
    modal = "\n".join(lines[start:end])
    assert "{{" not in modal and "submitDrawingRevision()" in modal
    body = (f'<div id="erp-dashboard-config" data-use-direct-upload="{"true" if direct else "false"}"></div>'
            '<button type="button" id="open" onclick="openRevisionRequestModal(5)">수정 요청</button>' + modal)
    pre = ("window.getDrawingCurrentFiles = function () { return []; };"
           "window.renderRevisionTargetSelector = function () {};"
           "window.getDrawingTargetNumber = function () { return null; };"
           "window.showErpToast = function () {};")

    def drive(page):
        page.click("#open")
        page.fill("#drawing-revision-note", "거실장 높이 바꿔 주세요")
        page.set_input_files("#drawing-revision-files", photos)
        page.click('button[onclick="submitDrawingRevision()"]')

    scripts = [_UP, ("orders/dashboard/erp-dashboard-drawing.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=_REVISION_API, pre_js=pre))


# ── ⑱ 도면 작업실 [수정요청 고치기] 새 사진(작업실 인라인 스크립트 + drawing-revision-edit.js) ──
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_drawing_workbench_revision_edit_photo(browser, photos, direct) -> None:
    cfg = {"use_direct_upload": direct, "order_id": 5, "drawing_status": "", "drawing_files": [], "history_json": [],
           "current_order_assignee_ids": []}
    body = ('<script id="erp-drawing-workbench-config" type="application/json">' + json.dumps(cfg) + "</script>"
            '<div class="modal" id="dwRevisionEditModal" data-order-id="5" data-drawing-count="1" data-edit-revision="{}">'
            '<textarea id="dw-edit-note"></textarea><div data-edit-files></div>'
            '<input type="file" id="dw-edit-new-files" multiple>'
            '<div data-edit-status></div><div data-edit-error></div>'
            '<button type="button" data-edit-submit>고친 요청 보내기</button></div>')

    def drive(page):
        page.fill("#dw-edit-note", "문짝 색을 바꿔 주세요")
        page.set_input_files("#dw-edit-new-files", photos)
        page.click("[data-edit-submit]")

    scripts = [_UP, ("templates/drawing/partials/workbench_detail_body.html::fomsDrawingUploadRevisionFiles", False),
               ("foms/drawing-revision-edit.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=_REVISION_API))


# ── ⑲ 주문 고치기 화면 [도면] 탭 사진 한 장(edit_order.html 인라인 스크립트) ──
@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_edit_order_blueprint_photo(browser, photos, direct) -> None:
    lines = (TPL / "orders/partials/edit_order_body.html").read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if 'id="blueprint-upload-area"' in ln)
    end = next(i for i in range(start, len(lines)) if 'id="blueprint-upload-progress-bar"' in lines[i]) + 3
    area = "\n".join(lines[start:end]).replace("{{ order.id }}", "5")
    assert "{{" not in area and "{%" not in area
    assert 'id="blueprint-file-input"' in area and "multiple" not in area  # 한 장만 받는 칸
    pre = f"var ORDER_ID = 5; var USE_DIRECT_UPLOAD = window.USE_DIRECT_UPLOAD = {'true' if direct else 'false'};"
    api = [("POST", r"/api/orders/5/blueprint(/complete)?$", {"success": True, "url": "/x.jpg"})]
    scripts = [_UP, ("templates/orders/edit_order.html::uploadBlueprint", False)]
    _check(_run_screen(browser, area, scripts, lambda page: _pick(page, "#blueprint-upload-area > div", photos[:1]),
                       api=api, expect=1, pre_js=pre), expect=1)

# ── 빠짐 막기: 파일을 서버로 보내는 스크립트는 위 화면 시험이 몰아 보거나, 아래 표에 까닭이 있어야 한다 ──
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
    "static/js/orders/estimate-preview.js": "견적서 화면을 갈무리한 PNG 한 장이다(서버도 image/png 만 받는다)",
    "static/js/shipment/orderer-logos.js": "발주사 로고 파일이다(서버가 2MB 넘으면 거절한다)",
    "static/js/runtime/erp-shell.js": "검색 폼 값을 주소 뒤에 붙일 뿐 파일을 보내지 않는다",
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


def _driven_files() -> set:
    """이 시험 파일이 화면째 실어 몬 스크립트 — 시험 글의 (경로, True|False) 짝에서 뽑는다."""
    own = Path(__file__).read_text(encoding="utf-8")
    out = set()
    for rel in re.findall(r'\(\s*"([^"]+\.(?:js|html)[^"]*)"\s*,\s*(?:True|False)\s*\)', own):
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
