// @vitest-environment happy-dom
/** 견적서 그림 뜨기와 낱말 도우미를 옛 스크립트와 새 코드에서 똑같이 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldScript from '../../../static/js/orders/estimate-preview.js?raw';

type Api = Record<string, (...args: never[]) => unknown>;
type Kind = 'old' | 'new';
type Log = unknown[];

const NAMES = ['getOrderId', 'isErpEnabled', 'ensureEstimatePreviewModalZoomReset', 'getEstimatePreviewState',
  'makeCellInput', 'withEstimateExportMode', 'waitForEstimateImages', 'waitForPreviewImageReady',
  'captureEstimateDataUrl', 'ensureHtml2canvas'];
const page = window as unknown as Record<string, unknown>;
const PAGE_NAMES = ['ORDER_ID', 'ERP_ORDER_ENABLED', '__erpLastStructuredData', 'html2canvas', 'fomsH2cOptions',
  'setEstimateTableExportMode', 'fomsBindAttachmentPreviewModalZoomReset'];
const imageProto = HTMLImageElement.prototype as unknown as Record<string, unknown>;
const decodeBefore = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'decode');

async function load(kind: Kind): Promise<Api> {
  if (kind === 'old') {
    const source = oldScript.replace(/\r\n/g, '\n');
    const body = source.slice(source.indexOf("'use strict';"), source.indexOf("    if (document.readyState === 'loading')"));
    const picks = NAMES.map((name) => `${name}: _${name}`).join(', ');
    return new Function(`${body}\nreturn { ${picks} };`)() as Api;
  }
  vi.resetModules();
  const words = await import('../../../frontend/order_edit/estimate/words');
  const capture = await import('../../../frontend/order_edit/estimate/capture');
  const loader = await import('../../../frontend/order_edit/estimate/html2canvas');
  // 파일 안에서만 쓰는 함수는 그림 뜨기를 거쳐서 견준다.
  return { ...words, ...capture, ...loader } as unknown as Api;
}

function clean() {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  PAGE_NAMES.forEach((name) => { delete page[name]; });
  if (decodeBefore) Object.defineProperty(HTMLImageElement.prototype, 'decode', decodeBefore);
  else delete imageProto.decode;
  document.body.innerHTML = '';
  document.head.innerHTML = '';
}
afterEach(clean);

/** 같은 장면을 두 쪽에서 돌려 남긴 기록이 같은지 보고, 새 쪽 기록을 돌려준다. */
async function both(scene: (load: () => Promise<Api>, log: Log) => unknown): Promise<Log> {
  const logs: Log[] = [];
  for (const kind of ['old', 'new'] as const) {
    clean();
    const log: Log = [];
    await scene(() => load(kind), log);
    logs.push(log);
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1]!;
}

const call = (api: Api, name: string, ...args: unknown[]) => (api[name] as (...a: unknown[]) => unknown)(...args);

describe('낱말 도우미', () => {
  it('주문 번호와 ERP 사용 여부', async () => {
    for (const [id, enabled] of [[7, true], [0, false]] as const) {
      const log = await both(async (get, seen) => {
        page.ORDER_ID = id;
        page.ERP_ORDER_ENABLED = enabled;
        const api = await get();
        seen.push(call(api, 'getOrderId'), call(api, 'isErpEnabled'));
      });
      expect(log).toEqual([id, enabled]);
    }
  });

  it('확대 되돌리기는 창과 함수가 다 있을 때만 묶는다', async () => {
    const log = await both(async (get, seen) => {
      const api = await get();
      const bind = (modal: HTMLElement, body: string, options: object) => seen.push([modal.id, body, options]);
      page.fomsBindAttachmentPreviewModalZoomReset = bind;
      call(api, 'ensureEstimatePreviewModalZoomReset');
      document.body.innerHTML = '<div id="erpEstimatePreviewModal"></div>';
      call(api, 'ensureEstimatePreviewModalZoomReset');
      delete page.fomsBindAttachmentPreviewModalZoomReset;
      call(api, 'ensureEstimatePreviewModalZoomReset');
    });
    expect(log).toEqual([['erpEstimatePreviewModal', 'erp-estimate-preview-body', {}]]);
  });

  it('견적서 상태 칸', async () => {
    const starts = [undefined, 'x', { estimate_preview: [1] }, { estimate_preview: 'a' }, { estimate_preview: { a: 1 }, b: 2 }];
    for (const start of starts) {
      await both(async (get, seen) => {
        page.__erpLastStructuredData = structuredClone(start);
        const api = await get();
        const state = call(api, 'getEstimatePreviewState') as object;
        const saved = page.__erpLastStructuredData as { estimate_preview?: unknown };
        seen.push(structuredClone(saved), state === saved.estimate_preview);
      });
    }
  });

  it('손으로 적는 칸', async () => {
    await both(async (get, seen) => {
      const api = await get();
      for (const multiline of [true, false]) {
        const el = call(api, 'makeCellInput', { id: 'r1', spec: '가나' }, 'spec', multiline) as HTMLInputElement;
        seen.push(el.outerHTML, el.value, el.type, el.getAttribute('rows'));
        seen.push((call(api, 'makeCellInput', { id: 'r2' }, 'color', multiline) as HTMLInputElement).value);
      }
    });
  });
});

