/** 옛 계산기 본문 템플릿으로 만든 화면에 옛 스크립트를 통째로 켜고, 새 모듈을 켤 똑같은 화면도 만든다. */

import { readFileSync } from 'node:fs';
import { createContext, runInContext } from 'node:vm';
import { vi } from 'vitest';
import type { Product } from '../../../../frontend/estimate/base/types';
import type { ChoiceCategory } from '../../../../frontend/estimate/state';

// 이름을 값으로 넘긴다. 바로 적으면 happy-dom 이 끌고 오는 Node 의 타입이 화면 코드의 타입과 부딪친다.
const HAPPY_DOM: string = 'happy-dom';
const BODY = 'templates/wdcalculator/partials/wdcalculator_body.html';
const BOOT = 'templates/wdcalculator/partials/wdcalculator_scripts.html';
const CHUNKS = [
  'shared', 'unsaved-exit-guard', 'layout-sync-wiring', 'composition', 'estimate-lifecycle',
  'spec-width-eval', 'primary-form', 'pricing-core', 'category-picker', 'multi-add-picker',
];

/** 시험이 시계를 멈춰 두어도 받은 답은 기다린다. */
const realTimeout = setTimeout;

/** 서버에 보낸 것 하나. */
export interface Sent {
  method: string;
  url: string;
  body: unknown;
}

export interface Answer {
  status?: number;
  json: unknown;
}

export interface PageSetup {
  products?: Product[];
  categories?: ChoiceCategory[];
  notesCategories?: ChoiceCategory[];
  embedded?: boolean;
  /** 주소의 물음표 뒤. 예: `?estimate_id=3` */
  search?: string;
  /** 제품 목록 말고 다른 주소의 답. 없으면 `{ success: true, estimates: [] }` 이다. `status` 를 주면 그 상태로 답한다. */
  answer?: (sent: Sent) => Answer | null | undefined;
  /** 확인 창의 답. 처음 값은 '확인'이다. */
  confirm?: boolean;
  /** 통째 켜지 않고 화면과 옛 전역만 쓴다. */
  still?: boolean;
  /** 본문 뒤에 이어서 켤 스크립트. 예: `['tablet-skin']` */
  after?: string[];
}

export interface Page {
  window: globalThis.Window & typeof globalThis;
  document: Document;
  sent: Sent[];
  /** 알림 창과 확인 창에 뜬 글. 뜬 차례대로 담긴다. */
  said: string[];
}

export type OldPage = Page & { names: Record<string, any> };

