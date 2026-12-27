/** 쓰는 동안 바뀌는 머리 줄. 보는 줄 · 쓰는 줄 · 묻는 줄이 한 자리를 번갈아 쓴다. */
import { zoom } from '../lib/links';
import * as eraser from './erase';
import type { Ink } from './types';

/** 알림을 이만큼 보이고 치운다. */
const TOAST_MS = 3200;

let toastTimer = 0;

export const part = <T extends HTMLElement = HTMLElement>(viewer: Element, selector: string): T | null => viewer.querySelector<T>(selector);

/** 머리 줄 아래에 한 줄로 알린다. 거절한 까닭은 `stay` 로 다음에 누를 때까지 남긴다. */
export function say(viewer: Element, text: string, stay = false): void {
  const box = part(viewer, '[data-pp-ptoast]');
  if (!box) return;
  box.textContent = text;
  box.hidden = !text;
  clearTimeout(toastTimer);
  if (text && !stay) toastTimer = window.setTimeout(() => { box.hidden = true; }, TOAST_MS);
}

type Bar = 'view' | 'edit' | 'ask';

/** 쓰는 동안에는 도면이 크게 보이도록 아래 줄을 숨긴다. */
export function showBar(viewer: Element, bar: Bar): void {
  for (const name of ['view', 'edit', 'ask'] as const) (part(viewer, `[data-pp-p${name}]`) as HTMLElement).hidden = bar !== name;
  const bottom = part(viewer, '.pp-vbot');
  if (bottom) bottom.hidden = bar !== 'view';
  viewer.classList.toggle('is-pen-edit', bar !== 'view');
}

/** 펜을 뗄 때마다 부르므로, 값이 달라졌을 때만 써서 화면을 다시 그리지 않게 한다. */
function put(viewer: Element, name: string, disabled: boolean, text?: string): void {
  const button = part<HTMLButtonElement>(viewer, `[data-pp-pen="${name}"]`);
  if (!button) return;
  if (button.disabled !== disabled) button.disabled = disabled;
  if (text !== undefined && button.textContent !== text) button.textContent = text;
}

function press(viewer: Element, name: string, value: string): void {
  viewer.querySelectorAll(`[${name}]`).forEach((button) => {
    const pressed = String(button.getAttribute(name) === value);
    if (button.getAttribute('aria-pressed') !== pressed) button.setAttribute('aria-pressed', pressed);
  });
}

/** 도면이 화면에 맞춘 크기의 몇 배로 보이는지. */
function showScale(viewer: Element): void {
  const button = part(viewer, '[data-pp-pen="fit"]');
  const text = `${Math.round((zoom()?.state().scale || 1) * 100)}%`;
  if (button && button.textContent !== text) button.textContent = text;
}

/** 단추를 지금 판에 맞춘다. `ready` 가 아니면 아직 받는 중이고, `busy` 면 저장 중이다. */
export function syncBar(viewer: Element, ink: Ink, { ready, busy }: { ready: boolean; busy: boolean }): void {
  const idle = ready && !busy;
  const tool = ink.get('tool');
  put(viewer, 'undo', !idle || !ink.canUndo());
  put(viewer, 'redo', !idle || !ink.canRedo());
  put(viewer, 'save', !idle || !ink.dirty(), busy ? '저장 중…' : '저장');
  put(viewer, 'cancel', busy);
  press(viewer, 'data-pp-tool', tool);
  press(viewer, 'data-pp-color', ink.get('color'));
  part(viewer, '[data-pp-colors]')?.classList.toggle('is-off', tool === 'erase' || tool === 'white');
  // 도구에 따라 밀대의 범위가 바뀌므로 굵기는 그다음에 보인다.
  eraser.sync(viewer, tool, ink.get('eraser'), ink.get('wmode'));
  eraser.width(viewer, ink);
  showScale(viewer);
}
