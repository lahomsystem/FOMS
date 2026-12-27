/** 표를 그림으로 바꾸는 바깥 도구를 처음 쓸 때 한 번만 싣는다. */

const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
/** 화면 틀이 싣지 않는 바깥 도구라서, 실린 뒤에 window 에서 찾아 쓴다. */
type Html2canvas = (target: HTMLElement, options: object) => Promise<HTMLCanvasElement>;
const page = window as Window & { html2canvas?: Html2canvas };
let _html2canvasPromise: Promise<void> | null = null;

/**
 * html2canvas는 PNG 저장 클릭 시에만 필요 → 첫 사용 1회 동적 로드 (perf guard G2).
 */
export function ensureHtml2canvas(): Promise<void> {
    if (typeof page.html2canvas === 'function') return Promise.resolve();
    if (_html2canvasPromise) return _html2canvasPromise;
    _html2canvasPromise = new Promise<void>(function (resolve, reject) {
        const s = document.createElement('script');
        s.src = HTML2CANVAS_SRC;
        s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
        s.crossOrigin = 'anonymous';
        s.async = true;
        s.onload = function () {
            if (typeof page.html2canvas === 'function') {
                resolve();
            } else {
                _html2canvasPromise = null;
                reject(new Error('html2canvas loaded but global missing'));
            }
        };
        s.onerror = function () {
            _html2canvasPromise = null;
            reject(new Error('html2canvas load failed'));
        };
        document.head.appendChild(s);
    });
    return _html2canvasPromise;
}

/** 실어 둔 도구로 요소를 그림으로 바꾼다. */
export function drawCanvas(target: HTMLElement, options: object): Promise<HTMLCanvasElement> {
    return page.html2canvas!(target, options);
}
