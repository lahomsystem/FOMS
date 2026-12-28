import { describe, expect, it, vi } from 'vitest';
import { NOW, only, same } from './phone-screen';
import type { Screen } from './phone-screen';

const html = `<div data-fld-week class="fld-week"><a id="day" class="fld-week__day" data-date="2026-05-06" href="#day">6</a></div>
  <a data-fld-week-prev href="#prev" hidden></a><a data-fld-week-next href="#next" hidden></a><a id="out" href="#out">밖</a>`;

type Point = [x: number, y: number];

/** 손가락이 닿은 자리마다 하나씩 적힌 이벤트를 보낸다. */
function touch(target: EventTarget, name: string, ...points: Point[]): void {
  const event = Object.assign(new Event(`touch${name}`, { bubbles: true }), { touches: points.map(([clientX, clientY]) => ({ clientX, clientY })) });
  target.dispatchEvent(event);
}

function swipe({ find }: Screen, ...points: Point[]): void {
  const day = find('#day');
  touch(day, 'start', [100, 100]);
  for (const point of points) touch(day, 'move', point);
  touch(day, 'end');
}

/** 숨은 링크가 눌린 것을 적는다. */
function before(root: HTMLElement): void {
  Object.defineProperty(root.querySelector('[data-fld-week]'), 'offsetWidth', { value: 320 });
}

function watchLinks({ root, did }: Screen): void {
  root.addEventListener('click', (event) => {
    did.push(['눌림', (event.target as Element).getAttribute('href'), event.defaultPrevented]);
    event.preventDefault();
  });
}

const wait = (ms: number): Promise<void> => new Promise((resolve) => { setTimeout(resolve, ms); });

describe('주간 띠 밀기', () => {
  it.each<[string, Point[], string | null]>([
    ['오른쪽으로 많이', [[110, 100], [170, 104]], '#prev'],
    ['왼쪽으로 많이', [[90, 100], [30, 100]], '#next'],
    ['딱 60px', [[160, 100]], null],
    ['61px', [[161, 100]], '#prev'],
    ['조금', [[130, 100]], null],
    ['거의 안 움직임', [[107, 107]], null],
    ['위아래로', [[105, 130], [190, 130]], null],
  ])('%s 밀었을 때', async (_name, points, href) => {
    const did = await same({ html, before }, async (screen) => {
      watchLinks(screen);
      swipe(screen, ...points);
      screen.look('뗀 직후');
      await wait(150);
      screen.did.push(['아직', only(screen.did, '눌림').length]);
      await wait(120);
    });
    expect(only(did, '아직')).toEqual([[0]]);
    expect(only(did, '눌림')).toEqual(href ? [[href, false]] : []);
  });

  it('미는 동안 띠가 손가락을 따라온다', async () => {
    const did = await same({ html, before }, (screen) => {
      const day = screen.find('#day');
      touch(day, 'start', [100, 100]);
      touch(day, 'move', [125, 101]);
      const strip = screen.find('[data-fld-week]');
      screen.did.push(['띠', strip.className, strip.style.getPropertyValue('--fld-week-drag')]);
      touch(day, 'cancel');
      screen.did.push(['띠', strip.className, strip.style.getPropertyValue('--fld-week-drag')]);
    });
    expect(only(did, '띠')).toEqual([['fld-week is-dragging', '25px'], ['fld-week is-settling', '0px']]);
  });

  it('두 번째 손가락이 화면 밖에 닿아도 밀기를 그만둔다', async () => {
    const did = await same({ html, before }, async (screen) => {
      watchLinks(screen);
      const day = screen.find('#day');
      touch(day, 'start', [100, 100]);
      touch(day, 'move', [190, 100]);
      touch(document.body, 'start', [190, 100], [10, 10]);
      touch(day, 'end');
      await wait(260);
    });
    expect(only(did, '눌림')).toEqual([]);
  });

  it('밀고 난 뒤 400ms 까지는 날짜 누름을 삼키고, 띠 밖의 누름은 두며, 새 주가 그려져도 이어진다', async () => {
    const did = await same({ html, before }, async (screen) => {
      watchLinks(screen);
      swipe(screen, [130, 100]);
      screen.did.push(['삼킴', (await screen.press('#day')).defaultPrevented]);
      await screen.press('#out');
      await screen.comeBack();
      watchLinks(screen);
      vi.spyOn(Date, 'now').mockReturnValue(NOW + 400);
      await screen.press('#day');
      vi.spyOn(Date, 'now').mockReturnValue(NOW + 401);
      await screen.press('#day');
    });
    expect(only(did, '눌림')).toEqual([['#out', false], ['#day', false]]);
  });

  it('뒤로 가기로 되살아나면 밀려 나간 띠를 제자리에 둔다', async () => {
    const did = await same({ html, before }, async (screen) => {
      watchLinks(screen);
      swipe(screen, [190, 100]);
      swipe(screen, [190, 100]);
      await wait(260);
      window.dispatchEvent(new Event('pageshow'));
      const strip = screen.find('[data-fld-week]');
      screen.did.push(['띠', strip.className, strip.style.getPropertyValue('--fld-week-drag')]);
    });
    expect(only(did, '띠')).toEqual([['fld-week', '']]);
    expect(only(did, '눌림')).toHaveLength(1);
  });
});
