"""화면마다 사람처럼 사진을 골라 올렸을 때, 서버(또는 R2)로 실제로 나간 사진이 작아졌는지 진짜 크롬으로 잰다.

test_upload_shrink_real_browser.py 는 공용 올리기 함수(upload-progress.js)를 직접 불러 잰다. 이 파일은 한 걸음 더 들어가
화면 스크립트 실물(static/js/...)을 그대로 싣고 단추 · 사진 칸을 사람처럼 몬다(set_input_files · click · 화면이 내놓은 함수).
페이지가 내보낸 요청 몸을 모두 가로채 JPEG · PNG 를 꺼내고, 하나하나 900KB 아래 · 긴 변 1920px 이하인지 본다.
사진이 한 장도 안 나갔으면 실패다.

화면 틀(DOM)은 실제 템플릿에서 필요한 만큼만 옮기고, 서버 답은 foms/api 의 실제 꼴대로 흉내 낸다.
음성 대조: 줄이기를 건너뛰는 샛길을 스크립트 글에 끼워 넣으면 이 시험이 실패해야 한다(맨 아래 두 시험).

건너뛴 곳(⑩): remake-report · as-reintake-sheet · as-installer-verdict · completion-viewer · as-dashboard-drawing-request ·
as-dashboard.js — 모두 같은 공용 올리기(fomsUploadOrderAttachmentsBatch · compressImageFile)를 부르는 곳이라
test_upload_shrink_real_browser.py 의 '부르는 곳 전수' 시험이 이미 잰다. as-dashboard.js 는 4천 줄이 넘어 AS 화면 전체 틀이
있어야 돌아서 이번에는 화면째 몰지 않았다.
"""
from __future__ import annotations

import io
import json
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
    """요청 몸 하나에서 사진(JPEG · PNG)을 모두 꺼내 (바이트 수, 가로, 세로) 로 돌려준다."""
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
        out.append((end - k, w, h))
        i = end


def _check(sent, expect: int = 1):
    """나간 사진이 expect 장 이상이고, 하나하나 900KB 아래 · 긴 변 1920px 이하인지 본다."""
    photos = [p for _url, body in sent for p in _photos_in(body)]
    where = sorted({url for url, body in sent if _photos_in(body)})
    assert len(photos) >= expect, f"사진이 {len(photos)}장만 나갔다(기대 {expect}장 이상). 요청: {[u for u, _ in sent]}"
    for size, w, h in photos:
        assert size < LIMIT_BYTES, f"{size // 1024}KB 사진이 그대로 나갔다({w}x{h}, {where})"
        assert max(w, h) <= LIMIT_SIDE, f"긴 변 {max(w, h)}px 사진이 나갔다({size // 1024}KB, {where})"
    print(f"\n  나간 사진: {[(s // 1024, max(w, h)) for s, w, h in photos]} (KB, 긴 변) → {where}")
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
    return (JS / rel).read_text(encoding="utf-8")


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


def _run_screen(browser, body_html, scripts, drive, api=(), r2=True, replacements=(), expect=1, wait_s=45):
    """화면을 싣고 drive(page) 로 사람처럼 몬 뒤, 사진을 담은 요청 몸 목록 [(url, body)] 를 돌려준다.

    scripts: [(static/js 아래 경로, 바꿀 것 여부)] — replacements 는 True 로 표시한 스크립트에만 적용한다.
    api: [(방법, 주소 정규식, 답)] — 위에서부터 먼저 맞는 것으로 답한다.
    """
    parts = [_inline(_STUBS)]
    for rel, patch in scripts:
        src = _read(rel)
        if patch:
            for old, new in replacements:
                assert old in src, f"바꿀 글을 못 찾음: {rel}: {old!r}"
                src = src.replace(old, new, 1)
        parts.append(_inline(src))
    html = ("<!doctype html><html><head><meta charset='utf-8'></head><body>" + body_html + "".join(parts) + "</body></html>")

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
def big_photo():
    data = _encode(_natural_photo(), "JPEG", quality=95)
    assert len(data) > 3 * 1024 * 1024  # 폰 원본 크기(약 5MB)
    return {"name": "big.jpg", "mimeType": "image/jpeg", "buffer": data}


