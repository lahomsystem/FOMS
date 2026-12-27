/** 작업 시트의 [불량]. 누르면 사유가 펼쳐지고, 사유를 누르면 바로 알린다. */

import { attr } from '../lib/dom';
import { T } from '../lib/words';
import { write } from '../lib/write';
import { failText, noteConnection, savedText, say, type Sheet, whenText } from './sheet';

const REASON = 'data-foms-sheet-defect-reason';

interface Defect {
  reason?: string;
  by_name?: string | null;
  at?: string | null;
}

interface Answer {
  data?: { latest?: Defect | null } | null;
}

/** 같은 요청이 두 번 가도 서버가 한 건으로 받게 하는 이름. */
function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `dfx-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function openReasons({ defectToggle, defectReasons }: Sheet, open: boolean): void {
  if (!defectToggle || !defectReasons) return;
  defectReasons.hidden = !open;
  defectToggle.setAttribute('aria-expanded', String(open));
}

export const toggleReasons = (sheet: Sheet): void => openReasons(sheet, Boolean(sheet.defectReasons?.hidden));

function showRecent({ defectRecent }: Sheet, latest: Defect, reason: string): void {
  if (!defectRecent) return;
  const who = [(latest.by_name || '').trim(), whenText(latest.at)].filter(Boolean).join(' ');
  defectRecent.textContent = [`${T('최근 불량')} · ${T(latest.reason || reason)}`, who].filter(Boolean).join(' · ');
  defectRecent.hidden = false;
}

export async function reportDefect(sheet: Sheet, chip: HTMLElement): Promise<void> {
  const reason = attr(chip, REASON);
  if (!reason) return;
  const chips = Array.from(sheet.page.querySelectorAll<HTMLButtonElement>(`[${REASON}]`));
  const lock = (locked: boolean): void => chips.forEach((one) => { one.disabled = locked; });
  lock(true);
  say(sheet, '알리는 중…');
  const url = `/api/orders/${encodeURIComponent(sheet.orderId)}/production/defect`;
  const result = await write<Answer>(url, { reason }, '서버 응답을 읽지 못했어요.', { 'Idempotency-Key': newKey() });
  lock(false);
  noteConnection(sheet, result);
  if (!result.ok) {
    say(sheet, failText(result), 'bad');
    return;
  }
  showRecent(sheet, result.data.data?.latest || {}, reason);
  openReasons(sheet, false);
  const told = T('불량을 알렸어요');
  say(sheet, sheet.net ? `${savedText(sheet, '')} · ${told}` : told, 'ok');
}
