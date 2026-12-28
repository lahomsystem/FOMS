/** 수정 제작이나 완료 취소를 할 도면을 고르는 창을 여닫는다. 저장은 부른 쪽이 한다. */

import { offer } from '../../shell/hub';
import { listen, whileShown } from '../common/while-shown';
import { attr } from '../lib/dom';
import type { SheetRework } from '../lib/sheet-links';
import { loopFocus } from './parts-focus';
import { keepNotice, note, showNotice, stopWatching } from './rework-notice';
import { resultOf, rowsOf, say, setUndo, showPicked } from './rework-window';

/** 두 번 누름의 둘째 누름이 새로 뜬 창까지 누르지 않게 이 시간(ms) 동안 버린다. */
const GUARD_MS = 400;
const PICK = 'data-foms-rework-pick';

type Go = Parameters<SheetRework['ask']>[1];

interface Opened {
  box: HTMLElement;
  opener: HTMLElement | null;
  go: Go;
  at: number;
}

let opened: Opened | null = null;
/** 고른 것을 넘긴 때. 바로 뒤에 사유 창이 같은 자리에 뜬다. */
let handedAt = 0;

/** 창을 닫고, 열려 있던 것을 돌려준다. */
function close(): Opened | null {
  const last = opened;
  opened = null;
  if (!last) return null;
  last.box.hidden = true;
  last.box.setAttribute('aria-hidden', 'true');
  setUndo(last.box, false);
  return last;
}

function closeAndReturn(): void {
  const opener = close()?.opener;
  if (opener?.isConnected) opener.focus();
}

/** 도면이 한 장뿐이거나 없으면 완료를 취소할 때 고를 것이 없다. */
const canPickUndo = (box: Element): boolean => attr(box, PICK) === 'drawings' && rowsOf(box).length > 1;

function open(box: HTMLElement, opener: HTMLElement | null, go: Go, undo: boolean): void {
  setUndo(box, undo);
  rowsOf(box).forEach((row) => row.setAttribute('aria-pressed', 'false'));
  say(box, '');
  showPicked(box);
  opened = { box, opener, go, at: Date.now() };
  box.hidden = false;
  box.setAttribute('aria-hidden', 'false');
  const first = rowsOf(box).find((row) => attr(row, 'aria-disabled') !== 'true');
  (first ?? box.querySelector<HTMLElement>('[data-foms-rework-close].foms-btn'))?.focus();
}

function ask(button: HTMLElement | null, go: Go, undo = false): boolean {
  const scope = button?.closest('[data-foms-prod-sheet-page]') ?? document;
  const box = scope.querySelector<HTMLElement>(`[${PICK}]`);
  if (!box) return false;
  if (!box.hidden) return true;
  if (undo && !canPickUndo(box)) return false;
  open(box, button, go, undo);
  return true;
}

/** 남의 공장 도면은 고르지 못하고 까닭만 보인다. */
function pick(box: Element, row: Element): void {
  if (attr(row, 'aria-disabled') === 'true') {
    say(box, attr(row, 'data-foms-rework-why'));
    return;
  }
  row.setAttribute('aria-pressed', String(attr(row, 'aria-pressed') !== 'true'));
  say(box, '');
  showPicked(box);
}

function handOver({ box, go }: Opened): void {
  const result = resultOf(box);
  close();
  handedAt = Date.now();
  go(...result);
}

function onClick({ target }: MouseEvent): void {
  if (!opened || !(target instanceof Element) || !opened.box.contains(target) || Date.now() - opened.at < GUARD_MS) return;
  const row = target.closest('[data-foms-rework-item]');
  const next = target.closest<HTMLButtonElement>('[data-foms-rework-next]');
  if (target.closest('[data-foms-rework-close]')) closeAndReturn();
  else if (row) pick(opened.box, row);
  else if (next && !next.disabled) handOver(opened);
}

/** 사유 창이 듣기 전에 막아야 하므로 내려가는 길에서 먼저 듣는다. */
function dropSecondPress(event: MouseEvent): void {
  if (Date.now() - handedAt >= GUARD_MS || !(event.target instanceof Element) || !event.target.closest('[data-foms-reason-sheet]')) return;
  event.stopPropagation();
  event.preventDefault();
}

function onKey(event: KeyboardEvent): void {
  if (!opened?.box.isConnected) return;
  if (event.key === 'Escape') closeAndReturn();
  else if (event.key === 'Tab') loopFocus(event, Array.from(opened.box.querySelectorAll('button')).filter((button) => !button.disabled));
}

export function startSheetRework(): void {
  whileShown([
    listen(document, 'click', dropSecondPress, { capture: true }),
    listen(document, 'click', onClick),
    listen(document, 'keydown', onKey),
    stopWatching,
    () => { opened = null; },
  ]);
  showNotice();
  offer<SheetRework>('FomsSheetRework', { ask, undo: (button, go) => ask(button, go, true), note, done: keepNotice }, { forOldScripts: true });
}
