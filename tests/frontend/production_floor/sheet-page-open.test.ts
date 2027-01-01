import { describe, expect, it, vi } from 'vitest';
import type { Log } from './browser';
import { find, setOnline, textOf } from './home-scene';
import { changed, click, key, ok, play, refuse, sentOf, type Step, together } from './home-screen';
import { chip, NET, PAGE, REASONS, sheet, start, STATUS, step, swapped, useCells, useChips, useViewer } from './sheet-page-scene';

const CAPTION = '[data-foms-sheet-dwg-cap]';
const TOGGLE = '[data-foms-sheet-defect-toggle]';
const RECENT = '[data-foms-sheet-defect-recent]';
const thumb = (at: number): string => `[data-foms-sheet-dwg-th="${at}"]`;
const online = (on: boolean): Step => () => {
  setOnline(on);
  window.dispatchEvent(new Event(on ? 'online' : 'offline'));
};
const keysOf = (seen: { log: Log }): unknown[] => seen.log.filter(([kind]) => kind === 'fetch').map(([, , init]) => (init as { headers: Record<string, string> }).headers['Idempotency-Key']);

describe('도면을 넘길 때', () => {
  it('작은 그림 · 앞뒤 단추 · 화살표로 넘기고 끝에서 처음으로 돌아간다', async () => {
    const seen = await sheet('sheet-lead-1', [], [
      click(`${thumb(2)} span`), click('[data-foms-sheet-dwg-next]'), click('[data-foms-sheet-dwg-prev]'), key('ArrowRight'), key('ArrowRight'), key('ArrowLeft'), key('ArrowLeft'), key('Enter')]);
    expect(changed(seen)).toEqual([true, true, true, true, true, true, true, false]);
    expect(textOf(CAPTION)).toBe('도면 3 / 3 · 화장대');
    expect(find(thumb(2)).classList.contains('is-on')).toBe(true);
  });

  it('글을 적는 중이면 화살표로 넘기지 않는다', async () => {
    const seen = await sheet('sheet-lead-1', [], [key('ArrowRight', `${PAGE} input`)]);
    expect(changed(seen)).toEqual([false]);
  });

  it('서버가 정한 글이 있으면 그 글을 적고, 번호와 제목이 없으면 순서만 적는다', async () => {
    const before = (): void => {
      find(thumb(1)).setAttribute('data-foms-sheet-dwg-cap', 'AS 도면 1 / 2');
      for (const name of ['no', 'title']) find(thumb(2)).removeAttribute(`data-foms-sheet-dwg-${name}`);
      find(thumb(2)).removeAttribute('data-foms-erp-attachment-label');
    };
    const seen = await sheet('sheet-lead-1', [], [click(thumb(1)), click(thumb(2))], { before });
    expect(seen.shots[1]?.[1].html).toContain('AS 도면 1 / 2 · 화장대');
    expect(textOf(CAPTION)).toBe('도면 3 / 3');
  });

  it('분할시공 주문은 도면마다 시공일을 바꿔 적고, 시공일을 모르는 도면에서는 감춘다', async () => {
    const badge = '[data-foms-sheet-dwg-round]';
    const before = (): void => {
      find(CAPTION).insertAdjacentHTML('afterend', '<span class="spl-b" data-foms-sheet-dwg-round>1/6 시공</span>');
      ['1/6 시공', '12/28 시공 끝', ''].forEach((words, at) => { find(thumb(at)).setAttribute('data-foms-sheet-dwg-round-words', words); });
      find(thumb(1)).insertAdjacentHTML('beforeend', '<span class="spl-t is-done">시공 끝</span>');
    };
    const look = (): unknown[] => [textOf(badge), find(badge).hidden, find(badge).className];
    await sheet('sheet-lead-1', [], [click(thumb(1))], { before });
    expect(look()).toEqual(['12/28 시공 끝', false, 'spl-b is-done']);
    await sheet('sheet-lead-1', [], [click(thumb(2))], { before });
    expect(look()).toEqual(['', true, 'spl-b']);
    await sheet('sheet-lead-1', [], [click(thumb(1)), click(thumb(0))], { before });
    expect(look()).toEqual(['1/6 시공', false, 'spl-b']);
  });

  it('누르면 보던 도면부터 크게 열고, 보는 창이 없으면 그대로 둔다', async () => {
    const steps = [click(thumb(1)), click('[data-foms-sheet-dwg-open]')];
    const seen = await sheet('sheet-lead-1', [], steps, { before: useViewer });
    const [[, photos, at] = []] = seen.log.filter(([kind]) => kind === 'viewer');
    expect(at).toBe(1);
    expect((photos as { view_url: string; download_url: string; filename: string }[])[1]).toEqual({
      view_url: '/api/files/view/orders/1/drawing/2.png', download_url: '/api/files/download/orders/1/drawing/2.png', filename: '시험손님작업중 2.png' });
    expect((await sheet('sheet-lead-1', [], steps)).log.filter(([kind]) => kind === 'error')).toEqual([]);
  });

  it('도면이 없으면 아무 일도 하지 않는다', async () => {
    const before = (log: Log): void => { useViewer(log); document.querySelectorAll('[data-foms-sheet-dwg-th]').forEach((node) => node.remove()); };
    const seen = await sheet('sheet-lead-1', [], [click('[data-foms-sheet-dwg-next]'), click('[data-foms-sheet-dwg-open]'), key('ArrowRight')], { before });
    expect(changed(seen)).toEqual([false, false, false]);
    expect(seen.log.filter(([kind]) => kind === 'viewer')).toEqual([]);
  });
});

