/** 검수 카드의 사진 줄. 카드가 들고 있는 사진 자료를 읽고 고쳐 적는다. */

import { attr, el, safeJsonParse } from '../lib/dom';
import { root } from '../lib/home';
import { cards } from '../lib/links';
import { labeledButton } from './inspect-upload-cells';
import { inspectUpload } from './inspect-upload';
import type { SavedPhoto } from './inspect-upload-draft';

/** 서버가 카드에 심어 준 것. */
interface CardPhotos {
  photos?: SavedPhoto[];
  /** 제작 완료한 주문인지. */
  made?: boolean;
  can_add?: boolean;
  /** 관리자라 사진을 지울 수 있는지. */
  admin?: boolean;
}

/** 줄마다 마지막으로 그린 상태. 그대로면 다시 그리지 않는다. */
const drawn = new WeakMap<Element, string>();

export const readPhotos = (card: Element): CardPhotos | null => (
  safeJsonParse<CardPhotos | null>(card.querySelector('[data-pp-insp]')?.getAttribute('data-pp-insp'), null));

export const isMade = (card: Element, data: CardPhotos): boolean => !!data.made || attr(card, 'data-pp-block') === 'done';

/** 같은 도면이 두 칸에 나란히 있으면 두 카드에 모두 적는다. */
export function storePhotos(card: Element, photos: SavedPhoto[]): void {
  const found = cards()?.find(attr(card, 'data-order-id'), attr(card, 'data-key')) ?? [];
  for (const one of found.length ? found : [card]) {
    const box = one.querySelector('[data-pp-insp]');
    const data = readPhotos(one);
    if (box && data) box.setAttribute('data-pp-insp', JSON.stringify({ ...data, photos }));
  }
}

function photoButton(photo: SavedPhoto, index: number): HTMLElement {
  const node = labeledButton('pp-insp__th', `검수 사진 ${index + 1} 크게 보기`);
  const image = el('img');
  image.src = photo.thumb || photo.url;
  image.alt = '';
  node.setAttribute('data-pp-insp-see', String(index));
  node.appendChild(image);
  return node;
}

function addButton(hasPhotos: boolean): HTMLElement {
  const node = labeledButton('foms-prod-home__btn pp-insp__add');
  node.setAttribute('data-pp-insp-add', '');
  node.innerHTML = inspectUpload().CAM;
  node.appendChild(el('span', '', hasPhotos ? '사진 올리기' : '검수 사진 올리기'));
  return node;
}

/** 올리기 단추가 있으면 사진 자리가 좁아, 석 장부터는 두 장만 보이고 나머지는 +숫자로 적는다. */
function drawLine(card: Element, box: HTMLElement, data: CardPhotos): void {
  const photos = data.photos || [];
  const count = photos.length;
  const canAdd = !isMade(card, data) && !!data.can_add;
  box.textContent = '';
  box.hidden = attr(card, 'data-state') === 'none' || (!count && !canAdd);
  if (box.hidden) return;
  const most = canAdd && count > 2 ? 2 : 4;
  const buttons = photos.slice(0, most).map(photoButton);
  if (count > most) buttons[most - 1]?.appendChild(el('span', 'pp-insp__more', `+${count - most + 1}`));
  box.append(...buttons);
  if (canAdd) box.appendChild(addButton(count > 0));
}

/** 상태나 사진이 바뀐 카드의 줄만 다시 그린다. */
export function paint(): void {
  for (const box of root.querySelectorAll<HTMLElement>('[data-pp-card] [data-pp-insp]')) {
    const card = box.closest('[data-pp-card]') as Element;
    const sign = [attr(card, 'data-state'), attr(card, 'data-pp-block'), attr(box, 'data-pp-insp')].join('|');
    if (drawn.get(box) === sign) continue;
    drawn.set(box, sign);
    const data = readPhotos(card);
    if (data) drawLine(card, box, data);
  }
}
