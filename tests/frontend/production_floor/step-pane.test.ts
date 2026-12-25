import { describe, expect, it, vi } from 'vitest';
import { find, textOf } from './home-scene';
import { changed, click, type Step, together, wait } from './home-screen';
import { kinds, lead, linkOf, paneHtml, paneOf, row, shownPane, useWords } from './steps-scene';

const WAIT = '[data-foms-home-stepq="cut"] [data-foms-step-wait]';
const TEXT = `${WAIT} [data-foms-step-wait-text]`;
const RETRY = `${WAIT} [data-foms-step-retry]`;
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const GONE = '이 주문은 그사이 다른 공정으로 옮겨졌어요. [다시 받기]를 눌러 주세요.';
const urlOf = (id: string, step = 'cut'): string => `https://foms.test/erp/production/home?tab=steps&order=${id}&view=panel&step=${step}`;
const drop = (selector: string): Step => () => { find(selector).remove(); };

describe('줄을 누르면 판을 받는다', () => {
  it('받는 동안 앞의 판을 숨기고, 받으면 그 판을 보인다', async () => {
    const seen = await lead([click(linkOf('1')), wait(100)], { panes: [paneOf('1', 100)] });
    expect(kinds(seen, 'pane')).toEqual([[urlOf('1'), {
      credentials: 'same-origin', cache: 'no-store', signal: 'signal', headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
    }]]);
    expect(seen.shots[1]?.[0].html).toContain('받는 중이에요…');
    expect(shownPane('cut')).toEqual(['1']);
    expect(find(WAIT)).toHaveProperty('hidden', true);
  });

  it('한 번 받은 판은 다시 받지 않는다', async () => {
    const seen = await lead([click(row('1')), click(row('14')), click(row('1'))], { panes: [paneOf('1')] });
    expect(changed(seen)).toEqual([true, true, true]);
    expect(kinds(seen, 'pane')).toHaveLength(1);
    expect(shownPane('cut')).toEqual(['1']);
  });

  it('잇달아 누르면 마지막 줄만 보이고, 받는 줄을 또 누르면 그대로 기다린다', async () => {
    const seen = await lead([together(click(row('1')), click(row('3')), click(row('3'))), wait(200)], { panes: [paneOf('1', 200), paneOf('3', 100)] });
    expect(kinds(seen, 'pane').map(([url]) => url)).toEqual([urlOf('1'), urlOf('3')]);
    expect(shownPane('cut')).toEqual(['3']);
  });

  it('받는 중에 받아 둔 줄을 누르면 받기를 그만둔다', async () => {
    const seen = await lead([click(row('1')), click(row('14')), wait(200)], { panes: [paneOf('1', 200)] });
    expect(kinds(seen, 'pane')).toHaveLength(1);
    expect(shownPane('cut')).toEqual(['14']);
    expect(find(WAIT)).toHaveProperty('hidden', true);
  });

  it('줄에 주소가 없으면 지금 주소로 받는다', async () => {
    const seen = await lead([click(row('1'))], { panes: [paneOf('1')], before: () => { find(linkOf('1')).removeAttribute('href'); } });
    expect(kinds(seen, 'pane')[0]?.[0]).toBe('https://foms.test/erp/production/home?view=panel&step=cut&order=1');
    expect(shownPane('cut')).toEqual(['1']);
  });

  it('받는 사이 같은 판이 들어와 있으면 겹쳐 끼우지 않는다', async () => {
    const slip: Step = () => { find('[data-foms-home-stepq="cut"] [data-foms-step-panes]').insertAdjacentHTML('afterbegin', paneHtml('1')); };
    await lead([click(row('1')), slip, wait(100)], { panes: [paneOf('1', 100)] });
    expect(shownPane('cut')).toEqual(['1']);
  });

  it('끼운 판을 작업 시트에 맡긴다', async () => {
    const init = vi.fn();
    await lead([click(row('1'))], { panes: [paneOf('1')], before: () => {
      Object.defineProperty(window, 'FomsProductionSheetPage', { configurable: true, enumerable: true, set: () => {}, get: () => ({ init }) });
    } });
    expect(init).toHaveBeenCalledTimes(2); // 옛것과 새것이 한 번씩
  });

  it('작업 시트와 판 자리가 없어도 멈추지 않는다', async () => {
    const seen = await lead([drop(WAIT), click(row('1'))], { panes: [paneOf('1')], scripts: ['home-steppane', 'home-steps'] });
    expect(kinds(seen, 'error')).toEqual([]);
    expect(shownPane('cut')).toEqual(['1']);
  });

  it('알림 글과 단추가 없는 판 자리도 그대로 쓴다', async () => {
    await lead([together(drop(TEXT), drop(RETRY)), click(row('1'))], { panes: [{ status: 500 }] });
    expect(find(WAIT).getAttribute('data-state')).toBe('bad');
  });
});

