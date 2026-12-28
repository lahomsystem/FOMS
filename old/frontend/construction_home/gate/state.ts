/** 완료 확인 창이 지금 어디까지 왔는지(사진 몇 장 · 서명)를 기억하고, 그대로 화면에 보인다. */

import { visitBlocked, visitButtonLabel } from './visit-items';

export const SHEET = '[data-foms-cgate-sheet]';
export const CANVAS = '[data-foms-cgate-canvas]';
export const COMPLETE = '[data-foms-cgate-complete]';
/** 완료하는 데 꼭 있어야 하는 시공 후 사진 수. */
const AFTER_NEEDED = 2;
const BASE_LABEL = '시공 완료';

/** 서버가 준 증빙 묶음에서 이 창이 보는 칸. */
interface Evidence {
  before?: unknown[] | null;
  after?: unknown[] | null;
  signature_att_id?: unknown;
}

interface Progress {
  after: number;
  signed: boolean;
}

const NOTHING_YET: Progress = { after: 0, signed: false };
const progress = new WeakMap<Element, Progress>();
/** 선을 그어 놓고 아직 저장하지 않은 서명 칸. */
const drawnCanvases = new WeakSet<Element>();

/** 화면이 갈아 끼워져도 지금 있는 창을 찾도록 부를 때마다 문서에서 찾는다. */
export function findSheet(): HTMLElement | null {
  return document.querySelector<HTMLElement>(SHEET);
}

export function isSigned(sheet: HTMLElement): boolean {
  return (progress.get(sheet) ?? NOTHING_YET).signed;
}

export function isDrawn(canvas: Element): boolean {
  return drawnCanvases.has(canvas);
}

export function markDrawn(canvas: Element, drawn: boolean): void {
  if (drawn) drawnCanvases.add(canvas);
  else drawnCanvases.delete(canvas);
}

/** 빨간 글을 보인다. 빈 글이면 감춘다. */
export function showError(sheet: HTMLElement, text: string): void {
  const line = sheet.querySelector<HTMLElement>('[data-foms-cgate-error]');
  if (!line) return;
  line.textContent = text;
  line.hidden = !text;
}

export function showCount(sheet: HTMLElement, kind: string, count: number): void {
  const place = sheet.querySelector(`[data-foms-cgate-count="${kind}"]`);
  if (!place) return;
  const short = kind === 'after' && count < AFTER_NEEDED;
  place.textContent = short ? `${count}장 · ${AFTER_NEEDED - count}장 더` : `${count}장`;
  place.classList.toggle('is-ok', kind === 'after' && !short);
}

/** 무엇이 남았는지 한 문장으로 적는다. 서명을 그려 놓고 저장하지 않았으면 저장부터 부탁한다. */
function gateMessage(left: number, signed: boolean, drawn: boolean, itemsBlocked: boolean): string {
  const photo = `시공 후 사진 ${left}장`;
  const sign = drawn ? '서명 저장을 눌러 주세요.' : '고객 서명을 받아 주세요.';
  if (left) return signed ? `${photo} 더 올려 주세요.` : `${photo}을 더 올리고 ${sign}`;
  if (!signed) return sign;
  return itemsBlocked ? '오늘 끝낸 제품을 골라 주세요.' : '다 됐습니다. 시공 완료를 눌러 주세요.';
}

function signText(signed: boolean, drawn: boolean): string {
  if (signed) return '받음';
  return drawn ? '저장 전' : '받기 전';
}

/** 진행 줄 세 칸과 단추 위 한 문장, 서명 칸의 글을 그린다. */
function paintProgress(sheet: HTMLElement, { after, signed }: Progress, itemsBlocked: boolean): void {
  const canvas = sheet.querySelector(CANVAS);
  const drawn = canvas !== null && isDrawn(canvas);
  const enough = after >= AFTER_NEEDED;
  const done = enough && signed && !itemsBlocked;
  for (const [name, on] of Object.entries({ photo: enough, sign: signed, done })) {
    sheet.querySelector(`[data-foms-cgate-step="${name}"]`)?.classList.toggle('is-on', on);
  }
  const status = sheet.querySelector('[data-foms-cgate-status]');
  if (status) {
    status.textContent = gateMessage(Math.max(0, AFTER_NEEDED - after), signed, drawn, itemsBlocked);
    status.classList.toggle('is-ok', done);
  }
  const sign = sheet.querySelector('[data-foms-cgate-sign-state]');
  if (sign) {
    sign.textContent = signText(signed, drawn);
    sign.classList.toggle('is-signed', signed);
  }
}

/**
 * 완료 단추의 글과 켜짐을 다시 맞춘다. 고른 제품에 따라 글이 달라지고, 하나도 고르지 않았거나 목록을 못 읽었으면 끈다.
 * 보내는 중이면 켜지 않는다. 늦게 온 목록이나 사진 답이 단추를 켜면 두 번 보내게 된다.
 */
export function refreshGate(sheet: HTMLElement): void {
  const button = sheet.querySelector<HTMLButtonElement>(COMPLETE);
  if (!button) return;
  const now = progress.get(sheet) ?? NOTHING_YET;
  const blocked = visitBlocked(sheet);
  button.textContent = visitButtonLabel(sheet, BASE_LABEL);
  button.disabled = button.hasAttribute('data-busy') || now.after < AFTER_NEEDED || !now.signed || blocked;
  paintProgress(sheet, now, blocked);
}

/** 사진 수와 서명 여부를 새로 적고 화면을 맞춘다. */
export function setProgress(sheet: HTMLElement, after: number, signed: boolean): void {
  progress.set(sheet, { after, signed });
  refreshGate(sheet);
}

/** 서버가 준 증빙대로 창을 고치고, 휴대폰 카드가 사진 수를 고치도록 문서에 알린다. */
export function applyEvidence(sheet: HTMLElement, evidence: unknown): void {
  const { before, after, signature_att_id: signature } = (evidence ?? {}) as Evidence;
  const afterCount = after?.length ?? 0;
  const signed = Boolean(signature);
  showCount(sheet, 'before', before?.length ?? 0);
  showCount(sheet, 'after', afterCount);
  setProgress(sheet, afterCount, signed);
  document.dispatchEvent(new CustomEvent('foms:cgate-evidence', {
    detail: { orderId: sheet.getAttribute('data-order-id'), afterCount, signed },
  }));
}
