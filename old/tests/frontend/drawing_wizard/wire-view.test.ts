/** 화면을 끌고 키우고 손가락으로 옮긴 자리가 옛 화면과 같은지 본다. */
import { expect, test } from 'vitest';
import { drawing, type Hands } from './both-wizards';
import { sameWork, typeIn } from './wire-kit';

const canvas = (): HTMLElement => document.getElementById('dws-canvas')!;

/** happy-dom 은 크기를 재지 않으므로 칸의 자리를 정해 주고 넉넉히 굴러가게 한다. */
function place(): void {
  canvas().getBoundingClientRect = () => ({ left: 30, top: 50, right: 930, bottom: 650, width: 900, height: 600 }) as DOMRect;
  canvas().scrollLeft = 400; canvas().scrollTop = 300;
}

/** `path` 는 지나간 요소마다 받은 일. 가로챈 일은 아래로 내려가지 않는다. */
function send(hands: Hands, evt: Event, at: EventTarget = document.getElementById('dws-anno')!): unknown[] {
  let reached = false;
  const hear = (): void => { reached = true; };
  document.getElementById('dws-anno')!.addEventListener(evt.type, hear);
  at.dispatchEvent(evt);
  document.getElementById('dws-anno')!.removeEventListener(evt.type, hear);
  return [evt.type, evt.defaultPrevented, reached, canvas().scrollLeft, canvas().scrollTop, canvas().className, hands.get('zoom'), document.getElementById('dws-anno')!.className];
}

const key = (type: string, code: string, name: string, more: object = {}): Event => new KeyboardEvent(type, { key: name, code, bubbles: true, cancelable: true, ...more });
const mouse = (type: string, x: number, y: number): Event => new MouseEvent(type, { clientX: x, clientY: y, bubbles: true, cancelable: true });

test('Space 를 누른 채 끌면 옛것과 같은 자리로 옮겨 가고, 놓거나 창을 떠나면 멈춘다', async () => {
  const seen = await sameWork(drawing([]), (hands) => {
    place();
    const down = (): unknown[] => send(hands, mouse('mousedown', 200, 200)), move = (x: number, y: number): unknown[] => send(hands, mouse('mousemove', x, y));
    const spaces = [['Space', ' '], ['', 'Spacebar'], ['Space', 'Unidentified'], ['KeyB', 'b']] as const;
    return [
      ...spaces.flatMap(([code, name]) => [
        send(hands, key('keydown', code, name)), send(hands, key('keydown', code, name, { repeat: true })), down(), move(150, 180), move(120, 260), send(hands, mouse('mouseup', 120, 260)), move(10, 10),
        down(), send(hands, key('keyup', 'KeyB', 'b')), move(220, 210), send(hands, key('keyup', code, name)), move(300, 300), down(),
      ]),
      send(hands, key('keydown', 'Space', ' ')), down(), send(hands, new Event('blur'), window), move(20, 20),
      (typeIn(document.getElementById('dws-zoom-range')!), send(hands, key('keydown', 'Space', ' '))), down(),
    ];
  });
  expect(seen[3]).toContain('"mousemove",true');
});

test('휠로 키우고 줄이면 옛것처럼 커서 아래의 자리가 그대로 있다', async () => {
  await sameWork(drawing([]), (hands) => {
    place();
    return [{}, { altKey: true }, { ctrlKey: true }, { metaKey: true }, { shiftKey: true }].flatMap((keys) => [-100, -1, 0, 1, 100, 100, 100, 100, 100, 100, 100, 100, 100, -5, -5, -5].map((deltaY, at) => {
      const evt = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY });
      Object.entries({ ...keys, clientX: 100 + at * 40, clientY: 90 + at * 20 }).forEach(([name, value]) => { Object.defineProperty(evt, name, { value }); });
      return send(hands, evt);
    })).concat(Array.from({ length: 40 }, () => {
      const evt = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY: -1 });
      Object.defineProperty(evt, 'ctrlKey', { value: true });
      return send(hands, evt);
    }));
  });
});

