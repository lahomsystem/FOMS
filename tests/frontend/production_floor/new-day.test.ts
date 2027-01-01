/** 화면을 켜 둔 채 날이 바뀐 아침. 화면은 2026-12-16 에 그린 것이고 첫 날 줄은 내일(12-17)이다. */
import { describe, expect, it, vi } from 'vitest';
import type { Log } from './browser';
import { click, type Step, wait } from './home-screen';
import { type DayAnswer, dayOf, days, find, leave, setOnline, textOf } from './home-scene';

const DRAWN = '2026-12-16';
const TODAY = '2026-12-17';
const NEXT = '2026-12-18';
const HOUR = 3600000;
const pick = (day: string): Step => click(`[data-foms-home-daybtn="${day}"]`);
const told: DayAnswer = { html: '{}', today: TODAY };
const shell = (log: Log): void => {
  vi.stubGlobal('FOMS_ERP_SHELL', {
    syncRenderedUrl: () => undefined,
    isShellFragmentSwapUrl: () => true,
    navigateByShell: async (url: string, options: unknown) => { log.push(['shell', url, options]); },
  });
};
const run = (answers: (DayAnswer | 'cut')[], steps: Step[], before: (log: Log) => void = shell) => days('date-lead', answers, steps, { before });
const urls = (seen: { log: unknown[][] }, kind: string): unknown[] => seen.log.filter(([name]) => name === kind).map(([, url]) => url);
const COUNTS = 'https://foms.test/erp/production/home?view=counts';
/** 이튿날 아침 8시에 태블릿을 깨운다. */
const wake: Step = () => {
  vi.setSystemTime(new Date('2026-12-17T08:00:00+09:00'));
  document.dispatchEvent(new Event('visibilitychange'));
};
const openWindow = (open: boolean): Step => () => {
  document.querySelector('#열린창')?.remove();
  if (open) document.body.insertAdjacentHTML('beforeend', '<div id="열린창"><div aria-modal="true"></div></div>');
};
const unsaved = (value: () => boolean): void => { vi.stubGlobal('fomsUnsaved', { pen: value }); };

