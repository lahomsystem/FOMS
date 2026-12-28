/** [이미지로 저장] 단추. 출고 표를 새로 그려 PNG 로 저장한다. */
import { saveImage } from '../../shell/bridges/save-image';
import { buildExportTable } from './draw-table';
import { loadDeferredPcTable } from './late-table';
import { collectExportRows, loadSummaryText } from './read-rows';

const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';

interface CaptureOptions {
    scale: number;
    useCORS: boolean;
    logging: boolean;
    backgroundColor: string;
}

type WithCapture = Window & {
    html2canvas?: (element: HTMLElement, options: CaptureOptions) => Promise<HTMLCanvasElement>;
    fomsH2cOptions?: (options: CaptureOptions) => CaptureOptions;
};

let capturing: Promise<void> | null = null;

/** html2canvas는 PNG 저장 클릭 시에만 필요 → 첫 사용 1회 동적 로드 (perf guard G2). */
function ensureHtml2canvas(): Promise<void> {
    if (typeof (window as WithCapture).html2canvas === 'function') return Promise.resolve();
    if (capturing) return capturing;
    capturing = new Promise((resolve, reject) => {
        const s = document.createElement('script');
        s.src = HTML2CANVAS_SRC;
        s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
        s.crossOrigin = 'anonymous';
        s.async = true;
        s.onload = () => {
            if (typeof (window as WithCapture).html2canvas === 'function') {
                resolve();
            } else {
                capturing = null;
                reject(new Error('html2canvas loaded but global missing'));
            }
        };
        s.onerror = () => {
            capturing = null;
            reject(new Error('html2canvas load failed'));
        };
        document.head.appendChild(s);
    });
    return capturing;
}

/** 오늘 날짜 YYYY-MM-DD (로컬). date 필터 입력이 없을 때의 폴백. */
function localDateIso(): string {
    const d = new Date();
    return [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, '0'),
        String(d.getDate()).padStart(2, '0')
    ].join('-');
}

// 태블릿은 [더보기] 안에서 누르면 판이 닫혀 단추의 "저장 중..."이 안 보인다 — 그림이 다 될 때까지(7초 남짓) 안내를 띄운다.
// 공용 fomsShowToast 는 휴대폰 틀 안에 있어 태블릿에서는 부모째 숨는다 — body 에 직접 붙인다.
function showMakingNotice(btn: HTMLElement): () => void {
    if (btn.offsetParent) return () => undefined;
    const note = document.createElement('div');
    note.className = 'foms-alpine-toast';
    note.setAttribute('role', 'status');
    note.textContent = '이미지를 만들고 있습니다. 잠시만 기다려 주세요.';
    document.body.appendChild(note);
    return () => { note.remove(); };
}

/** 화면 밖에 붙여 찍는다. 화면의 표는 건드리지 않고, 찍고 나면 떼어 낸다. */
async function capture(table: HTMLElement): Promise<HTMLCanvasElement> {
    const container = document.createElement('div');
    container.style.position = 'fixed';
    container.style.top = '0';
    container.style.left = '-100000px';
    container.style.padding = '0';
    container.style.margin = '0';
    container.style.backgroundColor = '#ffffff';
    container.appendChild(table);
    document.body.appendChild(container);
    const { html2canvas, fomsH2cOptions } = window as WithCapture;
    const options = { scale: Math.max(2, Math.min(window.devicePixelRatio || 1, 3)), useCORS: true, logging: false, backgroundColor: '#ffffff' };
    try {
        if (!html2canvas) throw new Error('html2canvas loaded but global missing');
        // 화면 배율을 바꾼 사람도 원래 크기로 찍히게 한다.
        return await html2canvas(table, fomsH2cOptions ? fomsH2cOptions(options) : options);
    } finally {
        container.remove();
    }
}

async function saveBoard(): Promise<void> {
    const liveTable = document.getElementById('shipment-dashboard-table') ?? document.querySelector('.shipment-table') ?? await loadDeferredPcTable();
    const items = liveTable ? collectExportRows(liveTable) : [];
    if (!items.some((r) => !r.group)) {
        alert('캡처할 시공 일정이 없습니다.');
        return;
    }
    await ensureHtml2canvas();
    const dateStr = document.querySelector<HTMLInputElement>('input[name="date"]')?.value || localDateIso();
    const searchWord = liveTable?.getAttribute('data-ship-search');
    const title = searchWord ? `'${searchWord}' 검색 결과` : dateStr + ' 시공 일정';
    const canvas = await capture(buildExportTable(document, items, title, loadSummaryText()));
    if (!await saveImage(canvas, searchWord ? '출고_검색결과.png' : '시공일정_' + dateStr + '.png')) throw new Error('저장 스크립트를 불러오지 못했습니다');
}

async function onExport(exportBtn: HTMLButtonElement): Promise<void> {
    const originalText = exportBtn.innerHTML;
    const stopNotice = showMakingNotice(exportBtn);
    try {
        exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
        exportBtn.disabled = true;
        await saveBoard();
    } catch (err) {
        console.error('이미지 저장 실패:', err);
        alert('이미지 저장 중 오류가 발생했습니다.\n' + (err instanceof Error && err.message ? err.message : String(err)));
    } finally {
        stopNotice();
        exportBtn.innerHTML = originalText;
        exportBtn.disabled = false;
    }
}

/** 표를 그림으로 저장하는 단추를 켠다. */
export function startImageExport(root: HTMLElement): void {
    const exportBtn = root.querySelector<HTMLButtonElement>('#btn-export-image');
    if (!exportBtn || exportBtn.dataset.fomsExportBound === '1') return;
    exportBtn.dataset.fomsExportBound = '1';
    exportBtn.addEventListener('click', () => { void onExport(exportBtn); });
}
