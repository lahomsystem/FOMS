/** 긴급 알림의 소켓을 여는 때와 값이 옛것과 같은지 본다. */

import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const OLD = readFileSync('static/js/measurement/map-urgent-bridge.js', 'utf8').replace(/\r\n/g, '\n');
const STEP = 700;

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

async function startNew(leaving = new AbortController()): Promise<void> {
  vi.resetModules();
  const { startUrgentAlerts } = await import('../../../frontend/site_map/urgent-bridge');
  startUrgentAlerts(leaving.signal);
}

const startOld = (): void => {
  vi.stubGlobal('__mapUrgentSocket', undefined);
  (0, eval)(OLD);
};

interface Tools { ready: number; debug?: boolean; broken?: boolean }

/** 도구가 `ready` 번째 기다림 뒤에 실린다. 열네 번 기다리며 한 일을 순서대로 적는다. */
async function outcome(start: () => void | Promise<void>, { ready, debug, broken }: Tools): Promise<unknown[]> {
  const log: unknown[] = [];
  const socket = { on: (event: string, listener: () => void) => { log.push(['듣기', event]); listener(); }, disconnect: () => { log.push('끊기'); } };
  const arrive = (): void => {
    vi.stubGlobal('io', (options: unknown) => { log.push(['열기', options]); if (broken) throw new Error('못 엶'); return socket; });
    vi.stubGlobal('FOMSUrgentAlert', { bindSocket: (one: unknown) => { log.push(['잇기', one === socket]); } });
  };
  vi.stubGlobal('io', undefined);
  vi.stubGlobal('FOMSUrgentAlert', undefined);
  vi.stubGlobal('FOMS_DEBUG', debug);
  vi.spyOn(console, 'warn').mockImplementation((text: string) => { log.push(text); });
  vi.spyOn(console, 'log').mockImplementation((text: string) => { log.push(text); });
  if (ready === 0) arrive();
  await start();
  for (let step = 1; step <= 14; step++) {
    if (step === ready) arrive();
    vi.advanceTimersByTime(STEP);
    log.push(step);
  }
  return log.filter((line, at) => typeof line !== 'number' || typeof log[at - 1] !== 'number');
}

it.each<[string, Tools, number]>([
  ['이미 실림', { ready: 0 }, 2],
  ['조금 늦게 실림', { ready: 3 }, 2],
  ['마지막에 겨우 실림', { ready: 11 }, 2],
  ['너무 늦게 실림', { ready: 12 }, 0],
  ['끝내 안 실림', { ready: 99, debug: true }, 1],
  ['개발용 기록을 켬', { ready: 0, debug: true }, 4],
  ['소켓을 못 엶', { ready: 0, broken: true }, 2],
])('소켓을 여는 때와 값이 같다: %s', async (_, tools, lines) => {
  const old = await outcome(startOld, tools);
  const fresh = await outcome(startNew, tools);
  expect(fresh).toEqual(old);
  expect(fresh.filter((line) => typeof line !== 'number')).toHaveLength(lines);
});

it('떠나면 소켓을 끊고 더 기다리지 않는다', async () => {
  const leaving = new AbortController();
  const log = await outcome(async () => { await startNew(leaving); leaving.abort(); }, { ready: 0 });
  expect(log).toContain('끊기');
  const gone = new AbortController();
  const waiting = await outcome(async () => { await startNew(gone); gone.abort(); }, { ready: 2 });
  expect(waiting.filter((line) => typeof line !== 'number')).toEqual([]);
});
