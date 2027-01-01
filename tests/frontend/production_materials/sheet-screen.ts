/** 옛 자재 입력 창과 새 창을 같은 화면 · 같은 서버 답으로 한 번씩 돌려, 화면과 보낸 요청을 견준다. */

import { expect, vi } from 'vitest';
import oldModal from '../../../templates/production/partials/materials_modal.html?raw';
import newModal from '../../../templates/production_materials/partials/materials_modal.html?raw';
import oldPicker from '../../../static/js/production/foms-production-materials-picker.js?raw';
import oldView from '../../../static/js/production/foms-production-materials-view.js?raw';
import oldMain from '../../../static/js/production/foms-production-materials.js?raw';
import { DAY, materials, order } from './sheet-data';

export const LIST = 'GET /api/production/materials';
export const ADD = 'POST /api/production/materials';
export const SHEETS = 'GET /api/orders/7/production/materials';
const GLOBALS = ['FomsMat', 'FomsProdLang', '__fomsMatBound', '__fomsMatHeads', 'fomsUnsaved'];

type Side = 'old' | 'new';
type Reply = { status: number; body: unknown } | 'cut' | Promise<{ status: number; body: unknown }>;

export const ok = (data: unknown): Reply => ({ status: 200, body: { success: true, data, error: null } });
export const refuse = (status: number, error: unknown): Reply => ({ status, body: { success: false, data: null, error } });
/** JSON 이 아닌 답. */
export const notJson = (status: number): Reply => ({ status, body: undefined });

export interface Stage {
  /** 고칠 수 있는 화면인지. */
  write?: boolean;
  /** "GET /주소" 마다 차례로 줄 답. 마지막 답은 되풀이한다. */
  replies?: Record<string, Reply[]>;
  /** 확인 창과 적는 창에 차례로 할 대답. */
  says?: unknown[];
  /** 스크립트를 싣기 전에 해 둘 일. */
  before?: () => void;
}

/** 한쪽을 돌리며 본 것을 차례로 적은 것. */
export interface Seen {
  sent: { url: string; init: RequestInit }[];
  asked: string[];
  /** 누른 일이 바깥 링크까지 갔는지, 기본 동작이 막혔는지. */
  events: string[];
  shots: string[];
}

const MODAL = '[data-foms-mat-modal]';
const values: Record<Side, string> = { old: oldModal, new: newModal };

