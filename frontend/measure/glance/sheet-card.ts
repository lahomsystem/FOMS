/** 아래 창에 넣은 주문 카드의 배치를 손본다. 같은 카드가 여러 번 들어와도 결과가 같아야 한다. */

const PHOTO_HEAD = 'data-meas-sheet-ph-h';

function photoHeader(att: Element): HTMLElement {
  const prev = att.previousElementSibling as HTMLElement | null;
  if (prev?.hasAttribute(PHOTO_HEAD)) return prev;
  const head = document.createElement('div');
  head.className = 'foms-meas-sheet__ph-h';
  head.setAttribute(PHOTO_HEAD, '');
  const title = document.createElement('h4');
  title.className = 'foms-meas-sheet__ph-title';
  title.textContent = '실측 사진';
  const count = document.createElement('span');
  count.className = 'foms-meas-sheet__ph-count';
  head.append(title, count);
  att.before(head);
  return head;
}

/** 사진 칸이 떠난 자리에 제목만 남은 것을 지운다. */
function dropLooseHeaders(card: Element, keep: Element): void {
  card.querySelectorAll(`[${PHOTO_HEAD}]`).forEach((h) => {
    if (h !== keep && !h.nextElementSibling?.classList.contains('queue-card__attachments')) h.remove();
  });
}

function placePhotoBox(card: Element, att: HTMLElement): void {
  att.hidden = !att.querySelector('img');
  if (att.hidden) {
    const prev = att.previousElementSibling as HTMLElement | null;
    if (prev?.hasAttribute(PHOTO_HEAD)) prev.hidden = true;
    return;
  }
  const head = photoHeader(att);
  dropLooseHeaders(card, head);
  // 주소 · 연락처 · 현장 메모를 먼저 읽고 사진을 본다.
  const above = card.querySelector('[data-meas-memo]') || card.querySelector('.queue-card__meta');
  if (above) {
    if (above.nextElementSibling !== head) above.after(head);
    if (head.nextElementSibling !== att) head.after(att);
  }
  head.hidden = false;
  const count = head.querySelector('.foms-meas-sheet__ph-count');
  if (count) count.textContent = `사진 ${att.querySelectorAll('[data-foms-erp-attachment-view-url]').length}`;
}

function placePhotos(card: Element): void {
  card.querySelectorAll<HTMLElement>('.queue-card__attachments').forEach((att) => placePhotoBox(card, att));
}

function placeHanded(card: Element): void {
  const done = card.querySelector('.foms-measure-done');
  const foot = card.querySelector('.queue-card__action');
  if (done && foot && done.parentNode !== foot) foot.appendChild(done);
}

function mark(el: Element | null, name: string, value: string | null): void {
  if (!el) return;
  if (value) el.setAttribute(name, value);
  else el.removeAttribute(name);
}

/** 줄마다 무엇이 들었는지. 먼저 맞는 것을 쓴다. */
const ROW_KINDS = [
  ['addr', ':scope > dd[data-queue-card-field="address"] > a[data-queue-card-map-link]'],
  ['phone', ':scope > dd[data-queue-card-field="phone"] > a[data-queue-card-call-link]'],
  ['date', ':scope > dd.foms-tabular'],
  ['mgr', ':scope > dd[data-queue-card-field="manager"]'],
] as const;

/** CSS 가 줄을 가려낼 표시를 단다. 안에 든 것으로 고르는 :has() 는 iOS 15.4 보다 옛 아이폰에서 안 된다. */
function tagRows(card: Element): void {
  for (const row of card.querySelector('.queue-card__meta')?.children ?? []) {
    const kind = ROW_KINDS.find(([, inside]) => row.querySelector(inside));
    mark(row, 'data-meas-sheet-row', kind ? kind[0] : null);
  }
  const badge = card.querySelector('.foms-queue-card-v2__head > .foms-stage-badge');
  mark(badge, 'data-meas-sheet-badge', badge?.classList.contains('foms-stage-badge--measure') ? 'stage' : null);
  const foot = card.querySelector('.queue-card__action');
  mark(foot, 'data-meas-sheet-foot', foot?.querySelector(':scope > .foms-measure-done') ? 'handed' : null);
}

export function decorate(card: Element, sheet: Element): void {
  const check = sheet.querySelector('[data-meas-sheet-check]');
  const title = card.querySelector('.queue-card__title');
  if (check && title && title.nextSibling !== check) title.after(check);
  placePhotos(card);
  placeHanded(card);
  tagRows(card);
}
