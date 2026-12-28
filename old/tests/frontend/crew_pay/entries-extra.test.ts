/** 추가 금액 창이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { loadCatalog } from '../../../frontend/crew_pay/tab/entries/catalog';
import { openExtra } from '../../../frontend/crew_pay/tab/entries/extra';
import type { ExtraTarget } from '../../../frontend/crew_pay/tab/entries/extra-form';
import type { Person } from '../../../frontend/crew_pay/tab/types';
import { need, press, settled } from '../support/screen';
import { cut, delayed, startServer } from '../support/server';
import type { Reply } from '../support/server';
import { ENTRIES_API, OK, entriesIn, look, save, windowsSame, write } from './entries-support';
import { MONTH_API, bad, fixToday, good, openBoth } from './support';

const SETTINGS = 'GET /api/installer-pay/settings';
const POST = `POST ${ENTRIES_API}`;
const DAY = '2026-11-05';
const COUNT = '.s-ip-step-in';
const NUMBER = 'input:not(.s-ip-step-in)';
const LADDER = { key: 'k1', label: '사다리차', unit_price: 50000, unit: '회', free_amount: false };
const FREE = { key: 'k2', label: '폐기물', unit_price: 0, unit: '', free_amount: true };
const NO_UNIT = { key: 'k3', label: '콘센트', unit_price: 1500.5, unit: '' };
const TARGET: ExtraTarget = { order_id: 501, item_ref: 'r1', item_name: '붙박이장', customer_name: '시험 고객' };

const settingsOf = (versions: unknown): Reply => () => good({ version: 1, settings: { price_versions: versions } });
const usual = settingsOf([{ effective_date: '2026-10-01', extras: [LADDER, FREE, NO_UNIT], as_items: [] }]);
const line = (extra: object) => ({ label: '사다리차', qty: 1, amount: 50000, created_at: '2026-11-27T10:00:00', created_by: '정산 담당', ...extra });
const PERSON = {
  worker: '가나다', worker_key: 'key-1',
  days: [{ day: DAY, extras: [
    line({ order_id: 501, item_ref: 'r1' }), line({ order_id: 501, item_ref: 'r2', label: '폐기물', qty: null }), line({ order_id: 501, item_ref: null, created_by: '' }),
    line({ order_id: 502, label: '', created_at: null }), line({ order_id: null, label: '없어진 항목', qty: 0, amount: 0 }), line({ qty: undefined, amount: '1500' }),
  ] }],
} as unknown as Person;

interface Case { settings?: Reply; reply?: () => Reply; target?: ExtraTarget; person?: Person }
type Act = (root: HTMLElement) => Promise<unknown> | void;

const extraSame = ({ settings = usual, reply, target, person = PERSON }: Case, act: Act) => windowsSame({
  old: (names, tab) => names.run('openExtra', tab, person, DAY, target),
  now: (tab) => openExtra(tab, person, DAY, target),
}, () => ({ [SETTINGS]: settings, ...(reply ? { [POST]: reply() } : {}) }), act);

fixToday();

describe('여는 모습', () => {
  it.each([
    ['그날 전체', undefined], ['품목 줄', TARGET], ['품목 번호가 없는 줄', { order_id: 501 }], ['빈 줄', {}], ['번호가 비었을 때', { order_id: undefined, item_name: '이름만' }],
  ] as [string, ExtraTarget | undefined][])('%s', async (_name, target) => { await extraSame({ target }, () => undefined); });
  it.each([
    ['설정을 못 읽음', () => bad(500, '서버 오류')], ['끊김', () => cut], ['빈 설정', () => good(null)], ['버전 없음', settingsOf([])], ['항목 없음', settingsOf([{ effective_date: '2026-01-01' }])],
  ] as [string, Reply][])('%s', async (_name, settings) => {
    const result = await extraSame({ settings }, async (root) => { write(root, NUMBER, '3000'); return save(root); });
    expect(entriesIn(result)).toEqual([{ kind: 'EXTRA', work_date: DAY, worker_name: '가나다', reason: null, amount: 3000 }]);
  });
  it('그날 자료가 없을 때', async () => {
    for (const person of [{ worker: '가', worker_key: 'k' }, { worker: '가', worker_key: 'k', days: [{ day: DAY }] }]) await extraSame({ person }, () => undefined);
  });
});

describe('저장', () => {
  it('개수로 넣는다. 1 아래로는 줄지 않는다', async () => {
    const result = await extraSame({}, async (root) => {
      const [minus, plus] = root.querySelectorAll<HTMLElement>('.s-ip-step-btn');
      minus?.click();
      const least = look(root);
      for (let turn = 0; turn < 3; turn += 1) plus?.click();
      minus?.click();
      write(root, 'textarea', ' 두 번 옮김 ');
      return [least, await save(root)];
    });
    expect(entriesIn(result)).toEqual([{ kind: 'EXTRA', work_date: DAY, worker_name: '가나다', reason: '두 번 옮김', extra_key: 'k1', qty: '3', unit_price: 50000 }]);
  });
  it.each(['', '0', '-2', '1.5', '2.255', '1,200', '많이', ' 3 '])('개수 칸이 "%s" 일 때', async (text) => { await extraSame({}, async (root) => {
    write(root, COUNT, text);
    const seen = await save(root);
    root.querySelectorAll<HTMLElement>('.s-ip-step-btn')[1]?.click();
    return seen;
  }); });
  it.each(['', '0', '-500', '12,000', '1.5', '많이'])('금액 칸이 "%s" 일 때', async (text) => {
    for (const item of ['1', 'own']) await extraSame({}, (root) => { write(root, 'select', item); write(root, NUMBER, text); return save(root); });
  });
  it('0 원과 빈 금액', async () => {
    const withAmount = (text: string) => extraSame({}, (root) => { write(root, 'select', '1'); write(root, NUMBER, text); return save(root); });
    expect(entriesIn(await withAmount('0'))).toMatchObject([{ extra_key: 'k2', amount: 0 }]);
    const empty = await withAmount('');
    expect([entriesIn(empty), empty.text]).toEqual([[], '금액을 0 이상의 숫자로 적어 주세요.']);
  });
  it('단위가 없는 항목도 센다', async () => { await extraSame({}, (root) => { write(root, 'select', '2'); write(root, COUNT, '3'); return save(root); }); });
  it('줄에서 열면 주문과 품목을 함께 보낸다', async () => {
    expect(entriesIn(await extraSame({ target: TARGET }, save))).toMatchObject([{ order_id: 501, item_ref: 'r1' }]);
    const moved = await extraSame({ target: TARGET }, (root) => { write(root, NUMBER, '502', 1); return save(root); });
    expect(entriesIn(moved)[0]).toMatchObject({ order_id: 502 });
    expect(entriesIn(moved)[0]).not.toHaveProperty('item_ref');
  });
  it.each(['', '0', '-1', '번호', '7.5', '1,234', '700'])('주문 번호 칸이 "%s" 일 때', async (text) => { await extraSame({}, (root) => { write(root, NUMBER, text, 1); return save(root); }); });
});

describe('서버의 답', () => {
  it.each([400, 403, 500])('%s 이면 까닭을 보이고 칸을 둔다', async (status) => {
    for (const text of ['넣을 수 없습니다.', null]) await extraSame({ reply: () => () => bad(status, text) }, save);
  });
  it('끊김', async () => { await extraSame({ reply: () => () => cut }, save); });
  it('409 이면 달을 새로 읽고 알린다', async () => {
    const result = await extraSame({ reply: () => () => bad(409, '같은 값') }, save);
    expect(result.text).toBe('이미 넣었습니다. 화면을 새로 읽었습니다.');
    expect(result.sent.filter(({ path }) => path === MONTH_API)).toHaveLength(1);
  });
  it('답이 늦을 때 겹쳐 눌러도 한 번만 보낸다', async () => {
    const waiting: ReturnType<typeof delayed>[] = [];
    const reply = (): Reply => { const late = delayed(); waiting.push(late); return () => late.reply; };
    const result = await extraSame({ reply }, async (root) => {
      await press(root, OK);
      need(root, OK).click();
      write(root, COUNT, '9');
      const during = look(root);
      waiting[waiting.length - 1]?.send(good({ id: 1 }));
      await settled();
      return during;
    });
    expect(entriesIn(result)).toHaveLength(1);
  });
});

it('그날 쓰는 단가표를 고른다', async () => {
  const { old, now } = await openBoth();
  const version = (effective_date: string, label: string) => ({ effective_date, extras: [{ label }], as_items: [{ label }] });
  const versions = [version('2026-05-01', '나'), version('2026-01-01', '가'), version('2026-05-01', '다'), version('2026-12-01', '라')];
  startServer().on(SETTINGS, settingsOf(versions));
  for (const day of ['2025-12-31', '2026-01-01', '2026-04-30', '2026-05-01', '2026-11-30', '2026-12-01']) {
    expect(await loadCatalog(now.tab, day), day).toEqual(await old.names.run('loadCatalog', old.tab, day));
  }
});
