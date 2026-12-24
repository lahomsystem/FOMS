/** 완료 화면 시험이 함께 쓰는 화면과 자료. 이름 · 전화 · 주소는 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import type { Order, Photo, ScreenView, Visit, Week } from '../../../frontend/completion/lib/types';
import template from '../../../templates/completion/body.html?raw';
import { need, plainHtml, settled } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

export const LIST = 'GET /api/orders/completion';
export const PHONE_LIST = '#erp-completion-list';
export const QUEUE = '[data-cmp-queue]';
export const DETAIL = '[data-cmp-detail]';
export const AS_BOX = '[data-cmp-asbox]';
/** 시험 속의 오늘은 수요일이다. */
export const TODAY = '2026-12-16';

const PICKS = /\{% macro people_picks\(\) -%\}([\s\S]*?)\{%- endmacro %\}/;
const TABS: Record<ScreenView, string[]> = { boss: [], sales: ['week', 'as', 'remake', 'done'], field: ['today', 'done', 'as', 'remake'] };

/** 이번 주에 시공을 끝낸 집. */
export function order(values: Partial<Order> = {}): Order {
  return {
    id: 101, status: 'COMPLETED', customer_name: '시험손님가', address: '서울 어딘가 1', phone: '010-0000-0000',
    this_week: true, completed_at: `${TODAY}T14:30:00`, construction_iso: TODAY, construction_label: '12/16 (수)',
    workers: ['시험기사가'], worker_count: 2, manager_name: '시험영업가', items_label: '붙박이장 3통', photo_count: 0, as_photo_count: 0,
    construction_photos: [], signature: null,
    ...values,
  };
}

/** 가야 할 AS 가 걸린 집. */
export function openAs(values: Partial<Order> = {}): Order {
  return order({
    id: 201, status: 'AS_RECEIVED', customer_name: '시험손님나', completed_at: null, as_received_date: TODAY,
    as_visit_date: '2026-12-17', as_visit_label: '12/17 (목)', as_content_text: '문짝이 안 닫힘', ...values,
  });
}

/** 하루에 다녀온 AS 방문. 요청에 실려 오는 모양이라 화면이 다는 표시는 없다. */
export function visit(values: Partial<Visit> = {}): Omit<Visit, 'isVisit'> {
  return {
    id: 'asv-1', order_id: 301, order_no: '#301', customer_name: '시험손님다', installer: '시험기사나', manager_name: '시험영업가',
    visit_date: TODAY, visit_time: '10:00', verdict: 'resolved', round: 1, photo_count: 0, photos: [], as_content: '경첩 교체',
    ...values,
  };
}

/** 사진 몇 장. 주소에 이름을 넣어 어느 사진인지 알아본다. */
export function photos(names: readonly string[], values: Partial<Photo> = {}): Photo[] {
  return names.map((name) => ({
    view_url: `/full/${name}`, small_url: `/small/${name}`, download_url: `/down/${name}`, file_type: 'image',
    category: 'construction', filename: `${name}.jpg`, storage_key: `key-${name}`, ...values,
  }));
}

export interface ListData {
  orders?: Order[];
  as_visits?: Omit<Visit, 'isVisit'>[];
  work_days?: Omit<Visit, 'isVisit'>[];
  today?: string;
  week?: Week;
  options?: { workers: string[]; managers: string[] };
}

export function listAnswer({ orders = [], as_visits = [], work_days = [], today = TODAY, week, options }: ListData = {}) {
  return json({ success: true, orders, as_visits, work_days, data: { today, week, options } });
}

interface ScreenValues {
  view?: ScreenView;
  canFinance?: boolean;
  canUpload?: boolean;
  directUpload?: boolean;
  asInstaller?: boolean;
  search?: string;
  focusOrder?: string;
  /** 폰 너비로 연다. 알림으로 들어왔을 때 하는 일이 갈린다. */
  isPhone?: boolean;
}

export interface Screen {
  root: HTMLElement;
  server: Server;
  /** 화면 아래에 잠깐 뜬 알림. */
  toasts: string[];
  /** 확인을 눌러야 닫히는 알림 창. */
  alerts: string[];
}

