/** 목록을 서버에서 받아 폰과 PC 화면을 그리고, 단추를 잇는다. */
import { bindDesk, focusOrder, renderDesk } from './desk';
import { openAsSheet } from './lib/as-sheet';
import { html, setHtml } from '../shell/html';
import { findOrder, needsOlder } from './lib/lists';
import { emptyNote } from './lib/parts';
import { pickPhotos } from './lib/photo-upload';
import { state } from './lib/state';
import type { Order, PhotoKind, Visit, Week } from './lib/types';
import { renderPhone } from './phone';
import { isPhoneScreen, openAlertOrder } from './phone-focus';
import { openSettlement } from './settle';
import { closeViewer, openViewer } from './viewer';

type Period = 'recent' | 'older';
type Person = 'worker' | 'manager';

/** 방문 기록은 서버에서 표시 없이 온다. */
type RawVisit = Omit<Visit, 'isVisit'>;

interface Reply {
  success?: boolean;
  orders?: Order[];
  as_visits?: RawVisit[];
  work_days?: RawVisit[];
  data?: { today?: string; week?: Week; options?: { workers?: string[]; managers?: string[] } };
}

export interface Feed {
  root: HTMLElement;
  /** 주소에 적혀 온 찾는 말. */
  search: string;
  /** 알림에서 온 주문 번호. */
  focusId: string;
  params: URLSearchParams;
}

/** 화면 주소를 읽어 목록 요청에 늘 붙일 것을 정한다. 폰에서 알림으로 왔으면 그 집은 창으로 따로 연다. */
function readFeed(root: HTMLElement): Feed {
  const page = new URLSearchParams(window.location.search);
  const search = (root.dataset.searchQ || '').trim() || (page.get('q') || page.get('search') || '').trim();
  const focusId = (root.dataset.focusOrder || '').trim() || (page.get('focus_order') || '').trim();
  const mine = (page.get('mine') || '').trim();
  const fromAlert = page.get('from_alert') === '1';
  const params = new URLSearchParams();
  if (search) params.set('q', search);
  if (focusId && !search && isPhoneScreen()) {
    void openAlertOrder(root, { focusId, mine, fromAlert });
  } else if (focusId) {
    params.set('focus_order', focusId);
    if (fromAlert) params.set('from_alert', '1');
  }
  if (mine) params.set('mine', mine);
  return { root, search, focusId, params };
}

function listUrl({ params, search }: Feed, period: Period): string {
  const query = new URLSearchParams(params);
  if (!search && !query.has('focus_order')) query.set('period', period);
  if (state.worker) query.set('worker', state.worker);
  if (state.manager) query.set('manager', state.manager);
  return `/api/orders/completion?${query}`;
}

function render({ root, search, focusId }: Feed): void {
  renderPhone(root, Boolean(search));
  renderDesk(root);
  if (focusId) focusOrder(root, focusId);
}

function showError({ root }: Feed, text: string): void {
  const list = root.querySelector('#erp-completion-list');
  if (list) setHtml(list, emptyNote(text));
}

/** 시공 기사 · 영업 담당 고르는 칸은 PC 와 폰에 하나씩 있다. */
function picks(root: HTMLElement, person: Person): NodeListOf<HTMLSelectElement> {
  return root.querySelectorAll<HTMLSelectElement>(`[data-cmp-${person}]`);
}

function fillPicks(root: HTMLElement, person: Person, names: readonly string[]): void {
  const options = html`<option value="">전체</option>${names.map((name) => html`<option value="${name}">${name}</option>`)}`;
  picks(root, person).forEach((select) => {
    setHtml(select, options);
    select.value = state[person];
  });
}

