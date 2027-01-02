/** 달이나 해의 자료를 받아 탭을 다시 그린다. */

import { syncAddress } from './address';
import { drawAll, show } from './draw';
import { request } from './server';
import type { State, Tab } from './state';
import type { Month, Year } from './types';
import { isMonth } from './words';

const NO_SETTINGS = '시공비 설정을 아직 저장하지 않았습니다. 오른쪽 위 [설정]에서 단가와 기사님을 먼저 넣어 주세요.';
const NO_WORK = '이 달에는 시공 내역이 없습니다.';

/** 새 자료에 없는 이름은 고른 것에서 뺀다. 남은 것이 모든 이름이면 '모두'로 본다. */
function dropMissing(state: State): void {
  if (!state.picked) return;
  const picked = state.picked.filter((name) => state.names.includes(name));
  state.picked = picked.length === state.names.length ? null : picked;
}

const isWholeMonth = (state: State): boolean => state.mode === 'month' && state.status === 'all';

/** 고를 수 있는 이름과 일한 날은 거르지 않은 달에서만 배운다. 아직 아무것도 모르면 거른 달에서라도 배운다. */
function learnNames(state: State): void {
  if (!isWholeMonth(state) && state.names.length) return;
  const people = state.data?.people ?? [];
  state.names = people.map((person) => person.worker);
  state.workDays = [...new Set(people.flatMap((person) => person.days ?? []).map((day) => day.day))].sort();
}

/** 주소에 적혀 있던 시공자가 자료에 하나도 없으면 거르기를 풀고, 적혀 있던 내역 창을 연다. */
function finishAddress(tab: Tab): void {
  const { parts, state } = tab;
  const workerKey = state.pendingOpen;
  state.pendingOpen = '';
  if (state.pickedFromAddress) {
    state.pickedFromAddress = false;
    if (state.picked?.length === 0) {
      state.picked = null;
      parts.filters.sync();
      drawAll(tab);
    }
  }
  if (workerKey && state.mode !== 'year') parts.detail.open(workerKey);
  syncAddress(tab);
}

async function loadYear(tab: Tab, isLate: () => boolean): Promise<void> {
  const { parts, state } = tab;
  const { year } = state;
  const { data } = await request<Year>('GET', `${tab.urls.year}?${new URLSearchParams({ year })}`);
  if (isLate()) return;
  tab.year = { year, data: data || {} };
  state.names = (tab.year.data.people ?? []).map((person) => person.name);
  dropMissing(state);
  state.shown = true;
  show(tab, 'content');
  parts.filters.sync();
  drawAll(tab);
  finishAddress(tab);
}

function monthUrl({ state, urls }: Tab): string {
  const query = new URLSearchParams({ month: state.month });
  if (state.mode === 'day' && state.day) query.set('day', state.day);
  if (state.status !== 'all') query.set('status', state.status);
  return `${urls.month}?${query}`;
}

async function loadMonth(tab: Tab, isLate: () => boolean): Promise<void> {
  const { parts, state } = tab;
  const { data } = await request<Month>('GET', monthUrl(tab));
  if (isLate()) return;
  const month = state.data = data || {};
  learnNames(state);
  dropMissing(state);
  parts.filters.sync();
  if (!month.people?.length && isWholeMonth(state)) {
    state.shown = false;
    show(tab, 'empty', month.settings_version === 0 ? NO_SETTINGS : NO_WORK);
    parts.detail.close();
    return;
  }
  state.shown = true;
  show(tab, 'content');
  drawAll(tab);
  parts.issues.load();
  finishAddress(tab);
}

/** 못 받았으면 표를 걷고 까닭을 보인다. 탭을 다시 열면 한 번 더 받는다. */
function showFailure(tab: Tab, error: Error): void {
  Object.assign(tab.state, { data: null, shown: false, loaded: false });
  tab.parts.detail.close();
  show(tab, 'empty', error.message);
}

/** 지금 고른 기간의 자료를 다시 받는다. 그사이 또 불렀으면 먼저 부른 답은 버린다. */
export async function reload(tab: Tab): Promise<void> {
  const { state } = tab;
  const number = state.loadNumber += 1;
  const isLate = (): boolean => number !== state.loadNumber;
  syncAddress(tab);
  if (state.mode !== 'year' && !isMonth(state.month)) return;
  if (!state.shown) show(tab, 'loading');
  tab.parts.detail.followInquiries();
  try {
    await (state.mode === 'year' ? loadYear : loadMonth)(tab, isLate);
    tab.parts.detail.askWithoutPanel();
  } catch (error) {
    if (!isLate()) showFailure(tab, error as Error);
  }
}
