import { expect, test } from 'vitest';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { look, play, press } from './scenes';

useHandClock();

type Point = [x: number, y: number];

async function touch(watch: Watch, name: string, selector: string, ...points: Point[]): Promise<void> {
  const event = new Event(name, { bubbles: true, cancelable: true });
  Object.assign(event, { touches: points.map(([clientX, clientY]) => ({ clientX, clientY })) });
  await watch.step(() => watch.find(selector).dispatchEvent(event));
  watch.note(name, event.defaultPrevented);
}

interface Gesture {
  from?: string;
  path: Point[];
  /** 끄는 데 걸린 시간. */
  ms?: number;
  end?: string;
  before?: (watch: Watch) => void;
}

/** 줄을 열고 끌어, 닫혔는지 돌려준다. */
async function drag({ from = '#handle', path, ms = 1000, end = 'touchend', before }: Gesture): Promise<boolean> {
  let isClosed = false;
  await play(async (watch) => {
    await press(watch, '#row-1');
    before?.(watch);
    await touch(watch, 'touchstart', from, [100, 100]);
    for (const point of path) await touch(watch, 'touchmove', from, point);
    await watch.wait(ms);
    await touch(watch, end, from);
    look(watch);
    isClosed = !watch.find('[data-ship-ph]').classList.contains('is-drawer');
    expect(watch.find('[data-ship-ph-drawer]').className).toBe('');
  });
  return isClosed;
}

test.each<[string, Gesture, boolean]>([
  ['끝까지 끌기', { path: [[100, 150], [100, 190]] }, true],
  ['조금 모자라게 천천히 끌기', { path: [[100, 189]] }, false],
  ['짧고 빠르게 끌기', { path: [[100, 145]], ms: 50 }, true],
  ['너무 짧게 빨리 끌기', { path: [[100, 140]], ms: 0 }, false],
  ['끌다가 도로 올리기', { path: [[100, 200], [100, 60]] }, false],
  ['조금 움직인 뒤 끌기', { path: [[100, 107], [100, 195]] }, true],
  ['비스듬히 끌기', { path: [[195, 195]] }, true],
  ['옆으로 민 뒤 끌기', { path: [[109, 105], [100, 195]] }, false],
  ['옆으로 조금 흔들린 뒤 끌기', { path: [[108, 105], [100, 195]] }, true],
  ['위로 올린 뒤 끌기', { path: [[100, 95], [100, 195]] }, false],
  ['살짝 올라간 뒤 끌기', { path: [[100, 96], [100, 195]] }, true],
  ['전화가 와서 끊긴 끌기', { path: [[100, 195]], end: 'touchcancel' }, true],
  ['움직이지 않은 누름', { path: [] }, false],
  ['입력 칸에서 시작한 끌기', { from: '#memo', path: [[100, 195]] }, false],
  ['창 밖에서 시작한 끌기', { from: '#row-2', path: [[100, 195]] }, false],
  ['창 안을 맨 위까지 올린 채 끌기', { from: '#text', path: [[100, 195]] }, true],
  ['창 안을 내려 둔 채 끌기', { from: '#text', path: [[100, 195]], before: (watch) => { watch.find('#scroll').scrollTop = 1; } }, false],
  ['위에 다른 서랍이 뜬 채 끌기', { path: [[100, 195]], before: (watch) => { watch.find('.offcanvas').classList.add('show'); } }, false],
])('%s', async (_, gesture, isClosed) => {
  expect(await drag(gesture)).toBe(isClosed);
});

test('두 손가락이 닿으면 끌지 않고, 닫힌 창은 끌리지 않는다', async () => {
  await play(async (watch) => {
    await touch(watch, 'touchstart', '#handle', [100, 100]);
    await touch(watch, 'touchmove', '#handle', [100, 195]);
    await touch(watch, 'touchend', '#handle');
    await press(watch, '#row-1');
    await touch(watch, 'touchstart', '#handle', [100, 100], [120, 100]);
    await touch(watch, 'touchmove', '#handle', [100, 195]);
    await touch(watch, 'touchstart', '#handle', [100, 100]);
    await touch(watch, 'touchmove', '#handle', [100, 195], [120, 195]);
    await touch(watch, 'touchend', '#handle');
    expect(watch.find('[data-ship-ph]').className).toBe('is-drawer');
    await touch(watch, 'touchstart', '#handle', [100, 100]);
    await touch(watch, 'touchmove', '#handle', [100, 150]);
    await touch(watch, 'touchstart', '#handle', [100, 150], [120, 150]);
    await touch(watch, 'touchend', '#handle');
  });
});
