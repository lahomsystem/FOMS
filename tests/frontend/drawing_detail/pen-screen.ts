/** 진짜 템플릿으로 확정 도면 펜 화면을 띄우고, 서버와 생산 펜 엔진을 흉내 낸다. */

import { vi } from 'vitest';
import template from '../../../templates/drawing_detail/workbench_final_pen.html?raw';
import { need, plainHtml } from '../support/screen';
import { calm, hung, runOldFile, same, type Side } from './document';

export type Stroke = Record<string, unknown>;

export const NAMES = ['FomsDrawingFinalPen', 'FomsFinalPenNote', 'FomsPartsZoom', 'FomsPen', 'FomsPenInk', 'FomsPenErase', 'FomsPenWhite',
  'FomsPenTouch', 'FomsFinalPenFix', 'FomsFixSend', 'fomsMutationFetch', 'fomsWriteFetch', 'fomsUiZoom', 'FOMS_MUTATION_TIMEOUT_MS'];
export const URL_7 = '/api/orders/7/final-pen';

const SCRIPTS = ['live', 'erase', 'white', 'ink', 'touch', 'mag', 'mag-fwd', 'native', 'zoom', 'note'];
/** 새 코드는 이것들을 따로 받지 않고 한 파일에 담는다. */
const BUNDLED = ['js-zoom', 'js-note', 'js-fix'];

export const line = (x: number): Stroke => ({ type: 'pen', points: [x, 2, 3, 4], stroke: '#e11d1d', strokeWidth: 5 });
export const sheet = (n: number, more: object = {}): object => (
  { n, key: `k${n}`, url: `/files/${n}.png`, is_image: true, saved: false, pen: false, ...more });
export const reply = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
export const sheetsReply = (...sheets: object[]): Response => reply({ success: true, data: { sheets } });
export const savedReply = (data: object = {}): Response => reply({ success: true, data });

/** 생산 펜의 쓰는 판을 흉내 낸 것. 부른 차례를 모두 적는다. */
class FakeInk {
  strokes: Stroke[] = [];
  values: Record<string, unknown> = { tool: 'pen', color: '#e11d1d', width: 5, eraser: 'normal', wmode: 'brush' };
  isDirty = false;
  isWriting = false;
  picture: () => Promise<Blob | null> = () => Promise.resolve(new Blob(['ink']));
  mounted: () => Promise<boolean> = () => Promise.resolve(true);

  constructor(private log: unknown[], readonly options: { onChange(): void; onLimit(): void; stage: Element; img: Element; text: Element }) {
    log.push(['판을 만든다', options.stage.className, options.img.tagName, options.text.className]);
  }

  /** 한 획을 쓴다. */
  write(...strokes: Stroke[]): void {
    this.strokes.push(...strokes);
    this.isDirty = true;
    this.options.onChange();
  }

  get = (name: string): unknown => this.values[name];
  set = (name: string, value: unknown): void => { this.values[name] = value; this.log.push(['고른다', name, value]); };
  canUndo = (): boolean => this.isDirty && this.strokes.length > 0;
  canRedo = (): boolean => this.isDirty && !this.strokes.length;
  undo = (): void => { this.strokes.pop(); };
  redo = (): void => { this.log.push(['다시 하기']); };
  commitText = (): void => { this.log.push(['글을 얹는다']); };
  dropText = (): void => { this.log.push(['글을 버린다']); };
  objects = (): Stroke[] => [...this.strokes];
  base = (): object => ({ w: 1400, h: 990 });
  dirty = (): boolean => this.isDirty;
  inking = (): boolean => this.isWriting;
  enable = (isOn: boolean): void => { this.log.push(['쓰게 한다', isOn]); };
  fit = (): void => { this.log.push(['판 크기를 맞춘다']); };
  destroy = (): void => { this.log.push(['판을 없앤다']); };
  toPng = (): Promise<Blob | null> => this.picture();
  mount = (strokes: Stroke[], note: object): Promise<boolean> => {
    this.strokes = [...strokes];
    this.log.push(['얹는다', strokes, note]);
    return this.mounted();
  };
}

