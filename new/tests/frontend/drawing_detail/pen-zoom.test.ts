/** 펜 화면의 그림 확대. 같은 손짓을 옛 스크립트와 새 엔트리에 걸어 그림의 자리와 배율을 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { dice, hung, pickOne } from './document';
import { only, samePen, sheet, sheetsReply, URL_7, type PenPage } from './pen-screen';

interface Finger {
  clientX: number;
  clientY: number;
}

interface Hands {
  /** 손짓 하나를 보내고 남은 모습을 적는다. */
  send(name: string, more?: object, target?: EventTarget, cancelable?: boolean): void;
  /** 손가락을 대거나 뗀다. 뗀 손가락은 `lifted` 에 적는다. */
  touch(name: string, fingers: Finger[], lifted?: Finger[], isCancelable?: boolean): void;
  scale(): string;
}

const at = (clientX: number, clientY: number): Finger => ({ clientX, clientY });
const box = (left: number, top: number, width: number, height: number): DOMRect => ({ left, top, width, height } as DOMRect);
const OPEN_FIT = '[data-pp-pen="fit"]';

async function openZoom(page: PenPage, uiZoom = 1): Promise<Hands> {
  hung.fomsUiZoom = () => uiZoom;
  document.documentElement.setAttribute('data-foms-ui-zoom', String(uiZoom));
  page.on(`GET ${URL_7}`, () => sheetsReply(sheet(1), sheet(2)));
  await page.open();
  const stage = page.el('[data-pp-v-zoom]');
  const img = page.el('[data-pp-v-img]');
  const ink = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  ink.setAttribute('data-pp-ink', '');
  stage.append(ink);
  vi.spyOn(stage, 'getBoundingClientRect').mockReturnValue(box(20, 60, 1000, 700));
  vi.spyOn(img, 'getBoundingClientRect').mockImplementation(() => {
    const scale = Number(/scale\((.*)\)/.exec(img.style.transform)?.[1] ?? 1);
    return box(0, 0, 900 * scale, 640 * scale);
  });
  const send: Hands['send'] = (name, more = {}, target = stage, cancelable = true) => {
    const event = Object.assign(new Event(name, { bubbles: true, cancelable }), more);
    target.dispatchEvent(event);
    page.log.push(['손짓', name, event.defaultPrevented, stage.className, img.style.transform, ink.style.transform, page.el(OPEN_FIT).textContent,
      (hung.FomsPartsZoom as { state(): object }).state()]);
  };
  return {
    send,
    touch: (name, touches, changedTouches = [], isCancelable = true) => send(name, { touches, changedTouches }, stage, isCancelable),
    scale: () => page.el(OPEN_FIT).textContent ?? '',
  };
}

const read = (page: PenPage, hands: Hands): void => { page.log.push(['배율', hands.scale()]); };

function tap(hands: Hands, finger: Finger, lifted = finger): void {
  hands.touch('touchstart', [finger]);
  hands.touch('touchend', [], [lifted]);
}