function keep({ root }: Feed, reply: Reply, orders: Order[], period: Period): void {
  const { today, week, options } = reply.data || {};
  const visits = [...(reply.as_visits || []), ...(reply.work_days || [])].map((visit) => ({ ...visit, isVisit: true as const }));
  state.today = today || state.today;
  if (week) state.week = week;
  if (period === 'older') {
    state.older = orders;
    state.olderVisits = visits;
    state.olderLoaded = true;
    return;
  }
  state.orders = orders;
  state.visits = visits;
  // 누구를 골라 놓았으면 서버가 준 이름도 그만큼 줄어 있다. 고르는 칸은 처음 것을 그대로 둔다.
  if (!options || state.worker || state.manager) return;
  fillPicks(root, 'worker', options.workers || []);
  fillPicks(root, 'manager', options.managers || []);
}

async function load(feed: Feed, period: Period): Promise<void> {
  try {
    const response = await fetch(listUrl(feed, period), { credentials: 'same-origin' });
    const reply = await response.json() as Reply;
    if (!response.ok || !reply.success || !Array.isArray(reply.orders)) {
      showError(feed, '목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.');
      return;
    }
    keep(feed, reply, reply.orders, period);
    render(feed);
  } catch (error) {
    console.error('completion list load error', error);
    showError(feed, '목록을 불러오는 중 문제가 생겼습니다.');
  }
}

export function reload(feed: Feed): Promise<void> {
  state.older = [];
  state.olderVisits = [];
  state.olderLoaded = false;
  return load(feed, 'recent');
}

/** 달력에서 고른 날로 옮긴다. 아직 안 불러온 옛날이면 지난 것을 먼저 받는다. */
function pickDay(feed: Feed, iso: string, apply: (iso: string) => void): void {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return;
  apply(iso);
  if (needsOlder(iso)) void load(feed, 'older');
  else render(feed);
}

function openPhotos(button: Element): void {
  openViewer(
    findOrder(button.getAttribute('data-cmp-view')),
    (button.getAttribute('data-kind') || 'construction') as PhotoKind,
    Number(button.getAttribute('data-index')),
  );
}

/** 누른 곳에서 가장 먼저 걸리는 일 하나만 한다. */
function handleClick(feed: Feed, target: Element): void {
  const tab = target.closest('[data-cmp-tabs] [data-tab]');
  const day = target.closest('[data-cmp-day]');
  const photos = target.closest('[data-cmp-view]:not(:disabled)');
  const upload = target.closest('[data-cmp-upload]');
  const as = target.closest('[data-cmp-as]');
  const settlement = target.closest('[data-action="open-settlement-modal"]');
  if (tab || day) {
    if (tab) state.tab = tab.getAttribute('data-tab') || '';
    else if (day) state.day = day.getAttribute('data-cmp-day') || '';
    renderPhone(feed.root, Boolean(feed.search));
  } else if (target.closest('[data-cmp-more]')) void load(feed, 'older');
  else if (photos) openPhotos(photos);
  else if (upload) pickPhotos(findOrder(upload.getAttribute('data-cmp-upload')), closeViewer);
  else if (as) openAsSheet(findOrder(as.getAttribute('data-cmp-as')));
  else if (settlement) openSettlement(settlement.getAttribute('data-order-id'));
}

function handleChange(feed: Feed, target: Element): void {
  const day = target.closest<HTMLInputElement>('[data-cmp-day-pick]');
  if (day) {
    pickDay(feed, day.value, (iso) => { state.day = iso; });
    return;
  }
  const select = target.closest<HTMLSelectElement>('[data-cmp-worker], [data-cmp-manager]');
  if (!select) return;
  const person = select.hasAttribute('data-cmp-worker') ? 'worker' : 'manager';
  state[person] = select.value;
  picks(feed.root, person).forEach((same) => { same.value = select.value; });
  void reload(feed);
}

export function startFeed(root: HTMLElement): Feed {
  const feed = readFeed(root);
  root.addEventListener('click', (event) => handleClick(feed, event.target as Element));
  root.addEventListener('change', (event) => handleChange(feed, event.target as Element));
  bindDesk(root, (iso, apply) => pickDay(feed, iso, apply));
  void load(feed, 'recent');
  return feed;
}
