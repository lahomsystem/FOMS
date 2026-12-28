/** PC 도면 목록 창의 저장 단추. 저장이 끝나면 목록을 다시 받아 서버가 가진 모습으로 그린다. */

import { attr } from '../lib/dom';
import { type PartSheet, type PcSaved, type PcSheetWrite, pcSheetWrite } from '../lib/sheet-links';
import { load } from './sheet-load';
import { ACT, box, closeButton, piece, say, state } from './sheet-page';

/** 답이 이보다 늦으면 단추와 [닫기]를 푼다. */
const BUSY_MS = 10_000;

function setBusy(busy: boolean): void {
  state.busy = busy;
  window.clearTimeout(state.busyTimer);
  if (busy) state.busyTimer = window.setTimeout(() => setBusy(false), BUSY_MS);
  for (const node of Array.from(box.querySelectorAll(`[${ACT}], .fpc-sheet__x`))) {
    node.classList.toggle('is-wait', busy);
    if (busy) node.setAttribute('aria-disabled', 'true');
    else {
      node.removeAttribute('aria-disabled');
      node.textContent = attr(node, 'data-label');
    }
  }
}

const rowOf = (key: string): Element | undefined => (
  key ? Array.from(piece('rows').children).find((node) => attr(node, 'data-key') === key) : undefined);

function showError(key: string, text: string): void {
  const error = rowOf(key)?.querySelector<HTMLElement>('.fpc-sheet__err');
  if (!error) {
    say(text);
    return;
  }
  error.textContent = text;
  error.hidden = false;
}

function focusAfter(key: string): void {
  const next = rowOf(key)?.querySelector<HTMLElement>(`[${ACT}]`) ?? box.querySelector<HTMLElement>(`[${ACT}]`) ?? closeButton();
  next.focus();
}

/** 마지막 검수까지 끝났으면 제작 완료할지 묻는다. */
const asked = (saved: PcSaved): boolean => (
  saved.ok && Boolean(saved.data?.order_ready) && state.sheet !== null && pcSheetWrite()?.ask(box, state.sheet) === true);

async function track(pressed: HTMLElement, key: string, saving: Promise<PcSaved>): Promise<void> {
  for (const error of Array.from(box.querySelectorAll<HTMLElement>('.fpc-sheet__err'))) error.hidden = true;
  say('');
  setBusy(true);
  pressed.textContent = '저장하는 중…';
  const { turn } = state;
  const saved = await saving;
  state.dirty = true;
  state.reload = state.reload || Boolean(saved.reload);
  await load(true);
  if (turn !== state.turn) return;
  setBusy(false);
  if (!saved.ok) showError(key, saved.message);
  else if (saved.notice) say(saved.notice);
  if (!asked(saved)) focusAfter(key);
}

function save(writer: PcSheetWrite, sheet: PartSheet, act: string, key: string): Promise<PcSaved> | null {
  if (act === 'hand-off') return writer.stepSet(sheet, false);
  if (act === 'ask-yes') return writer.complete(box, sheet);
  const row = sheet.rows.find((one) => one.key === key);
  if (!row) return null;
  return act === 'check' ? writer.check(sheet, row) : writer.uncheck(sheet, row);
}

export function press(pressed: HTMLElement): void {
  const writer = pcSheetWrite();
  if (!writer || !state.sheet || state.busy || attr(pressed, 'aria-disabled') === 'true') return;
  const act = attr(pressed, ACT);
  const key = attr(pressed, 'data-key');
  if (act === 'ask-no') {
    writer.hideAsk(box);
    focusAfter('');
    return;
  }
  const saving = save(writer, state.sheet, act, key);
  if (saving) void track(pressed, key, saving);
}
