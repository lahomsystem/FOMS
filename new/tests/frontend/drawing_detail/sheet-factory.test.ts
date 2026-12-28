/** 도면 장마다 공장을 고르는 칸. 저장하고 묻는 창까지 옛것끼리, 새것끼리 맞물려 같은 화면에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm } from './document';
import { type CardScreen, piece, sameCards, sheetBox, tick, transferModal } from './transfer-screen';

const MOVE = 'drawing/sheet-factory';
const PICK = 'drawing/workbench-sheet-factory';
const SPLIT = '[data-dsf-split]';
const SEND = '[data-dsf-send]';
const GO = 'dialog button:last-child';
const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';

/** 템플릿의 고르는 칸 하나. 도면 파일이면 `data-key`, 시트면 `data-sheet-id` 로 가리킨다. */
function picker(name: 'data-key' | 'data-sheet-id', value: string, factory: number, orderId = '77'): string {
  const holder = piece('sheet_factory_macros', '<div class="{{ wrap }}"><div class="dsf-sel"', '{%- elif current == 2');
  const group = need(holder, '[data-dsf-sel]');
  ['data-key', 'data-sheet-id'].forEach((each) => group.removeAttribute(each));
  group.setAttribute(name, value);
  group.setAttribute('data-order-id', orderId);
  group.setAttribute('data-label', `이름 ${value}`);
  holder.querySelectorAll('[data-fac]').forEach((button) => button.setAttribute('aria-pressed', String(Number(button.getAttribute('data-fac')) === factory)));
  return holder.innerHTML;
}

const chip = (): string => piece('sheet_factory_macros', '<div class="{{ wrap }}"><span class="dsf-chip', '{%- endif').innerHTML;

/** '현재 버전' 도면 셋(k1 · k2 는 1공장, k3 은 2공장)과 보낼 시트 둘(s2 는 1공장, s9 는 2공장)이 있는 화면. */
function screenHtml(orderId = '77'): string {
  const holder = document.createElement('div');
  holder.innerHTML = `<span class="dsf-split" data-dsf-split hidden></span>
    ${picker('data-key', 'k1', 1, orderId)}${picker('data-key', 'k2', 1, orderId)}${picker('data-key', 'k3', 2, orderId)}
    <button id="remove" data-order-id="${orderId}" data-mutation-version="3"></button><i id="other" data-order-id="8" data-mutation-version="5"></i>${transferModal()}`;
  const cells = holder.querySelectorAll('#dw-transfer-pending-cards > .col-6');
  cells[0]?.insertAdjacentHTML('beforeend', picker('data-sheet-id', 's2', 1, orderId));
  cells[1]?.insertAdjacentHTML('beforeend', picker('data-sheet-id', 's9', 2, orderId));
  holder.querySelectorAll('.dw-pending-checkbox').forEach((box) => box.setAttribute('checked', ''));
  return holder.innerHTML;
}

const sheets = <T>(scene: (screen: CardScreen) => Promise<T>, html = screenHtml()): Promise<T> => sameCards(async (screen) => {
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  vi.spyOn(Math, 'random').mockReturnValue(0.5);
  vi.spyOn(Date, 'now').mockReturnValue(1234);
  document.body.innerHTML = html;
  await screen.run(MOVE, PICK);
  return scene(screen);
});

const button = (at: string, factory: number): string => `[data-dsf-sel]${at} [data-fac="${factory}"]`;
const K1 = '[data-key="k1"]';
const S2 = '[data-sheet-id="s2"]';
const saved = (data: object = {}) => json({ success: true, data: { factory_by_key: { k1: 2, k3: 2 }, factory_by_sheet: { s9: 2 }, mutation_version: 4, ...data } });
const chosen = (): string => Array.from(document.querySelectorAll('[data-dsf-sel] [aria-pressed="true"]'), (each) => each.getAttribute('data-fac')).join('');
const bodies = (screen: CardScreen): unknown[] => screen.sent().map(([, options]) => JSON.parse((options as { body: string }).body));
const versions = (): (string | null)[] => ['#remove', '#other'].map((id) => need(document, id).getAttribute('data-mutation-version'));
const areDisabled = (): boolean[] => Array.from(document.querySelectorAll<HTMLButtonElement>('[data-dsf-sel] [data-fac]'), (each) => each.disabled);

