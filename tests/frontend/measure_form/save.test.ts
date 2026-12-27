/** 저장이 보내는 요청과 안내 글이 옛 양식과 같은지 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { OpenOrder, TopFields } from '../../../frontend/measure_form/model';
import { ask, offer } from '../../../frontend/shell/hub';
import { startSaving } from '../../../frontend/measure_form/leave';
import * as saving from '../../../frontend/measure_form/save';
import { cut, delayed, json, page } from '../support/server';
import { both, wait } from './support/old-form-d';
import type { Reply, Side, Work } from './support/old-form-d';

const NAMES = ['saveNow', 'scheduleAutosave', 'flushPending', 'refreshBaseline', 'syncVersion', 'showConflictBanner',
  'hasUnsavedConflict', 'requestSave', 'requestDraft'];
const READ = 'GET /api/orders/7/structured';
const SAVE = 'PUT /api/orders/7/structured';
const TOP: TopFields = { received_date: '', received_time: '', is_self_measurement: false, is_regional: false, construction_type: '' };
const SERVER_TOP = { received_date: '2026-01-02', is_regional: 1, construction_type: '하우드' };
const saved = (more: object = {}): Reply => () => json({ success: true, mutation_version: 9, ...more });
const latest = saved({ mutation_version: 20, ...SERVER_TOP });
const press = (name: string, ...given: unknown[]) => (side: Side): unknown => side.run(name, ...given);

interface Request { method?: string; headers?: Record<string, string>; body?: string }

/** 보낸 저장을 차례대로 꺼낸다. */
const puts = (seen: unknown[]): Request[] => (seen as [string, string, Request?][])
  .filter(([what, , init]) => what === '요청' && init?.method === 'PUT').map(([, , init]) => init as Request);
const bodyOf = (put?: Request): Record<string, unknown> => JSON.parse(put?.body ?? 'null') as Record<string, unknown>;

async function sameAsOld(work: Partial<Work> & Pick<Work, 'act'>): Promise<unknown[]> {
  const { before, after } = await both(NAMES, saving, { ...work, replies: { [READ]: latest, [SAVE]: saved(), ...work.replies } });
  expect(after).toStrictEqual(before);
  return after;
}

/** 새 양식에서만 켠다. 옛 양식은 읽힐 때 스스로 건다. */
const startOn = (side: Side): void => { if (side.isNew) startSaving(); };
function hide(state: DocumentVisibilityState): void {
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state);
  document.dispatchEvent(new Event('visibilitychange'));
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  // 듣던 것을 떼게 해야 다음 시험의 창 닫기에 함께 저장하지 않는다.
  ask<() => unknown>('measureFormHandOver')?.();
  offer('measureFormHandOver', null);
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(window, 'FomsChangeReason');
  vi.useRealTimers();
});

describe('보내는 값', () => {
  it('주문 문서와 판 번호를 옛것과 글자까지 같게 보낸다', async () => {
    const orders: Partial<OpenOrder>[] = [{}, { mutationVersion: null }, { confidence: 0 }, { schemaVersion: 0 }, { notes: null as never }, { notes: '메모' },
      { amounts: { deposit: '300,000', discount: '-5', freeText: '배송비', freeAmount: '50,000', cashReceipt: '010-0000-0000', balanceNote: '카드' } }];
    for (const order of orders) {
      const [put] = puts(await sameAsOld({ order, act: press('requestSave') }));
      expect(put?.headers?.['If-Match']).toBe(order.mutationVersion === null ? undefined : '3');
      expect(bodyOf(put)).toHaveProperty('structured_data.items');
    }
  });

  it('문서 밖의 칸은 바뀐 것만 보내고, 지방 여부와 시공 구분은 짝으로 보낸다', async () => {
    const extras: string[] = [];
    const regional = { is_regional: true, construction_type: '하우드' };
    for (const base of [{}, regional, { ...regional, construction_type: ' 협력사 ' }]) {
      for (const change of [{}, { received_date: '2026-02-03' }, { received_time: '오전' }, { is_self_measurement: true }, { is_regional: true }, regional,
        { is_regional: false }, { construction_type: '협력사' }, { construction_type: '' }, { construction_type: '하우드' }]) {
        const topBaseline = { ...TOP, ...base };
        const seen = await sameAsOld({ order: { topBaseline, top: { ...topBaseline, ...change } }, act: press('saveNow', { explicit: false }) });
        extras.push(Object.keys(bodyOf(puts(seen)[0])).slice(3).join());
      }
    }
    expect(new Set(extras)).toEqual(new Set(['', 'received_date', 'received_time', 'is_self_measurement', 'is_regional,construction_type']));
  });
});

