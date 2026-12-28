/** 담당 바꾸기와 반장의 시작 창에서 받을 사람을 고르는 일이 옛것과 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import type { Give } from '../../../frontend/production_floor/lib/links';
import { need, textsOf } from '../support/screen';
import { type Scene, type Step, click, ok, refuse, same, sentOf, together, wait } from './home-screen';

const swap = { 'parts-give': async () => { (await import('../../../frontend/production_floor/board/give')).startGive(); } };
const ME = { user_id: 17, name: '시험반장', me: true, line: '담당 시험보조 → 담당 시험반장' };
const OTHER = { user_id: 13, name: '시험재단', line: '담당 시험보조 → 담당 시험재단' };
/** 카드를 누르면 고르기 창이 취소할 것을 먼저 물어본다. */
const PREVIEW = refuse();
const NAMES = '[data-pp-modal-choices] button';
const BODY = '[data-pp-modal-body]';
const ERROR = '[data-pp-modal-err]';

const textIn = (selector: string): string => need(document, selector).textContent ?? '';
const openGive = [click('[data-pp-act="held"]'), click('[data-pp-choice][data-pp-next]')];
const openStart = [click('[data-pp-act="take"]')];
const pick = (id: number): Step => click(`[data-pp-who="${id}"]`);
const run = click('[data-pp-modal-run]');
const play = (scene: Partial<Scene>) => same({ page: 'board-lead', swap, steps: [], ...scene });

/** 답이 오지 않는 서버. */
const silent = (log: unknown[][]): void => {
  vi.stubGlobal('fetch', (url: string) => { log.push(['fetch', url, {}]); return new Promise(() => {}); });
};

describe('담당 바꾸기 창', () => {
  it('받을 사람을 옛것처럼 물어보고, 고른 사람에게 넘긴다', async () => {
    const seen = await play({ answers: [PREVIEW, ok({ people: [ME, OTHER] }), refuse()], steps: [...openGive, pick(13), run] });
    const [, asked, sent] = sentOf(seen) as [string, string, Record<string, unknown>][];
    expect(asked?.[1]).toMatch(/^\/api\/production\/part-marks\/receivers\?order_id=1&drawing_key=orders%2F1%2Fdrawing%2F2\.png&part=cut&target_user_id=15$/);
    expect(sent?.[2]).toMatchObject({ action: 'takeover', to_user_id: 13 });
    expect(seen.shots[2]?.[1].html).toContain('나 (시험반장)');
  });

  it('여러 파트가 섞인 화면에서는 옛것처럼 그 카드의 파트로 묻는다', async () => {
    const held = '[data-pp-card][data-part="assemble"] [data-pp-act="held"]';
    const seen = await play({ page: 'crew-lead', answers: [PREVIEW, ok({ people: [ME, OTHER] })], steps: [click(held), openGive[1] as Step] });
    expect(String((sentOf(seen)[1] as unknown[])[1])).toContain('&part=assemble&');
  });

  it('같이 작업하는 사람이 여럿이면 옛것처럼 고른 자리를 내준다', async () => {
    const helper = { uid: 15, name: '시험보조', subj: '시험보조가', at: '2026-12-15T04:10:00+00:00' };
    const lead = { uid: 17, name: '시험반장', subj: '시험반장이', at: '2026-12-16T01:00:00+00:00' };
    const cutter = { uid: 13, name: '시험재단', subj: '시험재단이', at: '2026-12-16T02:00:00+00:00' };
    const gone = { uid: 14, name: '끝낸사람', done: true };
    const plans: Record<string, unknown>[] = [];
    const planFor = (people: unknown[], seat?: unknown, who = '시험보조 외 2명'): Step => () => {
      const card = need(document, '[data-pp-card][data-state="need"]');
      card.setAttribute('data-pp-crew', JSON.stringify({ who, people }));
      plans.push({ ...(window as unknown as { FomsPartsGive: Give }).FomsPartsGive.plan(card, seat) });
    };
    const all = [helper, lead, cutter, gone];
    const steps = [
      planFor(all, 13), planFor(all, '17'), planFor(all, null), planFor(all, 14), planFor(all), planFor([helper, lead, gone]), planFor([lead], 99), planFor([], null, ''),
    ];
    await play({ steps });
    const now = plans.slice(steps.length);
    expect(now).toEqual(plans.slice(0, steps.length));
    expect(now.map(({ target }) => target)).toEqual([13, 17, null, null, null, 15, null, null]);
    expect(now[0]).toMatchObject({ line: '담당 시험보조 외 2명', locked: true, note: '시험재단이 12/16 11:00부터 작업 중인 도면이에요.' });
    expect(now[7]?.line).toBe('담당 시험보조');
  });

  it('받을 사람이 나뿐이면 옛것처럼 알린다', async () => {
    await play({ answers: [PREVIEW, ok({ people: [ME] })], steps: openGive });
    expect(textIn(BODY)).toBe('이 도면을 받을 수 있는 다른 사람이 없어요.');
    expect(textsOf(document, NAMES)).toEqual(['나 (시험반장)']);
  });

  it.each([
    ['거절하면 서버가 준 까닭을', refuse('권한이 없어요.'), '권한이 없어요.'],
    ['끊기면 못 불러왔다고', 'cut' as const, '받을 사람을 못 불러왔어요. 닫고 다시 눌러 주세요.'],
    ['답이 JSON 이 아니면 못 불러왔다고', [500, '<html>'] as [number, string], '받을 사람을 못 불러왔어요. 닫고 다시 눌러 주세요.'],
    ['명단이 없으면 못 불러왔다고', ok({ people: '없음' }), '받을 사람을 못 불러왔어요. 닫고 다시 눌러 주세요.'],
  ])('%s 옛것처럼 적는다', async (_name, answer, text) => {
    await play({ answers: [PREVIEW, answer], steps: openGive });
    expect(textIn(ERROR)).toBe(text);
    expect(textIn(BODY)).toBe('');
  });

  it('3초 안에 답이 없으면 옛것처럼 못 불러왔다고 적는다', async () => {
    const seen = await play({ before: silent, steps: [...openGive, wait(2999), wait(1)] });
    expect(seen.shots[3]?.[1].html).toContain('받을 사람을 불러오는 중…');
    expect(textIn(ERROR)).toContain('못 불러왔어요');
  });

  it('답이 오기 전에 창을 닫으면 옛것처럼 늦은 답을 버린다', async () => {
    const seen = await play({
      answers: [PREVIEW, ok({ people: [ME, OTHER] })], steps: [click('[data-pp-act="held"]'), together(openGive[1] as Step, click('[data-pp-modal-close]')), wait(3000)],
    });
    expect(sentOf(seen)).toHaveLength(2);
    expect(textsOf(document, NAMES)).not.toContain('시험재단');
    expect(textIn(ERROR)).toBe('');
  });
});