describe('공장 고르기', () => {
  it('바로 저장하고, 화면의 칸 · 장 수 · 판 번호를 서버 값으로 맞춘다', async () => {
    await sheets(async (screen) => {
      screen.replies.push(saved());
      await screen.press(button(K1, 2));
      expect(screen.sent()[0]?.[0]).toBe('/api/orders/77/drawing/sheet-factory');
      expect(bodies(screen)[0]).toMatchObject({ items: [{ key: 'k1', factory: 2 }], confirmed: false });
      expect([chosen(), versions()]).toEqual(['21212', ['4', '5']]);
      expect(need(document, SPLIT).outerHTML).toBe('<span class="dsf-split" data-dsf-split=""> · <em class="foms-fac foms-fac--1">1공장</em> 1장 · <em class="foms-fac foms-fac--2">2공장</em> 2장</span>');
      expect([textOf(document, SEND), need(document, SEND).hidden]).toEqual(['보낼 도면 2장 — 1공장 1장 · 2공장 1장', false]);
      expect(document.activeElement).toBe(need(document, button(K1, 2)));
      expect(areDisabled()).not.toContain(true);
    });
  });

  it('시트는 시트 번호로 저장하고, 모두 2공장이면 2공장만 적는다', async () => {
    await sheets(async (screen) => {
      screen.replies.push(saved({ factory_by_key: { k1: 2, k2: 2, k3: 2 }, factory_by_sheet: { s2: 2, s9: 2 } }));
      await screen.press(button(S2, 2));
      expect(bodies(screen)[0]).toMatchObject({ items: [{ sheet_id: 's2', factory: 2 }] });
      expect([textOf(document, SPLIT), textOf(document, SEND)]).toEqual(['· 2공장 3장', '보낼 도면 2장 — 2공장 2장']);
    });
  });

  it.each([['표가 비었음', {}], ['표가 없음', { factory_by_key: null, factory_by_sheet: undefined }]])('2공장 장이 없어지면 장 수를 감춘다: %s', async (_, tables) => {
    await sheets(async (screen) => {
      screen.replies.push(saved({ factory_by_key: {}, factory_by_sheet: {}, ...tables }));
      await screen.press(button('[data-key="k3"]', 1));
      expect([chosen(), need(document, SPLIT).hidden, need(document, SEND).hidden]).toEqual(['11111', true, true]);
    });
  });

  it.each([[null], [''], [undefined]])('판 번호가 오지 않으면 그대로 둔다: %s', async (version) => {
    await sheets(async (screen) => {
      screen.replies.push(saved({ mutation_version: version }));
      await screen.press(button(K1, 2));
      expect(versions()).toEqual(['3', '5']);
    });
  });

  it('이미 고른 공장이나 다른 칸을 누르면 저장하지 않는다', async () => {
    await sheets(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<div data-hfp><button data-fac="2" id="outside"></button></div>');
      await screen.press(button(K1, 1));
      await screen.press('#outside');
      expect(screen.sent()).toEqual([]);
      expect((screen.log as unknown[][]).filter(([what]) => what === '누른다').map((line) => line[2])).toEqual([false, false]);
    });
  });

  it('고른 표시가 하나도 없으면 1공장으로 친다', async () => {
    await sheets(async (screen) => {
      need(document, button(K1, 1)).setAttribute('aria-pressed', 'false');
      await screen.press(button(K1, 1));
      expect(screen.sent()).toEqual([]);
      need(document, `[data-dsf-sel]${K1}`).removeAttribute('data-label');
      screen.replies.push(json({ success: false, error: '막혔어요' }));
      await screen.press(button(K1, 2));
      expect(document.querySelector('.dsf-dialog__sub')).toBeNull();
    });
  });

  it('장 수를 적을 자리가 없어도 칸은 맞춘다', async () => {
    await sheets(async (screen) => {
      [SPLIT, SEND].forEach((selector) => need(document, selector).remove());
      screen.replies.push(saved());
      await screen.press(button(K1, 2));
      expect(chosen()).toBe('21212');
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, error: '출고한 도면이에요' }, 409), '출고한 도면이에요'],
    ['까닭이 묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
    ['인터넷 끊김', () => cut(), FAIL],
  ])('막히면 까닭을 보이고 고른 값은 그대로 둔다: %s', async (_, answer, text) => {
    await sheets(async (screen) => {
      screen.replies.push(answer);
      await screen.press(button(K1, 2));
      expect([textOf(document, '.dsf-dialog__body'), textOf(document, '.dsf-dialog__sub'), chosen(), versions()]).toEqual([text, '이름 k1', '11212', ['3', '5']]);
      expect(areDisabled()).not.toContain(true);
      await screen.press(GO);
      expect([document.querySelector('dialog'), document.activeElement]).toEqual([null, need(document, button(K1, 2))]);
    });
  });

  it.each([['옮기기', GO, 2, '21212'], ['그대로', 'dialog button', 1, '11212']])('생산에 내려간 장이면 묻는다: %s', async (_, press, count, after) => {
    await sheets(async (screen) => {
      screen.replies.push(json({ success: false, data: { code: 'CONFIRM_REQUIRED' } }, 409), saved());
      await screen.press(button(K1, 2));
      expect(textOf(document, '.dsf-dialog__title')).toBe('2공장으로 옮길까요?');
      await screen.press(press);
      expect([screen.sent().length, chosen()]).toEqual([count, after]);
      if (count === 2) expect(bodies(screen)[1]).toMatchObject({ confirmed: true });
    });
  });
});

