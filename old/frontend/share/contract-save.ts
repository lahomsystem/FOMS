/** 찍은 그림을 기기에 맞는 길로 저장한다. */
import {
  buildExportClone,
  canvasToUrl,
  captureScale,
  docRoot,
  ensureHtml2canvas,
  removeExportClone,
  showError,
  waitForImages,
  withTimeout,
  wrapEl,
  type CanvasUrl,
} from './contract-capture';

const RENDER_TIMEOUT_MS = 30000;

/* 저장물 폭 — ERP 계약서 문서 폭과 같다(estimate-preview.js _EST_EXPORT_WIDTH). */
const EXPORT_WIDTH = 700;

/** 앱 안에 박힌 브라우저(카카오톡 등)인가. */
function isInAppBrowser() {
    const ua = String(navigator.userAgent || '').toUpperCase();
    return ua.indexOf('KAKAOTALK') !== -1 || ua.indexOf('NAVER(INAPP') !== -1 ||
        ua.indexOf('FB_IAV') !== -1 || ua.indexOf('INSTAGRAM') !== -1 ||
        ua.indexOf('DAUMAPPS') !== -1;
}

/** <a download> 로 저장이 실제로 되는 환경인가. */
function downloadSupported() {
    return 'download' in document.createElement('a');
}

/** 손가락으로 쓰는 단말인가(폴백 이미지 노출 판정). */
function isTouchDevice() {
    if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) { return true; }
    return 'ontouchstart' in window || navigator.maxTouchPoints > 0;
}

/** 만든 이미지를 화면에 붙인다 — 길게 눌러 사진첩에 저장하는 폴백 경로. */
function showFallbackImage(url: string) {
    const box = document.querySelector<HTMLElement>('[data-share-contract-fallback]');
    const img = document.querySelector<HTMLImageElement>('[data-share-contract-fallback-img]');
    if (!box || !img) { return; }
    img.src = url;
    box.hidden = false;
}

function downloadFileName(node: HTMLElement) {
    const name = (node.getAttribute('data-share-customer-name') || '').trim();
    const date = (node.getAttribute('data-share-issued-date') || '').trim();
    const parts = ['계약서'];
    if (name) { parts.push(name.replace(/[\\/:*?"<>|]/g, '_')); }
    if (date) { parts.push(date); }
    return parts.join('_') + '.png';
}

function triggerDownload(url: string, filename: string) {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.rel = 'noopener';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

/** 화면 밖에 세워 둔 사본을 그림으로 그린다. */
function renderClone(clone: HTMLElement): Promise<HTMLCanvasElement> {
    const draw = window.html2canvas;
    if (!draw) { return Promise.reject(new Error('html2canvas global missing')); }
    const height = Math.max(1, Math.ceil(clone.scrollHeight || EXPORT_WIDTH));
    return withTimeout(draw(clone, {
        scale: captureScale(EXPORT_WIDTH, height),
        backgroundColor: '#ffffff',
        useCORS: true,
        imageTimeout: 8000,
        logging: false,
        width: EXPORT_WIDTH,
        height: height,
        windowWidth: EXPORT_WIDTH,
        windowHeight: height
    }), RENDER_TIMEOUT_MS, 'html2canvas render timed out');
}

/** 만든 그림을 파일로 내려받고, 내려받기가 안 될 수 있는 기기에서는 화면에도 붙인다. */
function deliver(result: CanvasUrl, node: HTMLElement) {
    if (downloadSupported()) {
        triggerDownload(result.url, downloadFileName(node));
    }
    // 인앱 브라우저는 download 속성을 무시하고, iOS 사파리는 비동기 클릭의
    // 다운로드를 막는 사례가 있다. 터치 단말에서는 성공 여부와 무관하게
    // 이미지를 화면에도 붙여 "길게 눌러 저장" 길을 남긴다(조용한 무반응 금지).
    const showOnPage = !downloadSupported() || isInAppBrowser() || isTouchDevice();
    if (showOnPage) {
        showFallbackImage(result.url);
    }
    // 폴백 이미지를 붙였으면 revoke 하지 않는다 — 60초 뒤 그림이 깨진다.
    if (result.revoke && !showOnPage) {
        window.setTimeout(function () { URL.revokeObjectURL(result.url); }, 60000);
    }
}

/** 사본을 세워 그림으로 바꾸고, 되든 안 되든 사본을 치운다. */
async function captureDocument(node: HTMLElement): Promise<CanvasUrl> {
    await ensureHtml2canvas();
    const clone = buildExportClone(node);
    let canvas: HTMLCanvasElement;
    try {
        await waitForImages(clone);
        canvas = await renderClone(clone);
    } finally {
        removeExportClone(clone);
    }
    return canvasToUrl(canvas);
}

export async function savePng(btn: HTMLButtonElement) {
    const node = docRoot();
    const wrap = wrapEl();
    if (!node) {
        showError('계약서를 찾을 수 없습니다. 페이지를 새로고침해 주세요.');
        return;
    }
    const label = btn.querySelector('[data-share-btn-label]') || btn;
    const original = label.textContent;
    btn.disabled = true;
    label.textContent = '만드는 중…';
    showError('');
    if (wrap) { wrap.classList.add('foms-share-contract--exporting'); }

    try {
        deliver(await captureDocument(node), node);
    } catch (err) {
        console.error('[share-contract] PNG 저장 실패', err);
        showError('이미지를 만들지 못했습니다. 인터넷 연결을 확인하시거나, ' +
            '화면을 길게 눌러 캡처하거나 담당자에게 문의해 주세요.');
    }
    btn.disabled = false;
    label.textContent = original;
    if (wrap) { wrap.classList.remove('foms-share-contract--exporting'); }
}
