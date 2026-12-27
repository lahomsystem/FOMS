/** 양식 칸에 보이는 것과 적은 것이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { drawing, everything, sameInBoth, shown, type Hands } from './both-wizards';
import { exact, mixer } from './mixed-values';

const UIS = ['v1', 'v2'] as const;
const PHONES = ['010-1111-2222 /010-3333-4444', '010-1111-2222', '010-1111-2222,\n02-333-4444;1', '01011112222/011-1111-2222', ' / ', ''];
const cell = (key: string): HTMLElement => document.querySelector<HTMLElement>(`[data-dws-form-key="${key}"]`)!;
const box = (key: string): HTMLElement => document.querySelector<HTMLElement>(`[data-dws-check="${key}"]`)!;
/** 지금 양식에는 체크하는 칸이 없지만 코드는 아직 다룬다. 예전 양식처럼 칸을 놓아 본다. */
const addBoxes = (): void => {
  ['d_site', 'p_etc', 'p_prod', 'p_glass'].forEach((key) => {
    const made = document.createElement('i');
    made.setAttribute('data-dws-check', key);
    document.getElementById('dws-form')!.appendChild(made);
  });
};
const send = (target: Element, type: string): void => { target.dispatchEvent(new Event(type, { bubbles: true })); };
const image = (id: string, x: number, y: number): object => ({ id, type: 'image', key: `orders/1/${id}.png`, x, y, w: 100, h: 80, natural_w: 400, natural_h: 300 });

test.each(UIS)('%s 에서 저장된 값이 칸마다 옛것과 같게 보인다', async (ui) => {
  const mix = mixer(11);
  const forms = Array.from({ length: 60 }, () => mix.build({
    phone: PHONES, page_no: ['', '-', ' - ', '3', ' 12 ', '1-1', null, 2], customer_name: ['CLAUDE-TEST-손님', null, 3], misc: ['<b>굵게</b>', '두\n줄'], order_list_on: ['1', '', null],
    checks: [null, {}, { d_site: true, p_etc: false }, { p_light: 1 }], logo: ['haud', 'orderer:3', null], cell_font: [16, 20, null], layout: [null, { top: 700 }],
  }));
  await sameInBoth({ ui, ...drawing([]) }, (hands) => forms.flatMap((form, index) => {
    hands.state.sheets = [0, 1].map((at) => ({ ...hands.state.sheets[0]!, id: `s${at}`, form: structuredClone(at ? form : { page_no: index % 2 ? '-' : '7' }) as never }));
    return [0, 1].map((at) => { hands.set('current', at); hands.call('renderForm'); return shown('dws-form'); });
  }), addBoxes);
});

test('양식이 없는 시트와 시트가 없는 도면에서도 옛것과 같다', async () => {
  await sameInBoth(drawing([]), (hands) => {
    delete (hands.state.sheets[0] as { form?: unknown }).form;
    hands.call('renderForm');
    const first = shown('dws-form');
    hands.state.sheets = [];
    ['renderForm', 'addPreset', 'setLogo', 'resetTableLayout'].forEach((name) => { hands.call(name, 'EP'); });
    hands.call('bumpCellFont', 1);
    hands.call('syncEditable', cell('misc'));
    box('d_site').click();
    send(document.getElementById('dws-orderlist-on')!, 'change');
    return [first, everything(hands)];
  }, addBoxes);
});

test('발주 리스트를 켰다고 보는 값이 옛것과 같다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => ['1', '0', '', undefined, 1].map((value) => {
    (hands.state.sheets[0]!.form as { order_list_on?: unknown }).order_list_on = value;
    hands.call('renderForm');
    return (document.getElementById('dws-orderlist-on') as HTMLInputElement).checked;
  }));
  expect(seen).toEqual(['true', 'false', 'false', 'false', 'false']);
});

function write(hands: Hands): unknown[] {
  const seen: unknown[] = [];
  const type = (key: string, words: string): void => { cell(key).textContent = words; send(cell(key), 'input'); seen.push(everything(hands)); };
  send(cell('misc'), 'focus');
  type('misc', '첫'); type('misc', '첫 글');
  send(cell('misc'), 'focus');
  type('misc', '');
  type('phone', '010-1111-2222');
  ['d_site', 'd_site', 'p_etc'].forEach((key) => { box(key).click(); seen.push(everything(hands)); });
  (hands.state.sheets[0]!.form as { checks?: unknown }).checks = undefined;
  box('p_prod').click();
  hands.call('wireFormEditing');   // 다시 걸어도 한 번만 바뀐다
  box('p_glass').click();
  document.getElementById('dws-logo-cell')!.click();
  return [...seen, everything(hands), shown('dws-logo-popup')];
}

