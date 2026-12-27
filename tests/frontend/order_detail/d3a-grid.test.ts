/** 목록 표의 칸 너비 끌기 · 저장 · 되돌리기가 옛 스크립트와 같은지 본다. */
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { clean, same, type Page } from './d3a-both';

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  // 시험용 화면은 칸 너비를 재지 못하므로 정해 준다.
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockReturnValue(120);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  clean();
});

const TABLE = '<table id="t"><thead><tr><th>번호</th><th>손님</th><th>단계</th></tr></thead></table><button id="reset"></button>';
const KEY = 'widths';
const start = (page: Page, more: object = {}) => {
  const { init } = page.value('ERPGridBoundaryResize') as { init(config: object): void };
  init({ tableSelector: '#t', resetButtonSelector: '#reset', storageKey: KEY, ...more });
};
const mouse = (type: string, pageX = 0, to: EventTarget = document) => {
  const event = new MouseEvent(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'pageX', { value: pageX });
  to.dispatchEvent(event);
  return event.defaultPrevented;
};
const handle = (at: number) => document.querySelectorAll('.erp-col-resizer')[at] ?? document;
const drag = (at: number, ...moves: number[]) => {
  const prevented = mouse('mousedown', 100, handle(at));
  for (const x of moves) mouse('mousemove', x);
  mouse('mouseup');
  return prevented;
};

test('끌면 너비가 바뀌고 놓으면 저장된다', async () => {
  const { shots, kept, result } = await same(TABLE, (page, shot) => {
    start(page);
    mouse('mousemove', 300);
    mouse('mouseup');
    shot();
    const prevented = mouse('mousedown', 100, handle(1));
    shot();
    mouse('mousemove', 160);
    shot();
    mouse('mousemove', -500);
    shot();
    mouse('mouseup');
    mouse('mousemove', 400);
    shot();
    drag(0, 130);
    return prevented;
  });
  expect(result).toBe(true);
  expect(new Set(shots.map((one) => JSON.stringify(one))).size).toBe(5);
  expect(kept).toEqual({ [KEY]: '{"0":"150px","1":"50px"}' });
});

test('손잡이는 마지막 칸을 빼고 한 번만 달리고, 눌러도 칸이 눌리지 않는다', async () => {
  const { html, result } = await same(TABLE, (page) => {
    let pressed = 0;
    document.querySelector('thead')?.addEventListener('click', () => { pressed += 1; });
    start(page);
    start(page);
    handle(0).dispatchEvent(new MouseEvent('click', { bubbles: true }));
    return pressed;
  });
  expect(html.match(/erp-col-resizer/g)).toHaveLength(2);
  expect(result).toBe(0);
});

test('저장된 너비를 되살리고 망가진 값은 넘긴다', async () => {
  const shown: string[] = [];
  for (const saved of ['{"1":"77px","9":"10px"}', '{', 'null', '', '3']) {
    const { html } = await same(TABLE, (page) => {
      localStorage.setItem(KEY, saved);
      start(page);
    });
    shown.push(html);
  }
  expect(shown[0]).toContain('77px');
  expect(shown[1]).not.toContain('px');
});

test('되돌리기를 누르면 저장한 것까지 지우고 한 번 알린다', async () => {
  const { html, kept } = await same(TABLE, (page) => {
    start(page);
    start(page);
    drag(0, 200);
    document.getElementById('reset')?.click();
  });
  expect(kept).toEqual({});
  expect(html.match(/초기화되었습니다/g)).toHaveLength(1);
});

test('저장 자리를 안 주면 정해 둔 이름을 쓰고, 표나 단추가 없으면 넘어간다', async () => {
  const { kept } = await same(TABLE, (page) => {
    start(page, { storageKey: '', resetButtonSelector: '' });
    start(page, { tableSelector: '#없음', storageKey: '다른 곳' });
    start(page, { tableSelector: document.getElementById('t'), storageKey: undefined, resetButtonSelector: '#없음' });
    drag(1, 90);
  });
  expect(Object.keys(kept)).toEqual(['erp-grid-widths']);
});

test('저장할 수 없으면 기록만 남긴다', async () => {
  const { seen } = await same(TABLE, (page) => {
    start(page);
    vi.stubGlobal('localStorage', { setItem() { throw new Error('가득 참'); } });
    drag(0, 150);
    vi.unstubAllGlobals();
  });
  expect(seen).toEqual([['기록', '컬럼 폭 저장 실패']]);
});

test('화면을 갈아 끼우면 새 표에서 끌리고 한 번만 저장된다', async () => {
  const { html, kept } = await same(TABLE, (page) => {
    start(page);
    drag(0, 150);
    page.swap(TABLE);
    start(page);
    drag(1, 200);
    document.getElementById('reset')?.click();
    drag(1, 180);
  });
  expect(kept).toEqual({ [KEY]: '{"1":"200px"}' });
  expect(html).toContain('200px');
});
