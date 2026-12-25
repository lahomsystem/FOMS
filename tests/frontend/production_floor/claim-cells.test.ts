/** 도면 카드의 담당 칸과 '내 작업' 꼬리가 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { Cards, Claim } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { type Seen, type Step, changed, same } from './home-screen';

const swap = { 'parts-claim': async () => { (await import('../../../frontend/production_floor/board/claim')).startClaim(); } };
const shared = window as unknown as { FomsPartsCards: Cards; FomsPartsClaim: Claim };
const CARD = '[data-pp-card]';

/** 첫 카드의 값을 바꾸고 다시 그린다. */
const redraw = (values: Record<string, string>): Step => () => {
  const card = need(document, CARD);
  for (const [name, value] of Object.entries(values)) card.setAttribute(`data-${name}`, value);
  shared.FomsPartsCards.render(card);
};

/** 단계마다 첫 카드의 단추 칸과 다른 파트 줄. */
function drawn(seen: Seen): string[] {
  return seen.shots.slice(1).map(([, { html }]) => {
    const page = document.createElement('div');
    page.innerHTML = html;
    const card = need(page, CARD);
    return [card.querySelector('.pp-tag')?.getAttribute('aria-label'), ...Array.from(card.querySelectorAll('.pp-actbox > *:not(.pp-why)'), (node) => node.textContent)]
      .filter(Boolean).join(' | ');
  });
}

describe('내가 작업 중인 카드', () => {
  it('언제부터 맡았는지와 누구에게서 넘어왔는지를 옛것처럼 적는다', async () => {
    const seen = await same({
      page: 'mine-cutter', swap,
      steps: [
        redraw({ 'picked-day': '2026-12-15' }),
        redraw({ 'picked-day': '2026-12-09' }),
        redraw({ 'picked-day': '2026-12-16' }),
        redraw({ 'picked-day': '모름' }),
        redraw({ 'handed-from': '시험보조', 'handed-at': '2026-12-16T00:05:00+00:00' }),
        redraw({ 'handed-at': '2026-12-15T14:59:00+00:00' }),
        redraw({ 'handed-at': '2026-12-01T03:00:00+00:00' }),
        redraw({ 'handed-at': '' }),
        redraw({ 'handed-from': '', 'picked-day': '2026-12-15', 'pp-crew': JSON.stringify({ me: 'held', tag: '시험보조와 같이' }) }),
      ],
    });
    expect(drawn(seen).map((text) => text.split(' | ')[0])).toEqual([
      '내 작업 · 어제부터', '내 작업 · 12/9부터', '내 작업', '내 작업', '내 작업 · 시험보조에서 바뀜 09:05', '내 작업 · 시험보조에서 바뀜 · 어제',
      '내 작업 · 시험보조에서 바뀜 · 12/1', '내 작업 · 시험보조에서 바뀜', '내 작업 · 시험보조와 같이 · 어제부터',
    ]);
  });

  it('시작 취소와 완료 단추를 옛것처럼 그리고, 막힌 주문이면 막힌 단추로 바꾼다', async () => {
    const hold = { 'pp-block': 'hold', 'pp-block-text': '보류', 'pp-block-why': '보류 중인 주문이에요.' };
    const seen = await same({
      page: 'mine-cutter', swap,
      steps: [
        redraw({ 'pp-block': '' }),
        redraw(hold),
        redraw({ 'picked-me': '0' }),
        redraw({ 'done-me': '1' }),
        redraw({ 'done-me': '0', 'pp-block': '' }),
        redraw({ ...hold, state: 'none' }),
        redraw({ state: 'done' }),
        redraw({ 'pp-block-code': 'NOT_IN_PRODUCTION' }),
        redraw({ state: 'hand', 'pp-hand': '재단 완료 · 시험반장', 'pp-hand-why': '작업 시트에서 고쳐 주세요.' }),
      ],
    });
    const texts = drawn(seen);
    expect(texts[0]).toContain('재단 시작\u00a0취소재단 완료');
    expect(texts[1]).toContain('재단 시작\u00a0취소보류');
    expect(texts[2]).toBe('보류');
    expect(texts[3]).not.toBe('보류');
    expect(texts[4]).toMatch(/같이\s작업/);
    expect(texts[5]).toBe('보류');
    expect(texts[7]).toBe('보류');
    expect(texts[8]).toBe('재단 완료 · 시험반장작업 시트에서 완료');
  });

  it('끝낸 것을 모아 둔 칸의 카드에는 옛것처럼 단추와 꼬리를 그리지 않는다', async () => {
    const seen = await same({
      page: 'mine-cutter', swap,
      steps: [() => { need(document, CARD).parentElement?.setAttribute('data-flow-done', ''); }, redraw({})],
    });
    expect(drawn(seen)[0]).toContain('내 작업');
    expect(drawn(seen)[1]).not.toMatch(/내 작업|취소/);
  });
});