test('칸에 적고 체크하면 시트와 되돌리기가 옛것과 같다', async () => { await sameInBoth(drawing([]), write, addBoxes); });
test('볼 수만 있으면 적거나 눌러도 옛것처럼 바뀌지 않는다', async () => {
  const seen = await sameInBoth({ loaded: { ...drawing([]).loaded, can_save: false } }, write, addBoxes);
  const changed = seen.slice(0, 7).map((one) => { const { sheets, undo, dirty } = JSON.parse(JSON.parse(String(one)) as string) as Record<string, unknown>; return JSON.stringify([sheets, undo, dirty]); });
  expect(new Set(changed).size).toBe(1);
});

test.each(UIS)('%s 에서 발주 리스트 칸을 켜고 끄면 옛것과 같고, 그림이 걸리면 알린다', async (ui) => {
  // 칸은 (1074, 40) 에서 366x190 이다. 걸친 것, 네 변에 딱 붙은 것, 떨어진 것을 놓는다.
  const images = [[1080, 50], [974, 50], [1440, 50], [1100, 230], [975, 229], [100, 300]].map(([x, y], index) => image(`g${index}`, x!, y!));
  const seen = await sameInBoth({ ui, ...drawing([...images, { id: 't', type: 'text', text: '글', x: 1100, y: 60 }]) }, (hands) => {
    const told: unknown[] = [];
    hands.get<Record<string, unknown[]>>('coreHandlers').orderbox = [(data: unknown) => { told.push(data); }];
    const on = document.getElementById('dws-orderlist-on') as HTMLInputElement;
    return [true, false].flatMap((checked) => { on.checked = checked; send(on, 'change'); return [everything(hands), told.slice()]; });
  });
  expect(String(seen[0]).includes('2장이 발주 리스트 칸에')).toBe(ui === 'v1');
});

test('글이 넘치면 옛것과 같은 크기까지 글씨를 줄인다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => [[40, 30], [8, 30], [40, 0], [200, 200], [3, 3]].flatMap(([high, wide], index) => {
    const el = document.createElement('div');
    document.body.appendChild(el);
    if (index % 2 === 0) el.setAttribute('data-dws-base-font', '20');
    const size = (): number => parseFloat(el.style.fontSize) || 16;
    Object.defineProperties(el, {
      clientHeight: { get: () => (index === 2 ? 0 : high) }, clientWidth: { get: () => wide },
      scrollHeight: { get: () => size() * 2.1 }, scrollWidth: { get: () => size() * 1.7 },
    });
    hands.call('fitCellText', el);
    return [el.style.fontSize];
  }));
  expect(new Set(seen).size).toBeGreaterThan(2);
});

test('그림 판의 빈 곳을 누르면 옛것과 같은 칸으로 넘긴다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => {
    const clicks: string[] = [];
    document.getElementById('dws-form')!.addEventListener('click', (event) => { clicks.push(`${(event.target as Element).outerHTML.slice(0, 40)}|${(event as MouseEvent).clientX}`); }, true);
    const inside = cell('misc');
    inside.textContent = '적어 둔 글';
    const rangeAt = (node: Node): Range => { const range = document.createRange(); range.setStart(node, 0); return range; };
    const targets: [Element | null, Range | null][] = [
      [inside, rangeAt(inside.firstChild!)], [inside, rangeAt(document.body)], [inside, null], [box('d_site'), null],
      [document.getElementById('dws-logo-cell'), null], [document.getElementById('dws-form'), null], [document.body, null], [null, null],
    ];
    return targets.map(([under, range], index) => {
      const covers: string[] = [];
      Object.assign(document, {
        elementFromPoint: () => { covers.push(document.getElementById('dws-anno')!.style.pointerEvents); return under; },
        caretRangeFromPoint: index === 2 ? undefined : () => range,
      });
      window.getSelection()!.removeAllRanges();
      (document.activeElement as HTMLElement | null)?.blur();
      vi.advanceTimersByTime(1000);
      hands.call('passthroughToForm', new MouseEvent('mousedown', { clientX: 30 + index, clientY: 40 }));
      const chosen = window.getSelection()!;
      return [covers, document.activeElement?.className, chosen.rangeCount && chosen.getRangeAt(0).startContainer.nodeName, clicks.slice(), hands.get('suppressLogoHideUntil'), exact(hands.state.sheets), shown('dws-anno')];
    });
  }, addBoxes);
  expect(new Set(seen).size).toBe(4);   // 누른 글자에 커서 · 칸 끝 · 체크 · 로고
});
