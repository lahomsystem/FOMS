/**
 * 옛 포장 스크립트와 새 포장 스크립트를 같은 화면 · 같은 서버 답 · 같은 누르기로 따로 돌리고 견준다.
 * 누를 때마다 누른 바로 뒤와 답이 온 뒤의 화면을 찍고, 그동안 일어난 일을 차례대로 적는다.
 */
import { expect, vi } from 'vitest';
import listScript from '../../../static/js/shipment/foms-packing.js?raw';
import factoryScript from '../../../static/js/shipment/foms-packing-factory.js?raw';
import factoryViewScript from '../../../static/js/shipment/foms-packing-factory-view.js?raw';
import sheet from '../../../templates/packing/sheet.html?raw';
import { need, plainHtml } from '../support/screen';

/** [상태 번호, 본문]. 본문이 글이면 JSON 이 아닌 답이고, 'cut' 은 인터넷이 끊긴 것이다. */
export type Answer = [status: number, body: unknown] | 'cut';
export type Step = () => void | Promise<void>;

export interface Scene {
  answers: Answer[];
  steps: Step[];
  /** 생산 화면의 영어 보기. */
  english?: boolean;
  /** 연결이 끊기면 기기에 모아 두는 공용 저장 함수가 있는 화면. */
  writer?: boolean;
  /** 부트스트랩이 아직 실리지 않은 화면. */
  noBootstrap?: boolean;
  /** 같은 스크립트가 두 번 실린 화면. */
  twice?: boolean;
}

interface Shot {
  html: string;
  fields: unknown[];
  focus: string;
}

export interface Seen {
  /** 듣기 · 보낸 요청 · 창 띄우기 · 문서까지 올라온 이벤트. */
  log: unknown[][];
  /** 누르기마다 [바로 뒤, 답이 온 뒤]. */
  shots: [Shot, Shot][];
  /** 쓰지 않은 답. */
  left: Answer[];
}

const TRIGGERS = `
<a href="#" id="list1" data-foms-packing-trigger data-order-id="101" data-date="2026-05-03"><i>포장</i><span data-foms-packing-badge hidden></span></a>
<button id="list2" data-foms-packing-trigger data-order-id="1 0/2">포장<span data-foms-packing-badge hidden></span></button>
<button id="list3" data-foms-packing-trigger>포장</button>
<a href="#" id="split1" data-foms-pf-trigger data-order-id="101"><i><span data-pf-label>패킹</span></i></a>
<button id="split2" data-foms-pf-trigger data-pf-own data-order-id="1 0/2"><span data-pf-label>패킹</span></button>
<button id="split3" data-foms-pf-trigger>포장</button>
<button id="split4" data-foms-pf-trigger data-order-id="104">포장</button>
<button id="other">다른 단추</button>`;

/** 시험이 시계를 바꾸기 전의 것. 답이 다 올 때까지 기다리는 데 쓴다. */
const realTimeout = setTimeout;

const HEARD = ['click', 'change', 'submit'];

function shoot(): Shot {
  const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, select, button'), (node) => (
    [node.className, node.value, node.checked, node.disabled]));
  return { html: document.body.innerHTML, fields, focus: document.activeElement?.outerHTML.slice(0, 90) ?? '' };
}

function stubPage(scene: Scene, log: unknown[][], answers: Answer[]): void {
  const reply = async (via: string, url: unknown, init: RequestInit): Promise<Response> => {
    log.push([via, url, JSON.parse(JSON.stringify(init))]);
    const answer = answers.shift();
    if (!answer) throw new Error('남은 답이 없습니다');
    if (answer === 'cut') throw new TypeError('Failed to fetch');
    const [status, body] = answer;
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status });
  };
  vi.stubGlobal('fetch', (url: unknown, init: RequestInit) => reply('fetch', url, init));
  if (scene.writer) vi.stubGlobal('fomsWriteFetch', (url: unknown, init: RequestInit) => reply('fomsWriteFetch', url, init));
  if (!scene.noBootstrap) {
    vi.stubGlobal('bootstrap', { Offcanvas: { getOrCreateInstance: (el: Element) => ({ show: () => { log.push(['show', el.id]); } }) } });
  }
  if (scene.english) {
    vi.stubGlobal('FomsProdLang', { on: () => true, raw: (node: Element) => { node.setAttribute('translate', 'no'); return node; } });
  }
  for (const mark of ['__FOMS_PACKING_BOUND', '__FOMS_PF_BOUND', 'FomsPackingFactoryView']) vi.stubGlobal(mark, undefined);
}

