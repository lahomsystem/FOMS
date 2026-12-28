"""사진 줄이기를 진짜 브라우저에서 돌려 크기와 화질을 잰다(2026-12-18, 판정 일꾼: 글자만 보는 시험으론 화질 저하를 못 잡음).

사장님 원문 목표: "폰으로 찍은 초고화질 사진(5~10MB)을 눈에 띄는 화질 저하 없이 가벼운 용량(수백 KB)으로 자동 압축·축소".
공용 줄이기(static/js/runtime/upload-progress.js 의 compressImageFile)를 크롬에서 그대로 부른다.
주 CI 에는 브라우저가 없어 건너뛴다(이 컴퓨터 · 판정 일꾼이 돌린다).
"""
from __future__ import annotations

import base64
import io
import json
import math
import re
from pathlib import Path

import pytest

from tests.domains._upload_new_code import new_ts_sources

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "static/js/runtime/upload-progress.js"

_RUN = """async ([name, b64, type, pngToJpeg]) => {
  const bin = atob(b64); const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const f = new File([bytes], name, {type});
  const o = await window.compressImageFile(f, {quality: 0.8, pngToJpeg});
  const ab = new Uint8Array(await o.arrayBuffer()); let st = '';
  for (let i = 0; i < ab.length; i += 0x8000) st += String.fromCharCode.apply(null, ab.subarray(i, i + 0x8000));
  return {size: o.size, type: o.type, name: o.name, b64: btoa(st)};
}"""


def _photo(width: int = 4032, height: int = 3024):
    """결이 고운 폰 사진 흉내(방충망 · 블라인드 같은 2~3픽셀 무늬 + 잡티). 무늬가 고울수록 거칠게 줄이면 바둑판 무늬가 생긴다."""
    rng = np.random.default_rng(1218)
    x = np.arange(width)[None, :]
    y = np.arange(height)[:, None]
    base = 128 + 55 * np.sin(2 * np.pi * x / 2.6) * np.cos(2 * np.pi * y / 3.1) + 30 * np.sin(2 * np.pi * (x + y) / 900)
    noisy = base[..., None] * np.array([1.0, 0.95, 0.9]) + rng.normal(0, 6, (height, width, 3))
    return np.clip(noisy, 0, 255).astype(np.uint8)