export type { FakeInk };

type Answer = (init: RequestInit) => Response | Promise<Response>;

export interface PenPage {
  log: unknown[];
  /** 지금 장의 판. */
  ink(): FakeInk;
  /** 이다음에 만들 판이 기록을 얹지 못하게 한다. */
  failNextMount(): void;
  /** 주소마다 답을 정한다. */
  on(route: string, answer: Answer): void;
  /** 받지 못하게 할 스크립트. */
  broken: Set<string>;
  el(selector: string): HTMLElement;
  press(selector: string): Promise<void>;
  /** 펜 단추를 눌러 펜 화면을 연다. */
  open(): Promise<void>;
  /** 지금 모습을 적는다. */
  look(name: string): void;
  /** 다른 화면으로 갔다가 돌아온 것처럼 화면을 갈아 끼우고 시작 파일을 다시 돌린다. */
  swap(): Promise<void>;
}

const NEEDED = '<button type="button" data-handover-pen data-order-id="7"><i>펜으로 확인하고 저장</i></button>';

/** 생산 · 시공 단계의 '공장 진행' 줄에 있는 단추. 두 번째 장을 가리킨다. */
const TO_FIX = '<button type="button" data-handover-pen data-order-id="7" data-pen-key="k2"><i>펜으로 이어서 고치기</i></button>';

function fragment(isFix: boolean): string {
  const box = document.createElement('div');
  box.innerHTML = (isFix ? TO_FIX : NEEDED) + plainHtml(template);
  const host = need(box, '[data-dw-final-pen]');
  host.setAttribute('data-order-id', '7');
  ['parts', 'pen'].forEach((name) => host.setAttribute(`data-css-${name}`, `/css-${name}.css`));
  SCRIPTS.forEach((name) => host.setAttribute(`data-js-${name}`, `/js-${name}.js`));
  // 조건문을 걷어 낸 템플릿에는 고치는 때의 표시가 늘 남는다.
  if (isFix) host.setAttribute('data-js-fix', '/js-fix.js');
  else ['data-pen-fix', 'data-save-text'].forEach((name) => host.removeAttribute(name));
  return box.innerHTML;
}

async function start(side: Side): Promise<void> {
  if (side === '옛') { runOldFile('drawing/foms-drawing-final-pen'); return; }
  vi.resetModules();
  await import('../../../frontend/drawing_detail/cards/final-pen-main');
}

/** 스크립트를 받으면 진짜 파일이나 흉내를 돌린다. 지우개와 화이트는 머리 줄을 고치므로 진짜를 쓴다. */
function serveScripts(page: { log: unknown[]; broken: Set<string> }, makeInk: (options: never) => FakeInk): void {
  const run: Record<string, () => void> = {
    'js-erase': () => runOldFile('production/foms-production-pen-erase'),
    'js-white': () => runOldFile('production/foms-production-pen-white'),
    'js-ink': () => { hung.FomsPenInk = { create: makeInk }; },
    'js-zoom': () => runOldFile('drawing/foms-drawing-final-pen-zoom'),
    'js-note': () => runOldFile('drawing/foms-drawing-final-pen-note'),
    'js-fix': () => runOldFile('drawing/foms-drawing-final-pen-fix'),
  };
  const add = Node.prototype.appendChild;
  // 옛 스크립트는 태그를 붙인 다음에 주소를 적으므로 한 박자 뒤에 읽는다.
  const serve = (node: Node): void => void Promise.resolve().then(() => {
    const address = (node as Element).getAttribute(node instanceof HTMLScriptElement ? 'src' : 'href') ?? '';
    const name = address.replace(/^\/|\.\w+$/g, '');
    // 진짜로 받으러 나가지 않도록 같은 주소를 적은 빈 태그만 남긴다.
    const mark = document.createElement('template');
    mark.setAttribute('data-got', address);
    add.call(document.head, mark);
    if (!BUNDLED.includes(name)) page.log.push(['받는다', address]);
    if (!page.broken.has(name)) run[name]?.();
    node.dispatchEvent(new Event(page.broken.has(name) ? 'error' : 'load'));
  });
  Object.assign(document.head, {
    append: serve,
    appendChild: (node: Node) => { serve(node); return node; },
  });
  const find = document.querySelector.bind(document);
  vi.spyOn(document, 'querySelector').mockImplementation((selector: string) => {
    const got = /^(?:script\[src|link\[href)="(.*)"\]$/.exec(selector);
    return find(got ? `[data-got="${got[1]}"]` : selector);
  });
}

async function readForm(form: FormData): Promise<object> {
  const text = async (name: string): Promise<string> => (form.get(name) as File).text();
  return { fields: [...form.keys()], payload: JSON.parse(await text('payload')) as object, ink: await text('ink') };
}

function serveAnswers(log: unknown[], answers: Map<string, Answer>): void {
  vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
    const route = `${init.method ?? 'GET'} ${url}`;
    // 새 코드의 공용 저장은 같은 저장을 알아보는 열쇠를 하나 더 붙인다. 이 주소의 서버는 읽지 않는다.
    const headers = Object.keys(init.headers ?? {}).filter((name) => name !== 'Idempotency-Key');
    log.push(['보낸다', route, headers, init.credentials, init.cache, init.body instanceof FormData ? await readForm(init.body) : null]);
    const answer = answers.get(route);
    if (!answer) throw new TypeError('Failed to fetch');
    return answer(init);
  });
}

