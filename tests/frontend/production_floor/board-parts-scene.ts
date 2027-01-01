/** 도면 카드 시험에서 함께 쓰는 화면 준비와 서버 답. */
import { type Answer, click, ok, same, type Scene, type Seen, type Step } from './home-screen';

const swap = {
  'parts-near': async () => { (await import('../../../frontend/production_floor/board/near')).startNear(); },
  parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
};

/** 알림 자리와 도면 카드 두 부품을 새것으로 바꿔 견준다. */
export const board = (page: string, answers: Answer[], steps: Step[], more: Partial<Scene> = {}): Promise<Seen> => same({ page, swap, answers, steps, ...more });

/** `1/3` 은 주문 1 의 도면 3 이다. */
export const keyOf = (spot: string): string => `orders/${spot.replace('/', '/drawing/')}.png`;
export const cardOf = (spot: string): HTMLElement => {
  const card = document.querySelector<HTMLElement>(`[data-key="${keyOf(spot)}"][data-order-id]`);
  if (!card) throw new Error(`화면에 ${spot} 카드가 없습니다.`);
  return card;
};
export const press = (spot: string, act: string): Step => click(`[data-key="${keyOf(spot)}"] [data-pp-act="${act}"]`);
export const run = click('[data-pp-modal-run]');
export const close = click('[data-pp-modal-close]');
export const statusText = (): string => document.querySelector('[data-foms-home-status]')?.textContent ?? '';
export const modalText = (): string => document.querySelector('[data-pp-modal]')?.textContent ?? '';
export const modalHidden = (): boolean => document.querySelector<HTMLElement>('[data-pp-modal]')?.hidden !== false;

interface Person { uid: number; name: string; at?: string; done?: boolean }

/** 화면을 새로 받은 횟수를 센다. 옛것과 새것이 한 번씩 받으면 2다. */
export function countReloads(): { first: Step; reloads: () => number } {
  let count = 0;
  const first: Step = () => {
    (window as Window & { __FOMS_PROD_PARTS_BOUND?: { syncTick?: unknown } }).__FOMS_PROD_PARTS_BOUND!.syncTick = () => { count += 1; return true; };
  };
  return { first, reloads: () => count };
}

/** 서버가 돌려주는 도면 표시. 시험재단(13)이 보는 것으로 적는다. */
export function mark(spot: string, state: string, people: Person[] = [], more: Record<string, unknown> = {}): Record<string, unknown> {
  const mine = people.find((person) => person.uid === 13);
  const me = mine ? (mine.done ? 'done' : 'held') : 'none';
  return {
    order_id: Number(spot.split('/')[0]), drawing_key: keyOf(spot), state, changed: true,
    picked_by_name: people[0]?.name ?? null, picked_by_user_id: people[0]?.uid ?? null, picked_at: people[0]?.at ?? null,
    done_by_name: null, done_by_user_id: null, basic_by_user_id: null,
    crew: {
      n: people.length, d: people.filter((person) => person.done).length, me, people,
      who: people.map((person) => person.name).join(', '), others_left: people.some((person) => person.uid !== 13 && !person.done),
    },
    ...more,
  };
}

export const ME = { uid: 13, name: '시험재단', at: '2026-12-16T05:00:00+00:00' };
export const MATE = { uid: 15, name: '시험보조', at: '2026-12-15T04:10:00+00:00' };
export const saved = (spot: string, state: string, people: Person[] = [], data: Record<string, unknown> = {}): Answer => (
  ok({ mark: mark(spot, state, people), ...data }));
export const no = (error: string, data: unknown, status = 409): Answer => [status, { success: false, error, data }];
