/** 저장한 뒤 다시 받은 작업 시트에 한 번 보이는 글과, 사유 창에 끼우는 한 줄. */

import { el, safeJsonParse } from '../lib/dom';
import { T } from '../lib/words';

const NOTICE = 'foms_sheet_rework_notice';
const NOTICE_MS = 6000;
const LINE = '[data-foms-rework-note]';

/** 수정 제작은 여기에 없다. 서버가 도면 수까지 적은 글을 준다. */
const DONE_TEXTS: Record<string, string | undefined> = {
  '/production/start': '제작 시작했어요', '/production/complete': '제작 완료했어요', '/production/uncomplete': '제작 완료 취소했어요',
  '/production/cancel': '제작 시작 취소했어요', hold: '보류했어요', unhold: '보류 해제했어요',
};

let watched: Element | null = null;
let observer: MutationObserver | null = null;

export function stopWatching(): void {
  observer?.disconnect();
  observer = null;
  watched = null;
}

/** 사유 창은 보류와 제작 취소도 함께 쓴다. 창이 닫히면 끼운 줄을 빼야 다음 창에 남지 않는다. */
function removeWhenClosed(sheet: HTMLElement): void {
  if (watched === sheet) return;
  stopWatching();
  watched = sheet;
  observer = new MutationObserver(() => {
    if (sheet.hidden) sheet.querySelector(LINE)?.remove();
  });
  observer.observe(sheet, { attributes: true, attributeFilter: ['hidden'] });
}

export function note(text?: string): void {
  const sheet = document.querySelector<HTMLElement>('[data-foms-reason-sheet]');
  if (!sheet) return;
  const line = sheet.querySelector(LINE);
  if (!text) {
    line?.remove();
    return;
  }
  if (line) line.textContent = text;
  else {
    const field = sheet.querySelector('.foms-reason-sheet__field');
    if (!field) return;
    const added = el('p', 'fpp-rwk-note', text);
    added.setAttribute('data-foms-rework-note', '');
    field.before(added);
  }
  removeWhenClosed(sheet);
}

/** 화면을 다시 받기 전에 글을 남겨 둔다. `path` 는 저장한 주소의 끝이거나 hold · unhold 다. */
export function keepNotice(orderId: string | number, answer: string | undefined, path: string): void {
  const known = DONE_TEXTS[path];
  const text = known ? T(known) : answer;
  if (!text) return;
  try {
    window.sessionStorage.setItem(NOTICE, JSON.stringify({ id: String(orderId), text }));
  } catch { /* 브라우저가 저장을 막았으면 알림 없이 다시 받는다. */ }
}

function takeNotice(): { id?: string | number; text?: string } {
  try {
    const kept = window.sessionStorage.getItem(NOTICE);
    window.sessionStorage.removeItem(NOTICE);
    return safeJsonParse(kept, {});
  } catch {
    return {};
  }
}

export function showNotice(): void {
  const { id, text } = takeNotice();
  const page = document.querySelector('[data-foms-prod-sheet-page]');
  const line = page?.querySelector('[data-foms-sheet-status]');
  if (!text || !page || !line || String(id) !== page.getAttribute('data-order-id')) return;
  line.textContent = text;
  line.classList.remove('is-bad');
  line.classList.add('is-ok');
  window.setTimeout(() => {
    if (line.textContent !== text) return;
    line.textContent = '';
    line.classList.remove('is-ok');
  }, NOTICE_MS);
}
