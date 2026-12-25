/** 상차 예정 표를 그림으로 저장한다. */
import { collectVisibleRows } from './shipping-rows';
import { buildExportTable } from './shipping-table';

// html2canvas는 이 기능 사용 시에만 필요 → 첫 클릭 시 1회 동적 로드.
// (전역 동기 CDN 로드로 모든 페이지 렌더를 막던 문제 회피 — perf guard G2)
const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
let _html2canvasPromise = null;

function ensureHtml2canvas() {
    if (typeof window.html2canvas === 'function') return Promise.resolve();
    if (_html2canvasPromise) return _html2canvasPromise;
    _html2canvasPromise = new Promise(function (resolve, reject) {
        const s = document.createElement('script');
        s.src = HTML2CANVAS_SRC;
        s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
        s.crossOrigin = 'anonymous';
        s.async = true;
        s.onload = function () {
            if (typeof window.html2canvas === 'function') {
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

/**
 * 오늘 날짜 YY-MM-DD (파일명용).
 * @returns {string}
 */
function todayYyMmDd() {
    const d = new Date();
    const y = String(d.getFullYear()).slice(-2);
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + day;
}

/**
 * 캡처 직전 셀 오버플로 자기검사.
 * 고정폭(table-layout:fixed) 표는 내용이 넘쳐도 브라우저가 아무 신호를 주지 않고
 * 옆 셀 위에 겹쳐 그릴 뿐이다(2026-08-07 '라홈시스템' 배지 침범 사고).
 * 표가 문서에 붙은 뒤 실측해 넘친 셀만 줄바꿈 허용으로 되돌린다 — 클립(정보 손실)보다 우선.
 * @param {HTMLTableElement} table 이미 문서에 붙어 레이아웃이 계산된 표
 * @returns {number} 보정한 셀 수
 */
function relaxOverflowingCells(table) {
    const overflowed = [];
    Array.prototype.forEach.call(table.querySelectorAll('td, th'), function (cell) {
        if (cell.scrollWidth > cell.clientWidth + 1) overflowed.push(cell);
    });
    overflowed.forEach(function (cell) {
        cell.style.whiteSpace = 'normal';
        cell.style.wordBreak = 'break-word';
        // 셀 안에서 nowrap을 걸어둔 조각(이름 span 등)도 함께 푼다.
        Array.prototype.forEach.call(cell.querySelectorAll('*'), function (node) {
            if (node.style && node.style.whiteSpace === 'nowrap') {
                node.style.whiteSpace = 'normal';
            }
        });
    });
    if (overflowed.length) {
        console.warn('[shipping-export] 셀 폭 초과 ' + overflowed.length + '건 자동 보정');
    }
    return overflowed.length;
}

function initRegionalShippingExport() {
    const exportBtn = document.getElementById('btn-export-shipping-image');
    if (!exportBtn) return;
    const card = exportBtn.closest('.shipping-alert-card');
    if (!card) return;

    exportBtn.addEventListener('click', async function () {
        const originalText = exportBtn.innerHTML;
        let container = null;
        try {
            exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
            exportBtn.disabled = true;

            const rows = collectVisibleRows(card);
            if (!rows.length) {
                alert('저장할 상차 예정 항목이 없습니다.');
                return;
            }

            await ensureHtml2canvas();

            const titleText = '상차 예정 알림';
            const table = buildExportTable(document, rows, titleText);

            // 오프스크린 컨테이너에 붙여 렌더 후 캡처.
            container = document.createElement('div');
            container.style.position = 'fixed';
            container.style.top = '0';
            container.style.left = '-100000px';
            container.style.padding = '0';
            container.style.margin = '0';
            container.style.backgroundColor = '#ffffff';
            container.appendChild(table);
            document.body.appendChild(container);

            // 붙인 직후 실측 → 넘친 셀만 줄바꿈 허용(캡처 전 마지막 게이트).
            relaxOverflowingCells(table);

            const captureScale = Math.max(2, Math.min(window.devicePixelRatio || 1, 3));
            let h2cOpts = {
                scale: captureScale,
                useCORS: true,
                logging: false,
                backgroundColor: '#ffffff'
            };
            // 화면 크기(배율) 를 바꾼 사람도 원래 크기로 찍히게 — layout_head 의 fomsH2cOptions
            if (typeof window.fomsH2cOptions === 'function') h2cOpts = window.fomsH2cOptions(h2cOpts);
            const canvas = await html2canvas(table, h2cOpts);

            await window.FomsSaveImage.fromCanvas(canvas, todayYyMmDd() + ' 상차예정.png');
        } catch (err) {
            console.error('상차 예정 이미지 저장 실패:', err);
            alert('이미지 저장 중 오류가 발생했습니다.\n' + (err && err.message ? err.message : String(err)));
        } finally {
            if (container && container.parentNode) {
                container.parentNode.removeChild(container);
            }
            exportBtn.innerHTML = originalText;
            exportBtn.disabled = false;
        }
    });
}
