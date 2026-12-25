/** 프리랜서와 달을 고른 대로 표를 받아 오고, 위 줄 조작을 상태에 맞춘다. */

import { make, refill } from '../lib/dom';
import { monthOk } from './format';
import { request } from './server';
import { notice, type Freelancer, type NearMiss, type Row, type Tab } from './state';
import { renderNear, renderRows } from './table';
import { EMPTY_TEXT, NO_FREELANCER } from './words';

/** 불러오는 중 · 빈 화면이나 실패 안내 · 표 가운데 하나만 보인다. */
function showState(tab: Tab, kind: 'loading' | 'empty' | 'table', text = ''): void {
  tab.els.loading.hidden = kind !== 'loading';
  tab.els.empty.hidden = kind !== 'empty';
  tab.els.gridwrap.hidden = kind !== 'table';
  if (kind === 'empty') tab.els.empty.textContent = text;
  tab.parts.mix.render();
}

export function syncControls(tab: Tab): void {
  const { els, state } = tab;
  const forecast = state.basis === 'measurement';
  for (const button of els.basis) {
    button.setAttribute('aria-pressed', String(button.getAttribute('data-settlement-cm-basis') === state.basis));
  }
  els.forecastNote.hidden = !forecast;
  els.dateHead.textContent = forecast ? '실측일' : '시공일';
  els.constructionHead.hidden = !forecast;
  if (state.month) els.month.value = state.month;
  if (state.userId) els.user.value = String(state.userId);
  tab.parts.closeBar.sync();
}

interface RowsData {
  rows?: Row[];
  near_misses?: NearMiss[];
}

function takeRows(tab: Tab, data: RowsData): void {
  const state = tab.state;
  state.rows = Array.isArray(data.rows) ? data.rows : [];
  for (const [key, slot] of tab.queue) if (!slot.pending) tab.queue.delete(key);
  renderNear(tab, data.near_misses);
  if (!state.rows.length) {
    tab.els.rows.textContent = '';
    showState(tab, 'empty', EMPTY_TEXT[state.basis]);
    return;
  }
  renderRows(tab);
  showState(tab, 'table');
}

/** 늦게 온 옛 답은 버린다. 다시 읽을 때는 표를 감추지 않아 깜빡이지 않는다. */
export async function load(tab: Tab): Promise<void> {
  const state = tab.state;
  if (!state.userId || !monthOk(state.month)) return;
  const seq = ++state.seq;
  if (!state.rows.length) showState(tab, 'loading');
  const query = new URLSearchParams({ user_id: String(state.userId), month: state.month, basis: state.basis });
  try {
    const body = await request<RowsData>('GET', `${tab.urls.rows}?${query.toString()}`);
    if (seq !== state.seq) return;
    takeRows(tab, body.data || {});
  } catch (error) {
    if (seq !== state.seq) return;
    state.rows = [];
    renderNear(tab, []);
    showState(tab, 'empty', (error as Error).message);
  }
}

interface FreelancerData {
  freelancers?: Freelancer[];
  default_month?: string;
}

function fillFreelancers(tab: Tab): void {
  refill(tab.els.user, tab.state.freelancers.map((person) => {
    const option = make('option', '', String(person.match_name));
    option.value = String(person.user_id);
    return option;
  }));
}

async function start(tab: Tab): Promise<void> {
  const state = tab.state;
  showState(tab, 'loading');
  try {
    const data = (await request<FreelancerData>('GET', tab.urls.freelancers)).data || {};
    state.freelancers = Array.isArray(data.freelancers) ? data.freelancers : [];
    if (!state.month) state.month = data.default_month || '';
    fillFreelancers(tab);
    const first = state.freelancers[0];
    if (!first) {
      showState(tab, 'empty', NO_FREELANCER);
      return;
    }
    state.userId = String(first.user_id);
    syncControls(tab);
    void load(tab);
    tab.parts.closings.load();
  } catch (error) {
    state.loaded = false; // 다음에 탭을 열 때 다시 받는다
    showState(tab, 'empty', (error as Error).message);
  }
}

export function ensureLoaded(tab: Tab): void {
  if (tab.state.loaded) return;
  tab.state.loaded = true;
  void start(tab);
}

/** 사람 · 달 · 기준을 바꾼 뒤 다시 받는다. 앞 조건의 도면 판은 닫는다. */
export function reload(tab: Tab): void {
  tab.parts.peek.close();
  tab.state.rows = [];
  notice(tab, '', false);
  syncControls(tab);
  void load(tab);
}
