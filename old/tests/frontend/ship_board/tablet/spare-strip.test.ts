import { expect, test, vi } from 'vitest';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { play, screenWith, swap } from './bar-scenes';
import { tap } from './scenes';

useHandClock();

const KEY = 'foms.shipment.capStripOpen';
const CAP = '[data-ship-cap-toggle]';

/** 띠가 열렸는지, 단추 표시, 브라우저에 남은 값. */
function noteStrip(watch: Watch, stored: () => string | null = () => localStorage.getItem(KEY)): void {
  watch.note(watch.find('.erp-dashboard-shipment').classList.contains('is-ship-cap-open'), watch.find(CAP).getAttribute('aria-expanded'), stored());
}
const stripNotes = (calls: unknown[][]): unknown[][] => calls.filter(([first]) => typeof first === 'boolean');

test('누르면 열고 기억하고, 다시 누르면 닫고 지운다', async () => {
  const { calls } = await play(async (watch) => {
    noteStrip(watch);
    await tap(watch, CAP);
    noteStrip(watch);
    await tap(watch, CAP);
    noteStrip(watch);
  });
  expect(stripNotes(calls)).toEqual([[false, 'false', null], [true, 'true', '1'], [false, 'false', null]]);
});

test.each([['1', true], ['0', false], ['true', false]])('기억이 %s 이면 화면을 열 때 띠가 열렸는지: %s', async (stored, open) => {
  vi.stubGlobal('localStorage', { clear: () => undefined, getItem: (name: string) => (name === KEY ? stored : null) });
  const { calls } = await play(async (watch) => { noteStrip(watch, () => null); });
  expect(stripNotes(calls)).toEqual([[open, String(open), null]]);
});

test('화면을 다시 받아도 열린 채이고, 한 번 누르면 한 번만 바뀐다', async () => {
  const { calls } = await play(async (watch) => {
    await tap(watch, CAP);
    await watch.step(() => swap(screenWith()));
    noteStrip(watch);
    await tap(watch, CAP);
    noteStrip(watch);
  });
  expect(stripNotes(calls)).toEqual([[true, 'true', '1'], [false, 'false', null]]);
});

test('저장소가 막혀도 여닫히고, 화면을 다시 받은 뒤까지 이어진다', async () => {
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  const { calls } = await play(async (watch) => {
    const real = localStorage;
    const refuse = (): never => { throw new Error('막힘'); };
    vi.stubGlobal('localStorage', { getItem: refuse, setItem: refuse, removeItem: refuse });
    await tap(watch, CAP);
    await watch.step(() => swap(screenWith()));
    noteStrip(watch, () => null);
    await tap(watch, CAP);
    await watch.step(() => swap(screenWith()));
    noteStrip(watch, () => null);
    vi.stubGlobal('localStorage', real);
  });
  expect(stripNotes(calls)).toEqual([[true, 'true', null], [false, 'false', null]]);
  expect(console.warn).toHaveBeenCalled();
});
