/** AS방 전송 확인 창의 파일 목록. 고른 것과 후보를 그리고, 빼기 · 되살리기 · 차례 바꾸기를 한다. */
import { NOTHING, html, setHtml } from '../shell/html';
import { closestOf } from './listen';

export interface PushFile {
  id: number;
  filename?: string;
  source?: string;
  url?: string;
  is_image?: boolean;
  selected?: boolean;
}

const CARD = '.as-push-confirm__file';

let dragFrom = -1;

const selectedEl = (): HTMLElement | null => document.getElementById('as-push-confirm-selected');

const filesEl = (): HTMLElement | null => document.getElementById('as-push-confirm-files');

const cardsIn = (box: Element): HTMLElement[] => Array.from(box.querySelectorAll<HTMLElement>(CARD));

export function selectedPushIds(): number[] {
  const box = selectedEl();
  if (!box) return [];
  return cardsIn(box).map((el) => Number(el.dataset.fileId)).filter((n) => Number.isFinite(n));
}

function pushFileCard(file: PushFile, selected: boolean) {
  const name = file.filename || '';
  const media = file.is_image
    ? html`<img class="as-push-confirm__thumb" src="${file.url}" alt="${name}" loading="lazy">`
    : html`<div class="as-push-confirm__doc"><i class="fas fa-file"></i></div>`;
  return html`<label class="as-push-confirm__file${selected ? html` is-on` : NOTHING}" draggable="${selected ? 'true' : 'false'}" data-file-id="${file.id}">
    <span class="as-push-confirm__ord">${selected ? '1' : ''}</span>
    <input type="checkbox" value="${file.id}"${file.selected ? html` checked` : NOTHING}>
    ${media}
    <span class="as-push-confirm__name" title="${name}">${name}</span>
    <span class="as-push-confirm__source">${file.source || ''}</span>
    <span class="as-push-confirm__nudge-row">
    <button type="button" class="as-push-confirm__nudge" data-dir="-1" aria-label="앞으로">▲</button>
    <button type="button" class="as-push-confirm__nudge" data-dir="1" aria-label="뒤로">▼</button>
    </span>
    </label>`;
}

/** 고른 수와 앞 20장 안내, 차례 번호를 다시 적는다. */
function syncPushCount(): void {
  const count = document.getElementById('as-push-confirm-count');
  const capHint = document.getElementById('as-push-confirm-cap-hint');
  const box = selectedEl();
  if (!count) return;
  const selected = selectedPushIds().length;
  const pool = filesEl()?.querySelectorAll(CARD).length ?? 0;
  count.textContent = (selected || pool) ? selected + '건 전송' : '';
  if (capHint) capHint.hidden = selected <= 20;
  if (!box) return;
  cardsIn(box).forEach((el, idx) => {
    el.classList.toggle('is-over-cap', idx >= 20);
    const ord = el.querySelector('.as-push-confirm__ord');
    if (ord) ord.textContent = String(idx + 1);
  });
}

export function renderPushFiles(files: PushFile[]): void {
  const pool = filesEl();
  const box = selectedEl();
  if (!pool) return;
  if (!files.length) {
    if (box) setHtml(box, NOTHING);
    setHtml(pool, html`<div class="as-push-confirm__empty">보낼 AS 첨부가 없습니다. 본문만 전송됩니다.</div>`);
    syncPushCount();
    return;
  }
  const selected = files.filter((f) => f.selected);
  const rest = files.filter((f) => !f.selected);
  if (box) setHtml(box, html`${selected.map((f) => pushFileCard(f, true))}`);
  setHtml(pool, rest.length
    ? html`${rest.map((f) => pushFileCard(f, false))}`
    : html`<div class="as-push-confirm__empty">후보 없음</div>`);
  syncPushCount();
}

function movePushSelected(from: number, to: number): void {
  const box = selectedEl();
  if (!box) return;
  const nodes = cardsIn(box);
  if (from < 0 || to < 0 || from >= nodes.length || to >= nodes.length || from === to) return;
  const taken = nodes[from]!;
  const target = nodes[to]!;
  if (from < to) box.insertBefore(taken, target.nextSibling);
  else box.insertBefore(taken, target);
  syncPushCount();
}

/** 고른 칸에서 체크를 풀면 후보로 보낸다. */
function takeOut(box: HTMLInputElement): void {
  if (box.checked) return;
  const label = box.closest(CARD);
  const pool = filesEl();
  if (!label || !pool) return;
  box.checked = false;
  label.classList.remove('is-on');
  label.setAttribute('draggable', 'false');
  pool.appendChild(label);
  syncPushCount();
}

/** 후보에서 체크하면 고른 칸 끝에 붙인다. */
function putBack(box: HTMLInputElement): void {
  if (!box.checked) return;
  const selected = selectedEl();
  const label = box.closest(CARD);
  if (!label || !selected) return;
  label.classList.add('is-on');
  label.setAttribute('draggable', 'true');
  selected.appendChild(label);
  syncPushCount();
}

export function onCheck(e: Event): void {
  const out = closestOf<HTMLInputElement>(e, '#as-push-confirm-selected input[type="checkbox"]');
  if (out) {
    takeOut(out);
    return;
  }
  const back = closestOf<HTMLInputElement>(e, '#as-push-confirm-files input[type="checkbox"]');
  if (back) putBack(back);
}

export function onDragStart(e: Event): void {
  const label = closestOf(e, '#as-push-confirm-selected .as-push-confirm__file');
  const box = selectedEl();
  if (!label || !box) return;
  dragFrom = cardsIn(box).indexOf(label);
}

export function onDragOver(e: Event): void {
  if (closestOf(e, '#as-push-confirm-selected')) e.preventDefault();
}

export function onDrop(e: Event): void {
  const label = closestOf(e, '#as-push-confirm-selected .as-push-confirm__file');
  const box = selectedEl();
  if (!label || !box) return;
  e.preventDefault();
  movePushSelected(dragFrom, cardsIn(box).indexOf(label));
  dragFrom = -1;
}

export function onNudge(e: Event): void {
  const nudge = closestOf(e, '.as-push-confirm__nudge');
  if (!nudge) return;
  e.preventDefault();
  const label = nudge.closest<HTMLElement>(CARD);
  const box = selectedEl();
  if (!label || !box) return;
  const from = cardsIn(box).indexOf(label);
  movePushSelected(from, from + Number(nudge.getAttribute('data-dir')));
}
