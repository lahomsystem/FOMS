/** 표 위의 거르기 줄. 기간 · 시공자 · 상태를 고르고 이름을 찾는다. */

import { slot } from '../dom';
import { drawTable } from '../draw';
import { reload } from '../load';
import type { Parts } from '../parts';
import type { State, Tab } from '../state';
import { isMonth, lastMonth } from '../words';
import { defaultDay, fillDays, fillYearMonth, thisMonth } from './periods';
import { listenToWorkers, syncWorkers } from './workers';

const MODES: readonly string[] = ['year', 'month', 'day'] satisfies State['mode'][];

const isMode = (mode: string): mode is State['mode'] => MODES.includes(mode);
const quickMonth = (name: string): string => (name === 'this' ? thisMonth() : lastMonth());

/** 같은 종류의 단추 가운데 고른 것만 눌린 모양으로 둔다. */
function press({ root }: Tab, name: string, isOn: (value: string) => boolean): void {
  for (const button of root.querySelectorAll(slot(name))) {
    button.setAttribute('aria-pressed', String(isOn(button.getAttribute(`data-settlement-ip-${name}`) ?? '')));
  }
}

function sync(tab: Tab): void {
  const { boxes, state } = tab;
  press(tab, 'mode', (mode) => mode === state.mode);
  press(tab, 'quick', (name) => state.mode === 'month' && state.month === quickMonth(name));
  press(tab, 'view', (view) => view === state.view);
  for (const mode of ['year', 'month', 'day'] as const) boxes[mode].hidden = state.mode !== mode;
  boxes.month.value = state.month;
  boxes.year.value = state.year;
  if (state.mode === 'day') fillDays(tab);
  boxes.status.value = state.status;
  boxes.status.disabled = state.mode === 'year';
  syncWorkers(tab);
}

/** 한 해를 볼 때는 확인 필요와 내역 창을 닫는다. */
function closeForYear({ parts, state }: Tab): void {
  parts.issues.hide();
  if (state.panelKey) parts.detail.close();
}

/** 연 · 월 · 일 가운데 무엇으로 볼지 바꾸고 서버에 다시 묻는다. */
function setMode(tab: Tab, mode: string): void {
  const { state } = tab;
  if (!isMode(mode)) return;
  state.mode = mode;
  if (mode !== 'day') state.day = '';
  else if (!state.day.startsWith(state.month)) state.day = defaultDay(state);
  if (mode === 'year') {
    state.year ||= state.month.slice(0, 4);
    closeForYear(tab);
  }
  sync(tab);
  void reload(tab);
}

/** 달이 바뀌면 앞 달에서 받은 것을 버린다. */
function leaveMonth({ parts, state }: Tab, month: string): void {
  if (month === state.month) return;
  Object.assign(state, { month, workDays: [], data: null, names: [] } satisfies Partial<State>);
  if (state.panelKey) parts.detail.close();
}

async function setMonth(tab: Tab, month: string): Promise<void> {
  const { state } = tab;
  if (!isMonth(month)) return;
  leaveMonth(tab, month);
  if (state.mode === 'year') state.mode = 'month';
  if (state.mode === 'day') state.day = defaultDay(state);
  fillYearMonth(tab);
  sync(tab);
  await reload(tab);
}

function showMonth(tab: Tab, month: string): Promise<void> {
  tab.state.mode = 'month';
  tab.state.day = '';
  return setMonth(tab, month);
}

function setView(tab: Tab, view: string): void {
  tab.state.view = view as State['view'];
  sync(tab);
  drawTable(tab);
}

const PRESSED: Readonly<Record<string, (tab: Tab, value: string) => void>> = {
  mode: setMode,
  quick: (tab, name) => { void showMonth(tab, quickMonth(name)); },
  view: setView,
  'settings-open': (tab) => { tab.parts.settings.open(); },
};

function listenToButtons(tab: Tab): void {
  tab.root.addEventListener('click', ({ target }) => {
    if (!(target instanceof Element)) return;
    for (const [name, run] of Object.entries(PRESSED)) {
      const button = target.closest(slot(name));
      if (!button) continue;
      run(tab, button.getAttribute(`data-settlement-ip-${name}`) ?? '');
      return;
    }
  });
}

function listenToBoxes(tab: Tab): void {
  const { boxes, state } = tab;
  const reloadOnChange = (box: HTMLSelectElement, keep: (value: string) => void): void => {
    box.addEventListener('change', () => {
      keep(box.value);
      void reload(tab);
    });
  };
  boxes.month.addEventListener('change', () => { void setMonth(tab, boxes.month.value); });
  reloadOnChange(boxes.year, (year) => { state.year = year; });
  reloadOnChange(boxes.day, (day) => { state.day = day; });
  reloadOnChange(boxes.status, (status) => { state.status = status as State['status']; });
  boxes.query.addEventListener('input', () => {
    state.query = boxes.query.value;
    drawTable(tab);
  });
}

export function filtersPart(tab: Tab): Parts['filters'] {
  fillYearMonth(tab);
  sync(tab);
  listenToButtons(tab);
  listenToBoxes(tab);
  listenToWorkers(tab);
  return { sync: () => { sync(tab); }, showMonth: (month) => showMonth(tab, month) };
}