def _natural_photo(width: int = 4032, height: int = 3024):
    """무늬 없는 보통 사진 흉내(자연 사진의 1/f 결 + 벽 · 가구 같은 곧은 모서리와 색 면 + 센서 잡티, JPG 95 로 약 5MB).

    결이 고운 _photo() 는 JPG 품질을 낮출수록 무늬가 뭉개져 점수가 오히려 오른다(0.8 32dB → 0.4 37dB).
    그래서 '화질을 낮추면 잡히는가'는 이 그림으로 잰다(크롬 실측 0.8 29.7 · 0.6 28.6 · 0.4 27.9 · 0.1 24.9dB, 2026-12-18 판정).
    저장소가 공개라 실제 현장 사진 대신 만든 그림을 쓴다."""
    from PIL import ImageDraw, ImageFilter

    rng = np.random.default_rng(1218)
    fy = np.fft.fftfreq(height)[:, None]
    fx = np.fft.rfftfreq(width)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1
    chans = []
    for _ in range(3):
        spec = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) / f
        spec[0, 0] = 0
        ch = np.fft.irfft2(spec, s=(height, width))
        chans.append((ch - ch.mean()) / ch.std())
    im = Image.fromarray(np.clip(128 + 40 * np.stack(chans, -1), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(40):
        x0, y0 = rng.integers(0, width - 400), rng.integers(0, height - 300)
        fill = tuple(int(v) for v in rng.integers(0, 255, 3))
        d.rectangle([x0, y0, x0 + rng.integers(100, 900), y0 + rng.integers(80, 700)], fill=fill, outline=(20, 20, 20), width=6)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    arr = np.asarray(im).astype(float) + rng.normal(0, 5, (height, width, 3))
    return np.clip(arr, 0, 255).astype(np.uint8)


def _encode(arr, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, fmt, **kw)
    return buf.getvalue()


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        pg = browser.new_page()
        sent: list[bytes] = []  # 브라우저가 서버(/api/orders/<번호>/attachments)로 실제 보낸 몸

        def _serve(route):
            req = route.request
            if req.url.endswith("/index.html"):
                return route.fulfill(body="<!doctype html><html><body></body></html>", content_type="text/html")
            # 운영 · 스테이징 기본 길(R2 직접 올리기): 올릴 주소를 받고 → R2 로 PUT → 다 됐다고 알림
            if req.url.endswith("/api/upload/session/batch"):
                files = json.loads(req.post_data)["files"]
                sessions = [{"client_id": f["client_id"], "upload_url": "http://probe.local/r2put", "key": "k"} for f in files]
                return route.fulfill(body=json.dumps({"success": True, "sessions": sessions}), content_type="application/json")
            if req.url.endswith("/r2put"):
                sent.append(req.post_data_buffer or b"")
                return route.fulfill(status=200, body="")
            if "/attachments/complete" in req.url:
                return route.fulfill(body='{"success": true, "attachment": {"id": 1}}', content_type="application/json")
            # R2 가 없을 때 쓰는 예비 길(서버로 폼 올리기)
            if req.method == "POST" and "/attachments" in req.url:
                sent.append(req.post_data_buffer or b"")
                return route.fulfill(body='{"success": true, "data": {"attachment": {"id": 1}}}', content_type="application/json")
            return route.fulfill(status=404, body="")

        pg.route("http://probe.local/**", _serve)
        pg.goto("http://probe.local/index.html")
        pg.add_script_tag(content=SCRIPT.read_text(encoding="utf-8"))
        pg.sent = sent  # 브라우저가 실제로 내보낸 사진 몸(R2 PUT 또는 폼 올리기)
        yield pg
        browser.close()


def _shrink(page, name: str, data: bytes, mime: str, png_to_jpeg: bool):
    r = page.evaluate(_RUN, [name, base64.b64encode(data).decode(), mime, png_to_jpeg])
    out = base64.b64decode(r["b64"])
    return r, out, Image.open(io.BytesIO(out))


def _psnr(out_img, src) -> float:
    ref = np.asarray(Image.fromarray(src).resize(out_img.size, Image.LANCZOS)).astype(float)
    got = np.asarray(out_img.convert("RGB")).astype(float)
    return 10 * math.log10(255 ** 2 / np.mean((got - ref) ** 2))


def test_big_phone_photo_shrinks_to_hundreds_of_kb_without_visible_loss(page) -> None:
    src = _photo()
    data = _encode(src, "JPEG", quality=95)
    assert 5 * 1024 * 1024 <= len(data) <= 12 * 1024 * 1024, len(data)  # 원문의 5~10MB 대
    r, out, img = _shrink(page, "IMG_1218.jpg", data, "image/jpeg", True)
    assert r["type"] == "image/jpeg"
    assert max(img.size) == 1920
    assert len(out) < 900 * 1024, len(out)  # 수백 KB
    # 기본값('낮음')으로 줄이면 이 사진은 약 25dB(바둑판 무늬). '높음'이면 30dB 를 넘는다.
    assert _psnr(img, src) >= 30, _psnr(img, src)


_GATE = ROOT / "static/js/construction/foms-complete-gate.js"
_GATE_CALL = re.compile(r"window\.fomsUploadOrderAttachmentsBatch\((\{.*?\})\)\.catch", re.S)

_RUN_GATE = """async ([literal, b64, direct]) => {
  const bin = atob(b64); const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const files = [new File([bytes], 'IMG_1218.jpg', {type: 'image/jpeg'})];
  const opts = new Function('orderId', 'files', 'directUploadOn', 'onFileDone', 'return (' + literal + ');')(
    1, files, function () { return direct; }, function () {});
  await window.fomsUploadOrderAttachmentsBatch(opts);  // 시공 완료 창이 부르는 묶음 올리기를 그대로
  return true;
}"""


@pytest.mark.parametrize("direct", [True, False], ids=["r2-direct", "form-fallback"])
def test_construction_complete_screen_sends_small_photo_to_server(page, direct) -> None:
    """사장님이 "특히" 짚은 시공 완료 창: 그 화면 코드에 적힌 설정 그대로 묶음 올리기를 불러, 실제로 나간 파일을 잰다.

    direct=True 가 운영 · 스테이징 기본 길(R2 직접 올리기, context_processors.py 가 R2 면 켬)이다(2026-12-18 판정: 이 길을 안 재면
    R2 로 원본이 나가도 시험이 통과했다)."""
    m = _GATE_CALL.search(_GATE.read_text(encoding="utf-8"))
    assert m, "시공 완료 창의 묶음 올리기 호출을 못 찾음"
    src = _natural_photo()
    data = _encode(src, "JPEG", quality=95)
    assert 5_000_000 <= len(data) <= 12_000_000, len(data)  # 원문의 5~10MB 대
    page.sent.clear()
    page.evaluate(_RUN_GATE, [m.group(1), base64.b64encode(data).decode(), direct])
    assert len(page.sent) == 1, len(page.sent)
    body = page.sent[0]
    assert len(body) < 900 * 1024, len(body)  # 원본 6MB 가 그대로 나가면 여기서 깨진다
    jpeg = body[body.index(b"\xff\xd8\xff"): body.rindex(b"\xff\xd9") + 2]
    img = Image.open(io.BytesIO(jpeg))
    assert max(img.size) == 1920
    # 지금 설정(품질 0.8)은 29.7dB. 시공 완료 창 품질을 0.6 아래로 낮추면 28.6dB 이하라 여기서 깨진다.
    assert _psnr(img, src) >= 29.2, _psnr(img, src)


def test_pasted_png_photo_becomes_small_jpeg(page) -> None:
    src = _photo(3000, 2000)
    data = _encode(src, "PNG")
    r, out, img = _shrink(page, "capture-20261218-101010.png", data, "image/png", True)
    assert r["type"] == "image/jpeg" and r["name"].endswith(".jpg")
    assert len(out) < 900 * 1024, len(out)
    assert max(img.size) == 1920  # 화질 기준은 위 폰 사진 시험이 맡는다(이 그림은 줄이는 폭이 작아 전후 차가 2dB 뿐)


def test_drawing_and_transparent_png_stay_png(page) -> None:
    src = _photo(3000, 2000)
    r, _, _ = _shrink(page, "drawing.png", _encode(src, "PNG"), "image/png", False)
    assert r["type"] == "image/png"
    rgba = np.dstack([src, np.full(src.shape[:2], 128, np.uint8)])
    r, _, _ = _shrink(page, "logo.png", _encode(rgba, "PNG"), "image/png", True)
    assert r["type"] == "image/png"


def test_pasted_photo_with_semi_transparent_edge_becomes_small_jpeg(page) -> None:
    """캡처해 붙여넣은 사진은 가장자리 몇 줄만 반투명한 일이 있다(2026-12-18 운영 주문 6275: 1440x1920, 반투명 0.24%, alpha 125).
    예전엔 픽셀 하나만 반투명해도 PNG 그대로 3~4MB 가 올라갔다. 흰 바탕에 얹어 JPG 로 줄여야 한다(가장자리가 검게 나오면 안 됨)."""
    src = _natural_photo(1440, 1920)
    alpha = np.full(src.shape[:2], 255, np.uint8)
    alpha[:, :2] = 125  # 왼쪽 두 줄 ≈ 0.14%
    alpha[:1, :] = 125  # 위 한 줄 ≈ 0.07%
    data = _encode(np.dstack([src, alpha]), "PNG")
    assert len(data) > 2 * 1024 * 1024, len(data)
    r, out, img = _shrink(page, "capture-20261218-091200.png", data, "image/png", True)
    assert r["type"] == "image/jpeg" and r["name"].endswith(".jpg"), r["type"]
    assert len(out) < 900 * 1024, len(out)
    edge = np.asarray(img.convert("RGB"))[5:-5, 0].astype(float)
    inner = np.asarray(img.convert("RGB"))[5:-5, 4].astype(float)
    assert edge.mean() > inner.mean() * 0.8, (edge.mean(), inner.mean())  # 검게 깔리면 여기서 깨진다
    # 음성 대조: 반투명이 넓은(1% 넘는) 그림은 그대로 PNG
    alpha[:, :40] = 125  # ≈ 2.8%
    r, _, _ = _shrink(page, "logo.png", _encode(np.dstack([src, alpha]), "PNG"), "image/png", True)
    assert r["type"] == "image/png"


# ── 공용 줄이기를 부르는 모든 곳(2026-12-18 판정: 시공 완료 창 한 곳만 재면 dashboard.js 같은 다른 길이 원본을 보내도 몰랐다) ──
_FNS = ("fomsUploadOrderAttachmentsBatch", "fomsPrepareUploadFiles", "compressImageFile")
_CALL = re.compile(r"window\.(" + "|".join(_FNS) + r")(?:\?\.)?\(")
# 다른 이름에 담아 부르는 곳. 새 화면 코드는 ask<모양>('이름') 으로도 꺼낸다.
_ALIAS = re.compile(r"(?:var|let|const)\s+(\w+)\s*=\s*(?:window\.|ask<\w+>\(')(" + "|".join(_FNS) + r")(?:'\))?\s*;")


def _balanced(text: str, start: int) -> str:
    """start 의 '(' 부터 짝이 맞는 ')' 까지 안쪽 글을 돌려준다(따옴표 · 템플릿 글자 안의 괄호는 센다 — 이 저장소 호출부는 짝이 맞음)."""
    depth = 0
    for i in range(start, len(text)):
        ch = text[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return text[start + 1: i]
    raise AssertionError("괄호 짝이 안 맞음")


def _split_args(inner: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in inner:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [a.strip() for a in out]


def _call_sites():
    sites = []
    olds = [(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="replace"))
            for p in sorted((ROOT / "static/js").rglob("*.js"))]
    for rel, text in [*olds, *new_ts_sources()]:
        if rel == "static/js/runtime/upload-progress.js":
            continue  # 줄이기 자신
        calls = [(m, m.group(1)) for m in _CALL.finditer(text)]
        for a in _ALIAS.finditer(text):
            calls += [(m, a.group(2)) for m in re.finditer(r"(?<![\w.])" + a.group(1) + r"\(", text)]
        for m, fn in calls:
            head = text[text.rfind("\n", 0, m.start()) + 1: m.start()].lstrip()
            if head.startswith(("*", "//", "/*")):
                continue  # 주석 속 이름은 호출이 아니다
            args = _split_args(_balanced(text, m.end() - 1))
            opt = args[0] if fn == "fomsUploadOrderAttachmentsBatch" else (args[1] if len(args) > 1 else "{}")
            line = text.count("\n", 0, m.start()) + 1
            sites.append(pytest.param(fn, opt, id=f"{rel.removeprefix('static/js/')}:{line}"))
    return sites


_SITES = _call_sites()


def test_call_site_scan_finds_every_caller() -> None:
    # 음성 대조: 찾기가 헛돌면 0 이 된다. 2026-12-18 기준 17곳(시공 · AS · 실측 · 주문 · 도면 · 상담 · 생산 · 협력사).
    ids = [p.id for p in _SITES]
    assert len(ids) >= 17, ids
    for must in ("construction/dashboard.js", "production/foms-production-defect-report.js", "partner/partner-upload-shrink.js",
                 "frontend/completion/lib/photo-upload.ts", "frontend/my_tasks/actions/upload.ts", "frontend/partner_portal/upload/shrink.ts"):
        assert any(i.startswith(must) for i in ids), (must, ids)


_RUN_SITE = """async ([fn, literal, b64, direct]) => {
  const bin = atob(b64); const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const photo = new File([bytes], 'IMG_1218.jpg', {type: 'image/jpeg'});
  // 호출부의 지역 이름(files · category · statusEl …)은 아무 일도 안 하는 빈 값으로 채운다. 설정 글자는 그대로 평가한다.
  const stub = new Proxy(function () {}, {get: (t, k) => k === Symbol.toPrimitive ? () => '' : stub, apply: () => stub});
  const scope = new Proxy({}, {has: (t, k) => typeof k === 'string' && !(k in globalThis),
                               get: (t, k) => k === Symbol.unscopables ? undefined : stub});
  const opts = Object.assign({}, new Function('scope', 'with (scope) { return (' + literal + '); }')(scope));
  for (const k of Object.keys(opts)) if (/^on[A-Z]/.test(k) || typeof opts[k] === 'function' && k !== 'directUploadOn') opts[k] = function () {};
  const toB64 = async (blob) => { const ab = new Uint8Array(await blob.arrayBuffer()); let s = '';
    for (let i = 0; i < ab.length; i += 0x8000) s += String.fromCharCode.apply(null, ab.subarray(i, i + 0x8000)); return btoa(s); };
  if (fn === 'compressImageFile') return {b64: await toB64(await window.compressImageFile(photo, opts))};
  if (fn === 'fomsPrepareUploadFiles') return {b64: await toB64((await window.fomsPrepareUploadFiles([photo], opts))[0].file)};
  // 사진 한 장에 맞춰 길이 · 번호 칸만 채운다(빈 값이면 묶음 올리기가 '길이가 다름'으로 일찍 돌아선다)
  opts.orderId = 1; opts.files = [photo];
  if ('sortOrders' in opts) opts.sortOrders = [0];
  for (const k of ['asLogId', 'itemIndex']) if (k in opts && typeof opts[k] !== 'string' && typeof opts[k] !== 'number') opts[k] = 1;
  if ('asKind' in opts && typeof opts.asKind !== 'string') opts.asKind = null;
  if (typeof opts.category !== 'string') opts.category = 'construction';
  opts.useDirectUpload = direct; opts.directUploadOn = function () { return direct; };
  await window.fomsUploadOrderAttachmentsBatch(opts);
  return {sent: true};
}"""


@pytest.fixture(scope="module")
def natural_photo():
    src = _natural_photo()
    return src, base64.b64encode(_encode(src, "JPEG", quality=95)).decode()


@pytest.mark.parametrize("direct", [True, False], ids=["r2-direct", "form-fallback"])
@pytest.mark.parametrize("fn,literal", _SITES)
def test_every_caller_sends_small_clear_photo(page, natural_photo, fn, literal, direct) -> None:
    """공용 줄이기를 부르는 모든 곳에서, 그 자리에 적힌 설정 그대로 5MB 폰 사진을 넣어 실제로 나가는 파일을 잰다."""
    if fn != "fomsUploadOrderAttachmentsBatch" and not direct:
        pytest.skip("올리기 길이 없는 줄이기 호출 — 한 번만 잰다")
    src, b64 = natural_photo
    page.sent.clear()
    r = page.evaluate(_RUN_SITE, [fn, literal, b64, direct])
    if fn == "fomsUploadOrderAttachmentsBatch":
        assert len(page.sent) == 1, len(page.sent)
        body = page.sent[0]
    else:
        body = base64.b64decode(r["b64"])
    assert len(body) < 900 * 1024, len(body)  # 원본(약 5MB)이 그대로 나가면 여기서 깨진다
    jpeg = body[body.index(b"\xff\xd8\xff"): body.rindex(b"\xff\xd9") + 2]
    img = Image.open(io.BytesIO(jpeg))
    assert max(img.size) == 1920, img.size
    assert _psnr(img, src) >= 29.2, _psnr(img, src)  # 품질을 0.6 아래로 낮추면 깨진다


# ── 시험 빈틈 둘(2026-12-18 판정 10차) ─────────────────────────────────────────────
# ① 주문 [첨부] 탭 erpUploadCommonAttachmentFiles: 위 호출 찾기는 파일 단위로만 세서, 이 함수가 원본을 따로 보내도 통과했다.
#    → 함수 본문을 파일에서 그대로 떼어 크롬에서 돌리고, 서버로 나간 몸을 모두 잰다.
# ② 상담 '고친 까닭' 사진 static/js/cs-agent/edit-detail.js: 공용 줄이기를 쓰지 않고(form.append(part.field, …)) 호출 찾기에 안 걸린다.
#    → 화면 조각을 만들어 파일 칸에 사진을 넣고, '보냄' 신호 뒤 서버로 나간 몸을 잰다.

ORDER_SHARED = ROOT / "static/js/orders/erp-order-shared.js"
EDIT_DETAIL = ROOT / "static/js/cs-agent/edit-detail.js"


def _order_tab_function() -> str:
    text = ORDER_SHARED.read_text(encoding="utf-8")
    start = text.index("async function erpUploadCommonAttachmentFiles(")
    brace = text.index(") {", start) + 2
    return text[start:brace] + "{" + _balanced(text, brace) + "}"


_ORDER_TAB_STUBS = """
var ERP_ORDER_ENABLED = true, ORDER_ID = 1, USE_DIRECT_UPLOAD = true;
function erpAttachmentsSetStatus() {}
async function erpRequireOrderIdOrWarn() { return 1; }
function erpNormalizeAttachmentCategory(v) { return v; }
function erpDrawingFinalCount() { return 0; }
function erpDrawingFinalConfirmText() { return ''; }
function erpIsMobileAttachmentLayout() { return false; }
function escapeHtml(s) { return String(s); }
async function erpLoadAttachments() {}
"""


@pytest.mark.parametrize("direct", [True, False], ids=["r2-direct", "form-fallback"])
def test_order_attachment_tab_sends_small_clear_photo(page, natural_photo, direct) -> None:
    src, b64 = natural_photo
    if not page.evaluate("typeof window.__orderTabUpload === 'function'"):
        page.evaluate("""() => { const s = document.createElement('select'); s.id = 'erp-attachments-category';
          s.innerHTML = '<option value="construction" selected>시공</option>'; document.body.appendChild(s);
          const g = document.createElement('div'); g.id = 'erp-attachments-gallery'; document.body.appendChild(g); }""")
        page.add_script_tag(content=_ORDER_TAB_STUBS + _order_tab_function() + "\nwindow.__orderTabUpload = erpUploadCommonAttachmentFiles;")
    page.sent.clear()
    page.evaluate("""async ([b64, direct]) => {
      const bin = atob(b64); const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      USE_DIRECT_UPLOAD = direct;
      await window.__orderTabUpload([new File([bytes], 'IMG_1218.jpg', {type: 'image/jpeg'})]);
    }""", [b64, direct])
    assert len(page.sent) == 1, len(page.sent)  # 원본을 따로 한 번 더 보내도 여기서 깨진다
    body = page.sent[0]
    assert len(body) < 900 * 1024, len(body)
    img = Image.open(io.BytesIO(body[body.index(b"\xff\xd8\xff"): body.rindex(b"\xff\xd9") + 2]))
    assert max(img.size) == 1920, img.size
    assert _psnr(img, src) >= 29.2, _psnr(img, src)


_CS_DETAIL_HTML = """<!doctype html><html><body><div data-cs-send><span data-cs-detail-status></span>
<details data-cs-detail open data-photos="1" data-detail-url="http://probe.local/cs/detail" data-photo-url="http://probe.local/cs/photo"
 data-limits='{"maxDetail": 1000, "maxPhotos": 5, "maxBytes": 5242880}'>
<textarea data-cs-detail-text></textarea><ul data-cs-detail-photos></ul><input type="file" data-cs-detail-file accept="image/*"></details>
</div></body></html>"""


def test_cs_edit_reason_photo_sends_small_clear_photo(page, natural_photo, tmp_path) -> None:
    src, b64 = natural_photo
    photo = tmp_path / "IMG_1218.jpg"
    photo.write_bytes(base64.b64decode(b64))
    pg = page.context.browser.new_page()  # 같은 크롬의 새 탭(이 화면만의 조각)
    sent: list[bytes] = []
    try:
        def _serve(route):
            req = route.request
            if req.url.endswith("/index.html"):
                return route.fulfill(body=_CS_DETAIL_HTML, content_type="text/html")
            if req.url.endswith("/cs/photo"):
                sent.append(req.post_data_buffer or b"")
                return route.fulfill(body='{"success": true, "data": {"seq": 1}}', content_type="application/json")
            if req.url.endswith("/cs/detail"):
                return route.fulfill(body='{"success": true, "data": {}}', content_type="application/json")
            return route.fulfill(status=404, body="")

        pg.route("http://probe.local/**", _serve)
        pg.goto("http://probe.local/index.html")
        pg.add_script_tag(content=EDIT_DETAIL.read_text(encoding="utf-8"))
        pg.set_input_files("[data-cs-detail-file]", str(photo))
        pg.wait_for_selector("[data-cs-detail-photos] li", timeout=20000)
        pg.evaluate("document.querySelector('[data-cs-send]').dispatchEvent(new Event('cs-send:sent'))")
        pg.wait_for_function("document.querySelector('[data-cs-detail-status]').textContent.includes('저장')", timeout=20000)
    finally:
        pg.close()
    assert len(sent) == 1, len(sent)
    body = sent[0]
    assert len(body) < 900 * 1024, len(body)  # 줄이기를 빼면 원본 약 5MB 가 나가 여기서 깨진다
    img = Image.open(io.BytesIO(body[body.index(b"\xff\xd8\xff"): body.rindex(b"\xff\xd9") + 2]))
    assert max(img.size) == 1920, img.size  # 이 칸도 다른 사진처럼 긴 변 1,920px(edit-detail.js LONG_EDGE, 12-18)
    assert _psnr(img, src) >= 29.2, _psnr(img, src)