function modalHtml(side: Side, write: boolean): string {
  return values[side].replace(/\{#[\s\S]*?#\}/g, '').replace(/\{\{ '1' if can_act else '0' \}\}/g, write ? '1' : '0')
    .replace(/\{\{ T\('([^']*)'\) \}\}/g, '$1').replace(/\{\{ no_tr\(\) \}\}/g, '').trim();
}

const CELLS = `<div id="cells">
  <span data-foms-mat="7" data-foms-mat-head="가온집 #7 · 붙박이장" role="button" tabindex="0" id="card">자재<small>처음</small></span>
  <a href="#row" id="row"><span data-foms-mat="7" data-foms-mat-day="${DAY}" role="button" tabindex="0" id="day">자재<small>처음</small></span></a>
  <span data-foms-mat="7" id="bare">자재</span>
  <span data-foms-mat="8" id="other">자재<small>처음</small></span>
</div>`;

/** 밀려 있던 답이 모두 화면에 닿기를 기다린다. */
export async function calm(): Promise<void> {
  for (let turn = 0; turn < 60; turn += 1) await Promise.resolve();
}

function stateOf(node: HTMLInputElement): string {
  return `${node.outerHTML} = ${node.value} / ${node.checked}`;
}

export class Screen {
  readonly seen: Seen = { sent: [], asked: [], events: [], shots: [] };
  readonly images: HTMLImageElement[] = [];

  constructor(readonly side: Side) {}

  get modal(): HTMLElement {
    return [...document.querySelectorAll<HTMLElement>(MODAL)].pop() as HTMLElement;
  }

  need<T extends HTMLElement = HTMLElement>(selector: string, nth = 0): T {
    const found = document.querySelectorAll<T>(selector)[nth];
    if (!found) throw new Error(`화면에 ${selector} ${nth + 1}번째 자리가 없습니다.`);
    return found;
  }

  /** 지금 화면을 적어 둔다. HTML 에 안 보이는 입력 값 · 초점 · 가로 자리도 함께 적는다. */
  shot(): void {
    const list = document.querySelector('[data-mat-list]');
    this.seen.shots.push([
      document.body.innerHTML,
      ...[...document.querySelectorAll('input')].map(stateOf),
      `초점 ${document.activeElement?.outerHTML.slice(0, 80)}`,
      `가로 ${list?.scrollLeft}`,
    ].join('\n'));
  }

  private async fire(target: HTMLElement, event: Event): Promise<void> {
    target.dispatchEvent(event);
    this.seen.events.push(`${event.type} ${event.defaultPrevented ? '막음' : '그대로'}`);
    await calm();
    this.shot();
  }

  click(selector: string, nth = 0): Promise<void> {
    return this.fire(this.need(selector, nth), new MouseEvent('click', { bubbles: true, cancelable: true }));
  }

  key(selector: string, key: string, nth = 0): Promise<void> {
    return this.fire(this.need(selector, nth), new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  }

  type(selector: string, text: string): Promise<void> {
    const input = this.need<HTMLInputElement>(selector);
    input.value = text;
    return this.fire(input, new Event('input', { bubbles: true }));
  }

  /** 보이는 글 하나로 단추를 찾아 누른다. */
  async press(scope: string, text: string): Promise<void> {
    const all = [...document.querySelectorAll<HTMLElement>(`${scope} button`)];
    const nth = all.findIndex((b) => (b.textContent ?? '').trim() === text);
    await this.click(`${scope} button`, nth < 0 ? all.length : nth);
  }

  text(selector: string, nth = 0): string {
    return (this.need(selector, nth).textContent ?? '').trim();
  }

  texts(selector: string): string[] {
    return [...document.querySelectorAll(selector)].map((node) => (node.textContent ?? '').trim());
  }

  async wait(ms: number): Promise<void> {
    vi.advanceTimersByTime(ms);
    await calm();
    this.shot();
  }

  body(): unknown {
    return JSON.parse(String(this.seen.sent.slice(-1)[0]?.init.body));
  }
}

/** 진짜 브라우저처럼, 기다리다 그만두면 요청이 끊긴다. */
function stopped(signal?: AbortSignal | null): Promise<never> {
  return new Promise((_, reject) => {
    signal?.addEventListener('abort', () => { reject(new DOMException('그만둠', 'AbortError')); });
  });
}

/** 나중에 답을 주는 요청. 시험이 `send` 를 불러야 답이 간다. */
export function later(data: unknown): { reply: Reply; send: () => Promise<void> } {
  let give: (reply: { status: number; body: unknown }) => void = () => undefined;
  const reply = new Promise<{ status: number; body: unknown }>((resolve) => { give = resolve; });
  return { reply, send: async () => { give({ status: 200, body: { success: true, data } }); await calm(); } };
}

function serve(screen: Screen, replies: Record<string, Reply[]>): void {
  const waiting = new Map(Object.entries(replies).map(([route, list]) => [route, [...list]]));
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    screen.seen.sent.push({ url, init: { ...init, signal: undefined } });
    const list = waiting.get(`${init.method} ${url}`);
    if (!list?.length) throw new Error(`답을 정하지 않은 요청입니다: ${init.method} ${url}`);
    const reply = await Promise.race([list.length > 1 ? list.shift() : list[0], stopped(init.signal)]);
    if (reply === 'cut' || !reply) throw new TypeError('Failed to fetch');
    return {
      status: reply.status,
      json: async () => {
        if (reply.body === undefined) throw new SyntaxError('JSON 이 아님');
        return JSON.parse(JSON.stringify(reply.body)) as unknown;
      },
    };
  });
}

function answerDialogs(screen: Screen, says: unknown[]): void {
  const left = [...says];
  for (const name of ['alert', 'confirm', 'prompt']) {
    vi.stubGlobal(name, (text: string) => {
      screen.seen.asked.push(`${name}: ${text}`);
      return name === 'alert' ? undefined : left.shift();
    });
  }
}

/** 화면이 스크립트를 싣는 일. 한 화면에서 두 번 실을 수도 있다. */
export async function loadScript(side: Side): Promise<void> {
  if (side === 'old') {
    [oldView, oldPicker, oldMain].forEach((text) => { new Function(text)(); });
    return;
  }
  vi.resetModules();
  await import('../../../frontend/production_materials/sheet/main');
}

type Scene = (screen: Screen) => Promise<void>;

async function run(side: Side, stage: Stage, scene: Scene): Promise<Screen> {
  const screen = new Screen(side);
  const bound: [string, EventListenerOrEventListenerObject, boolean | AddEventListenerOptions | undefined][] = [];
  const add = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject, how?: boolean | AddEventListenerOptions) => {
    bound.push([type, listener, how]);
    add(type, listener, how);
  });
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  vi.stubGlobal('Image', function Image() {
    const img = document.createElement('img');
    screen.images.push(img);
    return img;
  });
  serve(screen, { [LIST]: [ok({ materials: materials() })], [SHEETS]: [ok(order())], ...stage.replies });
  answerDialogs(screen, stage.says ?? []);
  document.body.innerHTML = CELLS + modalHtml(side, stage.write ?? true);
  screen.need('#row').addEventListener('click', () => { screen.seen.events.push('줄 링크가 눌림'); });
  try {
    stage.before?.();
    await loadScript(side);
    await scene(screen);
    screen.shot();
  } finally {
    bound.forEach(([type, listener, how]) => { document.removeEventListener(type, listener, how); });
    spy.mockRestore();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    GLOBALS.forEach((name) => { Reflect.deleteProperty(window, name); });
    document.body.innerHTML = '';
  }
  return screen;
}

/** 옛 창과 새 창을 똑같이 눌러 본 것이 모두 같은지 보고, 새 창에서 본 것을 준다. */
export async function sameInBoth(stage: Stage, scene: Scene): Promise<Seen> {
  const before = await run('old', stage, scene);
  const after = await run('new', stage, scene);
  expect(after.seen).toEqual(before.seen);
  return after.seen;
}
