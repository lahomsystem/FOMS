/** 창 안의 단추와 칸을 누를 때 하는 일. */

import { bulkTargets, fillAll, fillFromChip } from './fill/chips';
import { itemRows } from './fill/items';
import { closeDrawer, openDrawer } from './layout';
import { saveAssigned, saveChecked, saveReviewed } from './save';
import type { Chip } from './types';

/** 마지막에 만진 제품 줄. 값은 지금 보고 있는 제품에 넣어야 한다. */
let lastItemRow: HTMLElement | null = null;

const ask = (text: string): boolean => window.confirm(text);

/** 누른 단추의 글을 잠깐 결과로 바꿨다가 되돌린다. */
function flashButton(button: HTMLElement, text: string, className: string, ms: number): void {
  const original = button.textContent;
  button.classList.add(className);
  button.textContent = text;
  window.setTimeout(() => {
    button.textContent = original;
    button.classList.remove(className);
  }, ms);
}

function chipOf(button: Element): Chip {
  return {
    value: button.getAttribute('data-naver-dock-copy') || '',
    target: button.getAttribute('data-naver-dock-target') || '',
  };
}

/** 지금 화면에 그려진 값을 넣는다. 사람이 본품을 바꾸면 그려진 값도 바뀌어 있다. */
function onFillAll(button: HTMLButtonElement): void {
  if (button.disabled) return;
  const mount = button.closest('.erp-naver-dock-mount') ?? document;
  const chips = Array.from(mount.querySelectorAll('[data-naver-dock-target]'), chipOf);
  const done = fillAll(bulkTargets(chips), itemRows(document), lastItemRow, ask);
  if (!done.ok) {
    flashButton(button, `· ${done.reason}`, 'is-copied', 1600);
    return;
  }
  const skipped = done.skipped.length ? ` (${done.skipped.join('·')} 그대로)` : '';
  flashButton(button, `✓ ${done.itemLabel} · ${done.filled.join('·')} 넣음${skipped}`, 'is-filled', 2200);
}

/** 넣든 못 넣든 복사는 먼저 한다. 다른 칸에 또 붙일 수 있어야 한다. */
function onCopy(button: HTMLElement): void {
  const chip = chipOf(button);
  navigator.clipboard?.writeText(chip.value).catch((error: unknown) => console.error('복사하지 못했습니다.', error));
  const done = fillFromChip(chip, itemRows(document), lastItemRow, ask);
  if (done.ok) flashButton(button, `✓ ${done.itemLabel} ${done.filled.join('')}에 넣음`, 'is-filled', 1600);
  else flashButton(button, done.reason ? `✓ 복사됨 — ${done.reason}` : '✓ 복사됨', 'is-copied', 1200);
}

/** 표시 칸이 작아 줄의 아무 데나 눌러도 표시되게 한다. 글자를 끌어 고르는 중이면 그대로 둔다. */
function onRow(row: Element): void {
  if (String(window.getSelection?.() ?? '') !== '') return;
  const box = row.querySelector<HTMLInputElement>('[data-naver-dock-check]');
  if (!box) return;
  box.checked = !box.checked;
  box.dispatchEvent(new Event('change', { bubbles: true }));
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const fill = target.closest<HTMLButtonElement>('[data-naver-dock-fill-all]');
  if (fill) return onFillAll(fill);
  const copy = target.closest<HTMLElement>('[data-naver-dock-copy]');
  if (copy) return onCopy(copy);
  const row = target.closest('[data-naver-dock-row]');
  if (row && !target.closest('input, select, button, a, label, textarea')) return onRow(row);
  if (target.closest('#erpNaverDockFab, [data-naver-dock-open]')) return openDrawer();
  if (target.closest('[data-naver-dock-close]')) return closeDrawer();
  const done = target.closest<HTMLButtonElement>('[data-naver-dock-done]');
  if (done && !done.disabled) void saveReviewed();
}

function onChange(event: Event): void {
  const target = event.target as Element;
  const check = target.closest<HTMLInputElement>('[data-naver-dock-check]');
  if (check) {
    void saveChecked(check);
    return;
  }
  const assign = target.closest<HTMLSelectElement>('[data-naver-dock-assign]');
  if (assign) void saveAssigned(assign);
}

function onFocus(event: Event): void {
  const row = event.target instanceof Element && event.target.closest<HTMLElement>('.erp-item-row');
  if (row) lastItemRow = row;
}

function onKeydown(event: Event): void {
  if ((event as KeyboardEvent).key === 'Escape') closeDrawer();
}

const LISTENERS = { focusin: onFocus, click: onClick, change: onChange, keydown: onKeydown };

export function listen(): void {
  for (const [name, act] of Object.entries(LISTENERS)) {
    document.addEventListener(name, act); // perf-ok: main.ts 가 문서에 이미 붙었는지 보고 한 번만 부른다
  }
}
