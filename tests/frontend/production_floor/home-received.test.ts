import { describe, expect, it, vi } from 'vitest';
import { fire, type Step, wait } from './home-screen';
import { find, home, leave, setOnline, textOf } from './home-scene';

const PAGE = 'defects-lead';
const SYNC = '[data-foms-home-sync]';
const NOW = Date.parse('2026-12-16T14:00:00+09:00');
const MINUTE = 60_000;
const clockOf = (at: number): string => {
  const time = new Date(at);
  return `${String(time.getHours()).padStart(2, '0')}:${String(time.getMinutes()).padStart(2, '0')}`;
};
/** 문서를 연 때를 정한다. */
const opened = (at: number) => (): void => { vi.stubGlobal('performance', { timeOrigin: at, now: () => 0 }); };
const tell = (name: string): Step => fire(() => document, () => new CustomEvent(name));
const connection = (on: boolean): Step => () => {
  setOnline(on);
  window.dispatchEvent(new Event(on ? 'online' : 'offline'));
};
/** 옛것과 새것을 차례로 돌리므로 새것이 보인 글은 뒤쪽에 쌓인다. */
const seenTexts = (into: string[]): Step => () => { into.push(textOf(SYNC)); };
/** 셸이 끼운 화면처럼 본문에 확인한 때를 적는다. */
const stampedAt = (at: number): void => {
  const main = document.createElement('div');
  main.id = 'main-content';
  main.setAttribute('data-foms-shell-checked-at', String(at));
  const root = find('[data-foms-prod-home]');
  root.replaceWith(main);
  main.append(root);
};

describe('받은 시각', () => {
  it('1분마다 바꾸고 10분이 지나면 낡은 것으로 보인다', async () => {
    const texts: string[] = [];
    const look = seenTexts(texts);
    await home(PAGE, [], [look, wait(MINUTE), look, wait(8 * MINUTE), look, () => { texts.push(find(SYNC).className); }, wait(MINUTE), look], { before: opened(NOW) });
    expect(texts.slice(-5)).toEqual(['방금 받음', '1분 전에 받음', '9분 전에 받음', 'foms-prod-home__sync', '10분 전에 받음']);
    expect(find(SYNC).classList.contains('is-stale')).toBe(true);
  });

  it('연 때를 알 수 없는 브라우저에서는 스크립트가 돈 때로 센다', async () => {
    await home(PAGE, [], [wait(2 * MINUTE)], { before: opened(0) });
    expect(textOf(SYNC)).toBe('2분 전에 받음');
  });

  it('셸이 끼운 화면은 셸이 확인한 때로 세고, 다시 확인하면 바로 고친다', async () => {
    const texts: string[] = [];
    await home(PAGE, [], [
      seenTexts(texts), () => find('#main-content').setAttribute('data-foms-shell-checked-at', String(NOW)), tell('foms:shell-fragment-checked'),
    ], { before: () => { opened(NOW - 90 * MINUTE)(); stampedAt(NOW - 5 * MINUTE); } });
    expect(texts.slice(-1)).toEqual(['5분 전에 받음']);
    expect(textOf(SYNC)).toBe('방금 받음');
  });

  it('도면 카드를 새로 받으면 그때부터 다시 센다', async () => {
    const texts: string[] = [];
    await home(PAGE, [], [seenTexts(texts), tell('foms:prod-parts-synced'), seenTexts(texts), wait(3 * MINUTE)], { before: opened(NOW - 12 * MINUTE) });
    expect(texts.slice(-2)).toEqual(['12분 전에 받음', '방금 받음']);
    expect(textOf(SYNC)).toBe('3분 전에 받음');
  });

  it('끊기면 받은 시각만 보이고, 이어지면 되돌린다', async () => {
    const at = NOW - 4 * MINUTE;
    const texts: string[] = [];
    await home(PAGE, [], [connection(false), seenTexts(texts), () => { texts.push(textOf('[data-foms-home-sync-at]')); }, connection(true)], { before: opened(at) });
    expect(texts.slice(-2)).toEqual([clockOf(at), clockOf(at)]);
    expect(textOf(SYNC)).toBe('4분 전에 받음');
    expect(find('[data-foms-prod-home]').classList.contains('is-offline')).toBe(false);
  });

  it('끊긴 채로 열면 처음부터 끊긴 모습이다', async () => {
    await home(PAGE, [], [], { before: () => { opened(NOW)(); setOnline(false); } });
    expect(find('[data-foms-prod-home]').classList.contains('is-offline')).toBe(true);
  });

  it('영어 화면에서는 영어로 보인다', async () => {
    await home('date-english', [], [wait(MINUTE)], { before: opened(NOW) });
    expect(textOf(SYNC)).toMatch(/1/);
    expect(textOf(SYNC)).not.toMatch(/[가-힣]/);
  });

  it('도면 카드를 받은 때는 다른 탭으로 옮겨도 이어지고, 떠난 화면은 더 고치지 않는다', async () => {
    // 옛 스크립트는 문서에 한 번만 붙어 다시 돌지 않으므로 새 코드만 본다.
    vi.useFakeTimers({ now: NOW });
    opened(NOW - 30 * MINUTE)();
    const show = async (): Promise<HTMLElement> => {
      document.body.innerHTML = '<div data-foms-prod-home><span data-foms-home-sync></span></div>';
      vi.resetModules();
      (await import('../../../frontend/production_floor/home/home-received')).startReceived();
      return find(SYNC);
    };
    const first = await show();
    expect(first.textContent).toBe('30분 전에 받음');
    document.dispatchEvent(new CustomEvent('foms:prod-parts-synced'));
    vi.advanceTimersByTime(2 * MINUTE);
    expect(first.textContent).toBe('2분 전에 받음');
    await leave();
    expect(vi.getTimerCount()).toBe(0);
    const second = await show();
    expect(second.textContent).toBe('2분 전에 받음');
    await leave();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });
});
