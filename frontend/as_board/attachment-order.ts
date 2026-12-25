/**
 * 올리기 전의 사진 차례를 정하는 칸. 끌어 놓기 · 앞뒤 단추 · 빼기로 차례를 바꾼다.
 * 주문 화면과 협력사 화면도 같은 이름으로 부른다.
 */
import { html, setHtml, type Html } from '../shell/html';
import { offer, oldScriptRan } from '../shell/hub';
import { closestOf } from './listen';
import type { FileOrder } from './outside';

const NAME = 'fomsAsAttachmentOrder';
const ITEM = '.as-attach-order__item';

interface Item {
  file: File;
  url: string;
}

interface Options {
  onChange?: (files: File[]) => void;
}

/** 칸 하나가 들고 있는 것. */
interface Box {
  container: HTMLElement;
  options: Options;
  items: Item[];
  dragFrom: number;
}

function revokeUrls(items: (Item | undefined)[]): void {
  items.forEach((item) => {
    if (!item?.url) return;
    try {
      window.URL.revokeObjectURL(item.url);
    } catch {
      // 이미 버린 미리보기 주소는 그냥 둔다.
    }
  });
}

function toItem(file: File): Item {
  let url = '';
  if (file && file.type && file.type.indexOf('image/') === 0) {
    try {
      url = URL.createObjectURL(file);
    } catch {
      // 미리보기 주소를 못 만들면 파일 이름만 보여 준다.
    }
  }
  return { file, url };
}

/** `from` 자리의 것을 `to` 자리로 옮긴 새 목록. 옮길 수 없으면 받은 목록 그대로다. */
export function moveItem<T>(list: T[], from: number, to: number): T[] {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return list;
  const next = list.slice();
  const taken = next.splice(from, 1)[0] as T;
  next.splice(to, 0, taken);
  return next;
}

function cardOf(item: Item, idx: number): Html {
  const name = item.file && item.file.name ? item.file.name : 'file';
  const media = item.url
    ? html`<img src="${item.url}" alt="${name}">`
    : html`<span class="as-attach-order__name">${name}</span>`;
  return html`<div class="as-attach-order__item" draggable="true" data-idx="${idx}">
    <span class="as-attach-order__ord">${idx + 1}</span>
    ${media}
    <div class="as-attach-order__tools">
    <button type="button" class="as-attach-order__nudge" data-dir="-1" aria-label="앞으로">▲</button>
    <button type="button" class="as-attach-order__nudge" data-dir="1" aria-label="뒤로">▼</button>
    <button type="button" class="as-attach-order__remove" aria-label="삭제"><i class="fas fa-times" aria-hidden="true"></i></button>
    </div></div>`;
}

function paint({ container, items }: Box): void {
  if (!items.length) {
    container.innerHTML = '';
    container.hidden = true;
    return;
  }
  container.hidden = false;
  setHtml(container, html`${items.map(cardOf)}`);
}

function filesOf(box: Box): File[] {
  return box.items.map((item) => item.file);
}

/** 다시 그리고, 바뀐 차례를 알린다. */
function changed(box: Box): void {
  paint(box);
  if (typeof box.options.onChange === 'function') box.options.onChange(filesOf(box));
}

function onClick(box: Box, event: Event): void {
  const card = closestOf(event, ITEM);
  if (!card || !box.container.contains(card)) return;
  const idx = Number(card.getAttribute('data-idx'));
  if (closestOf(event, '.as-attach-order__remove')) {
    revokeUrls([box.items[idx]]);
    box.items.splice(idx, 1);
    changed(box);
    return;
  }
  const nudge = closestOf(event, '.as-attach-order__nudge');
  if (!nudge) return;
  box.items = moveItem(box.items, idx, idx + Number(nudge.getAttribute('data-dir')));
  changed(box);
}

function onDrop(box: Box, event: DragEvent): void {
  const card = closestOf(event, ITEM);
  if (!card || box.dragFrom < 0) return;
  event.preventDefault();
  box.items = moveItem(box.items, box.dragFrom, Number(card.getAttribute('data-idx')));
  box.dragFrom = -1;
  changed(box);
}

/** 이벤트는 칸 자신에 단다. 창이 화면을 떠나도 남으면 그 안에서 계속 눌린다. */
function wire(box: Box): void {
  const { container } = box;
  container.addEventListener('click', (event) => onClick(box, event));
  container.addEventListener('dragstart', (event) => {
    const card = closestOf(event, ITEM);
    if (!card) return;
    box.dragFrom = Number(card.getAttribute('data-idx'));
    if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
  });
  container.addEventListener('dragover', (event) => { if (box.dragFrom >= 0) event.preventDefault(); });
  container.addEventListener('drop', (event) => onDrop(box, event));
  container.addEventListener('dragend', () => { box.dragFrom = -1; });
}

function mount(container: HTMLElement, options: Options = {}): FileOrder {
  const box: Box = { container, options, items: [], dragFrom: -1 };
  wire(box);
  return {
    setFiles(files: File[]): void {
      revokeUrls(box.items);
      box.items = (files || []).map(toItem);
      changed(box);
    },
    addFiles(files: File[]): void {
      box.items = box.items.concat((files || []).map(toItem));
      changed(box);
    },
    getFiles: () => filesOf(box),
    clear(): void {
      revokeUrls(box.items);
      box.items = [];
      changed(box);
    },
  };
}

/** 옛 스크립트가 이미 내놓았으면 그것을 그대로 쓴다. */
export function offerAttachmentOrder(): void {
  if (!oldScriptRan(NAME)) offer(NAME, { mount, moveItem }, { forOldScripts: true });
}
