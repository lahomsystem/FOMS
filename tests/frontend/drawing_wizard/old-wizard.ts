/**
 * 진짜 템플릿으로 마법사 화면을 띄우고, 옛 wizard.js 의 안쪽 함수를 새 코드와 견준다.
 *   const page = await openWizard({ loaded: { state } });  const old = await runOld(page);   // 옛 마법사가 도면까지 불러온다
 *   old.call('clamp', 5, 0, 3);  old.get<number>('current');  old.set('current', 1);           // 안쪽 이름을 그대로 쓴다
 *   await openWizard({ loaded: { state } });  const rules = await import('…/core/rules');      // 새 코드는 화면을 다시 띄운 뒤에 불러온다
 * 시계는 멈춰 있고(`vi.advanceTimersByTime`), 밀린 답은 `answered()`, 요청은 `page.server`, 그린 것은 `page.brush` · `stageJson()` 으로 본다.
 */
import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import type { LoadedWizard, WizardConfig } from '../../../frontend/drawing_wizard/core/types';
import { json, startServer, type Server } from '../support/server';
import { nextTurn } from '../support/turn';
import { giveBrush, type Brush } from './fake-brush';
import { wizardPage } from './page-html';

export const ORDER_ID = 1;
export const API = `/api/orders/${ORDER_ID}/drawing-wizard`;
export const PRESETS_API = '/api/orders/drawing-wizard/presets';
/** 2026년 3월 11일 수요일 낮. */
export const NOW = new Date('2026-03-11T03:00:00Z');

export interface Options {
  ui?: 'v1' | 'v2';
  config?: Partial<WizardConfig>;
  /** 도면을 불러올 때 서버가 주는 답. 적지 않은 칸은 빈 도면이다. */
  loaded?: Partial<LoadedWizard>;
  now?: Date;
}

export interface Page {
  root: HTMLElement;
  server: Server;
  brush: Brush;
  /** 화면이 싣는 도면 스크립트(`js/drawing/…`). */
  scripts: string[];
}

export interface OldWizard {
  /** 안쪽 변수나 함수를 꺼낸다. */
  get<T = unknown>(name: string): T;
  /** 안쪽 변수를 바꾼다. */
  set(name: string, value: unknown): void;
  call<T = unknown>(name: string, ...args: unknown[]): T;
}

interface Inside { get(name: string): unknown; set(name: string, value: unknown): void }
type Globals = Record<string, unknown>;
const globals: Globals = window as Window & Globals;
const INSIDE = '__oldWizardInside';
const END = '})();';
const OPEN_INSIDE = `window.${INSIDE} = { get: function (n) { return eval(n); }, set: function (n, v) { eval(n + ' = v'); } };\n`;

const readStatic = (path: string): string => readFileSync(`static/${path}`, 'utf8');
const runText = (source: string): void => { (new Function(source) as () => void)(); };
let leaving: (() => void)[] = [];

/** 이제부터 거는 듣기를 적어 두었다가 화면을 치울 때 뗀다. */
function rememberListeners(target: Document | Window): void {
  type Listen = (...args: unknown[]) => void;
  const add = target.addEventListener.bind(target) as Listen;
  const remove = target.removeEventListener.bind(target) as Listen;
  vi.spyOn(target as Document, 'addEventListener').mockImplementation((...args: unknown[]) => {
    leaving.push(() => { remove(...args); });
    add(...args);
  });
}

/** 앞서 띄운 화면을 새 탭처럼 치운다. 한 시험에서 여러 번 띄워도 앞의 스크립트가 남지 않는다. */
function clearPage(): void {
  leaving.reverse().forEach((leave) => { leave(); });
  leaving = [];
  (globals.Konva as { stages: { destroy(): void }[] } | undefined)?.stages.slice().forEach((stage) => { stage.destroy(); });
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.resetModules();
  document.body.innerHTML = '';
  window.localStorage.clear();
  window.sessionStorage.clear();
  Object.keys(globals).filter((name) => /^(Foms|__DWS)/.test(name) || name === INSIDE).forEach((name) => { delete globals[name]; });
}

