/** 화면을 그림으로 뜨는 바깥 라이브러리(html2canvas)를 실어 온다. */

/** html2canvas 에 넘기는 설정. */
export interface Html2canvasOptions {
    scale: number;
    useCORS: boolean;
    imageTimeout: number;
    logging: boolean;
    backgroundColor: string;
    width: number;
    height: number;
    windowWidth: number;
    windowHeight: number;
}

/** 라이브러리가 실린 뒤 창에 생기는 함수. 공유 링크 화면도 같은 이름을 쓰므로 타입은 이 파일 안에만 적는다. */
export const page = window as unknown as {
    html2canvas?: (element: HTMLElement, options: Html2canvasOptions) => Promise<HTMLCanvasElement>;
};

// 견적서를 내보낼 때만 필요하므로 처음 쓸 때 한 번 싣는다. 화면을 여는 일을 막지 않는다.
const _HTML2CANVAS_LOAD_TIMEOUT_MS = 10000;
const _HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
let _html2canvasPromise: Promise<void> | null = null;

export function ensureHtml2canvas(): Promise<void> {
    if (typeof page.html2canvas === 'function') return Promise.resolve();
    if (_html2canvasPromise) return _html2canvasPromise;
    _html2canvasPromise = new Promise<void>(function (resolve, reject) {
        let settled = false;
        const timer = window.setTimeout(function () {
            if (settled) return;
            settled = true;
            _html2canvasPromise = null;
            reject(new Error('html2canvas load timed out'));
        }, _HTML2CANVAS_LOAD_TIMEOUT_MS);
        function finish(ok: boolean, err?: Error) {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            if (ok) {
                resolve();
                return;
            }
            _html2canvasPromise = null;
            reject(err);
        }
        const s = document.createElement('script');
        s.src = _HTML2CANVAS_SRC;
        s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
        s.crossOrigin = 'anonymous';
        s.async = true;
        s.onload = function () {
            if (typeof page.html2canvas === 'function') {
                finish(true);
            } else {
                finish(false, new Error('html2canvas loaded but global missing'));
            }
        };
        s.onerror = function () {
            finish(false, new Error('html2canvas load failed'));
        };
        document.head.appendChild(s);
    });
    return _html2canvasPromise;
}
