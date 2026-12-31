/** 현장주소 아래에 덧붙인 글. */
import { describe, expect, test } from 'vitest';
import { delayed, json } from '../../support/server';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import type { Order } from './scenes';
import { bodies, MENU, mousePress, play, save, saved, screen, swap, type } from './scenes';

useHandClock();

const ORDER: Order = { id: 1, extras: [['뒷문으로', 'red'], ['', 'black']] };
const RESTORED: Order = { ...ORDER, restored: true };
const kept = { site_extra: ['주차장 "가" <1> &', '경비실'] };
const row = (n: number): string => `.shipment-site-extra-row:nth-child(${n})`;
const view = (n: number): string => `${row(n)} .site-extra-view`;
const input = (n: number): string => `${row(n)} .site-extra-input`;
const lines = (...all: [string, string][]): object => ({ site_extra: all.map(([text, color]) => ({ text, color })) });

function pickColor(watch: Watch, n: number, color: string): Promise<void> {
  return watch.step(() => {
    const select = watch.find<HTMLSelectElement>(`${row(n)} .site-extra-color`);
    select.value = color;
    select.dispatchEvent(new Event('change', { bubbles: true }));
  });
}

async function choose(watch: Watch, button: string, n: number): Promise<void> {
  await mousePress(watch, button);
  await watch.wait(20);
  await mousePress(watch, `${MENU} a:nth-child(${n})`);
}

/** 한 줄에서 할 수 있는 일을 모두 한다. */
async function everything(watch: Watch, n: number): Promise<void> {
  await mousePress(watch, view(n));
  watch.note('열림', document.activeElement === watch.find(input(n)), watch.find(row(n)).className);
  await pickColor(watch, n, 'blue');
  await type(watch, input(n), ' 옆문 ');
  await type(watch, input(n), '');
  await type(watch, input(n), '정문');
  await pickColor(watch, n, 'red');
  const load = `${row(n)} .shipment-btn-load-saved-site-extra-row`;
  if (document.querySelector(load)) await choose(watch, load, 2);
  watch.note('색', watch.find(view(n)).className, watch.find(input(n)).className);
}

describe('덧붙인 글', () => {
  test('서버가 그린 줄을 고치고 색을 바꾼다', async () => {
    const seen = await play({ markup: screen([ORDER]), act: (watch) => everything(watch, 1) });
    expect(bodies(seen)).toEqual([
      lines(['뒷문으로', 'blue']), lines(['옆문', 'blue']), lines(), lines(['정문', 'blue']), lines(['정문', 'red']),
    ]);
    expect(seen.calls).toContainEqual(['색', 'site-extra-view site-extra-color-blue', expect.stringContaining('site-extra-color-red')]);
    expect(seen.calls.slice(-1)[0]).toEqual(['kept', { erp_shipment_site_extra_list: '["정문","옆문"]' }]);
  });

  test('[+] 로 더한 줄을 고치고 불러온다', async () => {
    const seen = await play({
      markup: screen([ORDER]),
      kept,
      act: async (watch) => {
        await mousePress(watch, '.btn-add-site-extra');
        await everything(watch, 3);
      },
    });
    expect(bodies(seen).slice(-1)[0]).toEqual(lines(['뒷문으로', 'red'], ['옆문', 'red']));
    // 불러오면 글자색은 앞에서 고친 색으로 남는다.
    expect(seen.calls.find(([name]) => name === '색')?.[1]).toBe('site-extra-view site-extra-color-blue');
  });

  test('되살린 화면의 줄은 불러오면 글자색까지 맞춘다', async () => {
    const seen = await play({ markup: screen([RESTORED]), kept, act: (watch) => everything(watch, 1) });
    expect(seen.calls.find(([name]) => name === '색')?.[1]).toBe('site-extra-view site-extra-color-red');
  });

  test('저장된 주소로 더한 줄은 바로 저장하고, 글을 눌러도 열리지 않는다', async () => {
    const seen = await play({
      markup: screen([RESTORED]),
      kept,
      act: async (watch) => {
        await choose(watch, '.shipment-btn-load-saved-site-extra', 1);
        await everything(watch, 3);
        await mousePress(watch, `${row(3)} .btn-remove-site-extra`);
      },
    });
    expect(bodies(seen)[0]).toEqual(lines(['뒷문으로', 'red'], ['주차장 "가" <1> &', 'black']));
    expect(bodies(seen).slice(-1)[0]).toEqual(lines(['뒷문으로', 'red']));
    expect(seen.calls).toContainEqual(['열림', false, 'shipment-site-extra-row d-flex gap-1 align-items-center flex-wrap has-value']);
  });

  test.each(['.line-remove-btn', '.btn-remove-site-extra'])('줄을 지우면(%s) 남은 줄을 저장한다', async (button) => {
    const seen = await play({
      markup: screen([ORDER]),
      act: async (watch) => {
        await mousePress(watch, '.btn-add-site-extra');
        await type(watch, input(3), '옆문');
        await mousePress(watch, `${row(1)} ${button}`);
        await mousePress(watch, `${row(2)} ${button}`);
      },
    });
    expect(bodies(seen)).toEqual([lines(['뒷문으로', 'red'], ['옆문', 'black']), lines(['옆문', 'black']), lines()]);
  });

  test('저장된 주소가 없으면 없다고 알린다', async () => {
    await play({
      markup: screen([RESTORED]),
      act: async (watch) => {
        await mousePress(watch, '.shipment-btn-load-saved-site-extra');
        expect(watch.find(MENU).textContent).toBe('저장된 값이 없습니다.');
        await watch.wait(2600);
      },
    });
  });

  test('고칠 수 없는 사람이 글을 눌러도 보내지 않는다', async () => {
    const seen = await play({ markup: screen([{ ...ORDER, canEdit: false }]), act: (watch) => mousePress(watch, view(1)) });
    expect(bodies(seen)).toEqual([]);
  });

  test('저장이 도는 동안 고친 것은 줄을 서고, 화면을 다시 열어도 앞 저장이 끝난 뒤에 보낸다', async () => {
    const first: ReturnType<typeof delayed>[] = [];
    const seen = await play({
      markup: screen([ORDER]),
      answers: (server) => {
        const slow = delayed();
        first.push(slow);
        let asked = 0;
        server.on(save(1), () => (asked++ ? saved : slow.reply));
      },
      act: async (watch) => {
        for (const text of ['가', '나', '다']) await type(watch, input(1), text);
        const count = (): number => watch.calls.filter(([name]) => name === 'fetch').length;
        watch.note('보냄', count());
        await watch.step(() => swap(screen([ORDER])));
        const asked = count();
        await type(watch, input(1), '라');
        watch.note('보냄', count() - asked);
        await watch.step(() => first[first.length - 1]?.send(json({ success: false }, 409)));
      },
    });
    expect(seen.calls.filter(([name]) => name === '보냄')).toEqual([['보냄', 1], ['보냄', 0]]);
    expect(bodies(seen).map((body) => JSON.stringify(body).match(/[가-라]/)?.[0])).toEqual(['가', '라', '다']);
  });
});
