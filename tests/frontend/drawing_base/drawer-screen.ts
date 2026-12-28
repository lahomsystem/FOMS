/** 요청 서랍을 진짜 템플릿으로 띄우고, 옛 스크립트나 새 엔트리를 싣는다. */
import { readFileSync } from 'node:fs';
import { type Mock, vi } from 'vitest';
import template from '../../../templates/drawing_base/workbench_request_drawer.html?raw';
import type { Item } from '../../../frontend/drawing_base/request_drawer/item';
import { need, plainHtml, settled } from '../support/screen';
import { json, type Reply, type Server, startServer } from '../support/server';
import { openPageWith } from './customer-screen';

export const LIST_URL = 'GET /erp/api/drawing-workbench/request-drawer';
export const DISMISS_URL = 'POST /erp/api/drawing-workbench/request-drawer/dismiss';
export const TODAY = '2026-03-10';

const NAMES = ['BOUND', 'LIVE_BOUND', 'DISMISS_BOUND'].map((name) => `__FOMS_REQUEST_DRAWER_${name}`)
  .concat('FOMSRequestDrawer', 'FOMSRequestDrawerAS', 'FOMSRequestDrawerDate', 'FOMSNotificationWrite', 'FOMSNotificationCenter', 'FOMSNotificationBadge', '__appSocket');
/** 옛 템플릿이 싣던 차례. */
const OLD = ['-as', '-date', '', '-live', '-dismiss'].map((name) => readFileSync(`static/js/drawing/workbench-request-drawer${name}.js`, 'utf8'));

export async function runOld(): Promise<void> {
  await Promise.resolve();
  OLD.forEach((source) => { (new Function(source) as () => void)(); });
}

export async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_base/request_drawer/main');
}

export const BOTH = [['옛', runOld], ['새', runNew]] as const;
export type Run = typeof runOld;

export function row(id: number, more: Partial<Item> = {}): Item {
  return { id, src: 'sales', status: 'open', title: `요청 ${id}`, who: '영업팀', at: `2026-03-0${id % 9 + 1}T09:00`, at_text: '오늘', ...more };
}

export const answer = (items: Item[], more: object = {}): ReturnType<typeof json> => json({ success: true, data: { items, today: TODAY, ...more } });

export function setGlobal(name: string, value: unknown): void {
  (window as unknown as Record<string, unknown>)[name] = value;
}

/** 화면 폭. `turn` 은 화면을 돌려 폭이 바뀐 일이다. */
export function useWidth(isNarrow: boolean): { turn(isNarrowNow: boolean): void } {
  const query = { matches: isNarrow, addEventListener: (_: string, listener: () => void) => { listeners.push(listener); } };
  const listeners: (() => void)[] = [];
  vi.stubGlobal('matchMedia', () => query);
  return {
    turn(isNarrowNow) {
      query.matches = isNarrowNow;
      listeners.forEach((listener) => { listener(); });
    },
  };
}

export interface Drawer {
  root: HTMLElement;
  server: Server;
  /** 옮겨 간 주소. */
  assign: Mock;
  alert: Mock;
}

/** 서랍을 띄운다. `before` 는 스크립트를 싣기 바로 전에 할 일이다. 소켓이 없으면 시험이 끝난 뒤에도 붙으려 하므로 조용한 소켓을 하나 둔다. */
export async function showDrawer(run: Run, list: Item[] | Reply, before: () => void = () => undefined): Promise<Drawer> {
  const server = startServer();
  const reply: Reply = typeof list === 'function' ? list : () => answer(list);
  server.on(LIST_URL, reply);
  const alert = vi.fn();
  vi.stubGlobal('alert', alert);
  const assign = vi.fn();
  await openPageWith(`<main id="outside"></main>${plainHtml(template)}`, () => {
    NAMES.forEach((name) => { delete (window as unknown as Record<string, unknown>)[name]; });
    vi.spyOn(window.location, 'assign').mockImplementation(assign);
    setGlobal('__appSocket', { on: () => undefined });
    before();
    return run();
  });
  await settled();
  return { root: need(document, '[data-dwrd-root]'), server, assign, alert };
}

export const api = (): NonNullable<typeof window.FOMSRequestDrawer> => window.FOMSRequestDrawer!;
export const isOpen = (): boolean => !need(document, '[data-dwrd-drawer]').hidden;

export function choose(root: ParentNode, name: string, isOn = true): void {
  const box = need<HTMLInputElement>(root, `[data-dwrd-opt="${name}"]`);
  box.checked = isOn;
  box.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 보이는 카드의 번호를 위에서부터 적는다. */
export const shownIds = (root: ParentNode): number[] => Array.from(root.querySelectorAll('[data-dwrd-item]'), (card) => Number(card.getAttribute('data-dwrd-item')));
