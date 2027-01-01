/**
 * [도면 수정 요청] 창에서 고른 도면을 크게 보여 준다. 창과 고르기는 도면 요청 스크립트가 그리고, 여기서는 그림만 맡는다.
 * 도면은 한 번에 한 장만 고를 수 있다.
 */

import { root } from '../lib/home';
import { board } from '../lib/links';
import { partRequest, penOwners, type RequestSheet, type RequestState } from '../lib/pen-links';

type Card = HTMLElement;

const attr = (node: Element | null, name: string): string => node?.getAttribute(name) ?? '';

/** 도면에 열쇠가 없으면 도면 번호로 찾는다. */
export function cardOf({ orderId }: RequestState, { key, no }: RequestSheet): Card | null {
  const isIt = (card: Card): boolean => attr(card, 'data-order-id') === String(orderId)
    && (key ? attr(card, 'data-key') === key : attr(card, 'data-no') === String(no));
  const now = board()?.current();
  if (now && isIt(now)) return now;
  return Array.from(root.querySelectorAll<Card>('[data-pp-card], [data-pp-away]')).find(isIt) ?? null;
}

function hide(box: HTMLElement, image: HTMLImageElement): void {
  box.hidden = true;
  image.removeAttribute('src');
}

function render(box: HTMLElement, image: HTMLImageElement): void {
  const request = partRequest()?.state();
  const sheet = request?.opts.find(({ no }) => request.picked[no]);
  const url = request && sheet ? penOwners()?.penUrl(request, sheet) || attr(cardOf(request, sheet), 'data-big-url') || attr(cardOf(request, sheet), 'data-view-url') : '';
  if (!sheet || !url) {
    hide(box, image);
    return;
  }
  // 같은 그림을 다시 받지 않는다.
  if (image.getAttribute('src') !== url) image.setAttribute('src', url);
  image.alt = `도면 ${sheet.no}`;
  box.hidden = false;
}

export function startRequestImage(): void {
  const box = root.querySelector<HTMLElement>('[data-pp-rq-big]');
  const image = box?.querySelector<HTMLImageElement>('[data-pp-rq-big-img]');
  if (!box || !image) return;
  image.addEventListener('error', () => hide(box, image));
  root.addEventListener('click', (event) => {
    const drawsWindow = (event.target as Element).closest('[data-pp-rq-no], [data-pp-v-req], [data-pp-note-req]');
    // 같은 누르기를 듣는 도면 요청 스크립트가 창을 다 그린 뒤에 그린다.
    if (drawsWindow) void Promise.resolve().then(() => render(box, image));
  });
}
