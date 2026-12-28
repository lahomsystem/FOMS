/** 견적서를 그림으로 뜬다. */
import { ask } from '../../shell/hub';
import { type Html2canvasOptions, ensureHtml2canvas, page } from './html2canvas';
import { isIosLike, isMobileEstimateView } from './words';

type SetExportMode = (on: boolean) => void;

declare global {
    interface Window {
        /** 화면 틀이 둔다. 화면 크기를 바꾼 사람에게 맞게 설정을 고쳐 준다. */
        fomsH2cOptions?: (options: Html2canvasOptions) => Html2canvasOptions;
    }
}

const _EST_EXPORT_WIDTH = 700;
export const MOBILE_ESTIMATE_MQ = '(max-width: 991.98px)';
const _MOBILE_CANVAS_MAX_SIDE = 4096;
const _MOBILE_CANVAS_MAX_PIXELS = 16000000;
const _HTML2CANVAS_RENDER_TIMEOUT_MS = 10000;

function _withTimeout<T>(promise: Promise<T>, timeoutMs: number, message: string): Promise<T> {
    return new Promise<T>(function (resolve, reject) {
        let settled = false;
        const timer = window.setTimeout(function () {
            if (settled) return;
            settled = true;
            reject(new Error(message));
        }, timeoutMs);

        Promise.resolve(promise).then(function (value) {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            resolve(value);
        }).catch(function (err) {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            reject(err);
        });
    });
}

function _withEagerLazyMedia<T>(run: () => Promise<T>): Promise<T> {
    if (!isIosLike()) {
        return Promise.resolve().then(run);
    }

    // 아이폰 사파리에서는 복제한 문서에 늦게 싣는 그림(loading="lazy")이 있으면 html2canvas 1.4.1 이
    // 끝없이 멈춰 있을 수 있다. 그림만 바로 싣게 바꾼다. 늦게 싣는 틀(iframe)까지 바꾸면
    // 견적서를 저장하다가 상관없는 도구가 깨어난다.
    const changed = Array.from(document.querySelectorAll('img[loading="lazy"]'));
    changed.forEach(function (el) {
        el.setAttribute('data-est-prev-loading', 'lazy');
        el.setAttribute('loading', 'eager');
    });

    return Promise.resolve()
        .then(run)
        .finally(function () {
            changed.forEach(function (el) {
                if (el.getAttribute('data-est-prev-loading') === 'lazy') {
                    el.setAttribute('loading', 'lazy');
                }
                el.removeAttribute('data-est-prev-loading');
            });
        });
}

/** 그림으로 뜰 PC 너비(700px) 견적서를 화면 밖에 하나 복제해 둔다. */
function _buildExportClone(sourceEl: HTMLElement) {
    const clone = sourceEl.cloneNode(true) as HTMLElement;
    clone.removeAttribute('id');
    clone.querySelectorAll('[id]').forEach(function (node) {
        node.removeAttribute('id');
    });
    clone.classList.add('erp-est-export-clone');
    document.body.appendChild(clone);
    return clone;
}

function _removeExportClone(cloneEl: HTMLElement | null) {
    if (cloneEl && cloneEl.parentNode) {
        cloneEl.parentNode.removeChild(cloneEl);
    }
}

function _withEstimateExportMode<T>(run: () => Promise<T>): Promise<T> {
    const itemsTable = document.getElementById('erp-estimate-items-table');
    const setMode = ask<SetExportMode>('setEstimateTableExportMode');
    if (typeof setMode === 'function') {
        setMode(true);
    } else if (itemsTable) {
        itemsTable.classList.add('erp-est-exporting');
    }

    return Promise.resolve()
        .then(run)
        .finally(function () {
            const restore = ask<SetExportMode>('setEstimateTableExportMode');
            if (typeof restore === 'function') {
                restore(false);
            } else if (itemsTable) {
                itemsTable.classList.remove('erp-est-exporting');
            }
        });
}

function _getEstimateCaptureMetrics(exportEl: HTMLElement) {
    const width = _EST_EXPORT_WIDTH;
    const height = Math.max(
        1,
        Math.ceil(exportEl.scrollHeight || exportEl.offsetHeight || exportEl.getBoundingClientRect().height || 1)
    );
    let scale = 2;

    if (isMobileEstimateView()) {
        const maxBySide = Math.min(_MOBILE_CANVAS_MAX_SIDE / width, _MOBILE_CANVAS_MAX_SIDE / height);
        const maxByArea = Math.sqrt(_MOBILE_CANVAS_MAX_PIXELS / (width * height));
        scale = Math.min(scale, maxBySide, maxByArea);
        if (!Number.isFinite(scale) || scale < 0.5) {
            throw new Error('estimate document too tall for mobile canvas');
        }
        scale = Math.max(0.5, Math.floor(scale * 100) / 100);
    }

    return {
        width: width,
        height: height,
        scale: scale
    };
}

