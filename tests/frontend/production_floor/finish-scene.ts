/** 검수 마지막 장과 제작 완료 시험에서 함께 쓰는 준비. */
import type { Cards } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { cardOf, keyOf, mark, press } from './board-parts-scene';
import { type Answer, click, ok, same, type Scene, type Seen, type Step, wait } from './home-screen';

const swap = {
  'parts-crew': async () => { (await import('../../../frontend/production_floor/board/crew')).startCrew(); },
  'parts-finish': async () => { (await import('../../../frontend/production_floor/board/finish')).startFinish(); },
};
/** 시험검수(16)의 화면에서 두 부품을 새것으로 바꿔 견준다. */
export const inspector = (answers: Answer[], steps: Step[], more: Partial<Scene> = {}): Promise<Seen> => (
  same({ page: 'board-inspector', swap, answers, steps, ...more }));

/** 카드의 값을 바꾸고 다시 그린다. 앞 공정은 모두 끝난 것으로 둔다. */
export const redraw = (spot: string, values: Record<string, string | object>): Step => () => {
  const card = cardOf(spot);
  for (const [name, value] of Object.entries({ 'pp-pre': '', 'pp-block': '', 'pp-hands': 'cut assemble', ...values })) {
    card.setAttribute(`data-${name}`, typeof value === 'string' ? value : JSON.stringify(value));
  }
  (window as unknown as { FomsPartsCards: Cards }).FomsPartsCards.render(card);
};
/** 내가 검수 중인 카드. */
export const mine = (spot: string, more: Record<string, string | object> = {}): Step => (
  redraw(spot, { state: 'need', 'picked-me': '1', 'pp-crew': { n: 1, d: 0, me: 'held' }, ...more }));
export const finished = (spot: string, more: Record<string, string | object> = {}): Step => redraw(spot, { state: 'done', 'done-me': '1', ...more });

export const photos = ok({ photos: [] });
/** 검수 완료를 저장한 서버 답. */
export const inspected = (spot: string, data: Record<string, unknown> = {}): Answer => (
  ok({ mark: mark(spot, 'done', [], { done_by_name: '시험검수', done_by_user_id: 16 }), ...data }));

/** 검수 완료를 누르고, 창의 단추가 풀리기를 기다린다. */
export const openDone = (spot: string): Step[] => [press(spot, 'done'), wait(1000)];
export const only = click('[data-pp-modal-run]:not([data-pp-finish])');
export const both = click('[data-pp-finish]');
export const bothHidden = (): boolean => need(document, '[data-pp-finish]').hasAttribute('hidden');
export const finButton = (spot: string): string | undefined => (
  document.querySelector(`[data-key="${keyOf(spot)}"] [data-pp-act="finish"]`)?.textContent ?? undefined);
