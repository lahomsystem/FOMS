/** PC 첫 화면과 작업 시트에서 공정 칸을 눌러 도면 목록 창을 여는 장면. */
import type { PartRow, PartSheet } from '../../../frontend/production_floor/lib/sheet-links';
import { type Answer } from './browser';
import { find } from './home-scene';
import { click, ok, same, type Scene, type Seen, type Step } from './home-screen';

export const BOX = '[data-foms-pc-sheet-box]';
export const CLOSE = '.fpc-sheet__x';
export const ONE = 'orders/2/drawing/1.png';
export const TWO = 'orders/2/drawing/2.pdf';

export const cellOf = (id: string, part: string): string => `[data-foms-home-dayrow="${id}"] [data-foms-pc-sheet="${part}"]`;
export const actOf = (key: string): string => `[data-key="${key}"] [data-foms-pc-sheet-act]`;
export const askFor = (name: string): string => `[data-foms-pc-sheet-act="${name}"]`;
/** 창 안의 칸에 적힌 글. */
export const read = (name: string): string => find(`[data-foms-pc-sheet-${name}]`).textContent ?? '';
export const closed = (): boolean => find(BOX).hasAttribute('hidden');

export const row = (key: string, extra: Partial<PartRow> = {}): PartRow => ({
  key, label: key === ONE ? '도면 1/2' : '도면 2/2', item: '붙박이장', filename: key.split('/').pop() as string, view_url: `/api/files/view/${key}`,
  thumb: key === ONE ? `/api/files/thumb/${key}` : null, state: 'need', word: '미완료', lines: [], act: 'check', seen: 'need', ...extra,
});

export const doneRow = (key: string, extra: Partial<PartRow> = {}): PartRow => row(key, {
  state: 'done', word: '완료', note: '11:30', lines: ['시작 홍길동 · 11/25 08:10', '완료 홍길동 · 11/25 11:30'], act: 'uncheck', seen: 'done', ...extra,
});

export const sheetOf = (extra: Partial<PartSheet> = {}): PartSheet => ({
  order_id: 2, customer_name: '시험손님대기', part: 'cut', label: '재단', total: 2, me: 7, can_write: true,
  rows: [row(ONE), row(TWO)], keys: [ONE, TWO], cancel_keys: [], sheets: [{ key: ONE }], parts: { cut: {} }, ...extra,
});

const LOG = [{ kind: 'done', at: '2026-12-15T11:30:00', part: 'cut', drawing_key: ONE, by_name: '홍길동' }];
/** 창을 열거나 저장한 뒤 다시 받는 두 답. */
export const got = (extra: Partial<PartSheet> = {}, items: unknown[] = LOG): Answer[] => [ok(sheetOf(extra)), ok({ items })];

/** 옛 스크립트가 두 번 붙지 않으려고 남기는 표시를 새것을 돌릴 때도 똑같이 붙인다. */
function mark(): void {
  document.querySelector(':is([data-foms-prod-home], [data-foms-prod-sheet-page]):has([data-foms-pc-sheet-box])')?.setAttribute('data-foms-pc-sheet-bound', '1');
}

export async function startSheet(): Promise<void> {
  const { startPcSheet } = await import('../../../frontend/production_floor/pc/sheet');
  mark();
  startPcSheet();
}
/** 첫 화면을 열자마자 창이 뜰 때 저장 부품이 빠지지 않게, 옛 화면처럼 둘을 사이 없이 잇달아 시작한다. */
export async function startBoth(): Promise<void> {
  const { startPcSheetWrite } = await import('../../../frontend/production_floor/pc/write');
  const { startPcSheet } = await import('../../../frontend/production_floor/pc/sheet');
  mark();
  startPcSheet();
  startPcSheetWrite();
}
export const editSwap = { 'pc-sheet': startBoth, 'pc-sheet-write': async (): Promise<void> => undefined };

type Extra = Partial<Omit<Scene, 'answers' | 'steps'>>;

/** [고치기]를 켠 PC 첫 화면. */
export const editing = (answers: Answer[], steps: Step[], extra: Extra = {}): Promise<Seen> => same({
  page: 'date-pc-edit', swap: editSwap, answers, steps, ...extra,
});

/** 보기만 하는 PC 첫 화면. */
export const reading = (answers: Answer[], steps: Step[], extra: Extra = {}): Promise<Seen> => same({
  page: 'date-pc', swap: { 'pc-sheet': startSheet }, answers, steps, ...extra,
});

export const open = click(cellOf('2', 'cut'));
