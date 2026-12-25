/** 완료 확인 창에서 사진이나 서명이 바뀌면 첫 화면 카드와 현장 상세의 글을 새로 받지 않고 고친다. */
import { stopWhenRemoved } from '../../shell/screen';

const CHANGED = 'foms:cgate-evidence';
const PHOTOS_NEED_DEFAULT = 2;

interface Evidence {
  orderId?: string | number | null;
  afterCount?: string | number;
  signed?: unknown;
}

function sameOrder(root: HTMLElement, attribute: string, orderId: string): Element[] {
  return Array.from(root.querySelectorAll(`[${attribute}]`)).filter((node) => node.getAttribute(attribute) === orderId);
}

function photosNeed(node: Element): number {
  const count = parseInt(node.getAttribute('data-fld-photos-need') || '', 10);
  return Number.isNaN(count) || count < 1 ? PHOTOS_NEED_DEFAULT : count;
}

function fill(node: Element, text: string, ok: boolean): void {
  node.textContent = text;
  node.setAttribute('data-fld-ok', ok ? '1' : '0');
}

/** 글 모양은 템플릿이 정한다. {n} 은 올린 장수, {need} 는 필요한 장수, {left} 는 남은 장수다. */
function fillPhotos(node: Element, after: number): void {
  const need = photosNeed(node);
  const format = node.getAttribute('data-fld-photos-format') || '{n}/{need}장';
  fill(node, format
    .replace('{n}', String(after))
    .replace('{need}', String(need))
    .replace('{left}', String(Math.max(0, need - after))), after >= need);
}

function fillSigned(node: Element, signed: boolean): void {
  const text = signed
    ? node.getAttribute('data-fld-signed-yes') || '서명 받음'
    : node.getAttribute('data-fld-signed-no') || '서명 받기 전';
  fill(node, text, signed);
}

function fillLeft(node: Element, after: number, signed: boolean): void {
  const left = Math.max(0, photosNeed(node) - after);
  const parts: string[] = [];
  if (left) parts.push(`시공 후 사진 ${left}장`);
  if (!signed) parts.push('고객 서명');
  fill(node, parts.length ? `남은 일: ${parts.join(' · ')}` : '완료할 준비가 끝났습니다.', !parts.length);
}

function applyEvidence(root: HTMLElement, detail: Evidence | null): void {
  if (detail?.orderId == null || detail.orderId === '') return;
  const orderId = String(detail.orderId);
  const count = parseInt(String(detail.afterCount), 10);
  const after = Number.isNaN(count) || count < 0 ? 0 : count;
  const signed = Boolean(detail.signed);
  for (const node of sameOrder(root, 'data-fld-photos', orderId)) fillPhotos(node, after);
  for (const node of sameOrder(root, 'data-fld-signed', orderId)) fillSigned(node, signed);
  for (const node of sameOrder(root, 'data-fld-left', orderId)) fillLeft(node, after, signed);
}

export function bindEvidence(root: HTMLElement): void {
  const onChanged = (event: Event): void => applyEvidence(root, (event as CustomEvent<Evidence | null>).detail);
  document.addEventListener(CHANGED, onChanged);
  stopWhenRemoved(root, [() => document.removeEventListener(CHANGED, onChanged)]);
}
