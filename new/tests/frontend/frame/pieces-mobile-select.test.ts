import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/components/foms-mobile-select.js?raw';
import { both, clean, click, press, put } from './pieces_pair';

const load = () => import('../../../frontend/frame/pieces/mobile-select');

const option = '<option value="1">하나</option><option value="2" selected>둘</option><option value="3" disabled>셋</option>';
const PAGE = `<label for="a.b">색상</label><select id="a.b" class="foms-select">${option}</select>`
  + `<div class="mb-3"><label>손잡이</label><select id="s2" data-sheet>${option}</select></div>`
  + `<select id="s3" data-sheet aria-label="마감">${option}</select><select id="s4" data-sheet>${option}</select>`
  + `<select id="no1">${option}</select><select id="no2" class="foms-select" multiple>${option}</select>`
  + `<select id="no3" class="foms-select" disabled>${option}</select><select id="no4" class="foms-select" data-no-sheet>${option}</select>`
  + `<select id="no5" class="foms-select d-none">${option}</select>`;
const IDS = ['a\\.b', 's2', 's3', 's4', 'no1', 'no2', 'no3', 'no4', 'no5'];

let log: unknown[] = [];

function prepare(small: boolean, coarse: boolean): void {
  log = [];
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-12-27T00:00:00Z'));
  document.body.innerHTML = PAGE;
  put(window, 'matchMedia', (query: string) => ({ matches: query === '(pointer: coarse)' ? coarse : small }));
  put(HTMLElement.prototype, 'offsetParent', document.body);
  put(HTMLElement.prototype, 'blur', function blur(this: HTMLElement) { log.push(['blur', this.id]); });
  put(HTMLElement.prototype, 'focus', function focus(this: HTMLElement, how: unknown) { log.push(['focus', this.id, how]); });
  put(Element.prototype, 'scrollIntoView', function scroll(this: Element, how: unknown) { log.push(['scroll', this.textContent, how]); });
}

const look = () => [Array.from(document.querySelectorAll('.foms-msel-sheet, .foms-msel-backdrop'), (one) => one.outerHTML), document.body.className];

function send(target: Element, type: string, extra: object = {}): boolean {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.entries(extra).forEach(([name, value]) => { Object.defineProperty(event, name, { value }); });
  target.dispatchEvent(event);
  return event.defaultPrevented;
}

const at = (x: number, y: number) => [{ clientX: x, clientY: y }];
const touch = (target: Element, x: number, y: number): boolean[] => [
  send(target, 'touchstart', { touches: at(0, 0) }),
  send(target, 'touchend', { changedTouches: at(x, y) }),
];

function use(): unknown[] {
  const seen: unknown[] = [];
  const shut = () => { if (document.querySelector('.foms-msel-sheet')) click('.foms-msel-sheet__close'); };
  ['input', 'change'].forEach((type) => document.addEventListener(type, (event) => log.push([type, (event.target as HTMLSelectElement).value])));
  IDS.forEach((id) => {
    const select = document.querySelector(`#${id}`)!;
    seen.push(send(select, 'mousedown'), look());
    shut();
    seen.push(...['Enter', ' ', 'Spacebar', 'a'].map((key) => { const stopped = press(key, select); shut(); return stopped; }));
    seen.push(touch(select, 10, -10), look(), send(select, 'mousedown'));
    shut();
    seen.push(touch(select, 11, 0), touch(select, 0, -11), look());
    vi.advanceTimersByTime(700);
  });
  const select = document.querySelector('#s2')!;
  send(select, 'mousedown');
  if (document.querySelector('.foms-msel-opt')) {
    click('.foms-msel-opt.is-disabled');
    click('.foms-msel-opt.is-active');
    send(select, 'mousedown');
    click('.foms-msel-opt:first-child');
    seen.push(look());
    send(select, 'mousedown');
    press('Escape');
    press('Escape');
    seen.push(look());
    send(select, 'mousedown');
    click('.foms-msel-backdrop');
  }
  send(select, 'touchstart', { touches: [...at(0, 0), ...at(1, 1)] });
  seen.push(send(select, 'touchend', { changedTouches: at(0, 0) }), look(), log);
  return seen;
}

afterEach(clean);

describe('아래에서 올라오는 고르기 창', () => {
  it.each([[true, true], [true, false], [false, true], [false, false]])('좁은 화면 %s, 터치 %s: 옛것과 같다', async (small, coarse) => {
    const [before, after] = await both(oldText, load, () => prepare(small, coarse), use);
    expect(after).toEqual(before);
  });

  it('좁은 화면에서 누르면 연결된 이름표를 제목으로 연다', async () => {
    const [, title] = await both(oldText, load, () => prepare(true, false), () => {
      send(document.querySelector('#a\\.b')!, 'mousedown');
      return document.querySelector('.foms-msel-sheet__title')?.textContent;
    });
    expect(title).toBe('색상');
  });
});