describe('저장한 뒤', () => {
  it('새 번호로 맞춰 다음 저장에 싣고, 서버가 다듬은 값을 처음 값으로 삼는다', async () => {
    for (const [answer, next] of [[{ mutation_version: 9 }, '9'], [{ mutation_version: 2 }, '3'], [{ mutation_version: '9' }, '20'], [{ mutation_version: null }, '20']] as const) {
      const seen = await sameAsOld({
        order: { top: { ...TOP, received_date: '2026-01-02' } },
        replies: { [SAVE]: saved(answer) },
        act: async (side) => { await side.run('saveNow', { explicit: true }); await wait(); side.run('requestDraft'); },
      });
      expect(puts(seen).map((put) => put.headers?.['If-Match'])).toEqual(['3', next]);
      expect(bodyOf(puts(seen)[0])).toHaveProperty('received_date');
      expect(bodyOf(puts(seen)[1])).not.toHaveProperty('received_date');
    }
  });

  it('번호를 다시 읽지 못하거나 다른 주문을 열었어도 옛것과 같다', async () => {
    for (const reply of [() => cut, () => page(500), () => json(null), () => json({ success: false })] as Reply[]) {
      await sameAsOld({ replies: { [READ]: reply }, act: (side) => { side.run('syncVersion', '7'); } });
    }
    for (const args of [['7'], ['7', true], ['7', true, true]]) {
      await sameAsOld({ order: { mutationVersion: 99 }, act: press('refreshBaseline', ...args) });
      await sameAsOld({ order: { orderId: '8' }, act: press('refreshBaseline', ...args) });
    }
    await sameAsOld({ order: { conflict: true }, act: press('syncVersion', '7') });
    await sameAsOld({ act: press('syncVersion', '8') });
  });

  it('금액이나 일정이 바뀌었으면 직접 저장한 때만 까닭을 묻는다', async () => {
    const ask = { change_reason_required: true, change_set: 'c1' };
    const count = (seen: unknown[]): number => (seen as string[][]).filter(([what]) => what === '까닭').length;
    for (const [answer, name, times] of [[ask, 'requestSave', 1], [ask, 'requestDraft', 0], [ask, 'flushPending', 0],
      [{ ...ask, change_reason_required: 1 }, 'requestSave', 0], [{ ...ask, change_set: '' }, 'requestSave', 0]] as const) {
      expect(count(await sameAsOld({ order: { dirty: true }, replies: { [SAVE]: saved(answer) }, act: press(name) }))).toBe(times);
    }
    const prompt = vi.fn();
    Reflect.set(window, 'FomsChangeReason', { prompt });
    expect(count(await sameAsOld({ replies: { [SAVE]: saved(ask) }, act: press('requestSave') }))).toBe(0);
    expect(prompt.mock.calls).toEqual(Array(2).fill([{ orderId: '7', changeSet: 'c1', mode: 'inline' }]));
  });
});

describe('저장하지 못했을 때', () => {
  it.each<[string, Reply, string]>([
    ['409', () => json({ success: false, message: '번호 다름' }, 409), '충돌 — 저장 중단'],
    ['428', () => json({ success: false }, 428), '충돌 — 저장 중단'],
    ['412', () => json({ success: false }, 412), '저장 실패'],
    ['까닭 있는 거절', () => json({ success: false, message: '전화번호가 없습니다' }, 400), '전화번호가 없습니다'],
    ['빈 답', () => json(null), '저장 실패'],
    ['JSON 이 아닌 답', () => page(502), '네트워크 오류 — 저장 실패'],
    ['인터넷 끊김', () => cut, '네트워크 오류 — 저장 실패'],
  ])('%s 뒤의 글 · 띠 · 다음 저장이 옛것과 같다', async (_name, reply, told) => {
    const answers: unknown[] = [];
    const seen = await sameAsOld({
      order: { dirty: true },
      replies: { [SAVE]: reply },
      act: async (side) => {
        for (const name of ['saveNow', 'scheduleAutosave', 'requestSave', 'flushPending']) {
          answers.push(await side.run(name, { explicit: true }), side.run('hasUnsavedConflict'));
          await wait(2000);
        }
      },
    });
    expect(answers.slice(answers.length / 2)).toEqual(answers.slice(0, answers.length / 2));
    expect(seen).toContainEqual(['안내', told]);
    expect(puts(seen)).toHaveLength(told.startsWith('충돌') ? 1 : 4);
  });

  it('충돌을 알리면 예약해 둔 저장을 없앤다', async () => {
    const seen = await sameAsOld({
      act: async (side) => { side.run('scheduleAutosave'); side.run('showConflictBanner'); await wait(2000); },
    });
    expect(seen.filter((one) => String(one) === '안내,충돌 — 저장 중단')).toHaveLength(1);
  });

  it('고친 것이 있고 충돌했을 때만 저장하지 못한 것이 있다고 한다', async () => {
    const answers: unknown[] = [];
    for (const conflict of [true, false]) {
      for (const dirty of [true, false]) {
        await sameAsOld({ order: { conflict, dirty }, act: (side) => { answers.push(side.run('hasUnsavedConflict')); } });
      }
    }
    expect(answers).toEqual([true, true, false, false, false, false, false, false]);
  });

  it('지방 주문인데 구분이 없으면 직접 저장은 막고 자동 저장은 짝을 빼고 보낸다', async () => {
    const order = { top: { ...TOP, is_regional: true } };
    const blocked = await sameAsOld({ order, act: press('requestSave') });
    expect(puts(blocked)).toHaveLength(0);
    expect(String(blocked[blocked.length - 1])).toContain('construction_type');
    expect(bodyOf(puts(await sameAsOld({ order, act: press('requestDraft') }))[0])).not.toHaveProperty('is_regional');
  });

  it('주문을 열지 않았거나 고칠 수 없는 주문이면 아무것도 보내지 않는다', async () => {
    const all = (side: Side): void => { for (const name of NAMES) if (name !== 'refreshBaseline') side.run(name, '7'); };
    expect(puts(await sameAsOld({ act: (side) => { side.open(null); all(side); } }))).toHaveLength(0);
    expect(puts(await sameAsOld({ order: { structured: {}, dirty: true }, act: all }))).toHaveLength(0);
  });
});

