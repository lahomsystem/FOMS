import { beforeEach, describe, expect, it, vi } from 'vitest';

import { startMenuChoice } from '../../../frontend/company_admin/users/menu-choice';

interface Row { id: string; on: boolean; off?: boolean }

const ROWS: readonly Row[] = [
  { id: 'dashboard', on: true }, { id: 'measure', on: false }, { id: 'as', on: true }, { id: 'history', on: true }, { id: 'pay', on: false, off: true },
];

function pageHtml(rows: readonly Row[], conditional: string): string {
  const lines = rows.map((row) => `<div class="foms-menu-choice__row"><label><input type="checkbox" data-menu-item="${row.id}"
    ${row.on ? 'checked' : ''} ${row.off ? 'disabled' : ''}></label><span data-menu-mark hidden></span></div>`);
  return `<form><div data-menu-team-note hidden></div>
    <fieldset data-menu-choice data-menu-default='["dashboard","measure","pay"]' data-menu-conditional='${conditional}' data-menu-total="5">
      <span data-menu-count></span><button type="button" data-menu-reset><i>팀 기본값으로</i></button>
      <div data-menu-zero hidden><button type="button" data-menu-zero-close></button></div>${lines.join('')}
    </fieldset><button id="save"></button></form>`;
}

/** 화면에 보이는 것. 표시 줄의 모양 이름과 글, 체크, 안내가 보이는지. */
function seen() {
  const all = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)];
  return {
    checks: all('[data-menu-item]').map((box) => (box as HTMLInputElement).checked),
    marks: all('[data-menu-mark]').map((mark) => [mark.className, mark.textContent, mark.hidden]),
    count: all('[data-menu-count]')[0]?.textContent,
    note: all('[data-menu-team-note]')[0]?.hidden,
    zero: all('[data-menu-zero]')[0]?.hidden,
  };
}

const click = (selector: string) => () => { document.querySelector<HTMLElement>(selector)?.click(); };
const press = (id: string) => click(`[data-menu-item="${id}"]`);
const save = () => { document.querySelector('form')?.dispatchEvent(new Event('submit', { cancelable: true })); };

const ACTIONS: Readonly<Record<string, readonly (() => void)[]>> = {
  '줄을 켜고 끈다': [press('measure'), press('dashboard'), press('dashboard'), press('pay')],
  '팀 기본값으로 되돌린다': [press('dashboard'), click('[data-menu-reset] i'), save],
  '모두 끄고 저장한 뒤 안내를 닫는다': [press('dashboard'), press('as'), press('history'), save, click('[data-menu-zero-close]'), save],
  '때에 따라 보이는 줄만 남긴다': [press('dashboard'), press('history'), save],
  '안내가 뜬 채로 다시 켠다': [press('dashboard'), press('as'), press('history'), save, press('measure'), save],
  '안내가 뜬 채로 되돌린다': [press('dashboard'), press('as'), press('history'), save, click('[data-menu-reset]')],
};

/** 형을 적은 파일이 없는 옛 스크립트라 주소를 글로 넘겨 부른다. */
const OLD_SCRIPT: string = '../../../static/js/admin/user-menu-choice.js';

async function run(side: 'old' | 'new', html: string, actions: readonly (() => void)[]) {
  document.body.innerHTML = html;
  if (side === 'old') await import(/* @vite-ignore */ OLD_SCRIPT);
  else document.querySelectorAll<HTMLElement>('[data-menu-choice]').forEach(startMenuChoice);
  const refused: boolean[] = [];
  document.querySelector('form')?.addEventListener('submit', (event) => {
    refused.push(event.defaultPrevented);
    event.preventDefault();
  });
  const steps = [seen()];
  for (const act of actions) {
    act();
    steps.push(seen());
  }
  return { steps, refused };
}

beforeEach(() => { vi.resetModules(); });

describe('옛 스크립트와 같은 일을 한다', () => {
  for (const [name, actions] of Object.entries(ACTIONS)) {
    for (const conditional of ['["as"]', '[]']) {
      it(`${name} (때에 따라 보이는 줄 ${conditional})`, async () => {
        const html = pageHtml(ROWS, conditional);
        expect(await run('new', html, actions)).toEqual(await run('old', html, actions));
      });
    }
  }
});

it('팀 기본값과 다른 줄에만 표시를 붙이고, 못 고르는 줄은 세지 않는다', async () => {
  const { steps } = await run('new', pageHtml(ROWS, '[]'), []);
  expect(steps[0]?.count).toBe('5개 중 3개 보임');
  expect(steps[0]?.marks.map(([, text]) => text)).toEqual(['', '이 사람만 숨김', '이 사람만 보임', '이 사람만 보임', '']);
  expect(steps[0]?.note).toBe(false);
});

it('보이는 메뉴가 하나도 없으면 보내지 않고, 하나라도 켜면 보낸다', async () => {
  const { steps, refused } = await run('new', pageHtml(ROWS, '["as"]'), [press('dashboard'), press('history'), save, press('measure'), save]);
  expect(refused).toEqual([true, false]);
  expect(steps.map((step) => step.zero)).toEqual([true, true, true, false, true, true]);
});

it('안내를 띄울 때만 옛것처럼 그 자리로 화면을 옮긴다', async () => {
  const moved = vi.spyOn(HTMLElement.prototype, 'scrollIntoView').mockImplementation(() => {});
  const actions = [press('dashboard'), press('history'), save, click('[data-menu-zero-close]'), press('measure')];
  const calls: unknown[][] = [];
  for (const side of ['old', 'new'] as const) {
    moved.mockClear();
    await run(side, pageHtml(ROWS, '["as"]'), actions);
    calls.push([...moved.mock.calls]);
  }
  expect(calls).toEqual([[[{ block: 'center' }]], [[{ block: 'center' }]]]);
  moved.mockRestore();
});

it('팀 기본값을 알려 주는 속성이 없어도 옛것처럼 빈 목록으로 본다', async () => {
  const html = pageHtml(ROWS, '[]').replace(/ data-menu-(default|conditional)='[^']*'/g, '');
  const shown = await run('new', html, [press('measure'), save]);
  expect(shown).toEqual(await run('old', html, [press('measure'), save]));
  expect(shown.steps[0]?.marks.map(([, text]) => text)).toEqual(['이 사람만 보임', '', '이 사람만 보임', '이 사람만 보임', '']);
});

it('메뉴 줄이 아닌 칸을 바꾸면 안내를 그대로 둔다', async () => {
  const html = pageHtml(ROWS, '["as"]').replace('<span data-menu-count></span>', '<span data-menu-count></span><input id="other">');
  const change = () => { document.querySelector('#other')?.dispatchEvent(new Event('change', { bubbles: true })); };
  const actions = [press('dashboard'), press('history'), save, change];
  const shown = await run('new', html, actions);
  expect(shown).toEqual(await run('old', html, actions));
  expect(shown.steps[actions.length]?.zero).toBe(false);
});
