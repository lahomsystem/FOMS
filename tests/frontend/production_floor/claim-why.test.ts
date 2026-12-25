/** 까닭 말풍선과 '어제부터 내 작업' 단추가 옛것과 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import type { Cards, Claim } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { type Scene, type Step, changed, click, key, same, wait } from './home-screen';

const swap = { 'parts-claim': async () => { (await import('../../../frontend/production_floor/board/claim')).startClaim(); } };
const shared = window as unknown as { FomsPartsCards: Cards; FomsPartsClaim: Claim };
const CARD = '[data-pp-card]';
const isHidden = (selector: string): boolean => need(document, selector).hasAttribute('hidden');

/** 새 코드로 돈 화면에서만 본 값이 남도록 단계마다 덮어쓴다. */
function look(into: Record<string, unknown>, name: string, value: () => unknown): Step {
  return () => { into[name] = value(); };
}

describe('까닭 말풍선', () => {
  const first = `${CARD} [data-pp-why]`;
  const bubble = `${CARD} .pp-why`;
  const held = (): boolean => shared.FomsPartsCards.held(need(document, CARD));

  it('막힌 칸을 누르면 옛것처럼 까닭이 열리고, 다시 누르거나 6초가 지나면 닫힌다', async () => {
    const saw: Record<string, unknown> = {};
    const seen = await same({
      page: 'board-inspector', swap,
      steps: [
        click(first), look(saw, 'open', held), click(first), look(saw, 'closed', held),
        click(first), wait(5999), wait(1), look(saw, 'late', held),
      ],
    });
    expect(changed(seen)).toEqual([true, false, true, false, true, false, true, false]);
    expect(saw).toEqual({ open: true, closed: false, late: false });
  });

  it.each(['data-pp-away', 'data-pp-elsewhere'])('남의 공장 카드(%s)에서도 옛것처럼 까닭이 열린다', async (mark) => {
    const move: Step = () => {
      const card = need(document, CARD);
      card.removeAttribute('data-pp-card');
      card.setAttribute(mark, '');
    };
    const seen = await same({ page: 'board-inspector', swap, steps: [move, click(`[${mark}] [data-pp-why]`)] });
    expect(changed(seen)).toEqual([true, true]);
    expect(isHidden(`[${mark}] .pp-why`)).toBe(false);
  });

  it('하나를 열면 다른 것이 닫히고, 밖을 누르거나 Esc 를 눌러도 옛것처럼 닫힌다', async () => {
    const seen = await same({
      page: 'board-inspector', swap,
      steps: [
        click('[data-pp-why]', 0), click('[data-pp-why]', 1), click(`${CARD}:not(.x) .pp-why`, 1), click('.pp-item'),
        click('[data-pp-why]', 0), key('Enter', first), key('Escape', first), () => { need(document, bubble).remove(); }, click('[data-pp-why]', 0),
      ],
    });
    expect(changed(seen)).toEqual([true, true, false, true, true, false, true, true, false]);
  });

  it('남이 먼저 시작했다는 안내는 옛것처럼 그림 위에 뜨고, 눌러도 도면이 열리지 않는다', async () => {
    const say = (text: string): Step => () => { shared.FomsPartsClaim.notice(need(document, CARD), text); };
    const seen = await same({
      page: 'board-cutter', swap,
      steps: [say(''), say('시험보조가 먼저 시작했어요.'), say('시험반장이 먼저 시작했어요.'), click('[data-pp-notice]'), say('다시'), wait(6000)],
    });
    expect(changed(seen)).toEqual([false, true, true, true, true, true]);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toEqual([]);
    expect(document.querySelectorAll('[data-pp-notice]')).toHaveLength(1);
  });
});