async function openPage(side: Side, hasSender: boolean, isFix: boolean): Promise<PenPage> {
  const log: unknown[] = [];
  const answers = new Map<string, Answer>();
  const inks: FakeInk[] = [];
  const broken = new Set<string>();
  let isMountFailing = false;
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: 1_000_000 });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push(['새로 읽는다']); });
  window.alert = (text?: string) => { log.push(['알림 창', text]); };
  serveAnswers(log, answers);
  const append = FormData.prototype.append;
  vi.spyOn(FormData.prototype, 'append').mockImplementation(function add(this: FormData, ...args: Parameters<FormData['append']>) {
    log.push(['파일로 싣는다', args[0], args[2]]);
    append.apply(this, args);
  } as FormData['append']);
  if (hasSender) runOldFile('foms/foms-write');
  if (isFix) runOldFile('drawing/drawing-fix-send');
  document.body.innerHTML = fragment(isFix);
  serveScripts({ log, broken }, (options) => {
    const ink = new FakeInk(log, options);
    inks.push(ink);
    if (isMountFailing) ink.mounted = () => Promise.resolve(false);
    isMountFailing = false;
    return ink;
  });
  await start(side);
  const el = (selector: string): HTMLElement => need(document, selector);
  const press = async (selector: string): Promise<void> => {
    el(selector).click();
    await calm();
  };
  return {
    log, broken, el, press,
    ink: () => inks[inks.length - 1] as FakeInk,
    failNextMount: () => { isMountFailing = true; },
    on: (route, answer) => { answers.set(route, answer); },
    open: () => press('[data-handover-pen] i'),
    look: (name) => {
      const active = document.activeElement;
      log.push([name, document.documentElement.className, active?.outerHTML, document.body.innerHTML, el('[data-pp-width-range]').getAttribute('value')]);
    },
    swap: async () => {
      document.body.innerHTML = '<main>다른 화면</main>';
      document.body.innerHTML = fragment(isFix);
      await start(side);
    },
  };
}

/** 펜 장면을 옛것과 새것으로 돌리고, 적힌 일을 견준다. 돌려주는 것은 새것이 적은 일이다. */
export function samePen(scene: (page: PenPage) => Promise<void>, { hasSender = true, isFix = false } = {}): Promise<unknown[]> {
  return same(NAMES, async (side) => {
    const page = await openPage(side, hasSender, isFix);
    await scene(page);
    await calm();
    page.look('끝');
    return page.log;
  });
}

/** 적힌 일 가운데 이름이 같은 것만 고른다. */
export function only(log: unknown[], name: string): unknown[] {
  return (log as unknown[][]).filter(([first]) => first === name).map(([, ...rest]) => (rest.length === 1 ? rest[0] : rest));
}
