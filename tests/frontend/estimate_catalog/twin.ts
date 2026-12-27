/** 옛 제품 설정 화면과 새 모듈을 같은 본문 위에 켜고, 같은 일을 시켜 겉으로 보이는 것을 견준다. */
import { readFileSync } from 'node:fs';
import { createContext, runInContext } from 'node:vm';
import { expect, vi } from 'vitest';
import { settle, shape } from '../estimate/twin/page';
import { MISSING_URL, renderSettings, type PageValues } from './template';

const HAPPY_DOM: string = 'happy-dom';
const SCRIPTS = ['product-settings', 'product-missing', 'product-settings-mobile', 'spec-presets-settings'];

export interface Reply {
  status?: number;
  json?: unknown;
  /** JSON 이 아닌 답. */
  text?: string;
}

/** 답이 `'끊김'` 이면 서버에 닿지 못한 것이다. */
export type Answering = (request: string) => Reply | '끊김' | undefined | Promise<Reply>;

export interface Setup extends Partial<PageValues> {
  answer?: Answering;
  confirm?: boolean;
  /** 휴대폰 너비로 연다. */
  phone?: boolean;
}

export interface Side {
  window: any;
  document: Document;
  /** 알림 · 확인 · 요청 · 새로 고침 · 스크롤이 일어난 차례. */
  log: string[];
}

export interface Twin {
  old: Side;
  fresh: Side;
  /** 두 화면에 같은 일을 시키고 견준다. 새 화면에 그사이 일어난 일을 돌려준다. */
  both(act: (side: Side) => void): Promise<string[]>;
  /** 시계를 돌린다. */
  wait(ms: number): Promise<string[]>;
}

function fakes(setup: Setup, side: () => Side) {
  const log = (text: string) => void side().log.push(text);
  const show = (element: Element) => log(`토스트 [${element.className}] ${element.querySelector('.toast-body')!.textContent}`);
  class Toast {
    constructor(readonly element: Element) {}
    show() { show(this.element); }
    static getOrCreateInstance(element: Element) { return new Toast(element); }
  }
  return {
    bootstrap: { Toast },
    confirm: (text: string) => {
      log(`확인 ${text}`);
      return setup.confirm ?? true;
    },
    fetch: async (url: string, init: RequestInit = {}) => {
      const request = `${init.method ?? 'GET'} ${url}`;
      log(`요청 ${request} ${JSON.stringify(init.headers ?? {})} ${init.credentials ?? ''} ${init.body ?? ''}`);
      const reply = await setup.answer?.(request) ?? {};
      if (reply === '끊김') throw new TypeError('Failed to fetch');
      const { status = 200, json = { success: true, message: '저장했습니다.' }, text } = reply;
      return { ok: status < 300, status, statusText: `상태 ${status}`, json: async () => JSON.parse(text ?? JSON.stringify(json)) };
    },
  };
}

/** happy-dom 의 창들은 요소의 바탕을 함께 쓴다. 그래서 스크롤은 요소가 든 문서를 보고 가른다. */
const logs = new WeakMap<Document, string[]>();

function watch(side: Side, setup: Setup): void {
  const { window: page, log } = side;
  page.happyDOM?.setViewport({ width: setup.phone ? 390 : 1400, height: 800 });
  page.sessionStorage.clear();
  logs.set(side.document, log);
  page.location.reload = () => log.push('새로 고침');
  page.Element.prototype.scrollIntoView = function scroll(this: Element, options: unknown) {
    logs.get(this.ownerDocument)!.push(`스크롤 ${this.id} ${JSON.stringify(options)}`);
  };
}

async function openOld(body: string, setup: Setup, admin: boolean): Promise<Side> {
  const { Window } = await import(HAPPY_DOM);
  const page = new Window({
    url: 'https://foms.test/wdcalculator/product-settings',
    settings: { enableJavaScriptEvaluation: true, suppressInsecureJavaScriptEnvironmentWarning: true },
  });
  const side: Side = { window: page, document: page.document, log: [] };
  Object.assign(page, fakes(setup, () => side), { console, setTimeout: (...args: Parameters<typeof setTimeout>) => setTimeout(...args) });
  watch(side, setup);
  page.document.body.innerHTML = body;
  const context = createContext(page);
  for (const name of SCRIPTS) {
    if (name === 'product-missing' && !admin) continue;
    runInContext(readFileSync(`static/js/wdcalculator/${name}.js`, 'utf8').replace(/\r\n/g, '\n'), context, { filename: `${name}.js` });
  }
  page.document.dispatchEvent(new page.Event('DOMContentLoaded'));
  return side;
}

