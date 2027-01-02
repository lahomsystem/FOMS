/** 탭 하나의 상태. 조각들은 이 값을 함께 읽고 고친다. */

import type { Stop } from '../../shell/screen';
import { need } from './dom';
import { emptyParts } from './parts';
import type { Parts } from './parts';
import type { Month, Person, Year } from './types';
import { lastMonth } from './words';

export interface Message {
  text: string;
  bad: boolean;
}

export interface State {
  mode: 'year' | 'month' | 'day';
  year: string;
  /** 네 자리 해와 두 자리 달을 줄표로 이은 글. */
  month: string;
  /** 날짜로 볼 때 고른 날. */
  day: string;
  /** 고른 시공자 이름. null 이면 모두다. */
  picked: string[] | null;
  status: 'all' | 'done' | 'notdone';
  /** 이름 찾기 칸의 글. */
  query: string;
  view: 'all' | 'unchecked';
  data: Month | null;
  /** 시공자 고르기에 보일 이름. */
  names: string[];
  /** 일한 사람이 있는 날. */
  workDays: string[];
  /** 표에 보이는 차례대로 적은 시공자 열쇠. 내역 창의 앞뒤 넘기기에 쓴다. */
  order: string[];
  /** 내역 창에 열려 있는 시공자 열쇠. */
  panelKey: string | null;
  /** 조회 번호. 늦게 온 옛 답을 버리는 데 쓴다. */
  loadNumber: number;
  /** 이 탭을 연 뒤 조회를 시작했다. */
  loaded: boolean;
  /** 표가 보이고 있다. */
  shown: boolean;
  /** 주소에 적힌 시공자를 아직 자료와 맞춰 보지 않았다. */
  pickedFromAddress: boolean;
  /** 주소에 적혀 있어 조회가 끝나면 열 내역 창. */
  pendingOpen: string;
  /** 알림을 눌러 들어온 기사님 문의 번호. */
  askId: number | null;
  /** `askId` 의 줄까지 이미 내려가 봤다. */
  askSeen: boolean;
  /** 화면의 단추로 `askId` 를 골랐다. 줄을 못 찾으면 알려 준다. */
  askPressed: boolean;
  /** 지사 내역 창에서 고른 보기. */
  branchView: 'all' | 'measure' | 'install';
  /** 마감 띠 아래의 안내. 내역 창에도 보인다. */
  closeMessage: Message | null;
}

export interface Tab {
  readonly root: HTMLElement;
  readonly boxes: ReturnType<typeof findBoxes>;
  readonly urls: ReturnType<typeof readUrls>;
  readonly isAdmin: boolean;
  /** 탭을 연 주소. 다른 화면으로 옮겨 갔는지 보는 데 쓴다. */
  readonly path: string;
  readonly state: State;
  readonly parts: Parts;
  /** 화면을 떠날 때 그만둘 일. */
  readonly stops: Stop[];
  /** 마지막으로 받은 한 해 자료와 그 해. */
  year: { year: string; data: Year } | null;
}

/** 확인 필요와 거르기를 뺀 나머지 조각이 그리는 자리도 여기서 한 번에 찾는다. */
function findBoxes(root: HTMLElement) {
  return {
    message: need(root, 'msg'),
    loading: need(root, 'loading'),
    empty: need(root, 'empty'),
    content: need(root, 'content'),
    totals: need(root, 'kpis'),
    grid: need(root, 'grid'),
    rows: need(root, 'rows'),
    foot: need(root, 'foot'),
    panel: need(root, 'panel'),
    issues: need(root, 'issues'),
    year: need<HTMLSelectElement>(root, 'year'),
    month: need<HTMLSelectElement>(root, 'month'),
    day: need<HTMLSelectElement>(root, 'day'),
    status: need<HTMLSelectElement>(root, 'status'),
    query: need<HTMLInputElement>(root, 'q'),
    workersText: need(root, 'workers-text'),
    workersList: need(root, 'workers-pop'),
  };
}

function readUrls(root: HTMLElement) {
  const urlOf = (name: string): string => root.getAttribute(`data-settlement-ip-${name}-api`) ?? '';
  return {
    month: urlOf('month'),
    year: urlOf('year'),
    settings: urlOf('settings'),
    freight: urlOf('freight'),
    entries: urlOf('entries'),
    ticks: urlOf('ticks'),
    issues: urlOf('issues'),
    distances: urlOf('distances'),
    checks: urlOf('checks'),
    closings: urlOf('closings'),
    dayClosings: urlOf('day-closings'),
    statements: urlOf('statements'),
    export: urlOf('export'),
  };
}

function firstState(): State {
  const month = lastMonth();
  return {
    mode: 'month', year: month.slice(0, 4), month, day: '', picked: null, status: 'all', query: '', view: 'all',
    data: null, names: [], workDays: [], order: [], panelKey: null, loadNumber: 0, loaded: false, shown: false,
    pickedFromAddress: false, pendingOpen: '', askId: null, askSeen: false, askPressed: false, branchView: 'all', closeMessage: null,
  };
}

export function createTab(root: HTMLElement): Tab {
  return {
    root,
    boxes: findBoxes(root),
    urls: readUrls(root),
    isAdmin: root.getAttribute('data-settlement-ip-admin') === '1',
    path: window.location.pathname,
    state: firstState(),
    parts: emptyParts(),
    stops: [],
    year: null,
  };
}

/** 지금 거른 조건. `workers` 가 비어 있으면 모두다. */
export function filtersOf({ state }: Tab) {
  const { mode, year, month, status, query, view } = state;
  return { mode, year, month, day: mode === 'day' ? state.day : '', workers: [...state.picked ?? []], status, query, view };
}

/** 고칠 수 있다. 마감한 달과 일 마감한 날은 못 고친다. 날을 주지 않으면 지금 보는 날이고, null 이면 달만 본다. */
export function canWrite({ state }: Tab, day: string | null = state.mode === 'day' ? state.day : null): boolean {
  const { data } = state;
  return !!data && !data.closed && !(day && data.day_closes?.[day]);
}

export function personOf({ state }: Tab, workerKey: string): Person | null {
  return state.data?.people?.find((person) => person.worker_key === workerKey) ?? null;
}

/** 마감 띠 아래에 안내를 띄운다. 글이 비면 지운다. */
export function sayClosing(tab: Tab, text: string, bad = false): void {
  tab.state.closeMessage = text ? { text, bad } : null;
  const box = need(tab.root, 'closemsg');
  box.hidden = !text;
  box.textContent = text;
  box.classList.toggle('is-bad', bad);
}