_UP = ("runtime/upload-progress.js", False)
_DIRECT = [True, False]
_DIRECT_IDS = ["r2-direct", "form-fallback"]


# ── ① 시공 완료 준비 시트(complete-gate) ─────────────────────────────
_GATE_INSERT = "    window.fomsUploadOrderAttachmentsBatch({\n      orderId: orderId,"


def _gate_screen(browser, photo, direct, replacements=()):
    sheet = _strip_jinja_comment((TPL / "construction/partials/complete_gate_sheet.html").read_text(encoding="utf-8"))
    body = (f'<div id="foms-construction-config" hidden data-foms-direct-upload="{"true" if direct else "false"}"></div>' + sheet)

    def drive(page):
        page.evaluate("window.openCompleteGate(5)")
        page.wait_for_timeout(300)
        page.set_input_files('[data-foms-cgate-input="after"]', [photo])

    api = [
        ("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {"construction": {"evidence": {}}}}),
        ("POST", r"/construction/evidence$", {"success": True, "data": {"data": {}}}),
    ]
    return _run_screen(browser, body, [_UP, ("construction/foms-complete-gate.js", True)], drive, api=api,
                       replacements=replacements)


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_complete_gate_sheet(browser, big_photo, direct) -> None:
    _check(_gate_screen(browser, big_photo, direct))


# ── ② 시공 대시보드 — 폰 '사진 다시 올리기' · PC 시공 완료 창(executeBatchUpload) ──
def _dashboard_body(direct) -> str:
    lines = (TPL / "construction/partials/modals.html").read_text(encoding="utf-8").splitlines()
    modals = "\n".join(lines[25:96])
    assert "erpConstructionCompleteModal" in modals and "erpConstructionReuploadModal" in modals
    return (f'<div id="foms-construction-config" hidden data-foms-direct-upload="{"true" if direct else "false"}"></div>'
            '<button type="button" class="erp-construction-action" id="btn-reupload" data-order-id="5" '
            'data-action="reuploadConstructionPhotos">사진 다시 올리기</button>'
            '<button type="button" class="erp-construction-action" id="btn-complete" data-order-id="5" '
            'data-action="completeConstruction">시공 완료</button>' + modals)


_DASH_API = [("POST", r"/construction/complete$", {"success": True, "data": {}})]


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_phone_reupload(browser, big_photo, direct) -> None:
    def drive(page):
        page.click("#btn-reupload")
        page.set_input_files("#erp-cons-reupload-input", [big_photo])
        page.click("#erp-cons-reupload-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


@pytest.mark.parametrize("direct", _DIRECT, ids=_DIRECT_IDS)
def test_construction_dashboard_pc_complete_modal(browser, big_photo, direct) -> None:
    def drive(page):
        page.click("#btn-complete")
        page.set_input_files("#erp-cons-complete-input", [big_photo])
        page.click("#erp-cons-complete-btn", force=True)

    _check(_run_screen(browser, _dashboard_body(direct), [_UP, ("construction/dashboard.js", False)], drive, api=_DASH_API))


# ── ③ 생산 화면 도면 수정 요청 사진(drawing-request) ──────────────────
def _drawing_request_screen(browser, photo, replacements=()):
    lines = (TPL / "production/partials/home_parts_overlays.html").read_text(encoding="utf-8").splitlines()
    overlay = "\n".join(lines[39:62]).replace("{{ no_tr() }}", "")
    assert "data-pp-rq " in overlay and "data-pp-rq-send" in overlay
    body = ('<div data-foms-prod-home><div data-pp-card data-order-id="5" data-no="1">'
            "<span data-pp-req data-pp-req-opts='[{\"no\":1,\"sheet_id\":1}]'></span></div>" + overlay + "</div>")

    def drive(page):
        page.evaluate("window.FomsPartRequest.open(document.querySelector('[data-pp-req]'))")
        page.set_input_files("[data-pp-rq-file]", [photo])

    api = [("POST", r"/production/drawing-request/photo$", {"success": True, "data": {"file": {"key": "k", "filename": "a.jpg"}}})]
    return _run_screen(browser, body, [_UP, ("production/foms-production-drawing-request.js", True)], drive, api=api,
                       replacements=replacements)


def test_production_drawing_request_photo(browser, big_photo) -> None:
    _check(_drawing_request_screen(browser, big_photo))


# ── ④ 생산 불량 알리기(defect-report) ─────────────────────────────────
@pytest.mark.parametrize("r2", [True, False], ids=["r2-direct", "r2-off-fallback"])
def test_production_defect_report_photo(browser, big_photo, r2) -> None:
    sheet = _render("production/partials/defect_report_sheet.html", defect_reasons=["찍힘"])
    body = ('<div data-foms-prod-sheet-page data-order-id="5"><button type="button" id="open" data-foms-defect-open>불량</button></div>'
            + sheet)

    def drive(page):
        page.click("#open")
        page.click("[data-foms-defect-report-reason]")
        page.set_input_files("[data-foms-defect-report-file]", [big_photo])
        page.click("[data-foms-defect-report-send]")

    api = [("POST", r"/production/defect$", {"success": True, "data": {}})]
    _check(_run_screen(browser, body, [_UP, ("production/foms-production-defect-report.js", False)], drive, api=api, r2=r2))


# ── ⑤ 폰 시공 탭 AS 처리 완료(foms-as-done) ───────────────────────────
@pytest.mark.parametrize("r2", [True, False], ids=["r2-direct", "r2-off-fallback"])
def test_construction_as_done_photo(browser, big_photo, r2) -> None:
    site = {"id": 5, "as_done": {"state": "open", "can_complete": True, "reception": {"text": "", "by": ""}, "done": None}}
    inner = _render("construction/partials/mobile_as_done.html", site=site)
    body = ('<div data-fld-detail>' + inner
            + '<button type="button" id="submit" data-asdone-act="submit" disabled>AS 처리 완료</button></div>')

    def drive(page):
        page.fill("[data-asdone-text]", "경첩 갈았습니다")
        page.set_input_files("[data-asdone-file]", [big_photo])
        page.click("#submit")

    api = [("POST", r"/as/installer-done$", {"success": True, "data": {"log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("construction/foms-as-done.js", False)], drive, api=api, r2=r2))


# ── ⑥ 주문 마법사 실측 사진(wizard-attachments) ───────────────────────
def test_order_wizard_attachment_photo(browser, big_photo) -> None:
    body = ('<div id="wiz"><div data-product-index="0"><input type="file" multiple data-wizard-attachment-input>'
            '<div data-wizard-attachment-preview></div></div></div>')

    def drive(page):
        page.evaluate("window.FomsWizardAttachments.bindAll(document.getElementById('wiz'), 'dk', null)")
        page.set_input_files("[data-wizard-attachment-input]", [big_photo])

    api = [("POST", r"/api/erp/order-draft/attachments$", {"success": True, "data": {"tmp_key": "t", "filename": "a.jpg", "view_url": ""}})]
    _check(_run_screen(browser, body, [_UP, ("foms/wizard-attachments.js", False)], drive, api=api))


# ── ⑦ 태블릿 실측 입력 현장 사진(tablet-measure-form) ─────────────────
def test_tablet_measure_form_scene_photo(browser, big_photo) -> None:
    body = ('<div class="foms-tablet-measure-detail"><div data-foms-tablet-measure-status></div>'
            '<div data-foms-tablet-measure-detail></div></div>')

    def drive(page):
        page.evaluate("window.FomsTabletMeasureForm.load(5, {})")
        page.wait_for_selector('input[data-tmf-upload="scene"][multiple]', state="attached", timeout=10000)
        page.set_input_files('input[data-tmf-upload="scene"][multiple]', [big_photo])

    api = [("GET", r"/api/orders/5/structured$", {"success": True, "structured_data": {
        "items": [{"name": "장"}], "parties": {"orderer": {"name": "가"}}}, "mutation_version": 1})]
    _check(_run_screen(browser, body, [_UP, ("foms/tablet-measure-form.js", False)], drive, api=api))


# ── ⑧ 협력사 화면(partner-portal · partner-as-receive, 줄이기는 partner-upload-shrink) ──
_PARTNER = [_UP, ("partner/partner-upload-shrink.js", False)]


def test_partner_revision_request_photo(browser, big_photo) -> None:
    body = ('<form data-pp-post-url="/api/partner/orders/5/revision" data-pp-confirm="보낼까요?">'
            '<textarea name="note">고쳐 주세요</textarea><input type="file" name="photos" multiple>'
            '<button type="submit" id="go">보내기</button><p data-pp-status></p></form>')

    def drive(page):
        page.set_input_files('input[name="photos"]', [big_photo])
        page.click("#go")

    _check(_run_screen(browser, body, _PARTNER + [("partner/partner-portal.js", False)], drive))


def test_partner_more_files_photo_zone(browser, big_photo) -> None:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TPL)), undefined=jinja2.ChainableUndefined)
    zone = env.from_string("{% from 'partner/partials/photo_zone.html' import photo_zone %}"
                           "{{ photo_zone('common', '사진', 'image/*', '아직 없음') }}").render()
    body = ('<p id="ppStatus"></p><form id="ppMoreFiles" data-upload-url="/api/partner/orders/5/files">' + zone
            + '<button type="submit" id="go">올리기</button></form>')

    def drive(page):
        page.set_input_files("[data-pp-photo-input]", [big_photo])
        page.wait_for_timeout(300)
        page.click("#go")

    scripts = _PARTNER + [("partner/partner-photo-stage.js", False), ("partner/partner-portal.js", False)]
    _check(_run_screen(browser, body, scripts, drive, api=[("POST", r"/files$", {"success": True})]))


def test_partner_as_receive_photo(browser, big_photo) -> None:
    modal = _render("partner/partials/as_receive_modal.html")
    body = '<button type="button" id="open" data-pp-as-open="/api/partner/orders/5/as">AS 접수</button>' + modal

    def drive(page):
        page.click("#open")
        page.wait_for_selector("#ppAsContent", state="visible", timeout=10000)
        page.fill("#ppAsContent", "문짝이 처졌어요")
        page.set_input_files("#ppAsFiles", [big_photo])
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
def test_drawing_workbench_as_start_photo(browser, big_photo) -> None:
    body = ('<div id="dw-as-card" data-order-id="5"><form data-dw-as-start-form>'
            '<textarea data-dw-as-content>AS 접수</textarea><input type="file" multiple data-dw-as-photos>'
            '<button type="submit" id="go">시작</button></form><div data-dw-as-status class="d-none"></div></div>')

    def drive(page):
        page.set_input_files("[data-dw-as-photos]", [big_photo])
        page.click("#go")

    api = [("POST", r"/drawing/as/start$", {"success": True, "data": {"registered_as": True, "reception_log_id": 9}})]
    _check(_run_screen(browser, body, [_UP, ("drawing/workbench-as.js", False)], drive, api=api))


# ── 음성 대조: 줄이기 샛길을 넣으면 위 시험이 잡아야 한다 ─────────────
def test_negative_drawing_request_skip_shrink_is_caught(browser, big_photo) -> None:
    bad = [("function shrink(file) {", "function shrink(file) { if (file.size < 20000000) { return Promise.resolve(file); }")]
    with pytest.raises(AssertionError, match="그대로 나갔다"):  # 원본(약 5MB)이 나간 것을 잡는다
        _check(_drawing_request_screen(browser, big_photo, replacements=bad))


def test_negative_complete_gate_single_original_is_caught(browser, big_photo) -> None:
    bad = [(_GATE_INSERT,
            "    if (files.length === 1) { var fd1 = new FormData(); fd1.append('file', files[0]); "
            "fetch('/api/orders/' + orderId + '/attachments', {method:'POST', body: fd1}); return; }\n" + _GATE_INSERT)]
    with pytest.raises(AssertionError, match="그대로 나갔다"):  # 원본(약 5MB)이 나간 것을 잡는다
        _check(_gate_screen(browser, big_photo, True, replacements=bad))