describe("'어제부터 내 작업' 단추", () => {
  const CHIP = '[data-pp-mchip]';
  const POPUP = '[data-pp-mpop]';
  const LINK = `${POPUP} a`;

  /** 화면에 보이는 장으로 치고, 앞의 두 카드를 어제 · 오늘 맡은 내 작업으로 바꾼다. */
  const before = (href?: string, day = '2026-12-15') => (): void => {
    vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([{}] as unknown as DOMRectList);
    document.querySelectorAll(CARD).forEach((card, index) => {
      if (index > 1) return;
      card.setAttribute('data-state', 'need');
      card.setAttribute('data-picked-me', '1');
      card.setAttribute('data-picked-day', index ? '2026-12-16' : day);
    });
    if (href) need(document, LINK).setAttribute('href', href);
  };
  const page = 'board-cutter';
  const here = '/erp/production/home?day=2026-12-17&part=cut#pp-mine';
  const scrolls = (seen: { log: unknown[][] }): number => seen.log.filter(([kind]) => kind === 'scrollIntoView').length;
  const play = (scene: Partial<Scene>) => same({ page, swap, steps: [], ...scene });

  it('누르면 옛것처럼 작은 창이 열리고 닫히며, Esc 로 닫으면 단추로 돌아온다', async () => {
    const saw: Record<string, unknown> = {};
    const seen = await play({
      steps: [
        click(CHIP), look(saw, 'open', () => isHidden(POPUP)), click(`${POPUP} p`), click(CHIP), click(CHIP), click('.pp-item'),
        click(CHIP), key('Escape', LINK), look(saw, 'focus', () => document.activeElement === need(document, CHIP)), key('Escape', LINK),
      ],
    });
    expect(changed(seen)).toEqual([true, false, false, true, true, true, true, true, false, false]);
    expect(saw).toEqual({ open: false, focus: true });
  });

  it('보고 있는 날을 가리키는 [보기]는 옛것처럼 다시 읽지 않고 어제 맡은 카드에 테두리를 두른다', async () => {
    const seen = await play({ before: before(here), steps: [click(CHIP), click(LINK)] });
    expect(scrolls(seen)).toBe(1);
    expect(seen.log).toContainEqual(['reached', 'click', true]);
    expect(document.querySelectorAll('.pp-card.is-focus')).toHaveLength(1);
    expect(isHidden(POPUP)).toBe(true);
  });

  it.each([
    ['다른 날', here.replace('12-17', '12-20'), '2026-12-15'],
    ['다른 파트', here.replace('part=cut', 'part=assemble'), '2026-12-15'],
    ['어제 맡은 카드가 없는 날', here, '2026-12-16'],
  ])('%s을 가리키는 [보기]는 옛것처럼 그 주소로 간다', async (_name, href, day) => {
    const seen = await play({ before: before(href, day), steps: [click(CHIP), click(LINK)] });
    expect(scrolls(seen)).toBe(0);
    expect(seen.log).toContainEqual(['reached', 'click', false]);
  });

  it('Ctrl 을 누르고 [보기]를 누르면 옛것처럼 새 탭으로 열게 둔다', async () => {
    const ctrlClick: Step = () => { need(document, LINK).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true })); };
    const seen = await play({ before: before(here), steps: [click(CHIP), ctrlClick] });
    expect(scrolls(seen)).toBe(0);
    expect(seen.log).toContainEqual(['reached', 'click', false]);
  });

  it('다른 날에서 [보기]로 오면 옛것처럼 접힌 묶음을 펼치고 그 카드로 간다', async () => {
    const folded = (): void => {
      before()();
      const card = need(document, CARD);
      const fold = document.createElement('details');
      fold.setAttribute('data-pp-fold', '');
      card.replaceWith(fold);
      fold.append(card);
    };
    const seen = await play({ before: folded, url: here });
    expect(scrolls(seen)).toBe(1);
    expect(need<HTMLDetailsElement>(document, '[data-pp-fold]').open).toBe(true);
  });

  it('주소가 주문을 가리키면 옛것처럼 서버가 테두리를 두른 카드로 간다', async () => {
    const marked = (): void => {
      before()();
      need(document, `${CARD}:nth-of-type(3)`).classList.add('is-focus');
    };
    const seen = await play({ before: marked, url: '/erp/production/home?order=1' });
    expect(scrolls(seen)).toBe(1);
  });

  it('보이는 장이 없으면 옛것처럼 아무 데도 가지 않는다', async () => {
    const hidden = (): void => { before()(); vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([] as unknown as DOMRectList); };
    expect(scrolls(await play({ before: hidden, url: here }))).toBe(0);
  });
});
