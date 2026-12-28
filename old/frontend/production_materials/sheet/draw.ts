/** 자재 입력 창을 그린다. */
import { NOTHING, html, setHtml } from '../../shell/html';
import { fill } from '../lib/dom';
import { T } from '../lib/words';
import { freeRow, materialRows } from './rows';
import { round1, sheetOf, shown, stateOf, usedLines } from './state';
import type { OpenSheet, Sheet } from './types';

const find = (ctx: OpenSheet, selector: string): HTMLElement => ctx.root.querySelector(selector) as HTMLElement;

function showThumb(card: HTMLElement, url: string): void {
  const img = new Image();
  img.alt = '';
  img.addEventListener('load', () => fill(card.querySelector('.thumb') as Element, [img]));
  img.src = url;
}

function sheetCard(sheet: Sheet, index: number): HTMLElement {
  const card = document.createElement('div');
  const title = T('도면 {no}', { no: sheet.no });
  card.className = 'dwg';
  card.setAttribute('role', 'button');
  card.setAttribute('tabindex', '0');
  card.setAttribute('data-d', String(index));
  setHtml(card, html`
    <div class="thumb">${title}</div>
    <div>
      <div class="dn">${title}</div>
      <div class="ds">${sheet.label || sheet.filename || ''}</div>
      <span class="badge" data-bd></span>${sheet.changed ? html` <span class="badge b-todo">${T('도면 바뀜 — 다시 확인')}</span>` : NOTHING}
    </div>`);
  if (sheet.thumb) showThumb(card, sheet.thumb);
  return card;
}

/** 휴대폰에서는 도면 목록이 가로 줄이다. 고른 도면이 줄 밖에 있으면 보이는 자리로 옮긴다. */
function scrollToCurrent(ctx: OpenSheet): void {
  const list = find(ctx, '[data-mat-list]');
  const card = list.children[ctx.cur];
  if (!card || list.scrollWidth <= list.clientWidth) return;
  list.scrollLeft += card.getBoundingClientRect().left - list.getBoundingClientRect().left;
}

function drawSheets(ctx: OpenSheet): void {
  const list = find(ctx, '[data-mat-list]');
  const fresh = !list.querySelector('.dwg');
  if (fresh) fill(list, ctx.sheets.map(sheetCard));
  list.querySelectorAll('.dwg').forEach((card, i) => card.classList.toggle('on', i === ctx.cur));
  if (!fresh && ctx.seen === ctx.cur) return;
  scrollToCurrent(ctx);
  ctx.seen = ctx.cur;
}

function drawNoneBox(ctx: OpenSheet, rows: HTMLElement): void {
  const undo = ctx.write ? html`<br><button type="button" data-mat-undo>${T('자재 다시 넣기')}</button>` : NOTHING;
  setHtml(rows, html`<div class="nonebox">${T('이 도면은 자재 없음으로 표시했어요')}${undo}</div>`);
  rows.querySelector('[data-mat-undo]')?.addEventListener('click', () => {
    stateOf(ctx).none = false;
    ctx.redraw();
  });
}

function drawRows(ctx: OpenSheet): void {
  const s = stateOf(ctx);
  const rows = find(ctx, '[data-mat-rows]');
  const extras = find(ctx, '[data-mat-extras]');
  fill(rows);
  fill(extras);
  if (s.none) {
    drawNoneBox(ctx, rows);
    return;
  }
  fill(rows, shown(ctx).flatMap((p) => materialRows(ctx, p)));
  fill(extras, s.free.map((line, i) => freeRow(ctx, line, i)));
}

/** 도면 하나에 붙는 배지. 판재는 장수로, 나머지는 몇 종인지로 센다. */
function badgeOf(ctx: OpenSheet, i: number): [className: string, text: string] {
  if (stateOf(ctx, i).none) return ['b-none', T('자재 없음')];
  const lines = usedLines(ctx, i);
  const pc = round1(lines.reduce((sum, line) => sum + (line.board ? line.n : 0), 0));
  const ec = lines.filter((line) => !line.board).length;
  if (ec) return ['b-ok', T('넣음 · 판재 {pc}장 + {ec}종', { pc, ec })];
  return pc ? ['b-ok', T('넣음 · 판재 {pc}장', { pc })] : ['b-todo', T('아직 안 넣음')];
}

function drawBadges(ctx: OpenSheet): void {
  ctx.root.querySelectorAll('[data-mat-list] [data-bd]').forEach((badge, i) => {
    const [className, text] = badgeOf(ctx, i);
    badge.className = 'badge ' + className;
    badge.textContent = text;
  });
}

function drawSum(ctx: OpenSheet): void {
  const totals = new Map<string, number>();
  for (const line of ctx.sheets.flatMap((_, i) => usedLines(ctx, i))) {
    const key = line.name + '|' + line.unit;
    totals.set(key, (totals.get(key) || 0) + line.n);
  }
  const parts = [...totals].map(([key, n], i) => {
    const [name, unit] = key.split('|');
    return html`${i ? ' · ' : ''}${name} <b>${round1(n)}</b>${unit}`;
  });
  setHtml(find(ctx, '[data-mat-sum]'), parts.length ? html`${T('이 주문 합계')} — ${parts}` : html`${T('이 주문 합계 — 아직 없음')}`);
}

export function draw(ctx: OpenSheet): void {
  const locked = stateOf(ctx).none || !ctx.write;
  drawSheets(ctx);
  find(ctx, '[data-mat-cur]').textContent = T('도면 {no}', { no: sheetOf(ctx).no });
  find(ctx, '[data-mat-none]').hidden = locked;
  find(ctx, '[data-mat-add]').hidden = locked;
  drawRows(ctx);
  drawBadges(ctx);
  drawSum(ctx);
}
