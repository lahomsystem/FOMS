/** 새 기록 칸에 사진을 고르거나 붙여 넣거나 끌어다 놓는다. */
import { html, NOTHING, setHtml, type Html } from '../shell/html';

import { chartDragWrap } from './chart-files';
import { fileOrderIn } from './file-order';
import { closestOf } from './listen';
import type { FileOrder } from './outside';
import { ensureRowStage, stageAddFiles } from './row-stage';

/** 사진을 받는 자리. 새 기록 칸이거나, 이미 저장된 기록에 연 올리기 칸이다. */
type Target = { kind: 'dock'; el: HTMLElement } | { kind: 'stage'; el: HTMLElement; item: HTMLElement | null };

const EXTENSIONS: Record<string, string> = { 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif' };

export function dockController(form: Element | null): FileOrder | null {
  return fileOrderIn(form, '.as-rchart-dock__preview');
}

const dockInput = (form: Element | null) => form?.querySelector<HTMLInputElement>('.as-rchart-dock__file') ?? null;

/** 새 기록 칸에 담아 둔, 아직 올리지 않은 파일. */
export function dockFiles(form: Element | null): File[] {
  return dockController(form)?.getFiles() ?? Array.from(dockInput(form)?.files ?? []);
}

function previewInner(file: File): Html {
  if (file.type.startsWith('image/')) {
    try {
      return html`<img src="${URL.createObjectURL(file)}" alt="${file.name}">`;
    } catch {
      // 미리보기 주소를 못 만들면 파일 이름만 보여 준다.
    }
  }
  return html`<span class="as-rchart-dock__preview-name">${file.name}</span>`;
}

export function renderDockPreview(form: Element | null): void {
  if (dockController(form)) return;
  const box = form?.querySelector<HTMLElement>('.as-rchart-dock__preview');
  if (!box) return;
  const files = dockFiles(form);
  box.hidden = !files.length;
  setHtml(box, files.length
    ? html`${files.map((file) => html`<div class="as-rchart-dock__preview-item" title="${file.name}">${previewInner(file)}</div>`)}`
    : NOTHING);
}

export function onDockPick(e: MouseEvent): void {
  const pick = closestOf(e, '.as-rchart-dock__pick');
  dockInput(pick?.closest('.as-timeline__quick-add') ?? null)?.click();
}

/** 붙여 넣은 것 가운데 그림만 골라 이름을 붙인다. */
function pastedImages(e: ClipboardEvent): File[] {
  const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
  return Array.from(e.clipboardData?.items ?? [])
    .filter((item) => item.kind === 'file' && item.type.startsWith('image/'))
    .map((item) => ({ raw: item.getAsFile(), itemType: item.type }))
    .filter((image): image is { raw: File; itemType: string } => image.raw !== null)
    .map(({ raw, itemType }, index) => {
      const type = raw.type || itemType;
      const name = `capture-${stamp}${index ? `-${index + 1}` : ''}.${EXTENSIONS[type] ?? 'png'}`;
      return new File([raw], name, { type, lastModified: Date.now() });
    });
}

/** 차례 칸을 붙일 도구가 없을 때 파일 칸에 바로 더한다. */
function appendToInput(form: Element, files: File[]): void {
  const input = dockInput(form);
  if (!input) return;
  try {
    const all = new DataTransfer();
    [...Array.from(input.files ?? []), ...files].forEach((file) => all.items.add(file));
    input.files = all.files;
  } catch {
    return; // DataTransfer 를 못 만드는 브라우저에서는 붙여넣기를 건너뛴다. 파일 단추는 그대로 된다.
  }
  renderDockPreview(form);
}

function attachTargetFrom(from: EventTarget | null): Target | null {
  if (!(from instanceof Element)) return null;
  const dock = from.closest<HTMLElement>('.as-rchart-dock');
  if (dock) return { kind: 'dock', el: dock };
  const stage = from.closest<HTMLElement>('.as-rchart-row__stage');
  return stage && { kind: 'stage', el: stage, item: stage.closest<HTMLElement>('.as-tl-item') };
}

/** 찾은 자리에 파일을 넣고 한 번 깜빡인다. */
function attachFiles(target: Target, files: File[]): void {
  if (target.kind === 'stage') {
    stageAddFiles(target.item, files);
  } else {
    const order = dockController(target.el);
    if (order) order.addFiles(files);
    else appendToInput(target.el, files);
  }
  target.el.classList.add('is-paste-hit');
  setTimeout(() => target.el.classList.remove('is-paste-hit'), 700);
}

/** 입력 칸 안에서 그림을 붙여 넣으면 바로 담는다. 그림이 없으면 글 붙여넣기를 막지 않는다. */
export function onPaste(e: ClipboardEvent): void {
  const target = attachTargetFrom(e.target) ?? attachTargetFrom(document.activeElement);
  if (!target) return;
  const files = pastedImages(e);
  if (!files.length) return;
  e.preventDefault();
  attachFiles(target, files);
}

/** 바깥에서 끌고 온 파일인지. 이미 올린 사진의 차례를 바꾸려고 끄는 것과 가른다. */
function isFileDrag(e: DragEvent): boolean {
  return !chartDragWrap && Array.from(e.dataTransfer?.types ?? []).includes('Files');
}

/** 끌어다 놓을 자리. 기록 줄에 그냥 놓아도 받는다. */
function dropTargetFrom(from: EventTarget | null): Target | null {
  const target = attachTargetFrom(from);
  if (target || !(from instanceof Element)) return target;
  const item = from.closest<HTMLElement>('.as-tl-item');
  return item?.dataset.logId ? { kind: 'stage', el: item, item } : null;
}

/** 여기서 막지 않으면 브라우저가 끌어온 파일을 그냥 연다. */
export function onFileDragOver(e: DragEvent): void {
  if (!isFileDrag(e)) return;
  const target = dropTargetFrom(e.target);
  if (!target) return;
  e.preventDefault();
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
  target.el.classList.add('is-drop-over');
}

export function onFileDragLeave(e: DragEvent): void {
  dropTargetFrom(e.target)?.el.classList.remove('is-drop-over');
}

export function onFileDrop(e: DragEvent): void {
  if (!isFileDrag(e)) return;
  const target = dropTargetFrom(e.target);
  if (!target) return;
  e.preventDefault();
  target.el.classList.remove('is-drop-over');
  const files = Array.from(e.dataTransfer?.files ?? []);
  if (!files.length) return;
  if (target.kind === 'stage' && target.el === target.item) {
    const stage = ensureRowStage(target.item);
    attachFiles({ kind: 'stage', el: stage, item: target.item }, files);
    stage.focus({ preventScroll: true });
    return;
  }
  attachFiles(target, files);
}

export function onDockChange(e: Event): void {
  const input = closestOf<HTMLInputElement>(e, '.as-rchart-dock__file');
  if (!input) return;
  const form = input.closest('.as-timeline__quick-add');
  const order = dockController(form);
  if (order) order.addFiles(Array.from(input.files ?? []));
  else renderDockPreview(form);
  input.value = '';
}