describe('반장의 시작 창', () => {
  it('내 단추가 처음부터 눌려 있고, 다른 사람을 고르면 옛것처럼 그 사람이 시작한다', async () => {
    const seen = await play({ answers: [ok({ people: [ME, OTHER] }), refuse()], steps: [...openStart, pick(13), run] });
    expect(seen.shots[1]?.[1].html).toMatch(/aria-pressed="true"[^>]*>나 \(시험반장\)/);
    expect(seen.shots[2]?.[1].html).toContain('미정 → 작업 중 · 시험재단');
    expect((sentOf(seen)[1] as unknown[])[2]).toMatchObject({ to_user_id: 13 });
  });

  it.each([
    ['받을 사람이 나뿐이면', ok({ people: [ME] })],
    ['끊기면', 'cut' as const],
    ['거절하면', refuse('권한이 없어요.')],
  ])('%s 옛것처럼 사람 단추 없이 그대로 쓴다', async (_name, answer) => {
    const seen = await play({ answers: [answer], steps: openStart });
    expect(sentOf(seen)).toHaveLength(1);
    expect(textsOf(document, NAMES)).toEqual([]);
    expect(textIn(ERROR)).toBe('');
  });

  it('영어 화면에서는 옛것처럼 사람 이름을 번역하지 않게 표시한다', async () => {
    const asLead = (): void => {
      const holder = need(document, '[data-foms-parts-config]');
      const config = JSON.parse(holder.getAttribute('data-foms-parts-config') ?? '') as object;
      holder.setAttribute('data-foms-parts-config', JSON.stringify({ ...config, mode: 'sub' }));
    };
    const seen = await play({ page: 'board-english', before: asLead, answers: [ok({ people: [ME, OTHER] })], steps: openStart });
    expect(sentOf(seen)).toHaveLength(1);
    expect(need(document, '[data-pp-who="13"]').outerHTML).toMatch(/raw|translate/);
  });
});

it('확인 창이 없는 읽기 전용 화면에서는 옛것처럼 시작하지 않는다', async () => {
  const offered: unknown[] = [];
  await play({ page: 'board-viewer', steps: [() => { offered.push('FomsPartsGive' in window); }] });
  expect(offered).toEqual([false, false]);
});
