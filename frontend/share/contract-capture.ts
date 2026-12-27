/** 계약서 화면을 그림으로 찍는다. */

type Html2canvas = (node: HTMLElement, options: Record<string, unknown>) => Promise<HTMLCanvasElement>;

declare global {
    interface Window {
        /** 저장을 처음 누를 때 바깥에서 받아 오는 그림 만들기 도구. */
        html2canvas?: Html2canvas;
    }
}

/** 만든 그림의 주소. `revoke` 는 다 쓴 뒤 풀어 줘야 하는 주소인지. */
export interface CanvasUrl {
    url: string;
    revoke: boolean;
}

const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
const LOAD_TIMEOUT_MS = 15000;

const IMAGE_WAIT_MS = 4000;
/* iOS 사파리 캔버스 상한(약 16.7M px) 아래로 유지 — 넘으면 toBlob 이 빈 이미지를 준다. */
const MAX_CANVAS_PIXELS = 16000000;

let _html2canvasPromise: Promise<void> | null = null;

/** 계약서 문서 루트(캡처 대상 노드 하나). */
export function docRoot() {
    return document.querySelector<HTMLElement>('[data-share-contract-doc]');
}

export function wrapEl() {
    return document.querySelector('[data-share-contract]');
}

/** 실패 안내를 화면에 띄운다(빈 문자열이면 감춘다). */
export function showError(message: string) {
    const el = document.querySelector<HTMLElement>('[data-share-contract-error]');
    if (!el) { return; }
    if (!message) {
        el.hidden = true;
        el.textContent = '';
        return;
    }
    el.textContent = message;
    el.hidden = false;
}

/* ── html2canvas lazy-load (wizard.js 패턴 복제, perf guard G2) ───────────── */
export function ensureHtml2canvas(): Promise<void> {
    if (typeof window.html2canvas === 'function') { return Promise.resolve(); }
    if (_html2canvasPromise) { return _html2canvasPromise; }
    _html2canvasPromise = new Promise<void>(function (resolve, reject) {
        let settled = false;
        const timer = window.setTimeout(function () {
            if (settled) { return; }
            settled = true;
            _html2canvasPromise = null;
            reject(new Error('html2canvas load timed out'));
        }, LOAD_TIMEOUT_MS);
        function finish(ok: boolean, err?: Error) {
            if (settled) { return; }
            settled = true;
            window.clearTimeout(timer);
            if (ok) { resolve(); return; }
            _html2canvasPromise = null;
            reject(err);
        }
        const s = document.createElement('script');
        s.src = HTML2CANVAS_SRC;
        s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
        s.crossOrigin = 'anonymous';
        s.async = true;
        s.onload = function () {
            if (typeof window.html2canvas === 'function') { finish(true); }
            else { finish(false, new Error('html2canvas loaded but global missing')); }
        };
        s.onerror = function () { finish(false, new Error('html2canvas load failed')); };
        document.head.appendChild(s);
    });
    return _html2canvasPromise;
}

export function withTimeout<T>(promise: Promise<T>, ms: number, message: string): Promise<T> {
    return new Promise<T>(function (resolve, reject) {
        let settled = false;
        const timer = window.setTimeout(function () {
            if (settled) { return; }
            settled = true;
            reject(new Error(message));
        }, ms);
        Promise.resolve(promise).then(function (value) {
            if (settled) { return; }
            settled = true;
            window.clearTimeout(timer);
            resolve(value);
        }, function (err) {
            if (settled) { return; }
            settled = true;
            window.clearTimeout(timer);
            reject(err);
        });
    });
}

/** 로고·인감이 아직 안 실렸으면 기다린다(빈 자리로 캡처되는 것 방지). */
export function waitForImages(node: HTMLElement): Promise<void> {
    const images = Array.from(node.querySelectorAll('img'));
    if (images.length === 0) { return Promise.resolve(); }
    return Promise.all(images.map(function (img) {
        if (img.complete) { return Promise.resolve(); }
        return new Promise<void>(function (resolve) {
            const timer = window.setTimeout(resolve, IMAGE_WAIT_MS);
            function done() { window.clearTimeout(timer); resolve(); }
            img.addEventListener('load', done, { once: true });
            img.addEventListener('error', done, { once: true });
        });
    })).then(function () { });
}

/** 캔버스 픽셀 상한 안에서 최대 배율(기본 2). */
export function captureScale(w: number, h: number) {
    const limit = Math.sqrt(MAX_CANVAS_PIXELS / (Math.max(1, w) * Math.max(1, h)));
    const scale = Math.min(2, limit);
    if (!isFinite(scale) || scale <= 0) { return 1; }
    return Math.max(0.5, Math.floor(scale * 100) / 100);
}

/** PC 계약서(700px) 오프스크린 클론 — 저장물이 폰 레이아웃으로 찍히는 걸 막는다.

   화면의 노드를 그대로 캡처하면 좁은 화면 규칙이 걸린 1단 레이아웃이 그림이 된다.
   고객이 보관·전달하는 문서는 ERP 계약서와 같은 모양이어야 한다(ERP
   estimate-preview.js `_buildExportClone` 과 같은 수단). html2canvas 는 별도
   iframe 에 렌더하므로 `windowWidth` 를 700 으로 주면 클론 쪽 미디어쿼리도
   PC 분기로 평가된다. */
export function buildExportClone(sourceEl: HTMLElement) {
    const clone = sourceEl.cloneNode(true) as HTMLElement;
    clone.removeAttribute('id');
    clone.querySelectorAll('[id]').forEach(function (el) { el.removeAttribute('id'); });
    clone.classList.add('foms-share-contract__export-clone');
    document.body.appendChild(clone);
    return clone;
}

export function removeExportClone(clone: HTMLElement | null) {
    if (clone && clone.parentNode) { clone.parentNode.removeChild(clone); }
}

/** canvas → 다운로드 가능한 URL.

   **dataURL 이 1순위다.** WKWebView(iOS 사파리·카카오톡 인앱)는 `blob:` URL 을
   `<a download>` 의 href 로 지원하지 않아(WebKit 216918) 클릭해도 아무 일도 안 난다 —
   원래 신고된 "저장 버튼 무반응"과 똑같은 증상이 재발한다. 저장소 선례
   (static/js/measurement/image-export.js)도 toDataURL 을 쓴다.
   거대 캔버스에서 dataURL 이 비거나 던질 때만 toBlob + objectURL 로 내려간다. */
export function canvasToUrl(canvas: HTMLCanvasElement): Promise<CanvasUrl> {
    let dataUrl = '';
    try {
        dataUrl = canvas.toDataURL('image/png');
    } catch (e) {
        dataUrl = '';
    }
    if (dataUrl && dataUrl !== 'data:,') {
        return Promise.resolve({ url: dataUrl, revoke: false });
    }
    if (typeof canvas.toBlob !== 'function') {
        return Promise.reject(new Error('canvas toDataURL returned empty image'));
    }
    return new Promise<CanvasUrl>(function (resolve, reject) {
        canvas.toBlob(function (blob) {
            if (!blob) {
                reject(new Error('canvas export returned empty image'));
                return;
            }
            resolve({ url: URL.createObjectURL(blob), revoke: true });
        }, 'image/png');
    });
}
