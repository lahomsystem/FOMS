/** 어느 화면에나 있는 알림 상자 · 위쪽 메뉴 · 전화번호 칸 · 상태 고르기 칸. */
import { afterAll, beforeEach, expect, test } from 'vitest';
import { clear, formPair, page, put, sameLog, SECOND, useFakeClock, type Player } from './runtime_player';

beforeEach(useFakeClock);
afterAll(clear);

const phone = (value: string): string => `<input name="phone" value="${value}">`;
const digits = (count: number): string => '01012345678901'.slice(0, count);

function open(html: string, path = '/') {
  return (player: Player): void => {
    const url = new URL(path, 'http://localhost');
    put(window, 'location', () => ({ pathname: url.pathname, search: url.search, reload: () => {} }));
    document.body.innerHTML = html;
    page.bootstrap = { Alert: class {
      constructor(private readonly element: Element) {}

      close(): void { player.note('닫음', this.element.id); }
    } };
  };
}

function start(player: Player): void {
  player.fire(document, 'DOMContentLoaded');
  look(player);
}

function look(player: Player): void {
  player.note('화면', document.body.innerHTML);
  player.note('칸', [...document.querySelectorAll('input')].map((input) => [input.value, input.checked]));
}

const values = (log: unknown[][]): unknown[] => log.filter((line) => line[1] === '칸').map((line) => line[2]);

test('알림 상자는 5초 뒤에 닫고, 직원이 답해야 하는 것은 남긴다', async () => {
  const html = '<div class="alert" id="a"></div><div class="alert" id="b" data-foms-no-autodismiss></div><div class="alert" id="c"></div>';
  const log = await sameLog(formPair, open(html), async (player) => {
    start(player);
    await player.pass(5 * SECOND - 1);
    player.note('아직');
    await player.pass(1);
  });
  expect(log.slice(2, 5).map((line) => line.slice(1))).toEqual([['아직'], ['닫음', 'a'], ['닫음', 'c']]);
});

test.each([
  ['/orders', ['/orders']],
  ['/orders?tab=as', ['/orders', '/orders?tab=as']],
  ['/edit/12', ['/']],
  ['/wdc/edit/12', ['/']],
  ['/edition', []],
  ['/trash', []],
])('%s 화면에서 표시하는 메뉴', async (path, marked) => {
  const links = ['/', '/orders', '/orders?tab=as', '/orders?tab=x'].map((href) => `<a class="nav-link" href="${href}"></a>`).join('');
  const html = `<nav class="navbar">${links}<a class="nav-link"></a></nav><a class="nav-link" href="${path}"></a>`;
  await sameLog(formPair, open(html, path), start);
  const found = [...document.querySelectorAll('.nav-link.active[aria-current="page"]')].map((link) => link.getAttribute('href'));
  expect(found).toEqual(marked);
});

test('전화번호는 숫자만 남겨 3 · 4 · 4 자리로 끊는다', async () => {
  const lengths = [0, 1, 3, 4, 7, 8, 11, 14];
  const html = lengths.map((count) => phone(digits(count))).join('') + phone('02) 123');
  const log = await sameLog(formPair, open(html), (player) => {
    start(player);
    const first = document.querySelector('input')!;
    first.value = '홍길동 010';
    player.fire(first, 'input');
    look(player);
  });
  expect((values(log)[0] as unknown[][]).map(([value]) => String(value).split('-').map((part) => part.length)))
    .toEqual([[0], [1], [3], [3, 1], [3, 4], [3, 4, 1], [3, 4, 4], [3, 4, 4], [3, 2]]);
  expect((values(log)[1] as unknown[][])[0]![0]).toBe('010');
});

test('메모가 섞인 번호가 있으면 수동입력을 켜고, 끄면 모두 다시 끊는다', async () => {
  const html = `<input type="checkbox" id="manual_phone_input">${phone(digits(5))}${phone(`${digits(11)} 김철수`)}${phone(digits(6))}`;
  const log = await sameLog(formPair, open(html), (player) => {
    start(player);
    const byHand = document.querySelector<HTMLInputElement>('#manual_phone_input')!;
    byHand.checked = false;
    player.fire(byHand, 'change');
    look(player);
  });
  expect(values(log)).toEqual([
    [['on', true], ['010-12', false], [`${digits(11)} 김철수`, false], [digits(6), false]],
    [['on', false], ['010-12', false], [[digits(3), digits(7).slice(3), digits(11).slice(7)].join('-'), false], ['010-123', false]],
  ]);
});

test('상태 고르기 칸은 고른 값에 맞춰 색을 바꾼다', async () => {
  const options = ['', 'RECEIVED', 'AS_COMPLETED', 'DRAWING'].map((value) => `<option value="${value}"></option>`).join('');
  const html = `<select class="status-on_hold mine" data-field="status">${options}</select><select data-field="team"></select>`;
  const seen: string[] = [];
  await sameLog(formPair, open(html), (player) => {
    start(player);
    const select = document.querySelector('select')!;
    seen.length = 0;
    for (const value of ['RECEIVED', 'AS_COMPLETED', 'DRAWING', 'RECEIVED', '']) {
      seen.push(select.className);
      select.value = value;
      player.fire(select, 'change');
      look(player);
    }
  });
  expect(seen).toEqual(['mine status-dropdown', 'mine status-dropdown status-received', 'mine status-dropdown status-as_completed',
    'mine status-dropdown status-drawing', 'mine status-dropdown status-drawing status-received']);
});
