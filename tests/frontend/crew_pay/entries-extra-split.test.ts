/** 추가 금액 나누기 · 고치기 · 빼기 창이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { openExtra } from '../../../frontend/crew_pay/tab/entries/extra';
import { openExtraFix, openExtraRemove } from '../../../frontend/crew_pay/tab/entries/extra-fix';
import type { ExtraTarget } from '../../../frontend/crew_pay/tab/entries/extra-form';
import type { ExtraLine } from '../../../frontend/crew_pay/tab/entries/types';
import type { Person } from '../../../frontend/crew_pay/tab/types';
import { ENTRIES_API, choose, entriesIn, save, windowsSame, write } from './entries-support';
import { fixToday, good } from './support';

const DAY = '2026-11-05';
const PERSON = { worker: '가나다', worker_key: 'key-1', days: [{ day: DAY, extras: [] }] } as unknown as Person;
const TARGET: ExtraTarget = {
  order_id: 501, item_ref: 'r1', item_name: '붙박이장', customer_name: '시험 고객', co_workers: [{ worker: '라마' }, { worker: '바사' }],
};
const SOCKET = { key: 'k1', label: '콘센트', unit_price: 10000, unit: '개', free_amount: false };
const settings = () => good({ version: 1, settings: { price_versions: [{ effective_date: '2026-10-01', extras: [SOCKET], as_items: [] }] } });
const NUMBERS = '.s-ip-in--num';
const VOID = `POST ${ENTRIES_API}/77/void`;

type Act = (root: HTMLElement) => Promise<unknown> | void;

const extra = (values: Partial<ExtraLine> = {}): ExtraLine => ({
  entry_id: 77, order_id: 501, item_ref: 'r1', label: '콘센트', extra_key: 'k1', qty: 4, amount: 13333, reason: '벽 매립', ...values,
});
const SPLIT = { total: 40000, people: 3, alone: false };

fixToday();

describe('넣기', () => {
  const adding = (target: ExtraTarget, act: Act) => windowsSame({
    old: (names, tab) => names.run('openExtra', tab, PERSON, DAY, target),
    now: (tab) => openExtra(tab, PERSON, DAY, target),
  }, () => ({ 'GET /api/installer-pay/settings': settings }), act);

  it('처음에는 나누기가 골라져 있다', async () => {
    const result = await adding(TARGET, (root) => { write(root, '.s-ip-step-in', '4'); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ order_id: 501, item_ref: 'r1', qty: '4', unit_price: 10000, together: 'SPLIT' }]);
  });
  it('이 사람만 넣는다', async () => {
    const result = await adding(TARGET, (root) => { choose(root, 'ONE'); write(root, 'select', 'own'); write(root, NUMBERS, '5000', 1); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ amount: 5000, together: 'ONE' }]);
  });
  it.each([['혼자 한 품목', { ...TARGET, co_workers: [] }], ['품목이 아닌 줄', { ...TARGET, item_ref: null }]] as [string, ExtraTarget][])('%s 은 묻지 않는다', async (_name, target) => {
    expect(entriesIn(await adding(target, save))[0]).not.toHaveProperty('together');
  });
});

describe('고치기', () => {
  const fixing = (line: ExtraLine, target: ExtraTarget, act: Act) => windowsSame({
    old: (names, tab) => names.run('openExtraFix', tab, PERSON, DAY, line, target),
    now: (tab) => openExtraFix(tab, PERSON, DAY, line, target),
  }, () => ({}), act);

  it('고르기 전에는 저장하지 못한다', async () => {
    expect(entriesIn(await fixing(extra({ split: SPLIT }), TARGET, save))).toEqual([]);
  });
  it('이 사람 금액만 고친다', async () => {
    const result = await fixing(extra({ split: SPLIT }), TARGET, (root) => { choose(root, 'ONE'); write(root, NUMBERS, '20,000', 1); return save(root); });
    expect(entriesIn(result)).toEqual([{
      kind: 'EXTRA', work_date: DAY, worker_name: '가나다', reason: '벽 매립', amount: 20000, replaces: 77,
      order_id: 501, item_ref: 'r1', extra_key: 'k1', qty: 4, together: 'ONE',
    }]);
  });
  it('나누기 전 금액을 고쳐 다시 나눈다', async () => {
    const result = await fixing(extra({ split: SPLIT }), TARGET, (root) => { choose(root, 'SPLIT'); write(root, NUMBERS, '60000'); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ amount: 60000, together: 'SPLIT' }]);
  });
  it('한 사람에게만 넣은 옛것도 나눈다', async () => {
    const result = await fixing(extra({ amount: 40000, split: null }), TARGET, (root) => { choose(root, 'SPLIT'); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ amount: 40000, together: 'SPLIT', replaces: 77 }]);
  });
  it('혼자 한 품목은 금액만 묻는다', async () => {
    const result = await fixing(extra({ qty: null, label: '', reason: '' }), {}, (root) => { write(root, NUMBERS, '', 1); return save(root); });
    expect(entriesIn(result)).toEqual([]);
    const saved = await fixing(extra({ qty: null }), {}, save);
    expect(entriesIn(saved)[0]).not.toHaveProperty('together');
    expect(entriesIn(await fixing(extra({ split: { total: null, people: null, alone: true } }), {}, save))).toMatchObject([{ together: 'ONE' }]);
  });
});

describe('빼기', () => {
  const removing = (line: ExtraLine, act: Act) => windowsSame({
    old: (names, tab) => names.run('openExtraRemove', tab, PERSON, DAY, line),
    now: (tab) => openExtraRemove(tab, PERSON, DAY, line),
  }, () => ({ [VOID]: () => good({}) }), act);
  const voided = ({ sent }: Awaited<ReturnType<typeof removing>>) => sent.filter(({ path }) => path.endsWith('/77/void')).map(({ body }) => body);

  it('나누지 않은 것은 까닭만 묻는다', async () => {
    expect(voided(await removing(extra(), (root) => { write(root, 'textarea', '잘못 넣음'); return save(root); }))).toEqual([{ reason: '잘못 넣음' }]);
  });
  it.each([['SPLIT', true], ['ONE', false]] as [string, boolean][])('나눈 것을 뺀다: %s', async (pick, together) => {
    const result = await removing(extra({ split: SPLIT }), (root) => { choose(root, pick); write(root, 'textarea', '잘못 넣음'); return save(root); });
    expect(voided(result)).toEqual([{ reason: '잘못 넣음', together }]);
  });
  it('누구 것인지 고르지 않으면 빼지 못한다', async () => {
    expect(voided(await removing(extra({ split: SPLIT }), (root) => { write(root, 'textarea', '잘못'); return save(root); }))).toEqual([]);
  });
});
