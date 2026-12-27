import { describe, expect, it, vi } from 'vitest';
import { find } from './home-scene';
import { changed, click, fire, type Step } from './home-screen';
import { kinds, lead, linkOf, paneOf, row, shownPane, useShell } from './steps-scene';

const RELOAD = '[data-foms-home-reload]';
const HOME = '/erp/production/home?tab=steps';
const press = (selector: string, options: MouseEventInit): Step => (
  fire(() => find(selector), () => new MouseEvent('click', { bubbles: true, cancelable: true, ...options })));

describe('줄 고르기', () => {
  it('고른 표시와 주소와 [다시 받기]를 그 주문으로 바꾼다', async () => {
    const seen = await lead([click(linkOf('1'))], { panes: [paneOf('1')], before: useShell });
    expect(find(row('1')).getAttribute('aria-current')).toBe('true');
    expect(find(row('14')).hasAttribute('aria-current')).toBe(false);
    expect(kinds(seen, 'replaceState')).toEqual([[null, `${HOME}&order=1`]]);
    expect(kinds(seen, 'sync')).toHaveLength(1);
    expect(find(RELOAD).getAttribute('href')).toBe(`${HOME}&order=1`);
    expect(kinds(seen, 'reached')).toEqual([['click', true]]);
  });

  it('주소를 바꾸지 못해도 판은 바뀐다', async () => {
    await lead([click(row('1'))], { panes: [paneOf('1')], before: () => {
      vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
    } });
    expect(shownPane('cut')).toEqual(['1']);
    expect(find(RELOAD).getAttribute('href')).toBe(`${HOME}&order=1`);
  });

  it.each([
    ['Ctrl 과 함께', linkOf('1'), { ctrlKey: true }],
    ['맥의 Command 와 함께', linkOf('1'), { metaKey: true }],
    ['Shift 와 함께', linkOf('1'), { shiftKey: true }],
    ['가운데 단추로', linkOf('1'), { button: 1 }],
    ['도면 링크를', `${row('1')} [data-foms-step-cards]`, {}],
  ])('%s 누르면 줄을 고르지 않고 링크에 맡긴다', async (_name, selector, options) => {
    const seen = await lead([press(selector, options)]);
    expect(changed(seen)).toEqual([false]);
    expect(kinds(seen, 'reached')).toEqual([['click', false]]);
  });

  it('줄이 아닌 곳을 누르면 아무 일도 없다', async () => {
    expect(changed(await lead([click('[data-foms-home-status]')]))).toEqual([false]);
  });

  it('태블릿을 세웠으면 이름은 작업 시트로 가고 줄은 그대로다', async () => {
    const seen = await lead([click(linkOf('1')), click(row('3'))], { upright: true });
    expect(kinds(seen, 'go')).toEqual([['/erp/production/sheet/1']]);
    expect(changed(seen)).toEqual([false, false]);
  });

  it('판을 받는 부품이 없으면 줄 링크에 맡긴다', async () => {
    const { same } = await import('./home-screen');
    const seen = await same({
      page: 'steps-lead', scripts: ['home-steps'], steps: [click(linkOf('1'))],
      swap: { 'home-steps': async () => {
        find('[data-foms-prod-home]').setAttribute('data-foms-home-steps-bound', '1');
        (await import('../../../frontend/production_floor/home/steps')).startSteps();
      } },
      before: () => { vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([{}] as unknown as DOMRectList); },
    });
    expect(changed(seen)).toEqual([false]);
    expect(kinds(seen, 'reached')).toEqual([['click', false]]);
  });
});

describe('공정 탭과 판', () => {
  it('탭을 바꾸면 그 공정에서 고른 주문의 주소로 맞추고, 빈 공정이면 탭 주소만 남긴다', async () => {
    const seen = await lead([click('[data-foms-home-steptab="assemble"]'), click('[data-foms-home-steptab="inspect"]')]);
    expect(kinds(seen, 'replaceState').map(([, url]) => url)).toEqual([`${HOME}&order=15`, HOME]);
  });

  it('공정 칸이 없는 탭도 주소만 맞춘다', async () => {
    const seen = await lead([click('[data-foms-home-steptab="inspect"]')], { before: () => { find('[data-foms-home-stepq="inspect"]').remove(); } });
    expect(kinds(seen, 'replaceState').map(([, url]) => url)).toEqual([HOME]);
  });

  it('주소로 연 주문의 공정을 지난번에 본 공정보다 먼저 연다', async () => {
    await lead([], { local: { 'foms-prod-step-tab': 'inspect' }, before: () => {
      find('[data-foms-prod-home]').insertAdjacentHTML('beforeend', '<i hidden data-foms-home-step-pin="assemble"></i>');
    } });
    expect(localStorage.getItem('foms-prod-step-tab')).toBe('assemble');
    expect(find('[data-foms-home-steptab].is-on').getAttribute('data-foms-home-steptab')).toBe('assemble');
  });

  it('[보류]를 누르면 그 판의 주문으로 주소를 맞추고, 판의 다른 곳은 그대로 둔다', async () => {
    const pane = '[data-foms-step-pane="14"]';
    const seen = await lead([click('[data-hold]'), click(pane)], { before: () => {
      find(pane).insertAdjacentHTML('beforeend', '<button type="button" data-hold data-tablet-sheet-action="none">보류</button>');
    } });
    expect(kinds(seen, 'replaceState').map(([, url]) => url)).toEqual([`${HOME}&order=14`]);
  });

  it('그림을 누르면 원본을 모두 크게 연다', async () => {
    const open = vi.fn();
    const VIEW = '[data-foms-step-view]';
    await lead([click(VIEW), () => { find(VIEW).setAttribute('data-foms-step-view', '[]'); }, click(VIEW)], {
      before: () => { vi.stubGlobal('GlobalImageViewer', { open }); },
    });
    expect(open).toHaveBeenCalledTimes(2); // 옛것과 새것이 한 번씩
    expect(open.mock.calls[1]).toEqual(open.mock.calls[0]);
    expect(open).toHaveBeenCalledWith([expect.objectContaining({ view_url: '/api/files/view/orders/14/drawing/1.png' })], 0);
  });

  it('내 공정 탭이 아닌 화면에서는 아무것도 하지 않는다', async () => {
    const seen = await lead([click(row('1'))], { before: () => { find('[data-foms-step-base]').removeAttribute('data-foms-step-base'); }, scripts: ['home-steppane', 'home-steps'], });
    expect(changed(seen)).toEqual([false]);
  });
});
