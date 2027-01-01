/** 시공 완료 확인 창을 열고 닫는다. 사진 두 장과 고객 서명을 받아야 시공을 완료할 수 있다. */

import { getWhole } from '../../shell/api';
import { NOTHING, setHtml } from '../../shell/html';
import { stopWhenRemoved } from '../../shell/screen';
import { showVisitItems, submitComplete } from './complete';
import { bindDrag, listenToDrag, stopDrag } from './drag';
import { onPhotoPicked, prepareAlbumInputs } from './photos';
import { mountProducts, resetProducts } from './products';
import { orderUrl } from './save';
import { bindSignature, clearSignature, saveSignature } from './signature';
import { applyEvidence, COMPLETE, findSheet, setProgress, SHEET, showCount, showError } from './state';
import { bindThumbs, initThumbs, seedThumbs } from './thumbs';
import { removeVisitItems } from './visit-items';

/** 뒤 화면이 움직이지 않게 몸통에 다는 표시. */
const PAGE_LOCK = 'foms-cgate-open';

interface Structured {
  success?: boolean;
  structured_data?: { construction?: { evidence?: unknown } | null } | null;
}

/** 앞서 연 주문의 사진과 글을 남기지 않는다. */
function resetSheet(sheet: HTMLElement): void {
  removeVisitItems(sheet);
  resetProducts(sheet);
  for (const kind of ['before', 'after']) {
    const thumbs = sheet.querySelector(`[data-foms-cgate-thumbs="${kind}"]`);
    if (thumbs) setHtml(thumbs, NOTHING);
    showCount(sheet, kind, 0);
  }
  const note = sheet.querySelector<HTMLTextAreaElement>('[data-foms-cgate-note]');
  if (note) note.value = '';
  showError(sheet, '');
  clearSignature(sheet);
  setProgress(sheet, 0, false);
}

/** 손님 이름을 휴대폰 카드, 현장 상세, 옛 휴대폰 카드, PC 표, 태블릿 카드 차례로 찾는다. 없으면 주문 번호를 보인다. */
function customerName(orderId: string): string {
  const row = `[data-order-id="${orderId}"]`;
  const places = [
    `.fld-card${row} .fld-card__name`,
    `.fld-detail${row} .fld-card__name`,
    `.foms-queue-card-v2${row} .foms-queue-card-v2__title`,
    `tr.erp-main-row${row} td[data-label="고객"] span`,
    `.foms-cwork-card${row} .foms-cwork-card__name`,
  ];
  for (const place of places) {
    const found = document.querySelector(place);
    if (found) return found.textContent?.trim() || `#${orderId}`;
  }
  return `#${orderId}`;
}

/** 남은 시공은 서버가 줄과 카드에 실어 준 글을 그대로 보인다. */
function showRemaining(sheet: HTMLElement, orderId: string): void {
  const line = sheet.querySelector<HTMLElement>('[data-foms-cgate-remaining]');
  if (!line) return;
  const source = document.querySelector(`[data-remaining-construction][data-order-id="${orderId}"]`);
  const text = source?.getAttribute('data-remaining-construction') ?? '';
  line.textContent = text;
  line.hidden = !text;
}

/** 분할시공이면 제목과 사진 줄에 몇 차 시공인지 적는다. 창 하나를 여러 주문이 함께 쓰므로 아니면 원래 글로 되돌린다. */
function showRound(sheet: HTMLElement, orderId: string): void {
  const source = document.querySelector(`[data-split-round][data-order-id="${orderId}"]`);
  const round = source?.getAttribute('data-split-round');
  const title = sheet.querySelector('.foms-cgate-sheet__title');
  if (title) title.textContent = round ? `${round}차 시공 완료 준비` : '시공 완료 준비';
  const photos = sheet.querySelector('.foms-cgate-group--after .foms-cgate-group__title');
  if (photos) photos.textContent = round ? `${round}차 시공 사진` : '시공 후 사진';
}

/** 이미 올려 둔 사진과 서명을 불러온다. 못 불러오면 하나도 없는 것으로 두고 시작한다. */
async function loadEvidence(sheet: HTMLElement, orderId: string): Promise<void> {
  try {
    const { success, structured_data: saved } = await getWhole<Structured>(orderUrl(orderId, 'structured'), () => '');
    if (!success || !saved) return;
    const evidence = saved.construction?.evidence || {};
    applyEvidence(sheet, evidence);
    seedThumbs(sheet, orderId, evidence);
  } catch {
    // 사진 수가 0 으로 남아 직원이 다시 올릴 수 있다.
  }
}

export function openCompleteGate(orderId: string): void {
  const sheet = findSheet();
  if (!sheet || !orderId) return;
  sheet.setAttribute('data-order-id', orderId);
  resetSheet(sheet);
  prepareAlbumInputs(sheet);
  const customer = sheet.querySelector('[data-foms-cgate-customer]');
  if (customer) customer.textContent = customerName(orderId);
  showRemaining(sheet, orderId);
  showRound(sheet, orderId);
  sheet.hidden = false;
  sheet.setAttribute('aria-hidden', 'false');
  document.body.classList.add(PAGE_LOCK);
  listenToDrag();
  void loadEvidence(sheet, orderId);
  void mountProducts(sheet, orderId);
  showVisitItems(sheet, orderId);
}

function closeSheet(): void {
  const sheet = findSheet();
  if (!sheet) return;
  sheet.hidden = true;
  sheet.setAttribute('aria-hidden', 'true');
  document.body.classList.remove(PAGE_LOCK);
  stopDrag(sheet);
}

function onClick(event: Event): void {
  const target = event.target as Element;
  if (target.closest('[data-foms-cgate-close]')) {
    event.preventDefault();
    closeSheet();
    return;
  }
  const sheet = target.closest<HTMLElement>(SHEET);
  if (!sheet) return;
  const actions: [string, () => unknown][] = [
    ['[data-foms-cgate-sign-clear]', () => clearSignature(sheet)],
    ['[data-foms-cgate-sign-save]', () => saveSignature(sheet)],
    [COMPLETE, () => submitComplete(sheet, closeSheet)],
  ];
  const action = actions.find(([place]) => target.closest(place));
  if (!action) return;
  event.preventDefault();
  void action[1]();
}

function onKey(event: KeyboardEvent): void {
  if (event.key !== 'Escape') return;
  if (findSheet()?.hidden === false) closeSheet();
}

export function bindCompleteGate(root: HTMLElement): void {
  initThumbs(applyEvidence);
  bindThumbs(root);
  bindSignature(root);
  bindDrag(root, closeSheet);
  root.addEventListener('click', onClick);
  root.addEventListener('change', onPhotoPicked);
  document.addEventListener('keydown', onKey);
  stopWhenRemoved(root, [() => document.removeEventListener('keydown', onKey)]);
}
