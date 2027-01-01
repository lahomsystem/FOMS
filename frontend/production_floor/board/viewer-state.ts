/** 크게 보기에 지금 띄운 장과 그림. 그림을 못 받으면 그 자리에 글을 보인다. */

import { attr, el } from '../lib/dom';
import { cfg, root } from '../lib/home';
import { zoom } from '../lib/links';
import { type Shown, pen, penOwners } from '../lib/pen-links';

const BROKEN_TEXT = '그림을 못 불러왔어요';

/** 크게 보기 창. 닫혀 있는 동안에는 숨겨 두고, 없는 화면도 있다. */
export const viewer = root?.querySelector<HTMLElement>('[data-pp-viewer]') ?? null;

export const inViewer = <E extends HTMLElement = HTMLElement>(selector: string): E => viewer?.querySelector<E>(selector) as E;

export const picture = inViewer<HTMLImageElement>('[data-pp-v-img]');

interface State {
  /** 넘겨 볼 장. 그날 판 전체다. */
  list: HTMLElement[];
  index: number;
  /** 크게 보기를 연 단추. 닫으면 초점을 돌려준다. */
  opener: HTMLElement | null;
  show: Shown;
}

export const state: State = { list: [], index: 0, opener: null, show: 'orig' };

export const shownCard = (): HTMLElement | undefined => state.list[state.index];

/** 펜으로 쓰는 동안에는 다시 그리거나 닫지 않는다. 쓰던 것이 사라진다. */
export const isWriting = (): boolean => !!pen()?.editing?.(viewer);

export const hasNote = (card: Element | undefined): card is HTMLElement => !!card?.hasAttribute('data-note-v');

/** 기록은 있어도 합친 그림이 주문 첨부에서 지워졌으면 원본만 볼 수 있다. */
export const hasNotePicture = (card: Element | undefined): boolean => hasNote(card) && attr(card, 'data-note-url') !== '';

/** 그 장을 열면 처음 띄울 그림. */
export function firstShown(card: HTMLElement | undefined): Shown {
  const settings = cfg.pen ?? {};
  const owners = penOwners();
  if (owners) return owners.first(card, settings);
  return settings.first && hasNotePicture(card) ? 'note' : 'orig';
}

export function srcOf(card: HTMLElement, show: Shown): string {
  const owners = penOwners();
  if (owners) return owners.src(card, show) || '';
  return (show === 'note' && hasNotePicture(card) && attr(card, 'data-note-url')) || attr(card, 'data-big-url') || attr(card, 'data-view-url');
}

export function callZoom(name: 'reset' | 'refit'): void {
  zoom()?.[name]?.();
}

export function markBroken(img: HTMLImageElement): void {
  const box = img.parentElement;
  if (!box || !img.getAttribute('src')) return;
  img.hidden = true;
  box.classList.add('is-broken');
  if (!box.querySelector('.pp-broken')) box.append(el('span', 'pp-broken', BROKEN_TEXT));
}

export function clearBroken(img: HTMLImageElement): void {
  img.parentElement?.classList.remove('is-broken');
  img.parentElement?.querySelector('.pp-broken')?.remove();
  img.hidden = false;
}