describe('펜 화면의 그림 확대', () => {
  it('두 손가락으로 키우고 가장자리까지만 끌리며, [100%] 를 누르면 되돌아온다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      hands.touch('touchstart', [at(400, 300)]);
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(300, 280), at(700, 320)]);
      read(page, hands);
      hands.touch('touchmove', [at(0, 0), at(2000, 900)]);
      read(page, hands);
      hands.touch('touchend', [at(300, 280)], [at(700, 320)]);
      hands.touch('touchmove', [at(5000, 5000)]);
      hands.touch('touchend', [], [at(5000, 5000)]);
      hands.touch('touchmove', [at(1, 1)]);
      hands.touch('touchend', []);
      await page.press(OPEN_FIT);
      read(page, hands);
      page.look('되돌림');
    });
    expect(only(log, '배율')).toEqual(['201%', '500%', '100%']);
  });

  it('거의 1배로 오므리면 제자리로 돌아온다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(396, 300), at(604, 300)]);
      read(page, hands);
      hands.touch('touchend', [at(396, 300)], [at(604, 300)]);
      read(page, hands);
      hands.touch('touchmove', [at(300, 300)]);
      hands.touch('touchstart', [at(5, 5), at(5, 5)]);
      hands.touch('touchmove', [at(5, 5), at(90, 5)]);
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['104%', '100%', '100%']);
  });

  it('두 번 두드리면 2.5배와 1배를 오가고, 느리거나 멀거나 끌린 두드림은 세지 않는다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      const pairs: [number, Finger, Finger?][] = [[299, at(300, 200)], [299, at(339, 200)], [300, at(300, 200)], [0, at(340, 200)], [0, at(300, 240)], [0, at(300, 200), at(320, 200)], [0, at(300, 200), at(300, 219)]];
      for (const [wait, second, lifted] of pairs) {
        tap(hands, at(300, 200));
        vi.advanceTimersByTime(wait);
        tap(hands, second, lifted);
        read(page, hands);
        await page.press(OPEN_FIT);
      }
      hands.touch('touchstart', [at(300, 200)]);
      vi.advanceTimersByTime(250);
      hands.touch('touchend', [], [at(300, 200)]);
      tap(hands, at(300, 200));
      read(page, hands);
      tap(hands, at(300, 200));
      vi.advanceTimersByTime(400);
      tap(hands, at(310, 200));
      tap(hands, at(310, 200));
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['250%', '250%', '100%', '100%', '100%', '100%', '250%', '100%', '100%']);
  });

  it('휠로 키우고 줄이며, 키운 뒤에만 마우스로 끌린다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page, 0.8);
      hands.send('mousedown', { button: 0, ...at(500, 400) });
      hands.send('mousemove', at(600, 500), document);
      for (let turn = 0; turn < 6; turn += 1) hands.send('wheel', { deltaY: -1, ...at(700, 500) });
      read(page, hands);
      hands.send('mousedown', { button: 2, ...at(500, 400) });
      hands.send('mousemove', at(600, 500), document);
      hands.send('mousedown', { button: 0, ...at(500, 400) });
      hands.send('mousemove', at(450, 390), document);
      hands.send('mousemove', at(-4000, 390), document);
      hands.send('mouseup', {}, document);
      hands.send('mousemove', at(600, 500), document);
      for (let turn = 0; turn < 7; turn += 1) hands.send('wheel', { deltaY: 1, ...at(100, 100) });
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['177%', '100%']);
  });

  it.each([
    ['펜이 닿아 있음', (page: PenPage) => { page.ink().isWriting = true; }],
    ['손바닥이 닿음', () => { hung.FomsPenTouch = { refuse: () => true }; }],
    ['그림을 숨김', (page: PenPage) => { page.el('[data-pp-v-img]').hidden = true; }],
    ['그림을 받지 못함', (page: PenPage) => { page.el('[data-pp-v-zoom]').classList.add('is-broken'); }],
    ['그림 주소가 없음', (page: PenPage) => { page.el('[data-pp-v-img]').removeAttribute('src'); }],
    ['화면을 닫음', (page: PenPage) => { page.el('[data-dw-final-pen]').hidden = true; }],
  ])('쓰는 중이거나 그림이 없으면 손짓을 받지 않는다: %s', async (_, block) => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      block(page);
      tap(hands, at(300, 200));
      tap(hands, at(300, 200));
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(300, 300), at(700, 300)]);
      hands.send('wheel', { deltaY: -1, ...at(700, 500) });
      hands.send('mousedown', { button: 0, ...at(500, 400) });
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['100%']);
    expect((only(log, '손짓') as unknown[][]).map(([, isPrevented]) => isPrevented)).not.toContain(true);
  });

  it('손바닥 거르기에는 손짓마다 물어본다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      hung.FomsPenTouch = { refuse: (event?: Event) => { page.log.push(['묻는다', event?.type]); return false; } };
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(300, 300), at(700, 300)]);
      hands.touch('touchend', []);
      hands.touch('touchcancel', []);
      hands.send('wheel', { deltaY: -1, ...at(700, 500) });
      hands.send('mousedown', { button: 0, ...at(500, 400) });
      window.dispatchEvent(new Event('resize'));
    });
    expect(only(log, '묻는다')).toEqual(['touchstart', 'touchmove', 'touchend', 'touchcancel', undefined, undefined, undefined]);
  });

  it('손짓이 끊기면 키운 모습은 두고, 거의 1배였으면 되돌린다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(396, 300), at(604, 300)]);
      hands.touch('touchcancel', []);
      read(page, hands);
      hands.touch('touchstart', [at(400, 300), at(600, 300)]);
      hands.touch('touchmove', [at(300, 0), at(700, 0)]);
      hands.touch('touchcancel', []);
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['100%', '200%']);
  });

  it('장을 바꾸거나 닫으면 1배로 돌아오고, 떠난 화면의 손짓은 받지 않는다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      const wheel = (): void => hands.send('wheel', { deltaY: -1, ...at(700, 500) });
      wheel();
      await page.press('[data-dw-fp-sheet="1"]');
      read(page, hands);
      wheel();
      const left = page.el('[data-pp-v-zoom]');
      await page.press('[data-pp-pen="cancel"]');
      read(page, hands);
      await page.swap();
      await page.open();
      hands.send('wheel', { deltaY: -1, ...at(700, 500) }, left);
      read(page, hands);
    });
    expect(only(log, '배율')).toEqual(['100%', '100%', '100%']);
  });

  it('창 크기가 바뀌거나 돋보기가 여닫히면 새 칸에 맞춰 자리를 다시 잡는다', async () => {
    await samePen(async (page) => {
      const hands = await openZoom(page);
      const zoom = hung.FomsPartsZoom as { refit(): void };
      zoom.refit();
      tap(hands, at(20, 60));
      tap(hands, at(20, 60));
      vi.spyOn(page.el('[data-pp-v-zoom]'), 'getBoundingClientRect').mockReturnValue(box(0, 0, 2000, 700));
      zoom.refit();
      hands.send('mouseup', {}, document);
      vi.spyOn(page.el('[data-pp-v-zoom]'), 'getBoundingClientRect').mockReturnValue(box(0, 0, 3000, 3000));
      hands.send('resize', {}, window);
      hands.touch('touchmove', [at(5, 5)]);
    });
  });

  it('1배와 거의 같게 줄이면 꼭 1배가 된다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      for (let turn = 0; turn < 19; turn += 1) hands.send('wheel', { deltaY: turn < 10 ? -1 : 1, ...at(700, 500) });
      page.log.push(['칸', page.el('[data-pp-v-zoom]').className.includes('is-zoomed')]);
    });
    expect(only(log, '칸')).toEqual([false]);
  });

  it('1배일 때 칸이 바뀌었으면 다음에 키울 때 그림을 다시 잰다', async () => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page);
      hands.send('wheel', { deltaY: -1, ...at(700, 500) });
      hands.send('wheel', { deltaY: 1, ...at(700, 500) });
      const measure = vi.spyOn(page.el('[data-pp-v-img]'), 'getBoundingClientRect').mockReturnValue(box(0, 0, 3000, 2000));
      measure.mockClear();
      hands.send('resize', {}, window);
      hands.send('wheel', { deltaY: -1, ...at(1000, 700) });
      page.log.push(['잰 횟수', measure.mock.calls.length]);
    });
    expect(only(log, '잰 횟수')).toEqual([1]);
  });

  it.each([1, 2, 3, 4, 5, 6])('아무 손짓이나 이어도 옛것과 같은 자리에 있다: %i', async (seed) => {
    const log = await samePen(async (page) => {
      const hands = await openZoom(page, seed % 2 ? 1 : 1.2);
      const roll = dice(seed);
      const finger = (): Finger => at(Math.floor(roll() * 1000), Math.floor(roll() * 700));
      const some = (): Finger[] => Array.from({ length: Math.floor(roll() * 4) }, finger);
      for (let turn = 0; turn < 400; turn += 1) {
        const name = pickOne(roll, ['touchstart', 'touchmove', 'touchmove', 'touchend', 'touchcancel', 'wheel', 'wheel', 'mousedown', 'mousemove', 'mouseup', 'resize', '두드림'] as const);
        vi.advanceTimersByTime(Math.floor(roll() * 200));
        if (name === '두드림') { const spot = finger(); tap(hands, spot); tap(hands, spot); }
        else if (name.startsWith('touch')) hands.touch(name, some(), some(), roll() > 0.2);
        else if (name === 'resize') hands.send(name, {}, window);
        else hands.send(name, { deltaY: roll() - 0.6, button: roll() > 0.8 ? 1 : 0, ...finger() }, name === 'mousemove' || name === 'mouseup' ? document : undefined);
      }
    });
    expect(new Set((only(log, '손짓') as unknown[][]).map((args) => args[3])).size).toBeGreaterThan(20);
  });
});
