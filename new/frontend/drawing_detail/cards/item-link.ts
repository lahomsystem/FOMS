/**
 * 도면 전달 창의 '어느 제품 도면인가요?'. 제품마다 시공일이 다른 주문에서만 묻는다.
 *
 * 바꾸는 도면의 제품이 하나면 이어받고, 없거나 여럿이면 묻는다.
 */
import { ask } from '../../shell/hub';
import { currentRows, forgetPreviews, linked, mode, uploadRows, type Choices, type LinkView, type Row } from './item-link-rows';

interface Uploaded {
  key: string;
  filename?: string;
}

const choices: Choices = { chosen: new Map(), opened: new Set() };

/** 칸마다 마지막으로 그린 모양. 같으면 다시 그리지 않는다. */
const drawn = new Map<string, string>();

/** [전달하기]를 눌러 봤으면 제품을 고르지 않은 줄을 빨갛게 한다. */
let tried = false;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function button(className: string, text: string, onClick: () => void): HTMLButtonElement {
  const made = el('button', className, text);
  made.type = 'button';
  made.addEventListener('click', onClick);
  return made;
}

function thumb({ src, name }: Row): HTMLElement {
  const box = el('span', 'dfx-thumb');
  if (!src) {
    box.textContent = (/\.([a-z0-9]+)$/i.exec(name)?.[1] ?? '파일').toUpperCase();
    return box;
  }
  const image = el('img', '');
  image.src = src;
  image.alt = name;
  box.append(image);
  return box;
}

/** 이어받은 제품을 알려 주는 줄. */
function inheritedNote(view: LinkView, row: Row): HTMLElement {
  const item = view.items.find(({ ref }) => ref === row.refs[0]);
  const note = el('div', 'dip-ok', `바꾸는 도면과 같은 제품: ${item?.name} · 시공 ${item?.day}`);
  note.append(button('', '다른 제품이면 바꾸기', () => {
    choices.opened.add(row.id);
    render();
  }));
  return note;
}

function chips(view: LinkView, row: Row): HTMLElement {
  const box = el('div', 'dfx-pick-chips');
  view.items.forEach(({ ref, name, day }) => {
    const isOn = row.refs.includes(ref);
    const chip = button(`dfx-chip dip-chip${isOn ? ' is-on' : ''}`, name, () => {
      choices.chosen.set(row.id, isOn ? row.refs.filter((one) => one !== ref) : row.refs.concat(ref));
      render();
    });
    chip.setAttribute('aria-pressed', String(isOn));
    chip.append(el('small', '', `시공 ${day}`));
    box.append(chip);
  });
  return box;
}

/** 파일을 빼는 단추. `data-file-index` 는 바꿀 도면을 고르는 스크립트도 보고 제 줄을 다시 그린다. */
function removeButton(index: number): HTMLElement {
  const made = button('btn btn-sm btn-outline-danger', '', () => {
    ask<(from: Element, previewId: string, inputId: string) => void>('removeFileFromPreview')?.(made, 'dw-transfer-preview', 'dw-transfer-files');
  });
  made.setAttribute('data-file-index', String(index));
  made.setAttribute('aria-label', '파일 빼기');
  made.append(el('i', 'fas fa-times'));
  return made;
}

function drawRow(view: LinkView, row: Row): HTMLElement {
  const isMissing = tried && !row.refs.length;
  const line = el('div', `dip-row${isMissing ? ' is-missing' : ''}`);
  const main = el('div', 'dip-main');
  main.append(el('div', 'dip-name', row.name));
  if (row.auto) {
    main.append(inheritedNote(view, row));
  } else {
    main.append(el('div', 'dip-ask', '어느 제품 도면인가요?'), chips(view, row));
    if (isMissing) main.append(el('div', 'dfx-error', '제품을 골라 주세요.'));
  }
  line.append(thumb(row), main);
  if (row.index !== undefined) line.append(removeButton(row.index));
  return line;
}