describe('저장하는 동안', () => {
  /** 첫 저장의 답을 붙들어 두고 그사이 할 일을 한다. */
  const during = (between: (side: Side) => void, order: Partial<OpenOrder> = {}): Promise<unknown[]> => {
    let late = delayed();
    let count = 0;
    return sameAsOld({
      order: { dirty: true, ...order },
      replies: { [SAVE]: () => { count += 1; return count === 1 ? late.reply : json({ success: true, mutation_version: 9 + count }); },
        'PUT /api/orders/8/structured': saved(), 'GET /api/orders/8/structured': latest },
      act: async (side) => {
        late = delayed();
        count = 0;
        side.run('requestSave');
        await wait();
        between(side);
        await wait(2000);
        late.send(json({ success: true, mutation_version: 9 }));
        await wait(2000);
      },
    });
  };

  it('또 고치면 끝난 뒤 새 번호로 한 번 더 저장한다', async () => {
    const seen = await during((side) => { side.order.notes = '더 적음'; side.run('scheduleAutosave'); });
    expect(puts(seen).map((put) => [put.headers?.['If-Match'], bodyOf(put).notes])).toEqual([['3', ''], ['9', '더 적음']]);
  });

  it('여러 번 눌러도 이어지는 저장은 한 번이다', async () => {
    const seen = await during((side) => { side.run('requestSave'); side.run('requestDraft'); side.run('requestSave'); });
    expect(puts(seen)).toHaveLength(2);
  });

  it('다른 주문을 열면 늦게 온 답을 새 주문에 쓰지 않는다', async () => {
    for (const busy of [false, true]) {
      const seen = await during((side) => { side.open({ ...structuredClone(side.order), orderId: '8', saving: busy, pendingSave: busy }); });
      expect(puts(seen)).toHaveLength(1);
      expect(seen).not.toContainEqual(['안내', '저장됨']);
    }
  });
});

describe('자동 저장과 떠날 때 저장', () => {
  it('마지막으로 고치고 1.5초 뒤에 한 번 저장한다', async () => {
    const counts: number[] = [];
    const seen = await sameAsOld({
      act: async (side) => {
        side.run('scheduleAutosave');
        await wait(1400);
        side.run('scheduleAutosave');
        await wait(1400);
        counts.push(vi.getTimerCount());
        await wait(200);
        expect(side.order.dirty).toBe(false);
      },
    });
    expect(puts(seen)).toHaveLength(1);
    expect(counts[0]).toBe(counts[1]);
  });

  it('화면이 가려지거나 창을 닫으면 고친 것을 바로 한 번만 보낸다', async () => {
    const ways: [() => void, number][] = [[() => { hide('hidden'); }, 1], [() => { window.dispatchEvent(new Event('pagehide')); }, 1],
      [() => { hide('hidden'); window.dispatchEvent(new Event('pagehide')); }, 1], [() => { hide('visible'); }, 0]];
    for (const [way, times] of ways) {
      for (const dirty of [true, false]) {
        const sent: number[] = [];
        const seen = await sameAsOld({ order: { dirty }, act: async (side) => { startOn(side); way(); await wait(); sent.push(1); } });
        expect(puts(seen)).toHaveLength(dirty ? times : 0);
      }
    }
  });

  it('떠난 뒤에도 못다 한 저장을 창을 닫거나 가릴 때마다 다시 보낸다', async () => {
    const seen = await sameAsOld({
      replies: { [SAVE]: () => cut },
      act: async (side) => {
        startOn(side);
        side.run('scheduleAutosave');
        await wait(2000);
        document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
        await wait();
        window.dispatchEvent(new Event('pagehide'));
        await wait();
        hide('hidden');
        await wait();
      },
    });
    expect(puts(seen)).toHaveLength(3);
  });
});
