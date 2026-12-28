/** 확정 도면 펜 화면의 머리 줄과 안내 글을 지금 상태에 맞춘다. */
import { penErase, type Ink, type Stroke } from './final-pen-engines';
import type { Sheet } from './final-pen-note';
import { TEXT } from './final-pen-words';

/** 열려 있는 펜 화면. */
export interface Pen {
  host: HTMLElement;
  viewer: HTMLElement;
  img: HTMLImageElement;
  /** 펜 화면을 연 단추. 닫으면 여기로 돌아간다. */
  opener: HTMLButtonElement;
  orderId: string;
  sheets: Sheet[];
  index: number;
  ink: Ink | null;
  isSaving: boolean;
  /** 전에 쓴 기록까지 다 얹어 쓸 수 있다. */
  isReady: boolean;
  /** 이 장을 열었을 때의 도면 key. */
  seenKey: string;
  /** 장마다 저장하지 않은 기록. */
  drafts: Map<number, Stroke[]>;
}

let toastTimer = 0;

export function q<T extends Element = HTMLElement>(root: ParentNode, selector: string): T | null {
  return root.querySelector<T>(selector);
}

export function say({ viewer }: Pen, text: string, isStaying = false): void {
  const box = q(viewer, '[data-pp-ptoast]');
  if (!box) return;
  box.textContent = text;
  box.hidden = !text;
  window.clearTimeout(toastTimer);
  if (text && !isStaying) toastTimer = window.setTimeout(() => { box.hidden = true; }, 3200);
}

function setOff(viewer: Element, name: string, isOff: boolean): void {
  const button = q<HTMLButtonElement>(viewer, `[data-pp-pen="${name}"]`);
  if (button) button.disabled = isOff;
}

function press(viewer: Element, name: string, value: unknown): void {
  viewer.querySelectorAll(`[${name}]`).forEach((button) => {
    button.setAttribute('aria-pressed', String(button.getAttribute(name) === String(value)));
  });
}

/** 단추를 기록의 지금 상태에 맞춘다. */
export function sync(pen: Pen): void {
  const { viewer, ink, isSaving } = pen;
  if (!ink) return;
  const isIdle = pen.isReady && !isSaving;
  const tool = ink.get('tool');
  setOff(viewer, 'undo', !isIdle || !ink.canUndo());
  setOff(viewer, 'redo', !isIdle || !ink.canRedo());
  setOff(viewer, 'save', !isIdle || !pen.sheets[pen.index]?.is_image);
  setOff(viewer, 'cancel', isSaving);
  const save = q(viewer, '[data-pp-pen="save"]');
  const label = isSaving ? TEXT.saving : pen.host.dataset.saveText || TEXT.save;
  if (save && save.textContent !== label) save.textContent = label;
  press(viewer, 'data-pp-tool', tool);
  press(viewer, 'data-pp-color', ink.get('color'));
  q(viewer, '[data-pp-colors]')?.classList.toggle('is-off', tool === 'erase' || tool === 'white');
  // 밀대가 움직일 수 있는 폭을 먼저 바꾼 다음에 값을 맞춘다.
  const erase = penErase();
  erase?.sync(viewer, tool, ink.get('eraser'), ink.get('wmode'));
  erase?.width(viewer, ink);
}

/** 장을 고르는 단추. 최종으로 저장한 장에는 점을 찍는다. */
export function drawSheets({ viewer, sheets, index }: Pen): void {
  const box = q(viewer, '[data-dw-fp-sheets]');
  if (!box) return;
  box.textContent = '';
  sheets.forEach((sheet, at) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('data-dw-fp-sheet', String(at));
    button.setAttribute('aria-pressed', String(at === index));
    button.textContent = `도면 ${sheet.n}`;
    if (sheet.saved) {
      const dot = document.createElement('i');
      dot.className = 'pp-pdot';
      dot.setAttribute('aria-hidden', 'true');
      button.append(dot);
      button.setAttribute('aria-label', `도면 ${sheet.n} · 최종 저장함`);
    }
    box.append(button);
  });
}

/** 머리 줄을 쓰는 단추들로, 또는 버릴지 묻는 줄로 바꾼다. */
export function showBar({ viewer }: Pen, name: 'edit' | 'ask'): void {
  const edit = q(viewer, '[data-pp-pedit]');
  const ask = q(viewer, '[data-pp-pask]');
  if (edit) edit.hidden = name !== 'edit';
  if (ask) ask.hidden = name !== 'ask';
}
