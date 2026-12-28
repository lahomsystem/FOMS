/** AS 접수 창의 칸. 서버가 알려 준 할 일(처음 접수 · 다시 접수 · 고치기)에 맞춰 칸을 보이고 채운다. */

export type Mode = 'new' | 'reintake' | 'edit';

/** 지난 AS 한 건. */
interface PastAs { ordinal?: number | null; received?: string | null; completed?: string | null; symptom?: string | null; rounds?: number | null }

interface Photo { id: number; filename: string; is_image: boolean; thumb_url: string }

/** 창을 열 때 서버가 주는 값. */
export interface AsView {
  mode: Mode;
  order_id: number;
  customer_name?: string | null;
  product?: string | null;
  cycle_no?: number | null;
  content?: string | null;
  prev?: PastAs | null;
  push?: { sent_label?: string | null } | null;
  construction_photos?: Photo[] | null;
}

/** 공용 스크립트 as-attachment-order.js 가 만든, 올릴 파일의 차례를 정하는 칸. */
export interface Attachments { addFiles(files: File[]): void; getFiles(): File[]; clear(): void }

/** 열려 있는 창의 칸과 상태. */
export interface AsWindow {
  modal: HTMLElement;
  content: HTMLTextAreaElement;
  note: HTMLInputElement;
  recurrence: HTMLInputElement;
  submit: HTMLButtonElement;
  retry: HTMLButtonElement;
  attachments: Attachments | null;
  /** 이 주문의 AS 주소. */
  base: string;
  view: AsView | null;
  busy: boolean;
  /** 접수가 끝났다. 창을 닫을 때 화면을 새로 읽는다. */
  done: boolean;
  /** AS방에 다시 보낼 때 함께 적을 바뀐 내용. */
  retryNote: string;
}

const TITLES: Record<Mode, string> = { new: 'AS 접수', reintake: 'AS 재접수', edit: 'AS 접수 수정' };

/** 창 안의 한 자리. 템플릿에 늘 있는 것만 찾는다. */
export function part<T extends HTMLElement>(modal: HTMLElement, selector: string): T {
  return modal.querySelector<T>(selector)!;
}

function write(modal: HTMLElement, selector: string, text: string): void {
  part(modal, selector).textContent = text;
}

export function say({ modal }: AsWindow, text: string, isError = false): void {
  const status = part(modal, '[data-pp-asm-status]');
  status.textContent = text;
  status.classList.toggle('pp-status--error', isError);
}

function showFor(modal: HTMLElement, mode: Mode): void {
  modal.querySelectorAll<HTMLElement>('[data-pp-asm-show]').forEach((box) => {
    box.hidden = !box.dataset.ppAsmShow!.split(' ').includes(mode);
  });
}

function pastLines(past: PastAs): Record<string, string | null | undefined> {
  return {
    ordinal: past.ordinal ? `${past.ordinal}번째 AS` : '',
    received: past.received,
    completed: past.completed,
    symptom: past.symptom,
    rounds: past.rounds ? `${past.rounds}차까지 처리` : '',
  };
}

/** 지난 AS 요약. 값이 없는 줄은 감춘다. */
function fillPrev(modal: HTMLElement, past: PastAs | null | undefined): void {
  const lines = past ? pastLines(past) : {};
  modal.querySelectorAll<HTMLElement>('[data-pp-asm-prev]').forEach((row) => {
    const line = lines[row.dataset.ppAsmPrev!] || '';
    write(row, '[data-pp-asm-val]', line);
    row.hidden = !line;
  });
}

function thumbnail(photo: Photo): HTMLElement {
  const image = document.createElement('img');
  image.src = photo.thumb_url;
  image.alt = photo.filename;
  image.loading = 'lazy';
  return image;
}

function fileName(photo: Photo): HTMLElement {
  const name = document.createElement('span');
  name.className = 'pp-photo__file';
  name.textContent = photo.filename;
  return name;
}

function pickRow(photo: Photo): HTMLElement {
  const box = document.createElement('input');
  box.type = 'checkbox';
  box.value = String(photo.id);
  box.setAttribute('aria-label', `${photo.filename} 를 AS 에 붙이기`);
  const label = document.createElement('label');
  label.className = 'pp-photo__pick';
  label.append(photo.is_image ? thumbnail(photo) : fileName(photo), box);
  const row = document.createElement('li');
  row.className = 'pp-photo';
  row.append(label);
  return row;
}

/** 저희가 찍은 완공 사진에서 고르는 칸. 사진이 없으면 칸을 통째로 감춘다. */
function fillPicks(modal: HTMLElement, photos: readonly Photo[]): void {
  const list = part(modal, '[data-pp-asm-pick-list]');
  list.textContent = '';
  list.append(...photos.map(pickRow));
  part(modal, '[data-pp-asm-picks]').hidden = !photos.length;
  countPicks(modal);
}

/** 고른 완공 사진의 번호. */
export function pickedPhotoIds(modal: HTMLElement): string[] {
  const boxes = modal.querySelectorAll<HTMLInputElement>('[data-pp-asm-pick-list] input:checked');
  return Array.from(boxes, (box) => box.value);
}

export function countPicks(modal: HTMLElement): void {
  const count = pickedPhotoIds(modal).length;
  write(modal, '[data-pp-asm-pick-count]', count ? `· ${count}장 고름` : '');
}

function titleOf({ mode, cycle_no: cycle }: AsView): string {
  return TITLES[mode] + (mode === 'reintake' && cycle && cycle > 1 ? ` · ${cycle}번째 AS` : '');
}

function fillHeading(modal: HTMLElement, view: AsView): void {
  const sent = view.push?.sent_label;
  write(modal, '[data-pp-asm-title]', titleOf(view));
  write(modal, '[data-pp-asm-order]', `#${view.order_id} ${view.customer_name || ''}${view.product ? ` · ${view.product}` : ''}`);
  write(modal, '[data-pp-asm-pushed]', sent ? `AS방에는 ${sent} 에 보냈어요.` : '');
  write(modal, '[data-pp-asm-submit-label]', view.mode === 'edit' ? '고친 내용 저장' : 'AS 접수 확인');
}

/** 앞서 적던 것을 모두 비우고 받은 값으로 채운다. 접수할 때는 AS 내용을 비워 두고, 고칠 때만 적어 둔 내용을 넣는다. */
export function fill(as: AsWindow, view: AsView): void {
  const { modal } = as;
  fillHeading(modal, view);
  part(modal, '[data-pp-asm-load-hint]').hidden = true;
  showFor(modal, view.mode);
  as.content.value = view.mode === 'edit' ? view.content || '' : '';
  as.note.value = '';
  as.recurrence.checked = false;
  fillPrev(modal, view.prev);
  fillPicks(modal, view.construction_photos ?? []);
  as.attachments?.clear();
  as.retry.hidden = true;
  as.submit.disabled = false;
  say(as, '');
}
