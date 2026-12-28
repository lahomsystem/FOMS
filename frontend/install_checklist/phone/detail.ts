/** 현장 상세의 도면 탭. 지금 고른 도면의 목록과 번호, 작은 그림의 확인 수를 그린다. */
import { html, setHtml } from '../../shell/html';
import { chip, countDone, listIn, type Checklist, type Sheet } from './lists';
import { drawPins, rowHtml } from './pieces';

/** 큰 그림을 감싸 번호 층을 얹는다. 그림 주소만 바뀌므로 한 번만 감싼다. */
function layerOn(stage: HTMLElement): HTMLElement | null {
  const made = stage.querySelector<HTMLElement>('.cl-pins');
  const image = stage.querySelector('[data-fld-drawing-img]');
  if (made || !image) return made;
  const frame = document.createElement('div'), layer = document.createElement('div');
  frame.className = 'cl-draw';
  layer.className = 'cl-pins';
  image.replaceWith(frame);
  frame.append(image, layer);
  return layer;
}

function drawThumbs(root: Element, list: Checklist): void {
  for (const thumb of root.querySelectorAll<HTMLElement>('[data-fld-src]')) {
    const rows = list.sheets.find((sheet) => sheet.view === thumb.dataset.fldSrc)?.rows;
    thumb.querySelector('small')?.remove();
    if (!rows) continue;
    const done = countDone(rows), count = document.createElement('small');
    count.className = done === rows.length ? 'all' : '';
    count.textContent = `${done}/${rows.length}`;
    thumb.classList.add('cl-th');
    thumb.append(count);
  }
}

function drawList(box: HTMLElement, list: Checklist, sheet: Sheet | undefined): void {
  box.hidden = !sheet;
  if (!sheet) return;
  // 다시 그려도 보조 기기와 키보드가 보던 줄을 잃지 않게 한다.
  const focused = box.contains(document.activeElement) ? (document.activeElement as HTMLElement).dataset.clRow : undefined;
  setHtml(box, html`<div class="cl-h">시공 체크리스트${chip(sheet.rows)}</div>${sheet.rows.map((row) => rowHtml(list, sheet, row))}`);
  if (focused) box.querySelector<HTMLElement>(`[data-cl-tick][data-cl-row="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
}

export function drawDetail(): void {
  const box = document.querySelector<HTMLElement>('[data-cl-list]');
  const root = box?.closest('[data-fld-detail]');
  const stage = root?.querySelector<HTMLElement>('[data-fld-drawing-stage]');
  const list = box && listIn(box);
  if (!box || !root || !stage || !list) return;
  const sheet = list.sheets.find((each) => each.view === stage.getAttribute('href'));
  drawList(box, list, sheet);
  drawThumbs(root, list);
  const layer = layerOn(stage);
  if (layer && sheet) drawPins(layer, list, sheet);
  else if (layer) layer.textContent = '';
}

/** 다른 도면을 고르면 그 도면의 것으로 다시 그린다. */
export function followDrawing(): void {
  const stage = document.querySelector('[data-cl-list]')?.closest('[data-fld-detail]')?.querySelector('[data-fld-drawing-stage]');
  if (stage) new MutationObserver(drawDetail).observe(stage, { attributes: true, attributeFilter: ['href'] });
}

/** 첫 화면의 체크리스트 줄을 눌러 왔으면 목록이 보이게 내린다. 새로 고칠 때 또 내려가지 않게 주소에서 뺀다. */
export function scrollToList(): void {
  const url = new URL(window.location.href);
  if (!url.searchParams.has('checklist')) return;
  url.searchParams.delete('checklist');
  window.history.replaceState(window.history.state, '', url);
  const box = document.querySelector<HTMLElement>('[data-cl-list]:not([hidden])');
  const image = document.querySelector<HTMLImageElement>('[data-fld-drawing-img]');
  if (!box) return;
  const scroll = (): void => box.scrollIntoView({ block: 'center' });
  // 도면 그림이 뜨기 전에는 목록 자리가 정해지지 않는다.
  if (image && !image.complete) image.addEventListener('load', scroll, { once: true });
  scroll();
}