/** 문서에 거는 듣기를 적어 두었다가, 돌려준 함수를 부르면 모두 뗀다. 다음 스크립트의 단추가 두 번 눌리지 않게 하려는 것이다. */
function watchListeners(log: unknown[][]): () => void {
  const added: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  const listen = (target: EventTarget, ...args: Parameters<EventTarget['addEventListener']>): void => {
    target.addEventListener(...args);
    added.push([target, args]);
  };
  const reached = (event: Event): void => {
    log.push(['reached', event.type, event.defaultPrevented, (event.target as HTMLInputElement).checked]);
    // 화면을 떠나는 것만 막는다. 체크 칸까지 막으면 체크가 되지 않는다.
    if (event.type === 'submit') event.preventDefault();
  };
  HEARD.forEach((type) => listen(window, type, reached));
  const original = document.addEventListener;
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((...args: unknown[]) => {
    log.push(['listen', args[0], args[2] ?? false]);
    added.push([document, args as never]);
    (original as (...all: unknown[]) => void).apply(document, args);
  });
  return () => {
    spy.mockRestore();
    added.forEach(([target, args]) => target.removeEventListener(...args));
  };
}

/** 목록 창과 공장마다 나눈 창의 스크립트는 화면에 늘 함께 실린다. */
const SCRIPTS: Record<'old' | 'new', (() => unknown)[]> = {
  old: [factoryViewScript, factoryScript, listScript].map((text) => () => new Function(text)()),
  // 빌드는 화면 스크립트를 하나씩 따로 묶는다. 그래서 여기서도 저마다 제 상태를 갖게 새로 불러온다.
  new: [() => import('../../../frontend/packing/factory/main'), () => import('../../../frontend/packing/main')],
};

async function play(kind: 'old' | 'new', scene: Scene): Promise<Seen> {
  const seen: Seen = { log: [], shots: [], left: [] };
  const answers = [...scene.answers];
  document.body.innerHTML = TRIGGERS + plainHtml(sheet);
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  stubPage(scene, seen.log, answers);
  const removeListeners = watchListeners(seen.log);
  try {
    for (const load of scene.twice ? [...SCRIPTS[kind], ...SCRIPTS[kind]] : SCRIPTS[kind]) {
      vi.resetModules();
      await load();
    }
    for (const step of scene.steps) {
      const waited = step();
      const now = shoot();
      await waited;
      for (let turn = 0; turn < 3; turn += 1) await new Promise((resolve) => { realTimeout(resolve, 0); });
      seen.shots.push([now, shoot()]);
    }
  } finally {
    removeListeners();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
  seen.left.push(...answers);
  return seen;
}

/** 옛 화면이 까닭을 `[object Object]` 로 적던 자리. 새 화면은 읽을 수 있는 글을 적으므로 그 글자만 바꿔 놓고 견준다. */
function readable(seen: Seen, reason: string): Seen {
  return JSON.parse(JSON.stringify(seen).split('[object Object]').join(reason)) as Seen;
}

/** 옛것과 새것이 같은지 보고, 새것이 한 일을 돌려준다. 이때 문서에는 새것이 그린 마지막 화면이 남아 있다. */
export async function same(scene: Scene, reason = ''): Promise<Seen> {
  const old = await play('old', scene);
  const now = await play('new', scene);
  if (reason) expect(readable(now, reason)).toEqual(readable(old, reason));
  else expect(now).toEqual(old);
  expect(now.left).toEqual([]);
  expect(now.shots).toHaveLength(scene.steps.length);
  return now;
}

/** 보낸 요청의 [방법, 주소, 본문]. */
export function sentOf(seen: Seen): unknown[] {
  return seen.log.filter(([kind]) => kind === 'fetch' || kind === 'fomsWriteFetch').map(([, url, init]) => {
    const { method, body } = init as RequestInit;
    return [method, url, body ? JSON.parse(body as string) : null];
  });
}

/** 저장할 때 보낸 것. 줄의 주문(order_id)은 어느 저장에나 똑같이 붙으므로 여기서 확인하고 뺀다. */
export function savedBodies(seen: Seen): unknown[] {
  return (sentOf(seen) as [string, string, { order_id?: string }][]).filter(([method]) => method === 'POST').map(([, url, body]) => {
    const { order_id: rowsOf, ...change } = body;
    expect(url).toContain(`/packing/${encodeURIComponent(String(rowsOf))}`);
    return change;
  });
}

// 서버 답

export const ok = (data: unknown): Answer => [200, { success: true, data }];
export const refuse = (error: unknown = '못 합니다', status = 409): Answer => [status, { success: false, error }];

// 직원이 하는 일

export const click = (selector: string): Step => () => { need(document, selector).click(); };
/** 답을 기다리지 않고 잇달아 한다. */
export const together = (...steps: Step[]): Step => () => { steps.forEach((step) => { void step(); }); };
export const wait = (ms: number): Step => async () => { await vi.advanceTimersByTimeAsync(ms); };
export const remove = (selector: string): Step => () => { document.querySelectorAll(selector).forEach((node) => node.remove()); };

export function fill(form: string, values: Record<string, string>): Step {
  return () => {
    for (const [name, value] of Object.entries(values)) need<HTMLInputElement>(document, `${form} [name="${name}"]`).value = value;
  };
}

/** 브라우저가 칸을 검사해 막는 일은 스크립트의 몫이 아니라 건너뛴다. */
export function submit(form: string): Step {
  return () => { need(document, form).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); };
}