function _waitForEstimateImages(exportEl: HTMLElement) {
    const images = Array.from(exportEl.querySelectorAll('img'));
    if (images.length === 0) return Promise.resolve();

    return Promise.all(images.map(function (img) {
        if (img.complete) return Promise.resolve();
        // 옛 브라우저에는 decode 가 없다.
        const decode: unknown = img.decode;
        if (typeof decode === 'function') {
            return Promise.race([
                img.decode().catch(function () { /* 못 풀어도 넘어간다. */ }),
                new Promise<void>(function (resolve) {
                    window.setTimeout(resolve, 4000);
                })
            ]);
        }
        return new Promise<void>(function (resolve) {
            function done() {
                window.clearTimeout(timer);
                resolve();
            }
            const timer = window.setTimeout(done, 4000);
            img.onload = done;
            img.onerror = done;
        });
    })).then(function () {});
}

export function waitForPreviewImageReady(img: HTMLImageElement | null, url: string): Promise<boolean> {
    return new Promise<boolean>(function (resolve) {
        if (!img || !url) {
            resolve(false);
            return;
        }

        let settled = false;
        let timer: number | undefined;
        function finish(ok: boolean) {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            // 바로 위에서 그림 요소가 없으면 이미 끝냈다.
            img!.removeEventListener('load', onLoad);
            img!.removeEventListener('error', onError);
            resolve(ok);
        }
        function onLoad() {
            finish(!!img!.naturalWidth);
        }
        function onError() {
            finish(false);
        }

        img.addEventListener('load', onLoad);
        img.addEventListener('error', onError);
        timer = window.setTimeout(function () {
            finish(false);
        }, 4000);
        img.src = url;

        if (img.complete) {
            window.setTimeout(function () {
                finish(!!img.naturalWidth);
            }, 0);
        }
    });
}

function _canvasToImageUrl(canvas: HTMLCanvasElement | null, preferBlobUrl: boolean): Promise<string> {
    if (!canvas || !canvas.width || !canvas.height) {
        return Promise.reject(new Error('empty canvas'));
    }

    if (
        preferBlobUrl
        && typeof canvas.toBlob === 'function'
        && typeof URL !== 'undefined'
        && typeof URL.createObjectURL === 'function'
    ) {
        return new Promise<string>(function (resolve, reject) {
            let settled = false;
            const timer = window.setTimeout(function () {
                if (settled) return;
                settled = true;
                reject(new Error('canvas toBlob timed out'));
            }, 4000);

            canvas.toBlob(function (blob) {
                if (settled) return;
                settled = true;
                window.clearTimeout(timer);
                if (!blob) {
                    reject(new Error('canvas toBlob returned empty image'));
                    return;
                }
                resolve(URL.createObjectURL(blob));
            }, 'image/png');
        });
    }

    const dataUrl = canvas.toDataURL('image/png');
    if (!dataUrl || dataUrl === 'data:,') {
        return Promise.reject(new Error('canvas toDataURL returned empty image'));
    }
    return Promise.resolve(dataUrl);
}

export function captureEstimateDataUrl(options?: { preferBlobUrl?: boolean }): Promise<string> {
    const docEl = document.getElementById('est-document');
    if (!docEl) return Promise.resolve('');
    const preferBlobUrl = !!(options && options.preferBlobUrl);

    return _withEstimateExportMode(function () {
        const exportEl = _buildExportClone(docEl);
        return ensureHtml2canvas().then(function () {
            return _waitForEstimateImages(exportEl);
        }).then(function () {
            const metrics = _getEstimateCaptureMetrics(exportEl);
            return _withEagerLazyMedia(function () {
                let h2cOpts: Html2canvasOptions = {
                    scale: metrics.scale,
                    useCORS: true,
                    imageTimeout: 8000,
                    logging: false,
                    backgroundColor: '#ffffff',
                    width: metrics.width,
                    height: metrics.height,
                    windowWidth: metrics.width,
                    windowHeight: metrics.height
                };
                // 화면 크기(배율)를 바꾼 사람도 원래 크기로 찍히게 화면 틀이 설정을 고쳐 준다.
                const adjust = ask<NonNullable<Window['fomsH2cOptions']>>('fomsH2cOptions');
                if (typeof adjust === 'function') h2cOpts = adjust(h2cOpts);
                // 바로 앞에서 라이브러리를 실었다.
                return _withTimeout(page.html2canvas!(exportEl, h2cOpts), _HTML2CANVAS_RENDER_TIMEOUT_MS, 'html2canvas render timed out');
            }).then(function (canvas) {
                return _canvasToImageUrl(canvas, preferBlobUrl);
            });
        }).finally(function () {
            _removeExportClone(exportEl);
        });
    }).catch(function (err) {
        console.error('[estimate-preview] capture error:', err);
        return '';
    });
}