type Finger = [x: number, y: number, kind?: 'stylus' | 'direct'];
function touch(type: string, fingers: Finger[], cancelable = true): Event {
  const evt = new Event(type, { bubbles: true, cancelable });
  Object.defineProperty(evt, 'touches', { value: fingers.map(([clientX, clientY, touchType]) => ({ clientX, clientY, touchType })) });
  return evt;
}

test('손가락 하나로 옮기고 둘로 벌린 결과가, 손가락 수가 도중에 바뀌어도 옛것과 같다', async () => {
  const A: Finger = [200, 200], B: Finger = [300, 260], PEN: Finger = [250, 250, 'stylus'];
  const stories: [string, Finger[], boolean?][][] = [
    [['touchstart', [A]], ['touchmove', [[180, 150]]], ['touchmove', [[260, 300, 'direct']]], ['touchend', []], ['touchmove', [A]]],
    [['touchstart', [A, B]], ['touchmove', [[180, 190], [340, 300]]], ['touchmove', [[240, 230], [250, 240]]], ['touchmove', [A, A]], ['touchend', []]],
    [['touchstart', [A]], ['touchmove', [[210, 220]]], ['touchstart', [A, B]], ['touchmove', [[150, 150], [400, 400]]], ['touchend', [B]], ['touchmove', [[280, 200]]], ['touchcancel', []], ['touchmove', [B]]],
    [['touchstart', [A]], ['touchmove', [A, B]], ['touchmove', [[100, 100], [500, 500]]], ['touchmove', [[120, 130]]], ['touchmove', [[140, 170]]], ['touchmove', []], ['touchend', []]],
    [['touchstart', [PEN]], ['touchmove', [PEN]], ['touchstart', [PEN, A]], ['touchmove', [PEN, [100, 120]]], ['touchend', [PEN]]],
    [['touchstart', [A], false], ['touchmove', [B], false], ['touchend', [], false]],
  ];
  const seen = await sameWork(drawing([]), (hands) => { place(); return stories.flatMap((story) => story.map(([type, fingers, cancelable]) => send(hands, touch(type, fingers, cancelable)))); });
  expect(seen[1]).toContain('"touchmove",true,false,420,350');
});

test('Alt 를 누르고 있는 동안의 커서와, 굴리거나 창 크기를 바꾼 뒤의 막대 자리가 옛것과 같다', async () => {
  await sameWork(drawing([{ id: 't', type: 'text', x: 300, y: 200, w: 200, text: '글', size: 20, color: '#000000' }, { id: 'r', type: 'rect', x: 700, y: 300, w: 120, h: 80 }]), (hands) => {
    const bars = (): unknown[] => ['dws-minitoolbar', 'dws-align-toolbar'].map((id) => document.getElementById(id)?.getAttribute('style'));
    // 도면은 굴린 만큼 밀려 올라간다. 막대가 따라가는지 보려면 자리가 바뀌어야 한다.
    document.getElementById('dws-anno')!.getBoundingClientRect = () => ({ left: 40 - canvas().scrollLeft, top: 60 - canvas().scrollTop, width: 1000, height: 700 }) as DOMRect;
    const cursor = (): unknown => [document.querySelector<HTMLElement>('.konvajs-content')?.style.cursor, document.getElementById('dws-anno')!.style.cursor, canvas().style.cursor];
    return [[], ['t'], ['t', 'r']].flatMap((ids) => {
      hands.set('selectedIds', ids);
      if (ids.length) hands.call('applySelection'); else hands.call('deselect');
      place();
      return [
        ...[{}, { ctrlKey: true }, { shiftKey: true }, { metaKey: true }].flatMap((more) => [[send(hands, key('keydown', 'AltLeft', 'Alt', more)), cursor()], [send(hands, key('keyup', 'AltLeft', 'Alt')), cursor()]]),
        [send(hands, key('keydown', 'AltLeft', 'Alt')), send(hands, new Event('blur'), window), cursor()],
        ...[[new Event('scroll'), canvas()], [new Event('resize'), window]].map(([evt, at]) => { canvas().scrollLeft += 70; canvas().scrollTop -= 90; return [send(hands, evt as Event, at as EventTarget), bars()]; }),
      ];
    });
  });
});