describe('판을 받지 못했을 때', () => {
  it.each([
    ['끊김', { error: new TypeError('Failed to fetch') }],
    ['서버 오류', { status: 500, id: '1' }],
    ['다른 주문의 머리글', paneOf('3')],
    ['머리글 없음', { html: paneHtml('1') }],
    ['다른 주문의 판', { id: '1', html: paneHtml('3') }],
    ['빈 답', { id: '1' }],
  ])('%s 이면 [다시 해 보기]로 다시 받는다', async (_name, answer) => {
    const seen = await lead([click(row('1')), click(RETRY)], { panes: [answer, paneOf('1')] });
    expect(seen.shots[1]?.[1].html).toContain(OFFLINE);
    expect(seen.shots[1]?.[1].html).toContain('다시 해 보기');
    expect(kinds(seen, 'pane')).toHaveLength(2);
    expect(shownPane('cut')).toEqual(['1']);
  });

  it('다른 공정으로 옮겨 간 주문이면 [다시 받기]로 화면을 새로 받는다', async () => {
    const seen = await lead([click(row('1')), click(RETRY)], { panes: [{ status: 404 }] });
    expect(textOf(TEXT)).toBe(GONE);
    expect(textOf(RETRY)).toBe('다시 받기');
    expect(kinds(seen, 'replace')).toEqual([['https://foms.test/erp/production/home?tab=steps&order=1']]);
  });

  it('[다시 받기] 주소가 없으면 지금 주소로 받는다', async () => {
    const seen = await lead([click(row('1')), drop('[data-foms-home-reload]'), click(RETRY)], { panes: [{ status: 404 }] });
    expect(kinds(seen, 'replace')).toEqual([['https://foms.test/erp/production/home?tab=steps&order=1']]);
  });

  it('브라우저가 화면을 옮기며 끊은 것은 알리지 않는다', async () => {
    await lead([click(row('1'))], { panes: [{ error: new DOMException('그만', 'AbortError') }] });
    expect(textOf(TEXT)).toBe('받는 중이에요…');
  });

  it('영어 화면에서는 영어로 알린다', async () => {
    const seen = await lead([click(row('1')), click(row('3'))], { panes: [{ status: 404 }, { status: 500 }], before: useWords });
    expect(seen.shots[1]?.[1].html).toContain('This order moved to another step. Tap [Refresh].');
    expect(textOf(TEXT)).not.toMatch(/[가-힣]/);
  });
});

describe('공정 탭을 바꿀 때', () => {
  it('고른 줄의 판이 없으면 받고, 받는 중이면 또 받지 않는다', async () => {
    const assemble = click('[data-foms-home-steptab="assemble"]');
    const seen = await lead([assemble, assemble, wait(100)], {
      panes: [paneOf('15', 100)], before: () => { find('[data-foms-step-pane="15"]').remove(); },
    });
    expect(kinds(seen, 'pane').map(([url]) => url)).toEqual([urlOf('15', 'assemble')]);
    expect(shownPane('assemble')).toEqual(['15']);
  });

  it('고른 줄이 보이게 굴리고, 태블릿을 세웠으면 굴리지 않는다', async () => {
    const tabs = [click('[data-foms-home-steptab="assemble"]'), click('[data-foms-home-steptab="inspect"]')];
    const seen = await lead(tabs);
    expect(kinds(seen, 'scrollIntoView').slice(-1)[0]).toEqual([expect.stringContaining('data-foms-home-qrow="15"'), { block: 'nearest', inline: 'nearest' }]);
    expect(kinds(await lead(tabs, { upright: true }), 'scrollIntoView')).toEqual([]);
  });
});
