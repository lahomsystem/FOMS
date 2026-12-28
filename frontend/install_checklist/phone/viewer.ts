/** 위치 보기. 도면을 그 번호가 가운데에 오게 키워 보이고, 아래에서 읽고 확인한다. */
import { html, setHtml } from '../../shell/html';
import { PAPER_H, PAPER_W, type Spot } from '../paper';
import { isPlaced, listOf, type Checklist, type Row, type Sheet } from './lists';
import { drawPins } from './pieces';

/** 도면을 보이는 크기. 치수 글자를 읽을 만큼 크고 앞뒤 칸이 함께 보일 만큼 작다. */
const ZOOM = 0.75;
/** 확대한 도면 위에서 번호가 이만큼 커 보인다. */
const PIN_SIZE = 1.1;

interface Seen { orderId: string; sheetId: string; rowId: string }

let shown: { host: HTMLElement; at: Seen; opener: Element | null } | null = null;

function build(root: Element): HTMLElement {
  const host = document.createElement('div');
  host.className = 'erp-construction-mobile-v2 vw';
  host.setAttribute('role', 'dialog');
  host.setAttribute('aria-modal', 'true');
  host.setAttribute('aria-label', '체크리스트 위치 보기');
  setHtml(host, html`
    <div class="vw-h"><span data-vw-title></span><button type="button" data-vw-close aria-label="닫기">×</button></div>
    <div class="vw-s"><div class="vw-i"><img alt="도면"><div class="cl-pins"></div></div></div>
    <div class="vw-b" data-vw-say></div>`);
  root.append(host);
  return host;
}

/** 번호가 가운데에 오게 하되 도면 바깥 빈자리는 보이지 않게 한다. */
function moveTo(host: HTMLElement, spot: Spot): void {
  const box = host.querySelector<HTMLElement>('.vw-s'), paper = host.querySelector<HTMLElement>('.vw-i');
  if (!box || !paper) return;
  const shift = (room: number, size: number, at: number): number => Math.min(0, Math.max(room - size * ZOOM, room / 2 - at * ZOOM));
  paper.style.setProperty('--inv', String(PIN_SIZE / ZOOM));
  paper.style.transform = `translate(${shift(box.clientWidth, PAPER_W, spot.x)}px, ${shift(box.clientHeight, PAPER_H, spot.y)}px) scale(${ZOOM})`;
}

function drawSay(host: HTMLElement, list: Checklist, row: Row, before: Row | undefined, after: Row | undefined): void {
  const step = (label: string, to: Row | undefined) =>
    html`<button type="button" class="fld-btn fld-btn--soft" data-vw-step="${to?.id}"${to ? html`` : html` disabled`}>${label}</button>`;
  setHtml(host.querySelector('[data-vw-say]')!, html`
    <p class="${row.done ? 'done' : ''}"><i>${row.no}</i><span>${row.text}</span></p>
    <div class="vw-a">${step('이전', before)}
      <button type="button" class="fld-btn ${row.done ? 'fld-btn--soft' : 'fld-btn--primary'}" data-vw-tick="${after?.id}"${list.can ? html`` : html` disabled`}>${row.done ? '확인 취소' : '확인'}</button>
      ${step('다음', after)}</div>`);
}

function seenSheet(at: Seen): { list: Checklist; sheet: Sheet; rows: (Row & Spot)[]; index: number } | null {
  const list = listOf(at.orderId);
  const sheet = list?.sheets.find((each) => each.id === at.sheetId);
  const rows = sheet?.rows.filter(isPlaced) ?? [];
  const index = rows.findIndex((row) => row.id === at.rowId);
  return list && sheet && index >= 0 ? { list, sheet, rows, index } : null;
}

export function drawViewer(): void {
  if (!shown) return;
  const { host, at } = shown;
  const seen = seenSheet(at);
  if (!seen || !host.isConnected) { closeViewer(); return; }
  const { list, sheet, rows, index } = seen;
  const row = rows[index]!;
  const image = host.querySelector('img')!;
  if (image.getAttribute('src') !== sheet.view) image.src = sheet.view;
  host.querySelector('[data-vw-title]')!.textContent = `도면 ${sheet.no} · 위치 ${rows.length}곳 중 ${index + 1}번째`;
  drawPins(host.querySelector<HTMLElement>('.cl-pins')!, list, sheet, row.id);
  drawSay(host, list, row, rows[index - 1], rows[index + 1]);
  moveTo(host, row);
}

export function openViewer(at: Seen, opener: Element): void {
  const root = document.querySelector('.erp-construction-dashboard');
  if (!root) return;
  if (shown) shown.at = at;
  else {
    shown = { host: build(root), at, opener };
    shown.host.querySelector<HTMLElement>('[data-vw-close]')?.focus();
  }
  drawViewer();
}

export function closeViewer(): void {
  if (!shown) return;
  const { host, opener } = shown;
  shown = null;
  host.remove();
  if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
}

/** 위치 보기 안에서 누른 것을 처리한다. 확인하면 다음 위치로 넘어간다. */
export function clickViewer(target: Element, check: (at: Seen) => void): void {
  if (!shown) return;
  const { at } = shown;
  const button = target.closest<HTMLElement>('button');
  const goTo = (rowId: string | undefined): void => {
    if (!shown || !rowId) return;
    shown.at = { ...at, rowId };
    drawViewer();
  };
  if (!button || !shown.host.contains(button)) return;
  if ('vwClose' in button.dataset) closeViewer();
  else if (button.dataset.vwStep) goTo(button.dataset.vwStep);
  else if ('vwTick' in button.dataset) {
    const seen = seenSheet(at);
    const wasDone = seen?.rows[seen.index]?.done;
    check(at);
    if (!wasDone) goTo(button.dataset.vwTick);
  }
}
