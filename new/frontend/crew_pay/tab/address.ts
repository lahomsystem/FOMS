/**
 * 보고 있는 화면을 주소에 적어, 새로 고치거나 주문 화면에 다녀와도 같은 화면이 뜨게 한다.
 * 이름은 모두 `ip_` 로 시작하고, 처음 값과 같으면 적지 않는다. 주소의 다른 값은 건드리지 않는다.
 */

import type { State, Tab } from './state';
import { isMonth, lastMonth } from './words';

const NAMES = ['mode', 'month', 'day', 'year', 'w', 'q', 'view', 'status', 'open', 'ask'];
const WAIT_MS = 250;
const QUERY_LENGTH = 60;

const timers = new WeakMap<Tab, number>();

type Read = (name: string) => string;

/** 기간을 읽는다. 말이 안 되는 값은 버리고 처음 값을 둔다. */
function readPeriod(state: State, read: Read): void {
  const [mode, month, day, year] = [read('mode'), read('month'), read('day'), read('year')];
  if (isMonth(month)) {
    state.month = month;
    state.year = month.slice(0, 4);
  }
  if (/^\d{4}$/.test(year) && Number(year) >= 2000 && Number(year) <= 2100) state.year = year;
  if (mode === 'year') state.mode = 'year';
  if (mode === 'day' && /^\d{4}-\d{2}-\d{2}$/.test(day) && day.slice(0, 7) === state.month) {
    state.mode = 'day';
    state.day = day;
  }
}

function readFilters(tab: Tab, read: Read): void {
  const { state } = tab;
  const status = read('status');
  if (status === 'done' || status === 'notdone') state.status = status;
  if (read('view') === 'unchecked') state.view = 'unchecked';
  const query = read('q').slice(0, QUERY_LENGTH);
  if (!query) return;
  state.query = query;
  tab.boxes.query.value = query;
}

/** 주소에 적힌 화면을 상태로 옮긴다. */
export function readAddress(tab: Tab): void {
  const { state } = tab;
  const params = new URLSearchParams(window.location.search);
  const read: Read = (name) => params.get(`ip_${name}`) ?? '';
  readPeriod(state, read);
  readFilters(tab, read);
  const workers = params.getAll('ip_w').filter(Boolean);
  if (workers.length) {
    state.picked = workers;
    state.pickedFromAddress = true;
  }
  if (state.mode !== 'year') state.pendingOpen = read('open');
  state.askId = state.pendingOpen && /^\d{1,9}$/.test(read('ask')) ? Number(read('ask')) : null;
}

/** 주소에 적을 값. 빈 글이면 적지 않는다. */
function valuesOf(state: State): [name: string, value: string][] {
  const { mode } = state;
  const isYear = mode === 'year';
  const isFirstMonth = mode === 'month' && state.month === lastMonth();
  const open = isYear ? '' : state.panelKey || state.pendingOpen;
  return [
    ['mode', mode === 'month' ? '' : mode],
    ['month', isYear || isFirstMonth ? '' : state.month],
    ['day', mode === 'day' ? state.day : ''],
    ['year', isYear ? state.year : ''],
    ...(state.picked ?? []).map((worker): [string, string] => ['w', worker]),
    ['q', state.query],
    ['view', state.view === 'all' ? '' : state.view],
    ['status', state.status === 'all' ? '' : state.status],
    ['open', open],
    ['ask', open && state.askId ? String(state.askId) : ''],
  ];
}

function writeAddress(state: State): void {
  const { pathname, search, hash } = window.location;
  const params = new URLSearchParams(search);
  for (const name of NAMES) params.delete(`ip_${name}`);
  for (const [name, value] of valuesOf(state)) if (value) params.append(`ip_${name}`, value);
  const query = params.toString();
  const next = pathname + (query ? `?${query}` : '') + hash;
  if (next !== pathname + search + hash) window.history.replaceState(window.history.state, '', next);
}

/** 상태가 바뀔 때마다 부른다. 글자를 칠 때마다 적지 않도록 잠깐 모았다가 한 번만 적는다. */
export function syncAddress(tab: Tab): void {
  window.clearTimeout(timers.get(tab));
  timers.set(tab, window.setTimeout(() => {
    // 다른 화면으로 옮겨 갔으면 그 화면의 주소라 손대지 않는다.
    if (tab.root.isConnected && window.location.pathname === tab.path) writeAddress(tab.state);
  }, WAIT_MS));
}
