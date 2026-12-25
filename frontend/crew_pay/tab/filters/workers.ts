/** 여러 명을 고를 수 있는 시공자 칸. */

import { add, make } from '../dom';
import { drawAll } from '../draw';
import type { State, Tab } from '../state';

const WORKER = 'data-settlement-ip-worker-cb';
/** 이보다 많이 고르면 이름 대신 몇 명인지만 적는다. */
const NAMES_SHOWN = 3;
/** 창에 그려 둔 이름들. */
const drawnNames = new WeakMap<Tab, string>();

const checksIn = ({ boxes }: Tab): HTMLInputElement[] => [...boxes.workersList.querySelectorAll<HTMLInputElement>(`[${WORKER}]`)];
const nameOf = (check: HTMLInputElement): string => check.getAttribute(WORKER) ?? '';

function choice(name: string): HTMLElement {
  const check = make('input');
  check.type = 'checkbox';
  check.setAttribute(WORKER, name);
  const label = make('label');
  add(label, check, name);
  return label;
}

function pickedText({ names, picked }: State): string {
  if (!picked || picked.length === names.length) return `${names.length}명 모두`;
  if (!picked.length) return '고른 사람 없음';
  return picked.length <= NAMES_SHOWN ? picked.join(' · ') : `${picked.length}명`;
}

/** 이름이 그대로면 창을 다시 만들지 않는다. 열어 둔 창에서 누르던 자리를 지킨다. */
function drawChoices(tab: Tab): void {
  const { names } = tab.state;
  const drawn = JSON.stringify(names);
  if (drawnNames.get(tab) === drawn) return;
  drawnNames.set(tab, drawn);
  const { workersList } = tab.boxes;
  workersList.textContent = '';
  if (!names.length) add(workersList, make('p', 's-ip-pop-empty', '이 기간에 일한 기사님이 없습니다.'));
  add(workersList, ...names.map(choice));
}

export function syncWorkers(tab: Tab): void {
  const { picked } = tab.state;
  tab.boxes.workersText.textContent = pickedText(tab.state);
  drawChoices(tab);
  for (const check of checksIn(tab)) check.checked = !picked || picked.includes(nameOf(check));
}

/** 켜진 이름만 고른 것으로 두고 다시 그린다. 모두 켜져 있으면 거르지 않는다. */
function pickChecked(tab: Tab): void {
  const picked = checksIn(tab).filter((check) => check.checked).map(nameOf);
  tab.state.picked = picked.length === tab.state.names.length ? null : picked;
  tab.parts.filters.sync();
  drawAll(tab);
}

export function listenToWorkers(tab: Tab): void {
  tab.boxes.workersList.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.matches(`[${WORKER}]`)) pickChecked(tab);
  });
}
