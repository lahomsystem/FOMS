/** 표의 줄 차례 · 시공자 색 · 출고 설정으로 채우는 고를 값. */
import { describe, expect, test, vi } from 'vitest';
import { cut, json, page } from '../../support/server';
import { useHandClock } from '../watched';
import { mousePress, play, rowIds, screen, SETTINGS, swap, type } from './scenes';

useHandClock();

const MIXED = [
  { id: 1, as: 1, workers: ['홍길동'] },
  { id: 2, workers: ['이영희'] },
  { id: 5, workers: ['김철수'], manager: '나' },
  { id: 4, workers: ['', ' 김철수 '], manager: '가' },
];
const HEADS = ['0|김철수', '0|이영희', '1|홍길동', '0|없는 사람'];

const colorOf = (id: number): string | null | undefined => document.querySelector(`#row-${id} .shipment-worker-cell`)?.getAttribute('data-worker-bg-color');
const suggestions = (name: string): (string | null)[] => [...document.querySelectorAll(`#datalist-${name} option`)].map((option) => option.textContent);

describe('줄 세우기', () => {
  test('시공자끼리 모아 세우고 묶음 머리와 색을 붙인다', async () => {
    const seen = await play({
      markup: screen(MIXED, { heads: HEADS }),
      act: async (watch) => { watch.note(rowIds(), [4, 5, 2, 1].map(colorOf)); await watch.step(); },
    });
    expect(seen.calls[0]).toEqual([
      ['0|없는 사람', '0|김철수', 'row-4', 'row-5', '0|이영희', 'row-2', '1|홍길동', 'row-1'],
      ['#B8D4E3', '#B8D4E3', '#FFE5CC', '#E8D5E9'],
    ]);
  });

  test('보기만 하는 표는 적힌 글로 세운다', async () => {
    const seen = await play({
      markup: screen(MIXED.map((order) => ({ ...order, canEdit: false }))),
      act: async (watch) => { watch.note(rowIds()); await watch.step(); },
    });
    expect(seen.calls[0]).toEqual([['row-4', 'row-5', 'row-2', 'row-1']]);
  });

  test('시공자가 없는 줄은 회색이다', async () => {
    const seen = await play({
      markup: screen([{ id: 1, workers: ['홍길동'] }, { id: 2, workers: [''] }, { id: 3 }]),
      act: async (watch) => { watch.note([1, 2, 3].map(colorOf)); await watch.step(); },
    });
    expect(seen.calls[0]).toEqual([['#B8D4E3', '#E9ECEF', '#E9ECEF']]);
  });

  test('이미 제 차례면 줄을 옮기지 않는다', async () => {
    const seen = await play({
      markup: screen([{ id: 1, workers: ['김철수'] }, { id: 2, workers: ['홍길동'] }]),
      act: async (watch) => {
        const moved = vi.fn();
        const watching = new MutationObserver(moved);
        watching.observe(watch.find('tbody'), { childList: true });
        await type(watch, '#row-1 .worker input', '김영');
        await watch.wait(5);
        watch.note('옮김', moved.mock.calls.length);
        await type(watch, '#row-1 .worker input', '황');
        await watch.wait(5);
        watch.note('옮김', moved.mock.calls.length > 0, rowIds());
        watching.disconnect();
      },
    });
    expect(seen.calls).toContainEqual(['옮김', 0]);
    expect(seen.calls).toContainEqual(['옮김', true, ['row-2', 'row-1']]);
  });

  test.each([[true, 1], [false, 5]])('카드 모양이 켜지면(%s) 서버가 정한 차례와 색을 둔다', async (matches, first) => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: matches && query === '(min-width: 992px) and (pointer: fine)' }));
    const seen = await play({
      markup: screen([{ id: 1, workers: ['홍길동'] }, { id: 5, workers: ['김철수'] }], { attributes: 'data-ship-card' }),
      act: async (watch) => { watch.note(rowIds()[0], colorOf(1)); await watch.step(); },
    });
    expect(seen.calls[0]).toEqual([`row-${first}`, matches ? '#123456' : '#FFE5CC']);
  });

  test('시공자 줄이 없어도, 표가 없어도 멈추지 않는다', async () => {
    await play({ markup: screen([]) });
    await play({ markup: '<div class="erp-dashboard-shipment"><div class="shipment-address-block">주소</div></div>', act: (watch) => watch.press('.shipment-address-block') });
  });

  test('늦게 온 표도 세우고 칠한다', async () => {
    const late = screen(MIXED).replace(/^[^]*<tbody>|<\/tbody>[^]*$/g, '');
    const { before, after } = await lateTable(late);
    expect(after).toEqual(before);
    expect(after.slice(0, 2)).toEqual(['row-4', 'row-5']);
  });
});