describe('[불량]을 누를 때', () => {
  it('사유를 펼치고, 사유를 누르면 알린 뒤 접는다', async () => {
    const latest = { reason: '파손', by_name: ' 김철수 ', at: '2026-12-16T09:05:00+09:00' };
    const seen = await sheet('sheet-lead-1', [ok({ latest })], [click(TOGGLE), click(TOGGLE), click(TOGGLE), click(chip('')), click(chip('파손'))], { before: useChips });
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/1/production/defect', { reason: '파손' }]]);
    expect(keysOf(seen)).toEqual([expect.stringContaining('0000-')]);
    expect(textOf(RECENT)).toMatch(/^최근 불량 · 파손 · 김철수 12\/1[56] \d\d:05$/);
    expect(textOf(STATUS)).toMatch(/^저장됨 \d\d:00 · 불량을 알렸어요$/);
    expect([find(REASONS).hidden, find(TOGGLE).getAttribute('aria-expanded')]).toEqual([true, 'false']);
  });

  it('첫 화면의 공정 탭에서는 저장한 때 없이 알렸다고만 적는다', async () => {
    const seen = await sheet('steps-lead', [ok({})], [click(TOGGLE), click(chip('자재 불량'))], { before: useChips, scripts: ['sheet-page', 'home', 'sheet-parts'], url: '/erp/production/home' });
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/14/production/defect', { reason: '자재 불량' }]]);
    expect([textOf(RECENT), textOf(STATUS)]).toEqual(['최근 불량 · 자재 불량', '불량을 알렸어요']);
  });

  it('거절하거나 끊기면 까닭을 적고 사유를 펼친 채 둔다', async () => {
    const seen = await sheet('sheet-lead-1', [refuse('못 알려요'), 'cut'], [click(TOGGLE), together(click(chip('파손')), click(chip('자재 불량'))), click(chip('파손'))], { before: useChips });
    expect(sentOf(seen)).toHaveLength(2);
    expect([textOf(NET), textOf(STATUS), find(REASONS).hidden]).toEqual(['연결 끊김', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.', false]);
  });

  it('무작위 이름을 만드는 함수가 없는 브라우저에서는 지금 시각으로 이름을 만든다', async () => {
    const before = (): void => { useChips(); vi.stubGlobal('crypto', {}); };
    const [name] = keysOf(await sheet('sheet-lead-1', [ok({})], [click(chip('파손'))], { before }));
    expect(name).toMatch(/^dfx-\d+-[0-9a-f]+$/);
  });
});

describe('시트를 열고 떠날 때', () => {
  it('연결이 끊기고 이어지는 대로 바꾼다', async () => {
    const seen = await sheet('sheet-lead-1', [], [online(false), online(true)]);
    expect(changed(seen)).toEqual([true, true]);
    expect(textOf(NET)).toBe('연결 좋음');
  });

  it('영어 화면에서는 영어로 적는다', async () => {
    const answer = { steps: [{ key: 'cut', done: false }] };
    await sheet('sheet-english-1', [ok(answer), 'cut'], [click(thumb(1)), click(step('cut')), click(step('edge'))], { before: () => useCells(['cut']) });
    expect(textOf(CAPTION)).toContain('2 / 3');
    expect([textOf(NET), textOf(`${step('cut')} small`), textOf(STATUS)].join('')).not.toMatch(/[가-힣]/);
  });

  it.each([
    ['생산 첫 화면이면 보던 날로', 'https://foms.test/erp/production/home?day=2026-12-24&tab=steps', '/erp/production/home?day=2026-12-24&tab=steps'],
    ['다른 화면이면 첫 화면으로', 'https://foms.test/erp/orders?day=1', '/erp/production/home'], ['다른 사이트면 첫 화면으로', 'https://other.test/erp/production/home?day=1', '/erp/production/home'],
    ['주소가 깨졌으면 첫 화면으로', '깨진 주소', '/erp/production/home']])('온 곳이 %s 돌아간다', async (_why, referrer, href) => {
    await sheet('sheet-lead-1', [], [], { before: () => { vi.spyOn(document, 'referrer', 'get').mockReturnValue(referrer); } });
    expect(find('[data-foms-prod-back]').getAttribute('href')).toBe(href);
  });

  it.each(['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'])('%s 때 새로 온 시트를 맡고, 맡은 시트는 다시 맡지 않는다', async (name) => {
    const add: Step = () => {
      const more = find(PAGE).cloneNode(true) as HTMLElement;
      more.removeAttribute('data-foms-sheet-init');
      more.setAttribute('data-order-id', '99');
      find(PAGE).after(more);
    };
    const seen = await sheet('sheet-lead-1', [ok({}), ok({})], [add, swapped(name), swapped(name), click(chip('파손')), click(chip('파손'), 1)], { before: useChips });
    expect(sentOf(seen)).toEqual(['1', '99'].map((id) => ['POST', `/api/orders/${id}/production/defect`, { reason: '파손' }]));
  });

  it('떠나면 듣기를 모두 떼고, 스크립트가 다시 돌아도 한 번만 듣는다', async () => {
    let left: string[] = [];
    let old: HTMLElement;
    const leave: Step = () => {
      const spies = [document, window].map((target) => vi.spyOn(target, 'removeEventListener'));
      old = find(PAGE);
      const fresh = old.cloneNode(true) as HTMLElement;
      fresh.removeAttribute('data-foms-sheet-init');
      old.replaceWith(fresh);
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
      left = spies.flatMap((spy) => spy.mock.calls.map(([name]) => name));
    };
    const again: Step = async () => { vi.resetModules(); await start(); };
    const scene = { page: 'sheet-lead-1', scripts: ['sheet-page'], swap: { 'sheet-page': start }, before: useChips, answers: [ok({})] };
    const seen = await play('new', { ...scene, steps: [leave, again, key('ArrowRight'), click(chip('파손'))] });
    for (const name of ['online', 'offline', 'keydown', 'foms:erp-shell-fragment-swapped', 'foms:main-content-swapped']) expect(left).toContain(name);
    expect(textOf(CAPTION)).toBe('도면 2 / 3 · 화장대');
    expect(old!.querySelector(CAPTION)?.textContent).toBe('도면 1 / 3 · 붙박이장');
    expect(sentOf(seen)).toHaveLength(1);
  });

  it('첫 화면이 판을 끼운 뒤 부르면 새 시트를 맡는다', async () => {
    let init: () => void = () => undefined;
    const before = (): void => {
      useChips();
      Object.defineProperty(window, 'FomsProductionSheetPage', { configurable: true, enumerable: true, set: (page: { init: () => void }) => { init = page.init; }, get: () => ({ init }) });
    };
    const add: Step = () => {
      const more = find(PAGE).cloneNode(true) as HTMLElement;
      more.removeAttribute('data-foms-sheet-init');
      find(PAGE).after(more);
      init();
    };
    const seen = await sheet('steps-lead', [ok({})], [add, click(chip('파손'), 1)], { before, scripts: ['sheet-page'], url: '/erp/production/home' });
    expect(sentOf(seen)).toHaveLength(1);
  });
});
