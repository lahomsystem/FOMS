/** 목록의 줄과 도면 위 번호. 상세 · 위치 보기 · 완료 준비가 함께 쓴다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { place } from '../paper';
import { isPlaced, type Checklist, type Row, type Sheet } from './lists';

/** 누른 것이 어느 집, 어느 도면의 어느 줄인지 적는다. */
const names = (list: Checklist, sheet: Sheet, row: Row): Html =>
  html`data-cl-order="${list.order_id}" data-cl-sheet="${sheet.id}" data-cl-row="${row.id}"`;

export function rowHtml(list: Checklist, sheet: Sheet, row: Row, isLeftover = false): Html {
  const number = isPlaced(row) && !isLeftover ? `${row.no}. ` : '';
  return html`<div class="cl-r${row.done ? ' done' : ''}">
    <button type="button" class="cl-t" data-cl-tick ${names(list, sheet, row)} role="checkbox" aria-checked="${String(row.done)}"${list.can ? NOTHING : html` aria-disabled="true"`}>
      <span class="cl-c" aria-hidden="true">✓</span>
      <span>${isLeftover ? html`<small>도면 ${sheet.no}</small>` : NOTHING}${row.changed ? html`<span class="cl-new">바뀜</span>` : NOTHING}${number}${row.text}</span></button>
    ${number ? html`<button type="button" class="cl-g" data-cl-go ${names(list, sheet, row)} aria-label="${row.no}번 위치 보기">위치</button>` : NOTHING}</div>`;
}

/** 번호를 그린 층. 층은 도면 그림과 크기가 같아야 한다. */
export function drawPins(layer: HTMLElement, list: Checklist, sheet: Sheet, selected?: string): void {
  const placed = sheet.rows.filter(isPlaced);
  setHtml(layer, html`${placed.map((row) => html`
    <button type="button" class="ck-pin${row.done ? ' done' : ''}${row.id === selected ? ' on' : ''}" data-cl-go ${names(list, sheet, row)}
      aria-label="${row.no}번 ${row.text}"><span><b>${row.no}</b></span></button>`)}`);
  placed.forEach((row, index) => {
    const pin = layer.children[index];
    if (pin instanceof HTMLElement) place(pin, row);
  });
}
