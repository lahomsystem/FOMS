/**
 * 엣지 판에서 같은 색끼리 붙여 세운 묶음의 '같은 색 N장'을 다시 센다.
 * 카드는 자리를 옮기지 않으므로, 처음 그렸을 때의 자리를 떠난 카드(미정에 섰다가 작업 중이 된 장)는 묶음에서 빼고 센다.
 */

import { attr } from '../lib/dom';
import { root } from '../lib/home';

type Card = HTMLElement;

const FINISHED = ['done', 'basic', 'hand'];

const places = new WeakMap<Card, string>();

const isFinished = (card: Card): boolean => FINISHED.includes(attr(card, 'data-state'));

function rankOf(card: Card): number {
  if (isFinished(card)) return 3;
  if (card.hasAttribute('data-pp-block') || card.hasAttribute('data-pp-pre')) return 4;
  return attr(card, 'data-state') === 'need' ? 1 : 0;
}

/** 서버가 카드를 세우는 자리. 내 작업인지와 상태로 정해진다. */
const placeOf = (card: Card): string => `${card.getAttribute('data-in-need')}:${rankOf(card)}`;

export function rememberPlaces(): void {
  root.querySelectorAll<Card>('[data-pp-run]').forEach((card) => places.set(card, placeOf(card)));
}

/** 다시 받아 끼운 카드는 적어 둔 자리가 없다. 서버가 막 세웠으니 제자리다. */
const isLeft = (card: Card): boolean => !isFinished(card) && (places.get(card) ?? placeOf(card)) === placeOf(card);

/** 나란히 선 같은 번호의 카드끼리 묶는다. */
function runsOf(grid: Element): Card[][] {
  const runs: Card[][] = [];
  let last: string | null = null;
  for (const card of grid.querySelectorAll<Card>('[data-pp-card]')) {
    const id = attr(card, 'data-pp-run');
    if (id !== last) runs.push([]);
    last = id;
    runs[runs.length - 1]?.push(card);
  }
  return runs;
}

/** 두 장 이상 남았을 때만, 아직 끝내지 않은 첫 카드에 적는다. */
function writeRun(run: Card[]): void {
  const left = run.filter(isLeft);
  for (const card of run) {
    const note = card.querySelector<HTMLElement>('[data-pp-colorn]');
    if (!note) continue;
    const shown = attr(card, 'data-pp-run') !== '' && left.length > 1 && card === left[0];
    note.hidden = !shown;
    note.textContent = shown ? `같은 색 ${left.length}장` : '';
  }
}

export function recolor(): void {
  if (!root.querySelector('[data-pp-run]')) return;
  root.querySelectorAll('[data-pp-grid]').forEach((grid) => runsOf(grid).forEach(writeRun));
}