/** 본문 템플릿에서 쓰는 만큼만 푼다. 조건은 `iframe 안인지`와 `프리랜서가 아닌지` 둘뿐이다. */
export function renderBody({ embedded = false, categories = [], notesCategories = [] }: PageSetup): string {
  const shown = [true];
  let out = '';
  for (const piece of readFileSync(BODY, 'utf8').replace(/\r\n/g, '\n').replace(/\{#[\s\S]*?#\}/g, '').split(/(\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\})/)) {
    if (piece.startsWith('{% if')) shown.push(shown.every(Boolean) && (piece.includes('embedded') ? embedded : true));
    else if (piece.startsWith('{% else')) shown.push(!shown.pop());
    else if (piece.startsWith('{% endif')) shown.pop();
    else if (piece.startsWith('{%') || !shown.every(Boolean)) continue;
    else if (!piece.startsWith('{{')) out += piece;
    else if (piece.includes('notes_categories')) out += quoted(notesCategories);
    else out += piece.includes('categories') ? quoted(categories) : '#';
  }
  return out;
}

function quoted(value: unknown): string {
  return JSON.stringify(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;');
}

/** 서버와 알림 창을 흉내 내고, 오간 것을 적어 둔다. */
function fakes(setup: PageSetup) {
  const sent: Sent[] = [];
  const said: string[] = [];
  const answer = async (url: unknown, init: RequestInit = {}) => {
    const one: Sent = { method: init.method ?? 'GET', url: String(url), body: init.body ? JSON.parse(String(init.body)) : null };
    sent.push(one);
    const products: Answer | null = one.url.includes('/products') ? { json: { success: true, products: setup.products ?? [] } } : null;
    const { status = 200, json } = setup.answer?.(one) ?? products ?? { json: { success: true, estimates: [] } };
    return new Response(JSON.stringify(json), { status, headers: { 'Content-Type': 'application/json' } });
  };
  return {
    sent,
    said,
    fetch: answer,
    alert: (text: unknown) => void said.push(`알림: ${String(text)}`),
    confirm: (text: unknown) => {
      said.push(`확인: ${String(text)}`);
      return setup.confirm ?? true;
    },
  };
}

/** 옛 화면. 시험의 문서와 따로 된 창에서 돈다. */
export async function openOldPage(setup: PageSetup = {}): Promise<OldPage> {
  const { sent, said, ...browser } = fakes(setup);
  const { Window } = await import(HAPPY_DOM);
  const inner = new Window({
    url: `https://foms.test/wdcalculator${setup.search ?? ''}`,
    width: window.innerWidth,
    height: window.innerHeight,
    settings: { enableJavaScriptEvaluation: true, suppressInsecureJavaScriptEnvironmentWarning: true },
  });
  // 기다리는 일은 시험의 시계를 따라가야 옛것과 새것을 나란히 돌린다.
  const timers = {
    setTimeout: (...args: Parameters<typeof setTimeout>) => setTimeout(...args),
    clearTimeout: (id: number) => clearTimeout(id),
    requestAnimationFrame: (run: FrameRequestCallback) => requestAnimationFrame(run),
    cancelAnimationFrame: (id: number) => cancelAnimationFrame(id),
  };
  Object.assign(inner, browser, timers, {
    console,
    wdCalculatorCategories: setup.categories ?? [],
    wdNotesCategories: setup.notesCategories ?? [],
    notesCategories: setup.notesCategories ?? [],
  });
  inner.document.body.innerHTML = renderBody(setup);
  const context = createContext(inner);
  const run = (code: string, filename: string) => runInContext(code.replace(/\r\n/g, '\n'), context, { filename });
  const runFile = (name: string) => run(readFileSync(`static/js/wdcalculator/${name}.js`, 'utf8'), `${name}.js`);
  CHUNKS.forEach(runFile);
  // 본문 스크립트는 문서를 다 읽은 뒤에 시작한다. 뒤에 실린 태블릿 · 휴대폰 스크립트가 먼저 돈다.
  setup.after?.forEach(runFile);
  if (!setup.still) run(/<script>([\s\S]*)<\/script>/.exec(readFileSync(BOOT, 'utf8'))![1]!, BOOT);
  const page = inner as unknown as Page['window'];
  await settle();
  return { window: page, document: page.document, sent, said, names: inner as unknown as Record<string, any> };
}

/** 앞 시험의 화면이 문서와 창에 달아 둔 것을 떼는 일들. */
const leftovers: (() => void)[] = [];

function remember(target: EventTarget): void {
  const add = target.addEventListener.bind(target);
  target.addEventListener = (...args: Parameters<EventTarget['addEventListener']>) => {
    leftovers.push(() => target.removeEventListener(...args));
    add(...args);
  };
}

/** 새 화면들은 문서 하나를 이어 쓴다. 앞 화면이 듣던 것이 남으면 다음 시험에서 두 번 움직인다. */
function forgetLastPage(): void {
  if (!Object.prototype.hasOwnProperty.call(document, 'addEventListener')) {
    remember(document);
    remember(window);
  }
  leftovers.splice(0).forEach((undo) => undo());
  const { matchMedia, MutationObserver: Watcher } = window;
  vi.stubGlobal('matchMedia', (query: string) => {
    const media = matchMedia.call(window, query);
    remember(media);
    return media;
  });
  vi.stubGlobal('MutationObserver', class extends Watcher {
    constructor(change: MutationCallback) {
      super(change);
      leftovers.push(() => this.disconnect());
    }
  });
}

/** 새 모듈을 켤 화면. 시험의 문서를 같은 본문으로 채운다. 켜는 것은 부르는 쪽이 한다. */
export function openNewPage(setup: PageSetup = {}): Page {
  forgetLastPage();
  const { sent, said, ...browser } = fakes(setup);
  for (const [name, value] of Object.entries(browser)) vi.stubGlobal(name, value);
  window.history.replaceState(null, '', `/wdcalculator${setup.search ?? ''}`);
  for (const { name } of Array.from(document.body.attributes)) document.body.removeAttribute(name);
  document.body.innerHTML = renderBody(setup);
  return { window, document, sent, said };
}

/** 받은 답을 화면에 다 그릴 때까지 기다린다. */
export async function settle(times = 4): Promise<void> {
  for (let i = 0; i < times; i += 1) await new Promise((done) => realTimeout(done, 0));
}

/** 사람이 적은 것처럼 값을 넣고 알린다. */
export function type(page: Page, selector: string, value: string, events = ['input', 'change']): void {
  const field = page.document.querySelector<HTMLInputElement>(selector);
  if (!field) throw new Error(`${selector} 칸이 없습니다`);
  field.value = value;
  for (const name of events) field.dispatchEvent(new (page.window as any).Event(name, { bubbles: true }));
}

export function click(page: Page, selector: string): void {
  const target = page.document.querySelector<HTMLElement>(selector);
  if (!target) throw new Error(`${selector} 단추가 없습니다`);
  target.click();
}

/** 화면 한 조각의 태그 · 속성 · 글자 · 칸 값. 줄바꿈과 속성 차례는 보지 않는다. */
export function shape(root: Element | null): unknown {
  if (!root) return null;
  const attributes = Array.from(root.attributes).map(({ name, value }) => `${name}=${value.trim().replace(/\s+/g, ' ')}`).sort();
  const children = Array.from(root.childNodes).flatMap((node) => {
    if (node.nodeType === 1) return [shape(node as Element)];
    const text = node.nodeType === 3 ? (node.textContent ?? '').replace(/\s+/g, ' ').trim() : '';
    return text ? [text] : [];
  });
  const { value, checked, disabled } = root as HTMLInputElement;
  const field = /^(INPUT|SELECT|TEXTAREA)$/.test(root.tagName) ? { value, checked } : {};
  return { tag: root.tagName, attributes, ...field, ...(disabled ? { disabled } : {}), children };
}
