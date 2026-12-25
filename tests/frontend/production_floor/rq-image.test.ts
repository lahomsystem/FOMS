/** [도면 수정 요청] 창의 큰 그림을 옛 `rq-image` 와 견준다. 창은 옛 도면 요청 스크립트가 그린다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { type Scene, type Step, click, fire, same } from './home-screen';

const swap = { 'rq-image': async () => { (await import('../../../frontend/production_floor/actions/rq-image')).startRequestImage(); } };
const IMAGE = '[data-pp-rq-big-img]';
const REQUEST = click('[data-pp-v-req]');
const CLOSE = click('[data-pp-rq-close]');

/** 도면이 세 장인 주문 1 의 카드. */
const card = (no: number): HTMLElement => need(document, `[data-pp-card][data-order-id="1"][data-no="${no}"]`);
const view = (no: number): Step => () => need(card(no), '[data-pp-open]').click();
const pick = (no: number): Step => click(`[data-pp-rq-no="${no}"]`);
const urlOf = (no: number): string => card(no).getAttribute('data-view-url') ?? '';
const shown = (): string | null => (need(document, '[data-pp-rq-big]').hidden ? null : need(document, IMAGE).getAttribute('src'));

/** 누를 때마다 큰 그림의 주소를 적어 돌려준다. 옛것과 새것이 같은지도 함께 본다. */
async function pictures(steps: Step[], more: Partial<Scene> = {}): Promise<(string | null)[]> {
  let seen: (string | null)[] = [];
  const watched = steps.flatMap((step) => [step, () => { seen.push(shown()); }]);
  await same({ page: 'board-lead', swap, answers: [], steps: [() => { seen = []; }, ...watched], ...more });
  return seen;
}

/** 내가 도면마다 남긴 펜 기록을 넣는다. */
function writeNotes(...numbers: number[]): void {
  const settings = JSON.parse(need(document, '[data-foms-parts-config]').getAttribute('data-foms-parts-config') ?? '{}') as { me_id: number };
  for (const no of numbers) {
    const note = { id: 50 + no, owner_id: settings.me_id, version: 1, by: '홍길동', at: '12.16 10:00', view_url: `/note/${no}.png` };
    card(no).setAttribute('data-notes', JSON.stringify([note]));
  }
}

describe('수정 요청 창의 큰 그림', () => {
  it('보던 도면을 크게 보이고 도면 번호를 알려 준다', async () => {
    expect(await pictures([view(2), REQUEST])).toEqual([null, urlOf(2)]);
    expect(need(document, IMAGE).getAttribute('alt')).toBe('도면 2');
  });

  it('다른 도면을 고르면 그 도면으로 바꾼다', async () => {
    expect(await pictures([view(1), REQUEST, pick(3), pick(2)])).toEqual([null, urlOf(1), urlOf(3), urlOf(2)]);
  });

  it('같은 도면을 다시 눌러도 그대로 보인다', async () => {
    expect(await pictures([view(2), REQUEST, pick(2)])).toEqual([null, urlOf(2), urlOf(2)]);
  });

  it('고른 도면이 없으면 숨긴다', async () => {
    const others = (): void => need(card(1), '[data-pp-req]').setAttribute('data-pp-req-opts', '[{"no": 2}, {"no": 3}]');
    expect(await pictures([view(1), REQUEST, pick(3)], { before: others })).toEqual([null, null, urlOf(3)]);
  });

  it('창을 새로 열면 보던 도면부터 다시 보인다', async () => {
    const again: Step[] = [view(1), REQUEST, pick(2), CLOSE, REQUEST];
    expect((await pictures(again)).pop()).toBe(urlOf(1));
  });

  it('도면에 열쇠가 있으면 번호보다 열쇠로 찾는다', async () => {
    const withKeys = (): void => {
      const mark = need(card(1), '[data-pp-req]');
      mark.setAttribute('data-pp-req-opts', JSON.stringify([{ no: 1, key: card(1).getAttribute('data-key') }, { no: 2, key: card(3).getAttribute('data-key') }, { no: 3, key: '없는 열쇠' }]));
    };
    expect(await pictures([view(1), REQUEST, pick(2), pick(3)], { before: withKeys })).toEqual([null, urlOf(1), urlOf(3), null]);
  });

  it('그림 주소가 없거나 그림을 못 받으면 숨긴다', async () => {
    expect(await pictures([view(1), REQUEST], { before: () => card(1).setAttribute('data-view-url', '') })).toEqual([null, null]);
    const broken = fire(() => need(document, IMAGE), () => new Event('error'));
    expect(await pictures([view(1), REQUEST, broken, pick(2)])).toEqual([null, urlOf(1), null, urlOf(2)]);
  });

  it('내 펜 기록을 함께 보낼 때는 기록을 합친 그림을 보인다', async () => {
    const steps = [view(1), click('[data-pp-note-req]'), pick(2), pick(3)];
    expect(await pictures(steps, { before: () => writeNotes(1) })).toEqual([null, '/note/1.png', urlOf(2), urlOf(3)]);
  });

  it('아래 줄 [도면 수정 요청]으로 열면 펜 기록이 있어도 원본을 보인다', async () => {
    expect(await pictures([view(1), REQUEST], { before: () => writeNotes(1) })).toEqual([null, urlOf(1)]);
  });

  it('큰 그림 칸이 없는 화면에서는 아무것도 하지 않는다', async () => {
    const seen = await same({ page: 'board-lead', swap, steps: [view(1), REQUEST], before: () => need(document, '[data-pp-rq-big]').remove() });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });

  it('영어 화면에서도 같은 그림을 보인다', async () => {
    const seen = await same({ page: 'board-english', swap, steps: [view(1), REQUEST, pick(2)] });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});
