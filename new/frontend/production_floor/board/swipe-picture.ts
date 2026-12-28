/** 장을 넘길 때 앞 장의 그림을 감추고 손님 이름을 띄우고, 앞뒤 장의 그림을 미리 받는다. */

import { attr, readText } from '../lib/dom';
import { type Swipe, board } from '../lib/links';
import { picture, viewer } from './viewer-state';

interface Kept {
  src: string;
  image?: HTMLImageElement;
  /** 받지 못했다. 다음에 다시 받는다. */
  failed?: boolean;
}

/** 미리 받은 그림. 서버가 그림을 저장해 두지 말라고 하므로 여기서 붙들고 있어야 넘길 때 곧바로 뜬다. */
let kept: Kept[] = [];

/** 새 그림이 뜰 때까지 앞 그림을 감춘다. 새 이름 아래에 다른 손님의 도면이 보이면 안 된다. */
export const moved: Swipe['moved'] = (was, card) => {
  if (!viewer || !card || was === card) return;
  if (!picture.hidden && !(picture.complete && picture.naturalWidth)) picture.classList.add('is-wait');
  if (!was || attr(was, 'data-order-id') === attr(card, 'data-order-id')) return;
  const tag = viewer.querySelector<HTMLElement>('[data-pp-v-flash]');
  if (!tag) return;
  tag.textContent = `${readText(card, '.fph-dr__nm b')} ${readText(card, '.fph-dr__nm small')}`;
  tag.classList.remove('is-on');
  // 잇달아 넘겨도 처음부터 다시 뜨게 한다.
  void tag.offsetWidth;
  tag.classList.add('is-on');
};

function receive(src: string): Kept {
  const image = new Image();
  const one: Kept = { src, image };
  image.onerror = () => { one.failed = true; };
  image.src = src;
  // 못 받으면 넘길 때 받는다.
  image.decode?.().catch(() => undefined);
  return one;
}

/** 지금 그림이 다 뜬 뒤에 다음 장과 앞 장의 그림을 받아 둔다. */
export function receiveNeighbors(): void {
  const found = board();
  if (!found || !viewer || viewer.hidden) return;
  const { list, index } = found.at();
  const now = picture.getAttribute('src');
  const old = kept;
  kept = [list[index + 1], list[index - 1]].flatMap((card) => (card && found.srcOf(card)) || []).map((src) => (
    old.find((one) => one.src === src && !one.failed) ?? (src === now ? { src } : receive(src))));
}