describe('다른 사람이 작업 중인 카드', () => {
  it('이름과 언제부터인지를 옛것처럼 적고, 서버에서 받은 표시를 카드에 옮긴다', async () => {
    const mark = {
      picked_by_user_id: 15, picked_day: '2026-12-16', picked_at: '2026-12-16T01:00:00+00:00', handed_from_name: '시험재단', handed_at: '2026-12-16T01:00:00+00:00',
    };
    const seen = await same({
      page: 'crew-lead', swap,
      steps: [
        redraw({ 'picked-day': '2026-12-14' }),
        redraw({ 'picked-day': '2026-12-16' }),
        () => { shared.FomsPartsClaim.setMarkAttrs(need(document, CARD), mark); },
        redraw({}),
        () => { shared.FomsPartsClaim.setMarkAttrs(need(document, CARD), {}); },
      ],
    });
    const texts = drawn(seen);
    expect(texts[0]).toContain('12/14부터');
    expect(texts[1]).not.toContain('부터');
    expect(texts[3]).toContain('시험재단에서 바뀜 10:00');
    expect(need(document, CARD).getAttribute('data-picked-id')).toBe('');
  });
});

it('같이 작업하는 사람 칸에 빌려주는 날짜 글이 옛것과 같다', async () => {
  const texts: string[] = [];
  const times = ['2026-12-15T04:10:00+00:00', '2026-12-31T15:05:00+00:00', '', '모름'];
  await same({ page: 'crew-lead', swap, steps: times.map((iso) => () => { texts.push(shared.FomsPartsClaim.sinceAt(iso)); }) });
  expect(texts).toEqual(['12/15 13:10', '1/1 00:05', '', '', '12/15 13:10', '1/1 00:05', '', '']);
});

describe('검수 판', () => {
  const finish = (part: string, state: string): Step => () => {
    const card = need(document, CARD);
    need(card, `[data-pp-other="${part}"]`).classList.add(state);
    shared.FomsPartsClaim.recheck(card);
  };

  it('앞 파트가 끝날 때마다 막힌 까닭이 옛것처럼 바뀌고, 모두 끝나면 열린다', async () => {
    const seen = await same({
      page: 'board-inspector', swap,
      steps: [redraw({}), redraw({ 'pp-pre': '' }), finish('cut', 'pp-w-basic'), finish('assemble', 'pp-w-done')],
    });
    const texts = drawn(seen);
    expect(texts.slice(0, 3)).toEqual(['재단 · 조립 미완료', '재단 · 조립 미완료', '조립 미완료']);
    expect(texts[3]).toBe('검수 시작');
    expect(seen.shots[3]?.[1].html).toContain('아직 검수할 수 없어요. 조립이 미완료예요.');
  });

  it('작업 시트에서 끝낸 파트는 옛것처럼 끝난 것으로 치고, 파트 칸이 없으면 끝나지 않은 것으로 본다', async () => {
    const seen = await same({
      page: 'board-inspector', swap,
      steps: [
        redraw({ 'pp-hands': 'edge cut' }),
        redraw({ 'pp-hands': 'cut assemble' }),
        () => { need(document, `${CARD} [data-pp-other="cut"]`).remove(); },
        redraw({ 'pp-hands': 'assemble' }),
      ],
    });
    const texts = drawn(seen);
    expect([texts[0], texts[1], texts[3]]).toEqual(['조립 미완료', '검수 시작', 'cut 미완료']);
  });

  it('다른 판에서는 옛것처럼 앞 파트를 다시 보지 않는다', async () => {
    const seen = await same({
      page: 'board-cutter', swap,
      steps: [() => { need(document, `${CARD} [data-pp-actbox]`).textContent = ''; }, () => { shared.FomsPartsClaim.recheck(need(document, CARD)); }, redraw({})],
    });
    expect(changed(seen)).toEqual([true, false, true]);
  });
});
