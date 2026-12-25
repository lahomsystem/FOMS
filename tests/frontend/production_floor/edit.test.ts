import { afterEach, describe, expect, it, vi } from 'vitest';
import { find } from './home-scene';
import { changed, click, fire, same, type Scene, type Seen, type Step, together, wait } from './home-screen';

const BUTTON = '[data-foms-prod-edit]';
/** 서버가 단추에 적어 준 시각. */
const SERVED = 1797397200;
const TAIL = 'path=/erp/production;SameSite=Lax;Secure';

afterEach(() => { vi.restoreAllMocks(); });

const recordCookie = (log: unknown[][]): void => {
  vi.spyOn(document, 'cookie', 'set').mockImplementation((text) => { log.push(['cookie', text]); });
};

function edit(page: string, steps: Step[], extra: Partial<Scene> = {}): Promise<Seen> {
  return same({
    page, steps,
    scripts: ['edit'],
    swap: {
      edit: async () => {
        const root = find('[data-foms-prod-home], [data-foms-prod-sheet-page]');
        (await import('../../../frontend/production_floor/home/edit')).startEdit(root);
      },
    },
    before: recordCookie,
    ...extra,
  });
}

const cookies = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'cookie').map(([, text]) => text);
const reloads = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'reload').length;
const press = (selector: string): Step => fire(() => find(selector), () => new MouseEvent('click', { bubbles: true, cancelable: true }));

describe('PC 화면의 [고치기]', () => {
  it.each(['date-pc', 'sheet-pc-7'])('%s 에서 누르면 쿠키를 심고 다시 받는다', async (page) => {
    const seen = await edit(page, [click(BUTTON)]);
    expect(cookies(seen)).toEqual([`foms_prod_edit=${SERVED};${TAIL}`]);
    expect(reloads(seen)).toBe(1);
    expect(find(BUTTON)).toHaveProperty('disabled', true);
  });

  it('켠 시각은 서버 시각에 화면이 뜬 뒤 흐른 시간을 더한다', async () => {
    const seen = await edit('date-pc', [wait(5900), click(BUTTON)]);
    expect(cookies(seen)).toEqual([`foms_prod_edit=${SERVED + 5};${TAIL}`]);
  });

  it('기기 시계가 뒤로 가도 서버 시각보다 앞당기지 않는다', async () => {
    const seen = await edit('date-pc', [() => { vi.setSystemTime(new Date('2026-12-16T13:00:00+09:00')); }, click(BUTTON)]);
    expect(cookies(seen)).toEqual([`foms_prod_edit=${SERVED};${TAIL}`]);
  });

  it('나중에 끼운 단추는 흐른 시간을 모르므로 서버 시각 그대로 쓴다', async () => {
    const seen = await edit('date-pc', [wait(30000), () => { const old = find(BUTTON); old.replaceWith(old.cloneNode(true)); }, click(BUTTON)]);
    expect(cookies(seen)).toEqual([`foms_prod_edit=${SERVED};${TAIL}`]);
  });

  it('서버 시각이 없으면 기기 시각을 쓴다', async () => {
    const seen = await edit('date-pc', [click(BUTTON)], {
      before: (log) => { recordCookie(log); find(BUTTON).removeAttribute('data-foms-prod-edit-now'); },
    });
    expect(cookies(seen)).toEqual([`foms_prod_edit=${Date.parse('2026-12-16T14:00:00+09:00') / 1000};${TAIL}`]);
  });

  it('https 가 아니면 Secure 를 붙이지 않는다', async () => {
    const seen = await edit('date-pc', [click(BUTTON)], { url: 'http://foms.test/erp/production/home' });
    expect(cookies(seen)).toEqual([`foms_prod_edit=${SERVED};path=/erp/production;SameSite=Lax`]);
  });

  it('두 번 눌러도 한 번만 다시 받고, 다른 곳을 누르면 아무 일도 없다', async () => {
    const seen = await edit('date-pc', [click('h1, h2, p'), together(press(BUTTON), press(BUTTON))]);
    expect(changed(seen)).toEqual([false, true]);
    expect(cookies(seen)).toHaveLength(1);
    expect(reloads(seen)).toBe(1);
  });

  it('쿠키를 못 쓰면 화면을 그대로 두고 다시 누를 수 있다', async () => {
    const seen = await edit('date-pc', [click(BUTTON)], {
      before: () => { vi.spyOn(document, 'cookie', 'set').mockImplementation(() => { throw new Error('막힘'); }); },
    });
    expect(seen.log).toEqual([['reached', 'click', true]]);
    expect(find(BUTTON)).toHaveProperty('disabled', false);
  });
});

it.each([0, 1])('[고치는 중]과 [그만 고치기]는 쿠키를 지우고 다시 받는다 (%i)', async (nth) => {
  const seen = await edit('date-pc-edit', [click(BUTTON, nth)]);
  expect(cookies(seen)).toEqual([`foms_prod_edit=;max-age=0;${TAIL}`]);
  expect(reloads(seen)).toBe(1);
});

it('화면을 떠나면 누르기를 더 듣지 않는다', async () => {
  const add = vi.spyOn(document, 'addEventListener');
  const remove = vi.spyOn(document, 'removeEventListener');
  const root = document.createElement('div');
  document.body.replaceChildren(root);
  (await import('../../../frontend/production_floor/home/edit')).startEdit(root);
  root.remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  const listener = add.mock.calls.find(([name]) => name === 'click')?.[1];
  expect(listener).toBeTypeOf('function');
  expect(remove).toHaveBeenCalledWith('click', listener);
});