interface Setup {
  images?: string;
  noDecode?: boolean;
  exportMode?: boolean;
  adjust?: boolean;
  ios?: boolean;
  preferBlobUrl?: boolean;
}

/** 그림 뜨기 한 번. 라이브러리는 이미 실려 있다. */
async function shoot(get: () => Promise<Api>, log: Log, setup: Setup, waitMs: number) {
  vi.useFakeTimers();
  if (setup.ios) vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('iPhone');
  document.body.innerHTML = '<div id="est-document"><table id="erp-estimate-items-table"></table>'
    + `${setup.images ?? ''}</div><img id="outside" loading="lazy">`;
  vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockImplementation(function (this: HTMLImageElement) {
    return !this.hasAttribute('data-wait');
  });
  if (setup.noDecode) Object.defineProperty(HTMLImageElement.prototype, 'decode', { configurable: true, writable: true, value: undefined });
  else {
    Object.defineProperty(HTMLImageElement.prototype, 'decode', {
      configurable: true,
      writable: true,
      value(this: HTMLImageElement) {
        const how = this.getAttribute('data-wait');
        if (how === 'ok') return Promise.resolve();
        if (how === 'fail') return Promise.reject(new Error('no'));
        return new Promise(() => {});
      },
    });
  }
  const table = document.getElementById('erp-estimate-items-table')!;
  if (setup.exportMode) page.setEstimateTableExportMode = (on: boolean) => log.push(['mode', on]);
  if (setup.adjust) page.fomsH2cOptions = (options: object) => ({ ...options, scale: 1 });
  page.html2canvas = (el: HTMLElement, options: object) => {
    log.push(['shot', el.outerHTML, options, table.className, document.getElementById('outside')!.getAttribute('loading')]);
    return Promise.resolve({ width: 1, height: 1, toDataURL: () => 'data:image/png;base64,AA',
      toBlob: (done: (blob: Blob) => void) => done(new Blob(['a'])) });
  };
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:one');
  vi.spyOn(console, 'error').mockImplementation((...args) => log.push(['error', String(args[1])]));
  const api = await get();
  let done = false;
  const run = (call(api, 'captureEstimateDataUrl', { preferBlobUrl: setup.preferBlobUrl }) as Promise<string>)
    .then((url) => { done = true; log.push(['url', url]); });
  await vi.advanceTimersByTimeAsync(0);
  log.push(['early', done]);
  // 옛 브라우저 길은 onload · onerror 를 기다린다.
  document.querySelectorAll<HTMLImageElement>('.erp-est-export-clone img').forEach((img) => {
    const how = img.getAttribute('data-wait');
    if (how === 'ok') img.onload?.(new Event('load'));
    if (how === 'fail') img.onerror?.(new Event('error') as unknown as string);
  });
  await vi.advanceTimersByTimeAsync(waitMs);
  log.push(['after', done, table.className, document.querySelectorAll('.erp-est-export-clone').length,
    document.getElementById('outside')!.getAttribute('loading'), vi.getTimerCount()]);
  await vi.advanceTimersByTimeAsync(20000);
  await run;
}

