/** 장을 넘길 때 앞 장의 그림을 감추고 손님 이름을 띄우고, 앞뒤 장의 그림을 미리 받는다. */

import { attr, readText } from '../lib/dom';
import { type Swipe, board } from '../lib/links';
import { picture, viewer } from './viewer-state';

interface Kept {
  src: string;
  image?: HTMLImageElement;
  /** 다 받았거나 받지 못했다. */
  done: boolean;
  /** 받지 못했다. 다음에 다시 받는다. */
  failed?: boolean;
}

/** 미리 받은 그림. 여기서 붙들고 있어야 넘길 때 곧바로 뜬다. 태블릿 메모리를 아끼려고 네 장만 둔다. */
let kept: Kept[] = [];
/** 작은 그림을 앞뒤로 미리 받아 두는 장 수. */
const AHEAD = 8;
/** 마지막으로 넘긴 방향. */
let heading = 1;

export function headTo(direction: number): void {
  heading = direction;
}

/** 받던 그림을 그만 받는다. 지금 띄울 그림이면 그대로 둔다. */
function drop(one: Kept, now: string | null): void {
  if (!one.image || one.done || one.src === now) return;
  one.image.onload = null;
  one.image.onerror = null;
  one.image.src = '';
}

/** 잇달아 넘겨 건너뛴 장은 그만 받는다. 지금 볼 그림이 먼저다. */
function dropSkipped(): void {
  const now = picture.getAttribute('src');
  kept.forEach((one) => drop(one, now));
  kept = kept.filter((one) => one.done);
}

/** 새 그림이 뜰 때까지 앞 그림을 감춘다. 새 이름 아래에 다른 손님의 도면이 보이면 안 된다. */
export const moved: Swipe['moved'] = (was, card) => {
  if (!viewer || !card || was === card) return;
  if (!picture.hidden && !(picture.complete && picture.naturalWidth)) {
    picture.classList.add('is-wait');
    dropSkipped();
  }
  if (!was || attr(was, 'data-order-id') === attr(card, 'data-order-id')) return;
  const tag = viewer.querySelector<HTMLElement>('[data-pp-v-flash]');
  if (!tag) return;
  tag.textContent = `${readText(card, '.fph-dr__nm b')} ${readText(card, '.fph-dr__nm small')}`;
  tag.classList.remove('is-on');
  // 잇달아 넘겨도 처음부터 다시 뜨게 한다.
  void tag.offsetWidth;
  tag.classList.add('is-on');
};

/** 마지막으로 그린 큰 그림의 주소. */
let drawn = '';

const showBehind = (image: string): void => {
  const stage = viewer?.querySelector<HTMLElement>('[data-pp-v-zoom]');
  if (stage) stage.style.backgroundImage = image;
};

/** 큰 그림이 떴으니 작은 그림을 치운다. */
export const soonOff = (): void => showBehind('');

/** 큰 그림을 받지 못했다. 다시 열면 작은 그림부터 보여 준다. */
export function soonAgain(): void {
  soonOff();
  drawn = '';
}

/** 큰 그림이 뜰 때까지 그 장의 작은 그림을 보여 준다. 펜 기록은 작은 그림에 글씨가 없어서 비워 둔다. */
export const soon: Swipe['soon'] = (card) => {
  const src = attr(picture, 'src');
  // 같은 장을 다시 그렸다.
  if (src === drawn) return;
  drawn = src;
  soonOff();
  const small = card.querySelector<HTMLImageElement>('img.pp-thumb');
  const ready = picture.complete && picture.naturalWidth;
  if (small && !picture.hidden && src === attr(card, 'data-big-url') && !ready) showBehind(`url(${JSON.stringify(small.src)})`);
};

/** 아직 받지 않은 가장 가까운 그림을 하나 받고, 다 받으면 그다음 그림으로 간다. */
function receiveNext(): void {
  const one = kept.find(({ done }) => !done);
  if (!one || one.image || viewer?.hidden || !picture.complete) return;
  const image = new Image();
  const finish = (failed: boolean): void => {
    one.done = true;
    one.failed = failed;
    receiveNext();
  };
  one.image = image;
  image.onload = () => finish(false);
  image.onerror = () => finish(true);
  image.src = one.src;
  // 못 받으면 넘길 때 받는다.
  image.decode?.().catch(() => undefined);
}

/** 지금 그림이 다 뜬 뒤에 가던 쪽 세 장과 뒤 한 장을 가까운 장부터 받아 둔다. */
export function receiveNeighbors(): void {
  const found = board();
  if (!found || !viewer || viewer.hidden) return;
  const { list, index } = found.at();
  const now = picture.getAttribute('src');
  const old = kept;
  // 아래로 내려 보지 않은 카드의 작은 그림도 미리 받는다.
  for (const card of list.slice(Math.max(0, index - AHEAD), index + AHEAD + 1)) {
    const small = card.querySelector<HTMLImageElement>('img.pp-thumb');
    if (small) small.loading = 'eager';
  }
  kept = [1, 2, 3, -1].map((count) => list[index + count * heading]).flatMap((card) => (card && found.srcOf(card)) || [])
    .map((src) => old.find((one) => one.src === src && !one.failed) ?? { src, done: src === now });
  old.filter((one) => !kept.includes(one)).forEach((one) => drop(one, now));
  receiveNext();
}