describe('보낼 시트 세기', () => {
  it('체크를 바꾸면 고른 시트만 다시 센다', async () => {
    await sheets(async (screen) => {
      tick(sheetBox('s2'), false);
      await screen.fire(sheetBox('s2'), 'change');
      expect([textOf(document, SEND), need(document, SEND).hidden]).toEqual(['보낼 도면 1장 — 2공장 1장', false]);
      tick(sheetBox('s2'));
      tick(sheetBox('s9'), false);
      await screen.fire(sheetBox('s9'), 'change');
      expect([textOf(document, SEND), need(document, SEND).hidden]).toEqual(['보낼 도면 1장 — 1공장 1장', true]);
    });
  });

  it('[전체 해제]는 체크가 바뀐 뒤에 센다', async () => {
    await sheets(async (screen) => {
      await screen.press('#dw-pending-select-toggle');
      const before = textOf(document, SEND);
      ['s2', 's9'].forEach((id) => tick(sheetBox(id), false));
      await screen.later(0);
      expect([before, textOf(document, SEND), need(document, SEND).hidden]).toEqual(['', '보낼 도면 0장 —', true]);
    });
  });

  it('다른 칸이 바뀌면 세지 않는다', async () => {
    await sheets(async (screen) => {
      await screen.fire('#dw-transfer-mode', 'change');
      expect(textOf(document, SEND)).toBe('');
    });
  });

  it('고를 수 없는 시트는 2공장 표시로 센다', async () => {
    await sheets(async (screen) => {
      const [first, second] = document.querySelectorAll('#dw-transfer-pending-cards > .col-6 > :last-child');
      first?.remove();
      if (second) second.outerHTML = chip();
      await screen.fire(sheetBox('s2'), 'change');
      expect(textOf(document, SEND)).toBe('보낼 도면 2장 — 1공장 1장 · 2공장 1장');
    });
  });

  it('바로 반영할 때 고르는 칸은 세지 않아 모두 1공장으로 친다', async () => {
    await sheets(async (screen) => {
      document.querySelectorAll('[data-sheet-id][data-dsf-sel]').forEach((group) => group.removeAttribute('data-dsf-sel'));
      await screen.fire(sheetBox('s9'), 'change');
      expect([textOf(document, SEND), need(document, SEND).hidden]).toEqual(['보낼 도면 2장 — 1공장 2장', true]);
    });
  });

  it('칸으로 묶이지 않은 시트는 바로 바깥에서 찾는다', async () => {
    await sheets(async (screen) => {
      document.querySelectorAll('.col-6').forEach((cell) => cell.classList.remove('col-6'));
      need(document, sheetBox('s2')).insertAdjacentHTML('afterend', picker('data-sheet-id', 's2', 2));
      await screen.fire(sheetBox('s2'), 'change');
      expect(textOf(document, SEND)).toBe('보낼 도면 2장 — 1공장 1장 · 2공장 1장');
    });
  });
});

describe('저장하는 사이', () => {
  it('칸을 모두 잠그고 한 번만 보낸다', async () => {
    await sheets(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(button(K1, 2));
      expect(areDisabled()).not.toContain(false);
      await screen.press(button(S2, 2));
      late.send(saved());
      await calm();
      expect([screen.sent().length, chosen(), areDisabled().includes(true)]).toEqual([1, '21212', false]);
    });
  });

  it('다른 주문 화면에 갔다 와도 끝나기 전에는 듣지 않고, 다른 주문의 판 번호는 건드리지 않는다', async () => {
    await sheets(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(button(K1, 2));
      document.body.innerHTML = screenHtml('9');
      await screen.run(MOVE, PICK);
      await screen.press(button(S2, 2));
      expect(screen.sent()).toHaveLength(1);
      late.send(saved());
      await calm();
      expect(versions()).toEqual(['3', '5']);
      screen.replies.push(saved());
      await screen.press(button(S2, 2));
      expect(screen.sent()[1]?.[0]).toBe('/api/orders/9/drawing/sheet-factory');
    });
  });
});

it('옮기는 스크립트가 아직 없으면 아무 일도 하지 않고, 나중에 오면 누를 때 찾는다', async () => {
  await sameCards(async (screen) => {
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    vi.spyOn(Date, 'now').mockReturnValue(1234);
    document.body.innerHTML = screenHtml();
    await screen.run(PICK);
    await screen.press(button(K1, 2));
    expect(screen.sent()).toEqual([]);
    await screen.run(MOVE);
    screen.replies.push(saved());
    await screen.press(button(K1, 2));
    expect(chosen()).toBe('21212');
  });
});

it.each([['옛', '새'], ['새', '옛'], ['새', '새']] as const)('화면을 갈아 끼워도 한 번만 보낸다: %s → %s', async (...sides) => {
  await sameCards(async (screen) => {
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    vi.spyOn(Date, 'now').mockReturnValue(1234);
    for (const side of sides) {
      document.body.innerHTML = screenHtml();
      await screen.load(side, MOVE);
      await screen.load(side, PICK);
    }
    screen.replies.push(saved());
    await screen.press(button(K1, 2));
    expect([screen.sent().length, chosen()]).toEqual([1, '21212']);
  });
});
