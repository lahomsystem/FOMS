/** 검수 메모의 규칙 · 기록과 메모 카드를 옛것과 견준다. */
import { expect, test, vi } from 'vitest';
import type * as Compare from '../../../frontend/drawing_wizard/bom/compare';
import type { ReviewGroup } from '../../../frontend/drawing_wizard/review/card';
import type * as Card from '../../../frontend/drawing_wizard/review/card';
import type * as Memo from '../../../frontend/drawing_wizard/review/memo';
import type { ImageObject, Sheet } from '../../../frontend/drawing_wizard/core/types';
import { runOldFile } from '../drawing_detail/document';
import { html, sameFrame } from './frame-kit';
import { exact, mixer } from './mixed-values';

type Rules = typeof Memo;
type Bom = Pick<typeof Compare, 'parseBom' | 'compare'>;

async function both(act: (memo: Rules, bom: Bom) => unknown[]): Promise<string[]> {
  ['FomsReviewMemo', 'FomsBomCalc'].forEach((name) => { Reflect.deleteProperty(window, name); });
  runOldFile('drawing/bom-calc');
  runOldFile('drawing/review-memo');
  const old = act(Reflect.get(window, 'FomsReviewMemo') as Rules, Reflect.get(window, 'FomsBomCalc') as Bom).map(exact);
  const now = act(await import('../../../frontend/drawing_wizard/review/memo'), await import('../../../frontend/drawing_wizard/bom/compare')).map(exact);
  expect(now).toEqual(old);
  return now;
}

const roll = mixer(31);
let made = 0;
const picture = (): object => ({
  id: `그림${made += 1}`, type: 'image', x: roll.pick([0, 37, 38, 100]), y: roll.pick([37, 38, 100]), h: roll.pick([200, 902, 903]), natural_h: 900,
  ...roll.build({ w: [0, 300, 1342, 1343], natural_w: [0, 600, 3000], key: ['a', 'b', ''], part: [{ label: '미분류' }, { label: '사진' }, { label: '그림 아님' }, { label: '정면·내부' }] }),
});
const words = (): object => ({ id: `글${made += 1}`, type: 'text', text: roll.pick(['[SR]\n60*2440=2', '[DOOR]\n483*2260=6\nㄴ피닉스바 3EA\n[EP]', '[옷봉]\n965=1', '메모', undefined]) });
const OUTS = ['[SR]\n60*2440=2', '[SR]\n70*2440=1\n[EP]\n610*2440=2\n[DOOR]\n483*2160=6\nㄴ피닉스바 2EA\n[옷봉]\n965=3\n[마이다]\n995*236=3', '[보조 목(긴 것)]\n60*2440=1', '보조목', ' ', 5];
const KEYS = ['head:phone', 'head:address', 'unsorted', 'dup', 'outside', 'text', 'bom:SR', 'bom:DOOR', '나쁜 이름', '', 'x'.repeat(41), 7, null];
const notes = (): unknown => roll.pick([null, undefined, 'x', {}, { off: 'x', seen: roll.many(4, () => roll.pick(KEYS)) }, { seen: roll.many(6, () => roll.pick(KEYS)), off: roll.many(6, () => roll.pick(KEYS)), 더: 1 }]);
const makeSheet = (): Sheet => ({
  id: 's1', name: '도면', ...roll.build({
    form: [{ customer_name: 'CLAUDE-TEST-손님', phone: ' ', address: '주소' }, { customer_name: 'CLAUDE-TEST-손님', phone: '1', address: '2', sales_manager: '홍길동' }, null],
    calc: OUTS.map((out) => ({ out })), review: [notes()], objects: [[...roll.many(5, picture), null, ...roll.many(3, words)]],
  }),
} as unknown as Sheet);
const BORDER = { x0: 40, y0: 40, x1: 1440, y1: 1000 };
const rectOf = (o: ImageObject): object | null => (o.x === 0 ? null : { x: o.x, y: o.y, w: o.w, h: o.h });

test('시트를 읽어 낸 메모와 그 글이 같다', async () => {
  const cases = Array.from({ length: 2000 }, () => ({ sheet: makeSheet(), ctx: roll.build({ unsure: ['미분류'], border: [BORDER, BORDER, null], minText: [8, 12, 0], useBom: [true, true, true, false], tall: [40, 0, 16] }) }));
  const seen = await both(({ check, note, off }, bom) => cases.flatMap(({ sheet, ctx: { useBom, tall, ...rest } }) => {
    const ctx = { ...rest, rectOf, bom: useBom ? bom : null, ...(tall === undefined ? {} : { textOf: () => tall as number }) } as unknown as Memo.ReviewContext;
    const memos = check(sheet, ctx);
    return [memos, note(sheet, memos), off(sheet, memos[0])];
  }));
  ['머리칸이', '미분류 그림', '두 번 놓였어요', '테두리 밖', '보다 작은 그림', '계산 칸과 달라요', ' 외 '].forEach((word) => { expect(seen.some((one) => one.includes(word)), word).toBe(true); });
});