function fill(name: string, box: Element | null, view: LinkView, rows: Row[], isForced: boolean): void {
  const shape = JSON.stringify([tried, rows]);
  if (!box || (!isForced && drawn.get(name) === shape)) return;
  drawn.set(name, shape);
  box.textContent = '';
  rows.forEach((row) => box.append(drawRow(view, row)));
}

export const active = (): boolean => linked() !== null;

/** 두 칸을 다시 그린다. 다른 코드가 파일 칸을 비웠으면 `isForced` 로 모양이 같아도 꼭 그린다. 묻지 않는 주문이면 false 다. */
export function render(isForced = false): boolean {
  const now = linked();
  if (!now) return false;
  const view = now.item_link;
  const files = uploadRows(view, choices);
  const rest = currentRows(now, choices);
  forgetPreviews(files);
  // '기존 유지' 에서는 파일 칸이 숨는다.
  if (mode() !== 'KEEP') fill('up', document.getElementById('dw-transfer-preview'), view, files, isForced);
  const wrap = document.querySelector<HTMLElement>('#dwTransferModal [data-dip-current]');
  if (wrap) {
    fill('now', wrap.querySelector('[data-dip-current-rows]'), view, rest, isForced);
    wrap.hidden = !rest.length;
  }
  return true;
}

/** 보내기 전에 본다. 제품을 고르지 않은 줄이 있으면 빨갛게 하고 그 줄로 옮긴 뒤 false 를 준다. */
export function check(): boolean {
  const now = linked();
  if (!now) return true;
  tried = true;
  render();
  if ([...uploadRows(now.item_link, choices), ...currentRows(now, choices)].every((row) => row.refs.length)) return true;
  document.querySelector('#dwTransferModal .dip-row.is-missing')?.scrollIntoView({ block: 'center' });
  return false;
}

/** 올라간 파일이 창의 몇 번째 줄이었는지 찾는다. 실패한 파일이 빠졌으면 이름으로 찾고, 한 번 찾은 줄은 다시 쓰지 않는다. */
function rowFinder(isSameCount: boolean, originals: File[]): (file: Uploaded | null, index: number) => number {
  const used = new Set<number>();
  return (file, index) => {
    const at = isSameCount ? index : originals.findIndex(({ name }, place) => !used.has(place) && name === file?.filename);
    if (at >= 0 && file) used.add(at);
    return at;
  };
}

/** 도면마다 보낼 제품. 올린 파일은 올라간 뒤의 key 로 적는다. 묻지 않는 주문이면 undefined 라 보내는 글에 실리지 않는다. */
export function links(created?: (Uploaded | null)[] | null, originals?: ArrayLike<File> | null): Record<string, string[]> | undefined {
  const now = linked();
  if (!now) return undefined;
  const rows = uploadRows(now.item_link, choices);
  const files = Array.from(originals ?? []);
  const find = rowFinder(created?.length === files.length, files);
  const picked: Record<string, string[]> = {};
  created?.forEach((file, index) => {
    const row = rows[find(file, index)];
    if (file && row) picked[file.key] = row.refs;
  });
  currentRows(now, choices).forEach(({ id, refs }) => { picked[id.slice(2)] = refs; });
  return picked;
}

/** 창 안을 누르거나 고르면, 그 일을 맡은 다른 스크립트가 끝난 뒤에 다시 그린다. */
function redrawSoon(event: Event): void {
  const isInside = event.composedPath().some((node) => node instanceof Element && node.id === 'dwTransferModal');
  if (isInside) window.setTimeout(render, 0);
}

function onOpen(event: Event): void {
  if (!(event.target instanceof Element) || event.target.id !== 'dwTransferModal' || !active()) return;
  choices.chosen.clear();
  choices.opened.clear();
  tried = false;
  // 보내는 방식과 바꿀 도면이 첫 모습으로 돌아간 뒤에 그린다.
  window.setTimeout(() => render(true), 0);
}

export function startItemLink(): void {
  document.addEventListener('click', redrawSoon, true);
  document.addEventListener('change', redrawSoon, true);
  document.addEventListener('show.bs.modal', onOpen);
}
