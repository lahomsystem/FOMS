/** 내역 창 조각 시험의 도우미. 창의 틀만 흉내 내고, 그 안을 옛 조각과 새 조각으로 그려 견준다. 이름은 모두 지어낸 것이다. */

import { expect, vi } from 'vitest';
import { createTab, personOf } from '../../../frontend/crew_pay/tab/state';
import type { State, Tab } from '../../../frontend/crew_pay/tab/state';
import type { Person } from '../../../frontend/crew_pay/tab/types';
import { need, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Reply, Sent } from '../support/server';
import { MONTH_API, good, monthData, openNew, openOld } from './support';
import type { OldTab } from './support';

type OldFunctions = Record<string, (...values: unknown[]) => unknown>;

/** 옛 조각과 새 조각을 그리는 법. `tab.boxes.panel` 에 창의 틀이 이미 있다. */
export interface Drawing {
  old(functions: OldFunctions, tab: OldTab, person: unknown, panel: HTMLElement, body: HTMLElement): void;
  now(tab: Tab, person: Person, body: HTMLElement): void;
}

export interface Setup {
  data: object;
  state?: Partial<State>;
  replies?: Record<string, Reply>;
  /** 창 몸통에 먼저 그려져 있는 것. */
  body?: string;
  /** 표에 적어 둔 주소. */
  manualApi?: string;
}

export interface Screen {
  root: HTMLElement;
  panel: HTMLElement;
  state: Partial<State>;
  /** 다음에 다시 받을 자료를 바꾼다. */
  setData(data: object): void;
  answer(route: string, reply: Reply): void;
  draw(): void;
  /** 지금 화면을 적어 둔다. */
  look(name: string): void;
  type(selector: string, value: string): void;
  key(selector: string, init: KeyboardEventInit): boolean;
  press(selector: string, at?: number): Promise<void>;
}

export interface Seen {
  screens: Record<string, string[]>;
  requests: Pick<Sent, 'method' | 'path' | 'body'>[];
}

const PLAIN_PROPERTIES = ['value', 'disabled', 'hidden', 'maxLength', 'inputMode', 'type', 'min', 'max', 'colSpan', 'title'];

/** 화면을 줄글로 적는다. 속성을 적은 차례는 견주지 않는다. */
function shapeOf(node: Node, depth = 0): string[] {
  const pad = ' '.repeat(depth);
  if (!(node instanceof HTMLElement)) return [`${pad}"${node.textContent}"`];
  const attributes = Array.from(node.attributes, ({ name, value }) => `${name}=${value}`).filter((text) => text !== 'class=').sort();
  const properties = PLAIN_PROPERTIES.map((name) => `${name}:${String(Reflect.get(node, name))}`);
  return [`${pad}${node.tagName} ${[...attributes, ...properties].join(' ')}`, ...Array.from(node.childNodes).flatMap((child) => shapeOf(child, depth + 1))];
}

function frame(panel: HTMLElement, body: string): HTMLElement {
  panel.innerHTML = '<div class="s-ipp-ph2"></div><div class="s-ipp-ph3"><span class="s-ipp-push"><button>기존 단추</button></span></div>'
    + `<div class="s-ipp-panelbody">${body}</div>`;
  return need(panel, '.s-ipp-panelbody');
}

interface Side {
  root: HTMLElement;
  shell: HTMLElement;
  state: Partial<State>;
  draw(): void;
}

async function oldSide(drawing: Drawing, body: string): Promise<Side> {
  const { root, shell } = await openOld({ noInquiries: true });
  const functions = (window as unknown as { FomsSettleInstallerPay: OldFunctions }).FomsSettleInstallerPay;
  const tab = (functions.mounts as unknown as OldTab[])[0] as OldTab;
  const state = tab.state as Partial<State>;
  const panel = need(root, '[data-settlement-ip-panel]');
  const draw = (): void => {
    const person = state.data?.people?.find(({ worker_key: key }) => key === state.panelKey);
    if (person) drawing.old(functions, tab, person, panel, frame(panel, body));
  };
  functions.renderPanel = draw;
  return { root, shell, state, draw };
}

async function newSide(drawing: Drawing, body: string): Promise<Side> {
  const { root, shell } = await openNew({ tab: 'other' });
  const tab = createTab(root);
  const draw = (): void => {
    const person = personOf(tab, tab.state.panelKey ?? '');
    if (person) drawing.now(tab, person, frame(tab.boxes.panel, body));
  };
  tab.parts.detail = { ...tab.parts.detail, draw };
  return { root, shell, state: tab.state, draw };
}

function focusedName(): string {
  const node = document.activeElement;
  return node instanceof HTMLElement ? `${node.tagName} ${node.className} ${node.getAttribute('data-ipm') ?? ''}` : '';
}