test('규칙 하나가 터져도 나머지 메모는 나온다', async () => {
  const sheet = { id: 's1', form: {}, objects: [{ id: 'a', type: 'image', key: 'k', w: 1 }, { id: 'b', type: 'image', key: 'k', w: 1 }], calc: { out: '[SR]\n1' } } as unknown as Sheet;
  const fail = (): never => { throw new Error('못 잼'); };
  const [memos] = await both(({ check }) => [check(sheet, { border: BORDER, rectOf: fail, textOf: fail, bom: { parseBom: fail, compare: fail } }), check(sheet), check(null as unknown as Sheet)]);
  expect(memos).toContain('두 번');
  expect(memos).toContain('머리칸');
});

test('남기는 기록은 칸 차례까지 같고 오래된 것부터 버린다', async () => {
  const long = Array.from({ length: 60 }, (_, at) => `bom:${at % 50}`);
  const kept = Array.from({ length: 600 }, notes);
  const seen = await both(({ sanitize, note, off, keyOf }) => [
    ...kept.map((one) => sanitize(one)), sanitize({ seen: long, off: ['dup'] }),
    note({ review: { seen: long, off: ['text'] } } as unknown as Sheet, [{ keys: ['dup', 'head:phone'] }, null]), note(null, null),
    off({ review: { seen: long } } as unknown as Sheet, { keys: ['bom:49', 'dup'] }), off(undefined, null),
    ...['SR', ' 문 폭 ', '기타 (긴)것!', '', null, '가'.repeat(40)].map((one) => keyOf(one)),
  ]);
  expect(seen.some((one) => one.startsWith('{"off"'))).toBe(true);
});

/** 옛 메모 카드와 새 메모 카드. */
function card(): { old: string[]; start(): Promise<void>; api(): typeof Card } {
  let made: typeof Card | null = null;
  return {
    old: ['review-card'],
    start: async () => { made = await import('../../../frontend/drawing_wizard/review/card'); },
    api: () => made ?? (Reflect.get(window, 'FomsReviewCard') as typeof Card),
  };
}
const memo = (rule: string, more: object = {}): Memo.ReviewMemo => ({ rule, keys: [rule], text: `${rule} 메모 <b>`, ids: [], field: null, ...more });
const GROUPS = (): ReviewGroup[] => [
  { sheetId: 's1', sheetName: '첫째', memos: [memo('head', { field: 'phone' }), memo('dup', { ids: ['a', 'b'] })] },
  { sheetId: 's2', sheetName: '', memos: [memo('bom')] }, { sheetId: 's3', sheetName: '셋째', memos: [] },
];
const CARD = '.dws-review-card';
const pressAll = (name: string, at: number): void => { document.querySelectorAll<HTMLElement>(`${CARD} ${name}`)[at]!.click(); };

test('메모 카드를 띄우고, 보고, 하나씩 끈다', async () => {
  const parts = card();
  await sameFrame(parts, ({ note }) => {
    const { show, hide, isOpen, count } = parts.api(), steps: unknown[] = [isOpen(), count()], given = GROUPS();
    const step = (): void => { steps.push([html(CARD), isOpen(), count(), document.querySelectorAll(CARD).length]); };
    hide();
    show([], {});
    step();
    show(given, { look: (id, one) => { note('보기', id, one); }, off: (id, one) => { note('끄기', id, one); } });
    step();
    [0, 1, 2].forEach((at) => { pressAll('.dws-review-look', at); });
    pressAll('.dws-review-off', 0);
    step();
    pressAll('.dws-review-off', 1);
    step();
    pressAll('.dws-review-off', 0);
    step();
    steps.push(given);
    show(GROUPS());
    pressAll('.dws-review-off', 0);
    pressAll('.dws-review-look', 0);
    const outside = vi.fn();
    document.addEventListener('keydown', outside);
    const typed = (key: string): void => { document.querySelector(CARD)!.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true })); };
    typed('a');
    step();
    typed('Escape');
    step();
    show(GROUPS());
    pressAll('.dws-review-close', 0);
    step();
    show(null);
    return [...steps, outside.mock.calls.length];
  });
});
