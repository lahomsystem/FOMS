/** 견적서를 그림으로 뜬다. */
import { _isIosLike, _isMobileEstimateView } from './words';

const _EST_EXPORT_WIDTH = 700;
export const _MOBILE_ESTIMATE_MQ = '(max-width: 991.98px)';
const _MOBILE_CANVAS_MAX_SIDE = 4096;
const _MOBILE_CANVAS_MAX_PIXELS = 16000000;
const _HTML2CANVAS_LOAD_TIMEOUT_MS = 10000;
const _HTML2CANVAS_RENDER_TIMEOUT_MS = 10000;

function _withTimeout(promise, timeoutMs, message) {
    return new Promise(function (resolve, reject) {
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

function _withEagerLazyMedia(run) {
    if (!_isIosLike()) {
        return Promise.resolve().then(run);
    }

    // html2canvas 1.4.1 can hang forever on iOS Safari when any lazy image
    // exists in the cloned document. Flip only images, not lazy iframes, to
    // avoid waking unrelated embedded tools during an estimate save.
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

/** PC 견적서(700px) 오프스크린 클론 — export/html2canvas용 */
function _buildExportClone(sourceEl) {
    const clone = sourceEl.cloneNode(true);
    clone.removeAttribute('id');
    clone.querySelectorAll('[id]').forEach(function (node) {
        node.removeAttribute('id');
    });
    clone.classList.add('erp-est-export-clone');
    document.body.appendChild(clone);
    return clone;
}

function _removeExportClone(cloneEl) {
    if (cloneEl && cloneEl.parentNode) {
        cloneEl.parentNode.removeChild(cloneEl);
    }
}

function _withEstimateExportMode(run) {
    const itemsTable = document.getElementById('erp-estimate-items-table');
    if (typeof window.setEstimateTableExportMode === 'function') {
        window.setEstimateTableExportMode(true);
    } else if (itemsTable) {
        itemsTable.classList.add('erp-est-exporting');
    }

    return Promise.resolve()
        .then(run)
        .finally(function () {
            if (typeof window.setEstimateTableExportMode === 'function') {
                window.setEstimateTableExportMode(false);
            } else if (itemsTable) {
                itemsTable.classList.remove('erp-est-exporting');
            }
        });
}

// html2canvas는 견적서 내보내기 시에만 필요 → 첫 사용 시 1회 동적 로드.
// (모든 ERP 페이지에서 CDN 동기 로드로 렌더를 차단하던 문제 제거)
const _HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
let _html2canvasPromise = null;

function _ensureHtml2canvas() {
    if (typeof window.html2canvas === 'function') return Promise.resolve();
    if (_html2canvasPromise) return _html2canvasPromise;
    _html2canvasPromise = new Promise(function (resolve, reject) {
        let settled = false;
        const timer = window.setTimeout(function () {
            if (settled) return;
            settled = true;
            _html2canvasPromise = null;
            reject(new Error('html2canvas load timed out'));
        }, _HTML2CANVAS_LOAD_TIMEOUT_MS);
        function finish(ok, err) {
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
            if (typeof window.html2canvas === 'function') {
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

function _getEstimateCaptureMetrics(exportEl) {
    const width = _EST_EXPORT_WIDTH;
    const height = Math.max(
        1,
        Math.ceil(exportEl.scrollHeight || exportEl.offsetHeight || exportEl.getBoundingClientRect().height || 1)
    );
    let scale = 2;

    if (_isMobileEstimateView()) {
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

function _waitForEstimateImages(exportEl) {
    const images = Array.from(exportEl.querySelectorAll('img'));
    if (images.length === 0) return Promise.resolve();

    return Promise.all(images.map(function (img) {
        if (img.complete) return Promise.resolve();
        if (typeof img.decode === 'function') {
            return Promise.race([
                img.decode().catch(function () {}),
                new Promise(function (resolve) {
                    window.setTimeout(resolve, 4000);
                })
            ]);
        }
        return new Promise(function (resolve) {
            function done() {
                window.clearTimeout(timer);
                resolve();
            }
            var timer = window.setTimeout(done, 4000);
            img.onload = done;
            img.onerror = done;
        });
    })).then(function () {});
}

export function _waitForPreviewImageReady(img, url) {
    return new Promise(function (resolve) {
        if (!img || !url) {
            resolve(false);
            return;
        }

        let settled = false;
        let timer = null;
        function finish(ok) {
            if (settled) return;
            settled = true;
            window.clearTimeout(timer);
            img.removeEventListener('load', onLoad);
            img.removeEventListener('error', onError);
            resolve(ok);
        }
        function onLoad() {
            finish(!!img.naturalWidth);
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

function _canvasToImageUrl(canvas, preferBlobUrl) {
    if (!canvas || !canvas.width || !canvas.height) {
        return Promise.reject(new Error('empty canvas'));
    }

    if (
        preferBlobUrl
        && typeof canvas.toBlob === 'function'
        && typeof URL !== 'undefined'
        && typeof URL.createObjectURL === 'function'
    ) {
        return new Promise(function (resolve, reject) {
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

export function _captureEstimateDataUrl(options) {
    const docEl = document.getElementById('est-document');
    if (!docEl) return Promise.resolve('');
    const preferBlobUrl = !!(options && options.preferBlobUrl);

    return _withEstimateExportMode(function () {
        const exportEl = _buildExportClone(docEl);
        return _ensureHtml2canvas().then(function () {
            return _waitForEstimateImages(exportEl);
        }).then(function () {
            const metrics = _getEstimateCaptureMetrics(exportEl);
            return _withEagerLazyMedia(function () {
                let h2cOpts = {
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
                // 화면 크기(배율) 를 바꾼 사람도 원래 크기로 찍히게 — layout_head 의 fomsH2cOptions
                if (typeof window.fomsH2cOptions === 'function') h2cOpts = window.fomsH2cOptions(h2cOpts);
                return _withTimeout(html2canvas(exportEl, h2cOpts), _HTML2CANVAS_RENDER_TIMEOUT_MS, 'html2canvas render timed out');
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
