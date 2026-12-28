/** 작업 시트의 공정 칸과 도면 고르는 창을 옛 스크립트와 견줄 장면. */
import type { SheetParts, SheetRework } from '../../../frontend/production_floor/lib/sheet-links';
import { need } from '../support/screen';
import { type Answer, type Log, plain } from './browser';
import { ok, same, type Scene, type Seen, type Step } from './home-screen';

export const startParts = async (): Promise<void> => {
  (await import('../../../frontend/production_floor/sheet/parts')).startSheetParts();
};
export const startRework = async (): Promise<void> => {
  (await import('../../../frontend/production_floor/sheet/rework')).startSheetRework();
};

type Extra = Partial<Omit<Scene, 'answers'>>;

/** 지금 도는 장면의 기록. 부품이 돌려준 값도 여기에 적어야 옛것과 견줄 수 있다. */
let log: Log = [];

function sheet(swap: Scene['swap'], page: string, answers: Answer[], steps: Step[], { before, ...extra }: Extra = {}): Promise<Seen> {
  return same({
    page, swap, answers, steps, ...extra,
    before: (now) => {
      log = now;
      // 창을 연 채 끝난 앞 장면의 표시가 본문에 남는다.
      document.body.removeAttribute('class');
      before?.(now);
    },
  });
}
export const parts = (page: string, answers: Answer[], steps: Step[], extra?: Extra): Promise<Seen> => (
  sheet({ 'sheet-parts': startParts }, page, answers, steps, extra));
export const rework = (page: string, answers: Answer[], steps: Step[], extra?: Extra): Promise<Seen> => (
  sheet({ 'sheet-rework': startRework }, page, answers, steps, extra));

type Offered = Window & { FomsSheetParts?: SheetParts; FomsSheetRework?: SheetRework };

export const say = (...values: unknown[]): void => { log.push(['said', ...values.map((value) => plain(value))]); };
/** 다른 스크립트가 부르듯이 부품을 바로 부르고, 돌려준 값을 기록에 남긴다. */
export const callParts = (call: (own: SheetParts) => unknown): Step => () => say(call((window as Offered).FomsSheetParts as SheetParts));
export const callRework = (call: (own: SheetRework) => unknown): Step => () => say(call((window as Offered).FomsSheetRework as SheetRework));
export const said = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'said').map(([, ...values]) => (values.length > 1 ? values : values[0]));

export const page = (): HTMLElement => need(document, '[data-foms-prod-sheet-page]');
export const find = (selector: string): HTMLElement => need(document, selector);
export const textOf = (selector: string): string => find(selector).textContent ?? '';

interface PartData {
  parts?: Record<string, unknown> | null;
  sheets?: number;
  per_sheet?: string;
  fix?: unknown;
}
export const partData = (): PartData => JSON.parse(find('[data-foms-sheet-parts]').getAttribute('data-foms-sheet-parts') ?? '{}') as PartData;
/** 서버가 심은 공정 자료를 바꾼다. */
export const plant = (data: PartData): void => {
  find('[data-foms-sheet-parts]').setAttribute('data-foms-sheet-parts', JSON.stringify({ ...partData(), ...data }));
};
export const part = (usesCards: boolean, left: number, total = 3): unknown => ({ done: left === 0, uses_cards: usesCards, left_n: left, total_n: total });

export const history = (items: unknown[]): Answer => ok({ items });