/** 옛것은 창에 내놓은 함수로, 새것은 알림으로 다시 세운다. */
async function lateTable(rows: string): Promise<{ before: string[]; after: string[] }> {
  const orders: string[][] = [];
  await play({
    markup: screen([]),
    act: async (watch) => {
      await watch.step(() => {
        watch.find('tbody').innerHTML = rows;
        (window as unknown as { __fomsShipApplyRowSort?: () => void }).__fomsShipApplyRowSort?.();
        document.dispatchEvent(new CustomEvent('foms:ship-pc-table-loaded'));
      });
      orders.push(rowIds());
    },
  });
  const [before = [], after = []] = orders;
  return { before, after };
}

describe('출고 설정', () => {
  const settings = {
    construction_time: ['10:00', { text: ' 오후 ' }, '', '10:00'],
    drawing_manager: '이영희',
    construction_workers: [{ name: '김철수', color: 'red' }, { text: '홍길동' }, {}, '이영희', null],
  };
  const kept = { construction_time: ['종일', '10:00'], drawing_manager: ['홍길동'], construction_workers: ['박', '김철수'] };

  test('설정과 기억한 값을 합쳐 채우고 시공자는 횟수를 붙인다', async () => {
    const seen = await play({
      markup: screen(MIXED),
      kept,
      answers: (server) => server.on(SETTINGS, () => json({ success: true, settings })),
      act: async (watch) => {
        watch.note(suggestions('construction-time'), suggestions('drawing-manager'), suggestions('construction-workers'));
        await watch.step();
      },
    });
    expect(seen.calls[0]).toEqual([['10:00', '오후', '종일'], ['홍길동'], ['김철수 2', '홍길동 1', '이영희 1', 'null', '박']]);
  });

  test.each([
    ['끊김', cut, 'row-1'],
    ['JSON 이 아님', page(502), 'row-1'],
    ['거절', json({ success: false }, 403), 'row-4'],
    ['빈 답', json(null), 'row-4'],
  ])('설정을 못 받으면(%s) 기억한 값만 채운다', async (_name, answer, first) => {
    const seen = await play({
      markup: screen(MIXED),
      kept,
      answers: (server) => server.on(SETTINGS, () => answer),
      act: async (watch) => { watch.note(rowIds()[0], suggestions('construction-workers')); await watch.step(); },
    });
    expect(seen.calls[0]).toEqual([first, ['박', '김철수 2']]);
  });

  test('프리랜서 화면은 설정을 묻지 않고 줄만 세운다', async () => {
    const seen = await play({
      markup: screen(MIXED, { more: '<script type="application/json" data-foms-prefetch-allow>[]</script>' }),
      act: async (watch) => { watch.note(rowIds()[0]); await watch.step(); },
    });
    expect(seen.requests).toEqual([]);
    expect(seen.calls[0]).toEqual(['row-4']);
  });

  test('기억한 값이 깨져 있으면 없는 것으로 본다', async () => {
    await play({ markup: screen(MIXED), kept: { construction_time: '{', drawing_manager: '{"a":1}' } });
  });

  test('화면을 다시 열어 설정을 못 받으면 전에 받은 것을 쓴다', async () => {
    const seen = await play({
      markup: screen(MIXED),
      answers: (server) => {
        let asked = 0;
        server.on(SETTINGS, () => (asked++ ? cut : json({ success: true, settings })));
      },
      act: async (watch) => {
        await watch.step(() => swap(screen(MIXED)));
        watch.note(suggestions('construction-workers')[0]);
      },
    });
    expect(seen.calls).toContainEqual(['김철수 2']);
  });
});

test('이미지 저장 단추들은 [이미지 저장] 을 대신 누른다', async () => {
  const button = '<button type="button" class="js-shipment-export-trigger">저장</button>';
  const seen = await play({
    markup: screen([], { more: `${button}<button type="button" id="btn-export-image">이미지 저장</button>` }),
    act: async (watch) => {
      watch.find('#btn-export-image').addEventListener('click', () => watch.note('이미지'));
      await mousePress(watch, '.js-shipment-export-trigger');
      watch.find('#btn-export-image').remove();
      await mousePress(watch, '.js-shipment-export-trigger');
    },
  });
  expect(seen.calls.filter(([name]) => name === '이미지')).toHaveLength(1);
});