function screenHtml(): string {
  const picks = PICKS.exec(template)?.[1] ?? '';
  const filled = template.replace(PICKS, '').replace(/\{\{ people_picks\(\)[^}]*\}\}/g, picks);
  return plainHtml(filled).replace(/<link[^>]*>|<script[\s\S]*?<\/script>/g, '');
}

/** 템플릿이 보는 사람마다 가르는 자리를 서버처럼 채운다. */
function fillRoot(root: HTMLElement, values: ScreenValues): void {
  const view = values.view ?? 'boss';
  Object.assign(root.dataset, {
    completionView: view, isConstructionTeam: String(view === 'field'), asInstaller: String(values.asInstaller ?? false),
    canFinance: String(values.canFinance ?? false), canUpload: String(values.canUpload ?? false),
    directUpload: String(values.directUpload ?? false), searchQ: values.search ?? '', focusOrder: values.focusOrder ?? '',
  });
  const tabs = need(root, '[data-cmp-tabs]');
  const button = need(tabs, '[data-tab]');
  tabs.replaceChildren(...TABS[view].map((name) => {
    const tab = button.cloneNode(true) as HTMLElement;
    tab.dataset.tab = name;
    return tab;
  }));
  if (view === 'boss') tabs.remove();
  else root.querySelectorAll('[data-cmp-worker], [data-cmp-manager]').forEach((select) => { select.closest('label')?.remove(); });
}

/** 부트스트랩 창 흉내. 열린 창에는 진짜처럼 `show` 가 붙는다. */
class FakeModal {
  constructor(private readonly element: Element) {}

  static getInstance(element: Element): FakeModal { return new FakeModal(element); }

  static getOrCreateInstance(element: Element): FakeModal { return new FakeModal(element); }

  show(): void { this.element.classList.add('show'); }

  hide(): void { this.element.classList.remove('show'); }
}

/** happy-dom 에는 `new Option(글, 값)` 이 없다. */
function makeOption(text: string, value: string): HTMLOptionElement {
  return Object.assign(document.createElement('option'), { textContent: text, value });
}

/** 화면 파일은 불러오는 순간 움직인다. 시험마다 새로 불러와 처음 연 화면으로 만든다. */
export async function startScripts(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/completion/main');
}

/** 셸이 다른 화면으로 갈아 끼울 때처럼 떼어 낸다. */
export function leaveScreen(root: HTMLElement): void {
  root.parentElement?.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  Reflect.deleteProperty(window, 'FomsCompletion');
}

/** 서버가 준 화면을 문서에 붙인다. 스크립트는 아직 돌지 않았다. */
export function placeScreen(values: ScreenValues = {}): HTMLElement {
  const main = document.createElement('main');
  main.innerHTML = screenHtml();
  const root = need(main, '.foms-cmp-root');
  fillRoot(root, values);
  document.body.append(main);
  onTestFinished(() => leaveScreen(root));
  return root;
}

/** 완료 화면을 열고 첫 목록이 다 그려질 때까지 기다린다. 요청마다 다르게 답하려면 `list` 에 답하는 함수를 준다. */
export async function openCompletion(values: ScreenValues = {}, list: ListData | Reply = {}): Promise<Screen> {
  const server = startServer();
  server.on(LIST, typeof list === 'function' ? list : () => listAnswer(list));
  const toasts: string[] = [];
  const alerts: string[] = [];
  vi.stubGlobal('fomsShowToast', (text: string) => { toasts.push(text); });
  vi.stubGlobal('alert', (text: string) => { alerts.push(text); });
  vi.stubGlobal('bootstrap', { Modal: FakeModal });
  vi.stubGlobal('Option', function Option(text: string, value: string) { return makeOption(text, value); });
  vi.stubGlobal('matchMedia', () => ({ matches: values.isPhone ?? false }));
  const root = placeScreen(values);
  await startScripts();
  await settled();
  return { root, server, toasts, alerts };
}

/** 칸에 값을 넣고, 직원이 고르거나 적었을 때처럼 알린다. */
export async function fill(root: ParentNode, selector: string, value: string, event: 'change' | 'input' = 'change'): Promise<void> {
  need<HTMLInputElement>(root, selector).value = value;
  need(root, selector).dispatchEvent(new Event(event, { bubbles: true }));
  await settled();
}
