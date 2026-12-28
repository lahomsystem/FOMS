/** 저장 상태 글과 그림 지문을 옛것과 견준다. */
import { expect, test } from 'vitest';
import type * as Status from '../../../frontend/drawing_wizard/save/status';
import type { Sheet } from '../../../frontend/drawing_wizard/core/types';
import { runOldFile } from '../drawing_detail/document';
import { exact, mixer } from './mixed-values';

type Functions = typeof Status;

async function both(act: (status: Functions) => unknown[]): Promise<string[]> {
  Reflect.deleteProperty(window, 'FomsSaveStatus');
  runOldFile('drawing/save-status');
  const old = act(Reflect.get(window, 'FomsSaveStatus') as Functions).map(exact);
  const now = act(await import('../../../frontend/drawing_wizard/save/status')).map(exact);
  expect(now).toEqual(old);
  return now;
}

const NOW = new Date(2026, 2, 11, 9, 5);
const FLAGS = [true, false, undefined];

test('저장 상태 표시는 상태마다 글까지 같다', async () => {
  const roll = mixer(11);
  const states = Array.from({ length: 1500 }, () => roll.build({
    canSave: [true, true, true, false], saving: [false, false, false, true], failed: [false, false, false, true], dirty: [false, false, true], paused: FLAGS,
    savedAt: [NOW, new Date(2026, 2, 11, 14, 30), null], savedAuto: FLAGS, queued: FLAGS, queuedAt: ['2026-03-11 08:07', '2026-03-09 18:00', '', '모름'],
    queuedFresh: FLAGS, now: [NOW], boxKnown: FLAGS, onServer: FLAGS,
  }));
  const seen = await both(({ chip }) => states.map((state) => chip(state)));
  expect(new Set(seen).size).toBeGreaterThan(30);
});

test('넣은 때 · 조사 · 알림 글', async () => {
  const words = ['도면', '시트 1', '시트 2', '시트 10', 'EP', 'SR', 'L', "'문'", '붙박이장 (복사)', '漢', '…', '', null, undefined, 7];
  await both((status) => [
    ...['2026-03-11 08:07', '2026-03-11T08:07:33', '2025-03-11 08:07', '2026-12-03 23:59', '2026-3-1', null].map((at) => status.atText(at, NOW)),
    ...words.flatMap((word) => [status.objJosa(word), status.queuedToast(word), status.queueFailToast(word)]),
    status.allQueuedToast(3, 3, []), status.allQueuedToast(3, 3), status.allQueuedToast(1, 3, ['가', '', '나']),
    status.emptyCopy(0, true), status.emptyCopy(2, true), status.emptyCopy(2, false),
  ]);
});

const text = (more: object): object => ({ id: 't', type: 'text', x: 1, y: 2, w: 80, text: '메모', ...more });
const sheet = (more: object = {}): Sheet => ({ id: 's1', name: '첫째', form: { a: '1', b: '2' }, objects: [text({})], ...more } as unknown as Sheet);
const SHEETS = [
  sheet(), sheet({ form: { b: '2', a: '1' } }), sheet({ objects: [text({ w: 81 })] }), sheet({ objects: [text({ w: 81, autoWidth: false })] }), sheet({ objects: [{ type: 'image', w: 3 }] }),
  sheet({ calc: 1, part: 'x', review: [], bom_row: '1' }), sheet({ name: '둘째' }), sheet({ form: { bom_row: '2', a: '1', b: '2' } }), sheet({ note: '가나다'.repeat(500) }), null, undefined,
];

test('그림 지문은 찍히는 것이 같으면 같다', async () => {
  const seen = await both((status) => {
    status.setCanon(null);
    const plain = SHEETS.map((one) => status.sheetSig(one));
    status.setCanon((one) => ({ name: one.name }));
    const canon = SHEETS.map((one) => status.sheetSig(one));
    status.setCanon(() => { throw new Error('못 바꿈'); });
    const broken = status.sheetSig(sheet());
    status.setCanon(null);
    return [...plain, '|', ...canon, '|', broken, status.sheetSigs([sheet(), null, sheet({ id: '' }), sheet({ id: 's2', name: '다름' })]), status.sheetSigs(null)];
  });
  expect(seen[1]).toBe(seen[0]);
  expect(seen[2]).toBe(seen[0]);
  expect(seen[3]).not.toBe(seen[0]);
  expect(seen[5]).toBe(seen[0]);
  expect(seen[6]).not.toBe(seen[0]);
});

test('전달본의 지문은 이 창에서 넣은 것과 서버가 준 것을 먼저 쓴다', async () => {
  await both((status) => {
    const queued = { a: '지금' };
    const seeded = status.seedQueuedSigs(queued, { a: '옛', b: '불러옴', d: '' }, new Set(['a', 'b', 'c', 'd'])), before = exact(seeded);
    const served = status.applyServerSigs(queued, [{ sheet_id: 'a', sig: 'v2:서버' }, { sheet_id: 'b', sig: 'v1:옛판' }, { sheet_id: 'c', sig: 'v2:' }, { sheet_id: 'e', sig: null }, { sig: 'v2:주인 없음' }, null]);
    return [before, seeded, served, seeded === queued, served === queued, status.seedQueuedSigs(null, { a: '1' }, ['a']), status.seedQueuedSigs(queued, null, ['a']), status.seedQueuedSigs(queued, {}, null), status.applyServerSigs(null, null), status.tagSig('x'), status.tagSig('')];
  });
});