describe('날이 바뀐 화면', () => {
  it('깨우면 서버에 오늘을 묻고 지금 주소를 셸로 새로 받는다', async () => {
    const seen = await run([told], [wake]);
    expect(urls(seen, 'fetch')).toEqual([COUNTS]);
    expect(seen.log).toContainEqual(['shell', 'https://foms.test/erp/production/home', { bypassCache: true, replaceHistory: true }]);
  });

  it('켜 둔 채 자정이 지나도 1분 안에 새로 받는다', async () => {
    const seen = await run([told], [wait(10 * HOUR + 60000)]);
    expect([urls(seen, 'fetch').length, urls(seen, 'shell').length]).toEqual([1, 1]);
  });

  it('날이 그대로면 아무것도 묻지 않는다', async () => {
    const seen = await run([], [wait(9 * HOUR), () => { document.dispatchEvent(new Event('visibilitychange')); }]);
    expect([urls(seen, 'fetch'), urls(seen, 'shell')]).toEqual([[], []]);
  });

  it('셸이 없으면 화면을 다시 연다', async () => {
    const seen = await run([told], [wake], () => undefined);
    expect(urls(seen, 'replace')).toHaveLength(1);
  });

  it('태블릿 시계만 틀렸으면 그대로 두고 10분 뒤에나 다시 묻는다', async () => {
    const seen = await run([{ ...told, today: DRAWN }, { ...told, today: DRAWN }], [wake, wait(9 * 60000), wait(2 * 60000)]);
    expect([urls(seen, 'fetch').length, urls(seen, 'shell').length]).toEqual([2, 0]);
  });

  it('끊겨서 못 물었으면 1분쯤 뒤 다시 묻고, 끊긴 동안에는 묻지 않는다', async () => {
    const seen = await run(['cut', told], [
      () => setOnline(false), wake, wait(3 * 60000), () => setOnline(true), wait(60000), wait(2 * 60000)]);
    expect([urls(seen, 'fetch').length, urls(seen, 'shell').length]).toEqual([2, 1]);
  });

  it('크게 보기나 창이 열려 있으면 닫은 뒤에 새로 받는다', async () => {
    const seen = await run([told], [openWindow(true), wake, wait(30000), (() => { expect(document.querySelector('#열린창')).not.toBeNull(); }), openWindow(false), wait(1000)]);
    expect(urls(seen, 'shell')).toHaveLength(1);
    const still = await run([told], [openWindow(true), wake, wait(30000)]);
    expect(urls(still, 'shell')).toEqual([]);
  });

  it('쓰던 것이 남아 있으면 끝난 뒤에 새로 받는다', async () => {
    let writing = true;
    const seen = await run([told], [() => { writing = true; }, wake, wait(5000), () => { writing = false; }, wait(1000)], (log) => { shell(log); unsaved(() => writing); });
    expect(urls(seen, 'shell')).toHaveLength(1);
    const still = await run([told], [() => { writing = true; }, wake, wait(5000)], (log) => { shell(log); unsaved(() => writing); });
    expect(urls(still, 'shell')).toEqual([]);
  });

  it('쓰던 것을 묻는 함수가 고장 나도 새로 받는다', async () => {
    const seen = await run([told], [wake], (log) => { shell(log); unsaved(() => { throw new Error('고장'); }); });
    expect(urls(seen, 'shell')).toHaveLength(1);
  });

  it('화면을 떠났으면 묻지도 새로 받지도 않는다', async () => {
    expect(urls(await run([], [leave, wake, wait(2 * 60000)]), 'fetch')).toEqual([]);
    const seen = await run([told], [openWindow(true), wake, leave, openWindow(false), wait(5000)]);
    expect(urls(seen, 'shell')).toEqual([]);
  });
});

describe('날이 바뀐 화면에서 날을 누르면', () => {
  it('오늘이 된 줄은 오류 글 없이 그 주소로 화면째 새로 받는다', async () => {
    const seen = await run([{ ...dayOf('recent'), today: TODAY }], [pick(TODAY)], (log) => {
      shell(log);
      find(`[data-foms-home-daypane="${TODAY}"]`).remove(); // 다른 날을 보던 화면이라 아직 받지 않은 날이다.
    });
    expect(urls(seen, 'shell')).toEqual([`https://foms.test/erp/production/home?day=${TODAY}`]);
    expect(find('[data-foms-home-dayerr]').hidden).toBe(true);
  });

  it('다른 날을 눌러도 화면째 새로 받는다', async () => {
    const seen = await run([{ ...dayOf(NEXT), today: TODAY }], [pick(NEXT)]);
    expect(urls(seen, 'shell')).toEqual([`https://foms.test/erp/production/home?day=${NEXT}`]);
    expect(urls(seen, 'loaded')).toEqual([]);
  });

  it('날이 그대로면 그날 목록만 끼운다', async () => {
    const seen = await run([{ ...dayOf(NEXT), today: DRAWN }], [pick(NEXT)]);
    expect([urls(seen, 'shell').length, urls(seen, 'loaded').length]).toEqual([0, 1]);
  });

  it('쓰던 것이 남아 있으면 받는 중에 멈추지 않고, 끝난 뒤 새로 받는다', async () => {
    let writing = true;
    const steps: Step[] = [() => { writing = true; }, pick('later'), () => { writing = false; }, wait(1000)];
    const seen = await run([{ ...dayOf('recent'), today: TODAY }], steps, (log) => { shell(log); unsaved(() => writing); });
    expect(urls(seen, 'shell')).toEqual(['https://foms.test/erp/production/home?day=later']);
    expect(textOf('[data-foms-home-dayerr]')).toContain('그날을 받지 못했어요');
    expect(find('[data-foms-home-dayload]').hidden).toBe(true);
  });
});
