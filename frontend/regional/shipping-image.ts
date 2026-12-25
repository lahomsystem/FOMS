/** 상차 예정 표를 그림으로 저장한다. */
import { saveImage } from '../shell/bridges/save-image';
import { collectVisibleRows } from './shipping-rows';
import { buildExportTable } from './shipping-table';

interface CaptureOptions {
  scale: number;
  useCORS: boolean;
  logging: boolean;
  backgroundColor: string;
}

/** 다른 스크립트가 window 에 올려 두는 것. */
interface ImageScripts {
  html2canvas?: (element: HTMLElement, options: CaptureOptions) => Promise<HTMLCanvasElement>;
  /** 화면 배율을 바꾼 사람도 원래 크기로 찍히게 설정을 고쳐 준다. */
  fomsH2cOptions?: (options: CaptureOptions) => CaptureOptions;
}

const scripts = window as unknown as ImageScripts;

const HTML2CANVAS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
let _html2canvasPromise: Promise<void> | null = null;

/** 그림을 찍는 라이브러리는 이 단추에서만 쓰므로 처음 누를 때 한 번 받는다. 못 받았으면 다음에 누를 때 다시 받는다. */
function ensureHtml2canvas(): Promise<void> {
  if (typeof scripts.html2canvas === 'function') return Promise.resolve();
  if (_html2canvasPromise) return _html2canvasPromise;
  _html2canvasPromise = new Promise(function (resolve, reject) {
    const s = document.createElement('script');
    s.src = HTML2CANVAS_SRC;
    s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
    s.crossOrigin = 'anonymous';
    s.async = true;
    s.onload = function () {
      if (typeof scripts.html2canvas === 'function') {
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

/** 파일 이름에 쓰는 오늘 날짜(YY-MM-DD). */
function todayYyMmDd(): string {
  const d = new Date();
  const y = String(d.getFullYear()).slice(-2);
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return y + '-' + m + '-' + day;
}

/** 폭을 넘친 칸만 줄을 바꾸게 푼다. 그대로 찍으면 글이 잘린다. 폭을 재야 하므로 문서에 붙인 뒤에 부른다. */
function relaxOverflowingCells(table: HTMLElement): void {
  const overflowed = Array.from(table.querySelectorAll<HTMLElement>('td, th'))
    .filter((cell) => cell.scrollWidth > cell.clientWidth + 1);
  for (const cell of overflowed) {
    cell.style.whiteSpace = 'normal';
    cell.style.wordBreak = 'break-word';
    for (const node of cell.querySelectorAll<HTMLElement>('*')) {
      if (node.style.whiteSpace === 'nowrap') node.style.whiteSpace = 'normal';
    }
  }
  if (overflowed.length) {
    console.warn('[shipping-export] 셀 폭 초과 ' + overflowed.length + '건 자동 보정');
  }
}

/** 화면 밖에 붙인다. 문서에 있어야 폭이 정해지고 그림으로 찍힌다. */
function putOffscreen(table: HTMLElement): HTMLElement {
  const container = document.createElement('div');
  container.style.position = 'fixed';
  container.style.top = '0';
  container.style.left = '-100000px';
  container.style.padding = '0';
  container.style.margin = '0';
  container.style.backgroundColor = '#ffffff';
  container.appendChild(table);
  document.body.appendChild(container);
  return container;
}

function capture(table: HTMLElement): Promise<HTMLCanvasElement> {
  const options: CaptureOptions = {
    scale: Math.max(2, Math.min(window.devicePixelRatio || 1, 3)),
    useCORS: true,
    logging: false,
    backgroundColor: '#ffffff'
  };
  const fit = scripts.fomsH2cOptions;
  return scripts.html2canvas!(table, typeof fit === 'function' ? fit(options) : options);
}

async function saveShippingImage(card: Element): Promise<void> {
  const rows = collectVisibleRows(card);
  if (!rows.length) {
    alert('저장할 상차 예정 항목이 없습니다.');
    return;
  }
  await ensureHtml2canvas();
  const table = buildExportTable(document, rows, '상차 예정 알림');
  const container = putOffscreen(table);
  try {
    relaxOverflowingCells(table);
    const canvas = await capture(table);
    const saved = await saveImage(canvas, todayYyMmDd() + ' 상차예정.png');
    if (!saved) throw new Error('그림을 저장하는 스크립트가 없습니다.');
  } finally {
    container.remove();
  }
}

/** 상차 예정 묶음의 [이미지 저장] 단추를 단다. 단추에만 다는 것이라 화면을 떠날 때 거둘 것이 없다. */
export function initRegionalShippingExport(): void {
  const exportBtn = document.getElementById('btn-export-shipping-image') as HTMLButtonElement | null;
  const card = exportBtn?.closest('.shipping-alert-card');
  if (!exportBtn || !card) return;

  exportBtn.addEventListener('click', async function () {
    const original = [...exportBtn.childNodes];
    try {
      exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
      exportBtn.disabled = true;
      await saveShippingImage(card);
    } catch (err) {
      console.error('상차 예정 이미지 저장 실패:', err);
      alert('이미지 저장 중 오류가 발생했습니다.\n' + ((err as Error | null)?.message || String(err)));
    } finally {
      exportBtn.textContent = '';
      exportBtn.append(...original);
      exportBtn.disabled = false;
    }
  });
}
