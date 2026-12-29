/**
 * 공동 시공이면 시공 후 사진 칸을 제품마다 하나씩 둔다. 제품 칸에 올린 사진은 완료 화면에서 그 제품을 맡은 기사에게 묶인다.
 * 원래 있던 칸은 맨 아래 '여러 제품이 함께 나온 사진' 칸이 된다. 혼자 시공하는 주문은 원래 칸 하나만 있다.
 */

import { getReply } from '../../shell/api';
import { html, NOTHING, setHtml } from '../../shell/html';
import { orderUrl } from './save';

/** 여러 제품이 함께 나온 사진. */
const SHARED = 'shared';
const PRODUCT = 'data-foms-cgate-product';

interface Product {
  ref: string;
  name: string;
  workers: string[];
  mine: boolean;
  /** 이 제품 칸에 이미 올린 사진. */
  photo_ids: (number | string)[];
}

/** 창마다, 이미 올린 사진이 어느 제품 것인지. */
const refs = new WeakMap<Element, ReadonlyMap<string, string>>();

function listOf(sheet: HTMLElement): HTMLElement | null {
  return sheet.querySelector<HTMLElement>('[data-foms-cgate-products]');
}

function showList(sheet: HTMLElement, shown: boolean): void {
  for (const part of [listOf(sheet), sheet.querySelector<HTMLElement>('[data-foms-cgate-shared]')]) {
    if (part) part.hidden = !shown;
  }
}

export function resetProducts(sheet: HTMLElement): void {
  refs.delete(sheet);
  const list = listOf(sheet);
  if (list) setHtml(list, NOTHING);
  showList(sheet, false);
}

/** 사진이 들어갈 칸. `ref` 가 없거나 모르는 제품이면 원래 칸이다. */
export function photoBox(sheet: HTMLElement, kind: string, ref: string | undefined): HTMLElement | null {
  const boxes = Array.from(sheet.querySelectorAll<HTMLElement>(`[data-foms-cgate-thumbs="${kind}"]`));
  return (ref && boxes.find((box) => box.getAttribute(PRODUCT) === ref)) || boxes.find((box) => !box.hasAttribute(PRODUCT)) || null;
}

/** 이미 올린 사진이 들어갈 칸. */
export function savedPhotoBox(sheet: HTMLElement, kind: string, attId: number | string): HTMLElement | null {
  return photoBox(sheet, kind, refs.get(sheet)?.get(String(attId)));
}

/** 누른 카메라 단추의 제품. 제품 칸이 없는 창이면 빈 글이다. */
export function pickedProduct(sheet: HTMLElement, input: HTMLInputElement): string {
  const list = listOf(sheet);
  if (!list || list.hidden || input.getAttribute('data-foms-cgate-input') !== 'after') return '';
  return input.getAttribute(PRODUCT) || SHARED;
}

/** 원래 사진 칸을 본떠 만들어 단추 모양과 고르는 창이 똑같다. */
function addRow(list: HTMLElement, { ref, name, workers, mine }: Product, shots: Element): void {
  const row = document.createElement('div');
  row.className = 'foms-cgate-product';
  setHtml(row, html`<div class="foms-cgate-product__head">
    <span class="foms-cgate-product__name">${name}</span>
    <span class="foms-cgate-product__who${mine ? ' is-mine' : ''}">${mine ? '내 제품' : workers.join(' · ') || '시공자 미정'}</span>
  </div>`);
  const copy = shots.cloneNode(true) as Element;
  const thumbs = copy.querySelector('[data-foms-cgate-thumbs]');
  if (thumbs) setHtml(thumbs, NOTHING);
  for (const part of [thumbs, copy.querySelector('[data-foms-cgate-input]')]) part?.setAttribute(PRODUCT, ref);
  copy.querySelector('[role="button"]')?.setAttribute('aria-label', `${name} 사진 올리기`);
  row.append(copy);
  list.append(row);
}

function render(sheet: HTMLElement, products: Product[]): void {
  const list = listOf(sheet);
  const home = photoBox(sheet, 'after', '');
  const shots = home?.closest('.foms-cgate-shots');
  if (!list || !home || !shots || products.length < 2) return;
  resetProducts(sheet);
  refs.set(sheet, new Map(products.flatMap(({ ref, photo_ids: ids }) => ids.map((id) => [String(id), ref] as const))));
  for (const product of products) addRow(list, product, shots);
  showList(sheet, true);
  // 이 답보다 먼저 그려진 사진을 제 제품 칸으로 옮긴다.
  home.querySelectorAll('[data-att-id]').forEach((tile) => {
    const place = savedPhotoBox(sheet, 'after', tile.getAttribute('data-att-id') ?? '');
    if (place && place !== home) place.append(tile);
  });
}

/** 창을 열 때 부른다. 제품을 못 읽으면 원래 칸 하나로 둔다. 사진 올리기를 막지 않는다. */
export async function mountProducts(sheet: HTMLElement, orderId: string): Promise<void> {
  const reply = await getReply<{ photo_products?: Product[] }>(orderUrl(orderId, 'construction/visit-items'), () => '', '');
  if (reply.ok && sheet.getAttribute('data-order-id') === orderId) render(sheet, reply.data.photo_products ?? []);
}