/** 이 뒤로 건 시계를 모아 두었다가 한꺼번에 멈춘다. 한쪽에서 건 시계가 다른 쪽에서 울리지 않게 한다. */
function watchTimers(): () => void {
  const real = globalThis.setTimeout;
  const started: ReturnType<typeof setTimeout>[] = [];
  const watched = (...values: Parameters<typeof setTimeout>) => {
    const timer = real(...values);
    started.push(timer);
    return timer;
  };
  vi.stubGlobal('setTimeout', watched);
  return () => {
    for (const timer of started) clearTimeout(timer);
    vi.stubGlobal('setTimeout', real);
  };
}

/** 한쪽을 열어 같은 일을 시키고 본 것을 모은다. */
async function run(side: Side, setup: Setup, act: (screen: Screen) => Promise<unknown> | void): Promise<Seen> {
  const { root, state } = side;
  const server = startServer();
  const seen: Seen = { screens: {}, requests: server.requests };
  const panel = need(root, '[data-settlement-ip-panel]');
  let data = setup.data;
  const clone = (): NonNullable<State['data']> => structuredClone(data);
  server.on(`GET ${MONTH_API}`, () => good(clone()));
  server.on('GET /api/installer-pay/issues', () => good({ items: [], counts: {} }));
  for (const [route, reply] of Object.entries(setup.replies ?? {})) server.on(route, reply);
  if (setup.manualApi) root.setAttribute('data-settlement-ip-manual-api', setup.manualApi);
  Object.assign(state, { month: '2026-11', shown: true, panelKey: 'key-가람', data: clone() }, setup.state);
  const screen: Screen = {
    root, panel, state, draw: side.draw,
    setData: (next) => { data = next; },
    answer: (route, reply) => server.on(route, reply),
    look: (name) => {
      const others = ['[data-settlement-ip-dbackdrop]', '[data-settlement-ip-toast]'].flatMap((selector) => shapeOf(need(root, selector)));
      seen.screens[name] = [`초점 ${focusedName()}`, ...shapeOf(panel), ...others.map((line) => line.replace(/foms-settle-ip-f\d+/g, 'field'))];
    },
    type: (selector, value) => {
      const box = need<HTMLInputElement>(panel, selector);
      box.value = value;
      box.dispatchEvent(new Event('input', { bubbles: true }));
    },
    key: (selector, init) => need(panel, selector).dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init })),
    press: async (selector, at = 0) => {
      const button = root.querySelectorAll<HTMLElement>(selector)[at];
      if (!button) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
      button.click();
      await settled();
    },
  };
  const stopTimers = watchTimers();
  side.draw();
  await act(screen);
  await settled();
  screen.look('끝');
  stopTimers();
  side.shell.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  return { ...seen, requests: server.requests.map(({ method, path, body }) => ({ method, path, body })) };
}

/** 옛것과 새것에 같은 일을 시켜 화면 · 요청을 견주고, 새것이 본 것을 준다. */
export async function seenSame(drawing: Drawing, setup: () => Setup, act: (screen: Screen) => Promise<unknown> | void = () => undefined): Promise<Seen> {
  const oldSetup = setup();
  const old = await run(await oldSide(drawing, oldSetup.body ?? ''), oldSetup, act);
  vi.unstubAllGlobals();
  const nowSetup = setup();
  const now = await run(await newSide(drawing, nowSetup.body ?? ''), nowSetup, act);
  expect(now).toEqual(old);
  return now;
}

/** 본 것이 따로 필요 없을 때 쓴다. */
export async function drawnSame(...values: Parameters<typeof seenSame>): Promise<void> {
  await seenSame(...values);
}

export const postsOf = (seen: Seen) => seen.requests.filter(({ method }) => method === 'POST');
export const textOfScreen = (seen: Seen, name = '끝'): string => (seen.screens[name] ?? []).join('\n');

/** 한 사람만 있는 달. */
export function monthOf(person: object, extra: object = {}): object {
  return monthData({ people: [person], ...extra });
}

/** 날짜 표. 줄 첫머리 날짜만 있다. */
export function dayTable(...days: string[]): string {
  const rows = days.map((day) => `<tr class="is-dstart"><td class="s-ipp-date"><b>${day}</b></td></tr><tr><td>이어진 줄</td></tr>`).join('');
  return `<table class="s-ipp-det"><thead><tr><th>날짜</th></tr></thead><tbody>${rows}</tbody></table><div class="s-ipp-adj">지난달 조정<table class="s-ipp-det s-ipp-adjtbl"><tbody></tbody></table></div>`;
}
