/** 확인 창 시험에서 함께 쓰는 화면 준비. */
import { onTestFinished } from 'vitest';
import type { Modal } from '../../../frontend/production_floor/lib/links';
import { type Scene, type Seen, type Step, same } from './home-screen';

const swap = {
  'parts-modal': async () => { (await import('../../../frontend/production_floor/board/modal')).startModal(); },
  'parts-cancel': async () => { (await import('../../../frontend/production_floor/board/cancel')).startCancel(); },
};

/** 확인 창과 취소 안내를 새것으로 바꿔 견준다. */
export const play = (scene: Partial<Scene>): Promise<Seen> => same({ page: 'board-lead', swap, steps: [], ...scene });

export const win = (): Modal => (window as unknown as { FomsPartsModal: Modal }).FomsPartsModal;
export const offered = (): boolean => 'FomsPartsModal' in window;

/** 시험 화면에는 크기가 없어, 숨기지 않은 칸은 모두 보이는 것으로 친다. */
export const visible = (): void => {
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true,
    get(this: HTMLElement) { return this.closest('[hidden]') ? null : document.body; },
  });
  onTestFinished(() => { Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent'); });
};

/** 옛것과 새것에서 차례로 돌며 돌려준 값을 모은다. 두 벌이 같은지는 `twice` 로 본다. */
export function collector<V>(make: () => V): { step: Step; twice: () => [old: V | undefined, now: V | undefined] } {
  const values: V[] = [];
  return { step: () => { values.push(make()); }, twice: () => [values[0], values[1]] };
}