/** 부를 때마다 달라지는 id 를 옛것과 새것이 똑같이 받게 한다. */
function fixRandom(): void {
  let seed = 7;
  vi.spyOn(Math, 'random').mockImplementation(() => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; });
}

function serverFor(loaded: Partial<LoadedWizard>): Server {
  const server = startServer();
  const data: LoadedWizard = {
    order_id: ORDER_ID, customer_name: 'CLAUDE-TEST-손님', state: null, defaults: {}, products: [], measure_photos: [], drew_assignee_en: null,
    can_save: true, drew_default: '', pending_count: 0, factory_by_sheet: {}, logo_options: [], ...loaded,
  };
  server.on(`GET ${API}`, () => json({ success: true, data }));
  server.on(`GET ${API}/pending`, () => json({ success: true, data: { pending: [] } }));
  server.on(`GET ${PRESETS_API}`, () => json({ success: true, data: { presets: [], version: 0 } }));
  return server;
}

/** 스크립트는 아직 싣지 않은 화면을 띄운다. 다시 부르면 앞의 화면을 치우고 새로 띄운다. */
export async function openWizard({ ui = 'v1', config = {}, loaded = {}, now = NOW }: Options = {}): Promise<Page> {
  clearPage();
  onTestFinished(clearPage);
  if (!globals.Konva) runText(readStatic('vendor/konva.min.js'));
  const { brush, leave } = giveBrush();
  leaving.push(leave);
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'requestAnimationFrame', 'cancelAnimationFrame', 'Date'], now });
  fixRandom();
  rememberListeners(document);
  rememberListeners(window);
  const canSave = loaded.can_save ?? true;
  const { html, scripts } = wizardPage({
    wizard_ui: ui, can_save: canSave, wizard_config: { order_id: ORDER_ID, can_save: canSave, ui, ...config },
  });
  document.body.innerHTML = html;
  await Promise.resolve();
  return { root: document.getElementById('dws-root')!, server: serverFor(loaded), brush, scripts };
}

/** 옛 wizard.js 의 감싼 함수가 끝나기 바로 앞에 안쪽을 여는 한 줄을 끼운다. */
function openedWizard(): string {
  const source = readStatic('js/drawing/wizard.js');
  const end = source.lastIndexOf(END);
  if (end < 0 || source.slice(end + END.length).trim()) throw new Error('옛 wizard.js 의 끝을 찾지 못했습니다.');
  return source.slice(0, end) + OPEN_INSIDE + source.slice(end);
}

/**
 * 옛 스크립트를 화면이 싣는 차례대로 돌린다. 보통은 wizard.js 까지만 싣는다.
 * `rest` 를 켜면 그 뒤의 것(v2 화면 · 저장과 발송 등)까지 싣고, `start` 를 끄면 마법사가 화면을 켜지 않아 셈만 볼 수 있다.
 */
export async function runOld(page: Page, { rest = false, start = true } = {}): Promise<OldWizard> {
  const wizardAt = page.scripts.indexOf('js/drawing/wizard.js');
  const waiting = start ? null : vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
  page.scripts.slice(0, rest ? undefined : wizardAt + 1).forEach((path, index) => {
    runText(index === wizardAt ? openedWizard() : readStatic(path));
  });
  waiting?.mockRestore();
  await answered();
  const inside = globals[INSIDE] as Inside;
  return {
    get: <T>(name: string) => inside.get(name) as T,
    set: (name, value) => { inside.set(name, value); },
    call: <T>(name: string, ...args: unknown[]) => (inside.get(name) as (...given: unknown[]) => T)(...args),
  };
}

/** 밀린 답이 모두 돌아오기를 기다린다. 미뤄 둔 일(`setTimeout`)은 하지 않는다. */
export async function answered(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

/** 지금 떠 있는 주석 판에 놓인 것 모두. 옛 화면과 새 화면이 같은지 볼 때 쓴다. */
export function stageJson(): string {
  const stage = (globals.Konva as { stages: { toJSON(): string }[] }).stages.slice(-1)[0];
  if (!stage) throw new Error('주석 판이 아직 없습니다.');
  return stage.toJSON();
}