async function openFresh(body: string, setup: Setup): Promise<Side> {
  vi.resetModules();
  const side: Side = { window, document, log: [] };
  for (const [name, value] of Object.entries(fakes(setup, () => side))) vi.stubGlobal(name, value);
  watch(side, setup);
  document.body.innerHTML = body;
  const area = '../../../frontend/estimate_catalog';
  const { startProducts } = await import(`${area}/products.ts`);
  const { startOptions } = await import(`${area}/options.ts`);
  const { startNotes } = await import(`${area}/notes.ts`);
  const { startMissing } = await import(`${area}/missing.ts`);
  const { startSpecPresets } = await import(`${area}/spec-presets.ts`);
  document.body.removeAttribute('class');
  const { startPhone } = await import(`${area}/phone/phone.ts`);
  startProducts();
  startOptions();
  startNotes();
  void startMissing();
  startSpecPresets();
  startPhone();
  return side;
}

/** 옛 화면이 태그에 바로 적던 모양을 새 화면의 클래스 이름으로 바꿔 적는다. */
const RENAMED: [RegExp, string][] = [
  [/\{"tag":"TH","attributes":\["style=width: 60px;"\]/g, '{"tag":"TH","attributes":["class=wdps-col-id"]'],
  [/\{"tag":"TH","attributes":\["style=width: 180px;"\]/g, '{"tag":"TH","attributes":["class=wdps-col-work"]'],
  [/ spec-preset-chip","data-preset-id=([^"]*)","style=padding[^"]*opacity: 0\.5;"/g, ' spec-preset-chip is-deleting","data-preset-id=$1"'],
  [/ spec-preset-chip","data-preset-id=([^"]*)","style=[^"]*"/g, ' spec-preset-chip","data-preset-id=$1"'],
  [/,"style=font-size: ?\.6rem;"/g, ''],
  // happy-dom 은 textContent 에 숫자 0 을 넣으면 빈칸으로 둔다. 브라우저에는 0 이 보인다.
  [/("data-ps-count=\w+"\],"children":)\[\]/g, '$1["0"]'],
  // 비고 표는 늘 보인다. 옛 화면은 보이라는 말을 태그에 한 번 더 적었다.
  [/,"style=display: (block|table); visibility: visible;( opacity: 1;)?"/g, ''],
];

export function look(side: Side): unknown {
  const text = RENAMED.reduce((made, [from, to]) => made.replace(from, to), JSON.stringify(shape(side.document.body)));
  return JSON.parse(text.replace(/"class=([^"]*?) "/g, '"class=$1"'));
}

export async function openTwin(setup: Setup = {}): Promise<Twin> {
  const { products = [], categories = [], notes = [], presets = {}, admin = false } = setup;
  const body = renderSettings({ products, categories, notes, presets, admin });
  const old = await openOld(body, setup, admin);
  const fresh = await openFresh(body, setup);
  let seen = 0;
  const compare = async (): Promise<string[]> => {
    await settle();
    expect(fresh.log).toEqual(old.log);
    expect(look(fresh)).toEqual(look(old));
    const news = fresh.log.slice(seen);
    seen = fresh.log.length;
    return news;
  };
  await compare();
  return {
    old,
    fresh,
    both(act) {
      act(old);
      act(fresh);
      return compare();
    },
    wait(ms) {
      vi.advanceTimersByTime(ms);
      return compare();
    },
  };
}

export function press(side: Side, selector: string): void {
  const target = side.document.querySelector<HTMLElement>(selector);
  if (!target) throw new Error(`${selector} 단추가 없습니다`);
  target.click();
}

/** 칸마다 값을 적고 알린다. */
export function write(side: Side, values: Record<string, string>): void {
  for (const [id, value] of Object.entries(values)) {
    const input = side.document.getElementById(id) as HTMLInputElement;
    input.value = value;
    for (const name of ['input', 'change']) input.dispatchEvent(new side.window.Event(name, { bubbles: true }));
  }
}

export { MISSING_URL };
