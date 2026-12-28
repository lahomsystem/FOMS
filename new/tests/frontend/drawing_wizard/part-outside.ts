/** 그림 종류 AI 가 바깥에서 받는 실행기 · 모델 · 분류기를 흉내 낸다. */

import { vi } from 'vitest';
import { hung } from '../drawing_detail/document';
import { dice, LABELS } from './part-kit';

export const NAMED = LABELS.slice(0, 9);
const FEATURE = 3; // 흉내 낸 모델이 내놓는 한 줄의 길이

export interface Outside {
  /** 브라우저가 모델을 담아 두는 곳. 'none' 이면 그런 곳이 없는 브라우저다. */
  shelf?: 'empty' | 'full' | 'broken' | 'none';
  model?: number;
  head?: unknown;
  runtime?: 'ready' | 'loads' | 'fails';
}

export const HEAD = { version: 'h7', threshold: 0.4, labels: NAMED, b: NAMED.map((_, n) => n / 20),
  W: NAMED.map((_, n) => Array.from({ length: FEATURE * 2 }, (__, k) => Math.sin(n * 7 + k) * 2)) };

/** 바깥 것을 흉내 내고, 부른 차례를 적는다. */
export function outside(log: unknown[], { shelf = 'empty', model = 200, head = HEAD, runtime = 'ready' }: Outside = {}): void {
  const roll = dice(21);
  const ort = {
    env: { wasm: { wasmPaths: '', numThreads: 0 } },
    InferenceSession: {
      create: async (bytes: ArrayBuffer, options: object) => {
        log.push(['모델을 연다', bytes.byteLength, options, { ...ort.env.wasm }]);
        return { inputNames: ['pixel_values'], run: async (feeds: Record<string, { data: Float32Array }>) => {
          log.push(['돌린다', Object.entries(feeds).map(([name, one]) => [name, { ...one, data: [...one.data.slice(0, 40)] }])]);
          return { last_hidden_state: { dims: [1, 4, FEATURE], data: Float32Array.from({ length: 4 * FEATURE }, () => roll.next() - 0.5) } };
        } };
      },
    },
    Tensor: class { constructor(readonly type: string, readonly data: Float32Array, readonly dims: number[]) {} },
  };
  if (runtime === 'ready') hung.ort = ort;
  vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
    const script = node as unknown as HTMLScriptElement;
    log.push(['스크립트를 받는다', script.src, script.async, script.crossOrigin]);
    queueMicrotask(() => {
      if (runtime === 'fails') { script.onerror?.(new Event('error')); return; }
      hung.ort = ort;
      script.onload?.(new Event('load'));
    });
    return node;
  });
  vi.stubGlobal('fetch', async (url: string, options: object) => {
    log.push(['받는다', url, options]);
    return url.includes('huggingface') ? new Response(new Uint8Array(5), { status: model })
      : new Response(JSON.stringify(head), { status: head === null ? 500 : 200 });
  });
  const box = {
    match: async (url: string) => { log.push(['찾는다', url]); return shelf === 'full' ? new Response(new Uint8Array(9)) : undefined; },
    put: async (url: string) => { log.push(['담는다', url]); if (shelf === 'broken') throw new Error('자리가 없다'); },
  };
  vi.stubGlobal('caches', shelf === 'none' ? undefined : { open: async (name: string) => { log.push(['연다', name]); return box; } });
  vi.spyOn(console, 'warn').mockImplementation((...said) => { log.push(['알린다', ...said.map(String)]); });
}
