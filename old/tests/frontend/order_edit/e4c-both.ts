/** 주문 상세의 첨부와 담당자를 그리던 옛 스크립트와 새 코드를 같은 화면에서 돌려 견주는 도우미. */
import { expect, vi } from 'vitest';
import oldScript from '../../../static/js/orders/order-detail-fragment.js?raw';
import { nextTurn } from '../support/turn';

type Call = (...given: unknown[]) => unknown;

export interface Desk {
  /** window 에 걸린 이름으로 부르고, 돌려준 값이나 난 오류를 적는다. */
  call: (name: string, ...given: unknown[]) => unknown;
  /** 화면을 새것으로 바꾸고 스크립트를 다시 싣는다. */
  swap: (html: string) => void;
  /** 지금 화면과 window 에 걸린 값을 적는다. */
  shot: (name: string) => void;
  /** 기다리던 답을 준다. 몇 번째로 물은 것인지 적는다. */
  reply: (index: number, value: unknown) => Promise<void>;
}

export interface World {
  html?: string;
  /** 다른 스크립트가 window 에 걸어 둔 것. `undefined` 면 없앤다. */
  page?: Record<string, unknown>;
}

const startKeys = new Set(Object.getOwnPropertyNames(window));
const seen: unknown[] = [];
export const note = (...words: unknown[]): void => { seen.push(words); };

const LOOKED = ['__orderDetailLoadGen', '__attachmentsCache', '__attachmentsCacheAt', '__orderDetailImageGroups', '__drawingGatewayImageGroups', '__FOMS_MAIN_ATTACH_STRIP_BOUND'];
/** HTML 글은 브라우저가 읽은 모양으로 적는다. 작은따옴표를 적는 법(&#039; · &#39;)만 다르고 화면은 같다. */
const asDrawn = (value: unknown): unknown => {
  if (typeof value !== 'string' || !value.startsWith('<')) return structuredClone(value);
  const box = document.createElement('template');
  box.innerHTML = value;
  return box.innerHTML;
};
const hung = (name: string): unknown => Reflect.get(window, name);

function clean(): void {
  for (const key of Object.getOwnPropertyNames(window)) if (!startKeys.has(key)) Reflect.deleteProperty(window, key);
  document.body.innerHTML = '';
  seen.length = 0;
}

const escapeHtml = (text: unknown): string =>
  String(text ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#039;');

function hangPage(world: World, waiting: ((value: unknown) => void)[]): void {
  const page: Record<string, unknown> = {
    escapeHtml,
    safeJsonFetch: (url: string, fallback: unknown) => {
      note('요청', url, fallback);
      return new Promise((resolve) => { waiting.push(resolve); });
    },
    GlobalImageViewer: { open: (files: unknown, index: number) => note('크게 엶', files, index) },
    openAttachmentPreviewModal: (...given: unknown[]) => note('하나만 엶', ...given),
    __orderDetailLoadGen: { 7: 1 }, __attachmentsCache: {}, __attachmentsCacheAt: {}, __drawingGatewayImageGroups: {},
    ...world.page,
  };
  // 받아 둔 값은 스크립트가 고치므로 두 쪽에 따로 준다.
  for (const [name, value] of Object.entries(page)) if (value !== undefined) Reflect.set(window, name, name.startsWith('__') ? structuredClone(value) : value);
  vi.spyOn(Date, 'now').mockReturnValue(1_772_670_000_000);
  vi.spyOn(console, 'warn').mockImplementation((...words) => note('warn', ...words.map(String)));
  vi.spyOn(performance, 'mark').mockImplementation((name) => { note('시간 표시', name); return {} as PerformanceMark; });
  vi.spyOn(performance, 'measure').mockImplementation((...given) => { note('시간 재기', ...given); throw new Error('시작한 때가 없다'); });
}

/** 문서에 건 듣기를 적어 두었다가 뗀다. 안 떼면 옛것과 새것이 함께 듣는다. */
function watchListeners(): () => void {
  const bound: Parameters<Document['addEventListener']>[] = [];
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((...given: Parameters<Document['addEventListener']>) => {
    bound.push(given);
    real(...given);
  });
  return () => { for (const [kind, heard, options] of bound) document.removeEventListener(kind, heard, options); };
}

const runOld = (): void => { (0, eval)(oldScript.replace(/\r\n/g, '\n')); };

/** 화면을 갈아 끼워도 처음 돈 묶음을 이어 쓰므로 시작 함수만 다시 부른다. */
async function openNew(): Promise<() => void> {
  vi.resetModules();
  const { startOrderDetailFragment } = await import('../../../frontend/order_edit/autosave/detail');
  return startOrderDetailFragment;
}

async function run(kind: 'old' | 'new', world: World, step: (desk: Desk) => unknown): Promise<unknown[]> {
  clean();
  const waiting: ((value: unknown) => void)[] = [];
  hangPage(world, waiting);
  const unbind = watchListeners();
  document.body.innerHTML = world.html ?? '';
  const before = new Set(Object.getOwnPropertyNames(window));
  const start = kind === 'old' ? runOld : await openNew();
  start();
  const names = Object.getOwnPropertyNames(window).filter((name) => !before.has(name) && name !== 'fomsHub').sort();
  note('걸린 이름', names);
  const desk: Desk = {
    call: (name, ...given) => {
      try {
        const value = (hung(name) as Call)(...given);
        if (!(value instanceof Promise)) note(name, asDrawn(value));
        return value;
      } catch (error) {
        note(name, '오류', String(error));
        return undefined;
      }
    },
    swap: (html) => { document.body.innerHTML = html; start(); },
    shot: (name) => { note(name, document.body.innerHTML, structuredClone(LOOKED.map((key) => [key, hung(key)]))); },
    reply: async (index, value) => {
      waiting[index]?.(value);
      for (let turn = 0; turn < 3; turn += 1) await nextTurn();
    },
  };
  await step(desk);
  desk.shot('끝');
  const told = [...seen];
  unbind();
  vi.restoreAllMocks();
  clean();
  return told;
}

/** 두 쪽을 같은 차례로 돌려 적힌 것이 모두 같은지 본다. 새 코드 쪽에 적힌 것을 돌려준다. */
export async function same(world: World, step: (desk: Desk) => unknown): Promise<unknown[]> {
  const old = await run('old', world, step);
  const fresh = await run('new', world, step);
  expect(fresh).toEqual(old);
  return fresh;
}
