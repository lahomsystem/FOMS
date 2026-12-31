/** 도면 카드를 보는 쪽. 칸 단추와 크게 보기를 맡고, 펜으로 쓰는 스크립트는 쓸 때가 되면 받는다. 서버에 쓰는 일은 하지 않는다. */

import { ask, offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { cfg, hasBoard, root } from '../lib/home';
import { type Board, cards } from '../lib/links';
import { type Shown, pen, penOwners } from '../lib/pen-links';
import type { InkBridge } from '../pen/types';
import { pages, render } from './viewer-draw';
import { applyView, cardsOf, paneOf, readEmptyText } from './viewer-pane';
import { callZoom, firstShown, inViewer, isWriting, markBroken, picture, shownCard, srcOf, state, viewer } from './viewer-state';

function openViewer(card: HTMLElement, opener: HTMLElement): void {
  if (!viewer) return;
  state.list = pages().list(paneOf(card));
  state.index = Math.max(0, state.list.indexOf(card));
  state.opener = opener;
  state.show = firstShown(shownCard());
  viewer.hidden = false;
  callZoom('reset');
  render();
  inViewer('[data-pp-v-close]')?.focus();
  // 처음 누를 때 받으면 그동안 단추가 멈춘 듯 보인다. 못 받으면 누를 때 다시 받는다.
  const write = inViewer('[data-pp-pen-open]');
  if (write && !write.hidden) loadPen(write).catch(() => offer(LOADING, null));
}

function go(index: number): void {
  const was = shownCard();
  state.index = index;
  state.show = firstShown(shownCard());
  callZoom('reset');
  render();
  pages().moved(was, shownCard());
}

function closeViewer(): void {
  if (!viewer || viewer.hidden || isWriting()) return;
  viewer.hidden = true;
  callZoom('reset');
  picture.removeAttribute('src');
  state.opener?.focus();
}

/** 그림은 그 자리에서 키워 보고, 그림이 아닌 파일만 새 창으로 연다. */
function openFile(): void {
  const card = shownCard();
  if (!card || card.querySelector('[data-pp-open]')) return;
  window.open(attr(card, 'data-view-url'), '_blank', 'noopener');
}

/** 카드의 진짜 단추를 대신 누른다. 확인 창과 저장은 카드와 같은 길로 간다. */
function pressOnCard(copy: Element): void {
  shownCard()?.querySelector<HTMLElement>(`[data-pp-actbox] [data-pp-act="${copy.getAttribute('data-pp-proxy')}"]`)?.click();
}

/** 받는 중에 다른 화면에 다녀와도 두 번 받지 않게 문서에 남겨 두는 이름. */
const LOADING = 'FomsPenLoading';

function addScript(src: string | null): Promise<unknown> {
  return new Promise((done, failed) => {
    const tag = document.createElement('script');
    tag.setAttribute('src', String(src));
    tag.addEventListener('load', done);
    tag.addEventListener('error', failed);
    document.head.append(tag);
  });
}

/** 도면 '최종 확인' 화면도 같은 문서에 `FomsPen` 을 걸어 두므로, 있는지 보지 않고 이 화면이 받았는지만 본다. */
function loadPen(button: Element): Promise<unknown> {
  const started = ask<Promise<unknown>>(LOADING);
  if (started) return started;
  const loading = addScript(button.getAttribute('data-pp-pen-js'));
  offer(LOADING, loading);
  return loading;
}

function startPen(card: HTMLElement): void {
  const writer = pen();
  // 받는 사이 창을 닫거나 다른 장으로 넘겼으면 열지 않는다.
  if (!writer || !viewer || viewer.hidden || shownCard() !== card) return;
  const done = (show: Shown | null): void => {
    const owners = penOwners();
    state.show = owners ? owners.done(card, show, state.show) : show || state.show;
    render();
  };
  writer.start({ viewer, img: picture, card, done });
}

function openPen(button: HTMLButtonElement): void {
  const card = shownCard();
  if (!card || button.disabled) return;
  button.disabled = true;
  void loadPen(button).then(() => {
    button.disabled = false;
    startPen(card);
  }, () => {
    offer(LOADING, null);
    button.disabled = false;
  });
}

/** 공장 태블릿 앱의 펜을 잇는다. 쓰기 전에도 앱이 진단을 보내므로 화면을 열 때 받는다. 도면 화면이 걸어 둔 옛것은 `made` 가 없다. */
function loadTabletPen(): void {
  if (ask<{ proto?: number }>('FomsTabletApp')?.proto !== 1 || ask<Partial<InkBridge>>('FomsPenNative')?.made) return;
  const button = inViewer('[data-pp-pbar] [data-pp-pen-native]');
  if (button) addScript(button.getAttribute('data-pp-pen-native')).catch(() => undefined);
}

type Press = [selector: string, run: (node: HTMLElement) => void];

const ON_BOARD: Press[] = [
  ['[data-pp-view]', (tab) => applyView(paneOf(tab), tab.getAttribute('data-pp-view'))],
  ['[data-pp-open]', (open) => openViewer(open.closest('[data-pp-card]') as HTMLElement, open)],
];

const ON_VIEWER: Press[] = [
  ['[data-pp-v-step]:not([disabled])', (step) => pages().step(Number(step.getAttribute('data-pp-v-step')))],
  ['[data-pp-sheet]', (sheet) => go(Number(sheet.getAttribute('data-pp-sheet')))],
  ['[data-pp-show]', (pick) => { state.show = attr(pick, 'data-pp-show'); render(); }],
  ['[data-pp-pen-open]', (write) => openPen(write as HTMLButtonElement)],
  ['[data-pp-v-close]', closeViewer],
  ['[data-pp-v-zoom]', openFile],
  ['[data-pp-proxy]', pressOnCard],
];

/** 맨 먼저 맞는 단추 하나만 누른 것으로 친다. */
function press(target: Element, list: Press[]): boolean {
  return list.some(([selector, run]) => {
    const node = target.closest<HTMLElement>(selector);
    if (node) run(node);
    return !!node;
  });
}

function onClick({ target }: Event): void {
  if (!(target instanceof Element) || press(target, ON_BOARD)) return;
  if (viewer && !viewer.hidden && viewer.contains(target)) press(target, ON_VIEWER);
}

/** 쓰는 중이면 [취소]와 같고, 확인 창이 열려 있으면 확인 창이 먼저 닫히게 크게 보기는 그대로 둔다. */
function onEscape(): void {
  if (isWriting()) return pen()?.cancel();
  const modal = root.querySelector<HTMLElement>('[data-pp-modal]');
  if (!modal || modal.hidden) closeViewer();
}

/** 카드가 바뀌면 열려 있는 크게 보기도 다시 그린다. 키워 둔 것은 그대로 둔다. */
function onCardUpdated(): void {
  if (!viewer || viewer.hidden) return;
  render();
  callZoom('refit');
}

/** 카드 쪽보다 먼저 물어야 확인 창이 열려 있는지 알 수 있다. */
function onKey({ key }: KeyboardEvent): void {
  if (key !== 'Escape') return;
  onEscape();
  cards()?.onEscape?.();
}

function onPictureError({ target }: Event): void {
  if (target instanceof HTMLImageElement && (target.classList.contains('pp-thumb') || target === picture)) markBroken(target);
}

/** 스크립트가 돌기 전에 이미 실패한 그림은 오류 이벤트를 놓치므로 한 번 훑는다. */
function markFailedThumbs(): void {
  for (const img of root.querySelectorAll<HTMLImageElement>('img.pp-thumb')) {
    if (img.complete && img.naturalWidth === 0) markBroken(img);
  }
}

const board: Board = {
  cfg, root, applyView, paneOf, cardsOf, closeViewer, go, onEscape, onCardUpdated,
  srcOf: (card) => (card.querySelector('[data-pp-open]') ? srcOf(card, firstShown(card)) : ''),
  at: () => ({ list: state.list, index: state.index }),
  current: () => (viewer && !viewer.hidden ? shownCard() ?? null : null),
};

export function startViewer(): void {
  if (!hasBoard) return;
  readEmptyText();
  root.addEventListener('click', onClick);
  // 그림 오류는 위로 올라오지 않아 내려가는 길에서 받는다.
  root.addEventListener('error', onPictureError, true);
  markFailedThumbs();
  offer('FomsPartsBoard', board, { forOldScripts: true });
  loadTabletPen();
  document.addEventListener('keydown', onKey);
  document.addEventListener('foms:part-card-updated', onCardUpdated);
  stopWhenRemoved(root, [
    () => document.removeEventListener('keydown', onKey),
    () => document.removeEventListener('foms:part-card-updated', onCardUpdated),
  ]);
}