const WAITS = '<img data-wait="ok"><img data-wait="fail"><img>';

describe('그림 뜨기', () => {
  it('내보내기 모양 · 설정 고치기 · 아이폰', async () => {
    for (const setup of [{}, { exportMode: true, adjust: true, ios: true, preferBlobUrl: true }]) {
      const log = await both((get, seen) => shoot(get, seen, setup, 0));
      expect(JSON.stringify(log)).toContain('shot');
    }
  });

  it('그림을 기다린다', async () => {
    for (const noDecode of [false, true]) {
      await both((get, seen) => shoot(get, seen, { noDecode, images: WAITS }, 0));
      await both((get, seen) => shoot(get, seen, { noDecode, images: '<img data-wait="hang">' }, 3999));
      await both((get, seen) => shoot(get, seen, { noDecode, images: '<img data-wait="hang">' }, 4000));
    }
  });

  it('견적서가 없으면 빈 글', async () => {
    const log = await both(async (get, seen) => {
      const api = await get();
      seen.push(await call(api, 'captureEstimateDataUrl'));
    });
    expect(log).toEqual(['']);
  });
});

describe('라이브러리 싣기', () => {
  it('실었을 때 · 실패 · 늦음 · 다시 부르기', async () => {
    for (const how of ['ok', 'empty', 'error', 'late'] as const) {
      await both(async (get, seen) => {
        vi.useFakeTimers();
        const scripts: HTMLScriptElement[] = [];
        vi.spyOn(document.head, 'appendChild').mockImplementation(<T extends Node>(node: T) => {
          scripts.push(node as unknown as HTMLScriptElement);
          return node;
        });
        const api = await get();
        const ensure = () => (call(api, 'ensureHtml2canvas') as Promise<void>)
          .then(() => seen.push('loaded'), (err: Error) => seen.push(err.message));
        const first = ensure();
        const second = ensure();
        const s = scripts[0]!;
        seen.push(scripts.length, s.src, s.integrity, s.crossOrigin, s.async);
        if (how === 'ok') page.html2canvas = () => null;
        if (how === 'ok' || how === 'empty') s.onload?.(new Event('load'));
        if (how === 'error') s.onerror?.(new Event('error'));
        await vi.advanceTimersByTimeAsync(9999);
        seen.push(seen.length);
        await vi.advanceTimersByTimeAsync(1);
        await Promise.all([first, second]);
        seen.push(vi.getTimerCount());
        const third = ensure();
        seen.push(scripts.length);
        await vi.advanceTimersByTimeAsync(10000);
        await third;
      });
    }
  });
});

describe('미리보기 그림 기다리기', () => {
  it('열림 · 깨짐 · 늦음 · 이미 열림', async () => {
    const cases = [['load', 10], ['load', 0], ['error', 10], ['late', 10], ['done', 10], ['done', 0]] as const;
    for (const [how, width] of cases) {
      await both(async (get, seen) => {
        vi.useFakeTimers();
        const img = document.createElement('img');
        vi.spyOn(img, 'complete', 'get').mockReturnValue(how === 'done');
        vi.spyOn(img, 'naturalWidth', 'get').mockReturnValue(width);
        const removed = vi.spyOn(img, 'removeEventListener');
        const api = await get();
        let done = false;
        const run = (call(api, 'waitForPreviewImageReady', img, 'data:x') as Promise<boolean>)
          .then((ok) => { done = true; seen.push(ok); });
        if (how === 'load' || how === 'error') img.dispatchEvent(new Event(how));
        await vi.advanceTimersByTimeAsync(3999);
        seen.push(done, img.getAttribute('src'));
        await vi.advanceTimersByTimeAsync(1);
        await run;
        seen.push(removed.mock.calls.map((args) => args[0]), vi.getTimerCount());
        seen.push(await call(api, 'waitForPreviewImageReady', null, 'a'), await call(api, 'waitForPreviewImageReady', img, ''));
      });
    }
  });
});
