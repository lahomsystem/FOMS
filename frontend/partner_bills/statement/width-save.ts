/** 가로에서 뺄 폭을 저장한다. 한 줄은 한 번에 하나만 보내고, 그사이 고친 값은 마지막 것만 이어서 보낸다. */
import { call } from '../lib/request';
import { status, won, type Page } from './page';
import type { Line, Statement } from './types';

export type Draft = { minus: string; reason: string };
type Next = { minus: number; reason: string };

/** 치는 중인 값. 저장 답으로 다시 그려도 잃지 않게 줄 번호로 담아 둔다. */
export const drafts: Record<string, Draft> = {};

const saving: Record<string, boolean> = {};
const queued: Record<string, Next> = {};
/** 이유 칸에 한글을 조합하는 줄. 조합이 끝나기 전에 표를 다시 그리면 치던 글자가 깨진다. */
const composing: Record<string, boolean> = {};
const waiters: Record<string, (() => void)[]> = {};

export function isComposing(ref: string): boolean { return Boolean(composing[ref]); }
export function isSaving(ref: string): boolean { return Boolean(saving[ref]); }

export function startCompose(ref: string): void { composing[ref] = true; }

export function endCompose(ref: string): void {
  delete composing[ref];
  (waiters[ref] || []).forEach(function (done) { done(); });
  delete waiters[ref];
}

export function whenIdle(ref: string): Promise<void> {
  if (!composing[ref]) return Promise.resolve();
  return new Promise(function (done) { (waiters[ref] = waiters[ref] || []).push(done); });
}

/** 저장하는 사이에 또 오면 마지막 것 하나만 남겨, 앞 답이 준 새 판으로 보낸다. */
export async function saveWidth(page: Page, line: Line, minus: number, reason: string): Promise<void> {
  const { ref } = line;
  if (saving[ref]) {
    queued[ref] = { minus, reason };
    return;
  }
  saving[ref] = true;
  showBusy(page, ref, true);
  try {
    let next: Next | undefined = { minus, reason };
    while (next && await sendOne(page, ref, next)) {
      next = queued[ref];
      delete queued[ref];
    }
  } finally {
    delete saving[ref];
    delete queued[ref];
    showBusy(page, ref, false);
  }
}

function showBusy(page: Page, ref: string, on: boolean): void {
  const tag = page.root.querySelector<HTMLElement>('[data-pse-wref="' + ref + '"] [data-pse-wbusy]');
  if (tag) tag.hidden = !on;
}

/** 가로만 보낸다. 고치다 만 단가는 그대로 두고 명세서만 새로 받는다. 다시 그린 뒤에는 보던 칸으로 돌아간다. */
async function sendOne(page: Page, ref: string, { minus, reason }: Next): Promise<boolean> {
  const res = await call<Statement>(page.api + '/' + page.id + '/save', { version: page.stmt.version,
    edits: [{ ref, width_minus: minus, width_reason: reason }] });
  if (!res.ok) {
    status(page, res.error);
    return false;
  }
  const cur = drafts[ref];
  if (cur && Number(cur.minus || 0) === minus && cur.reason.trim() === reason) delete drafts[ref];
  await whenIdle(ref);
  const spot = document.activeElement?.getAttribute('data-pse-w');
  page.stmt = res.data;
  page.draw();
  status(page, minus ? '가로 ' + won(minus) + ' 뺀 값으로 다시 셌습니다.' : '가로를 빼지 않는 것으로 돌렸습니다.');
  if (spot) page.root.querySelector<HTMLElement>('[data-pse-wref="' + ref + '"] [data-pse-w="' + spot + '"]')?.focus();
  return true;
}
