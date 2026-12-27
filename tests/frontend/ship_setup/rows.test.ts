import { describe, expect, it, vi } from 'vitest';
import { useHandClock } from '../ship_board/watched';
import type { Watch } from '../ship_board/watched';
import { last, screenWith, setupScene, write } from './scenes';

useHandClock();

const KEYS = [
  'construction_time', 'drawing_manager', 'measurement_manager', 'site_extra', 'orderer_options',
  'construction_workers', 'as_technicians', 'separate_installers',
];

function rowsOf(html: string | undefined, key: string): Element[] {
  const holder = document.createElement('div');
  holder.innerHTML = html ?? '';
  return [...holder.querySelectorAll(`#list-${key} > li`)];
}

const add = (watch: Watch, key: string): Promise<void> => watch.press(`.btn-add-setting[data-key="${key}"]`);

describe('줄 더하기와 지우기', () => {
  it.each(KEYS)('%s 목록에 줄을 더하고, 더한 줄과 있던 줄을 지운다', async (key) => {
    const { steps } = await setupScene({
      act: async (watch) => {
        await add(watch, key);
        await add(watch, key);
        await watch.press(`#list-${key} > li:nth-child(2) .btn-remove-setting`);
        await watch.press(`#list-${key} > li:first-child .btn-remove-setting`);
      },
    });
    expect(steps.map((html) => rowsOf(html, key).length)).toEqual([1, 2, 3, 2, 1]);
  });

  it('별도 시공을 더할 때마다 종류 단추의 묶음 이름이 다르고, 처음에는 외주가 골라져 있다', async () => {
    const { html } = await setupScene({
      act: async (watch) => { await add(watch, 'separate_installers'); await add(watch, 'separate_installers'); },
    });
    const checked = rowsOf(html, 'separate_installers').slice(1).map((row) => row.querySelector('input[checked]'));
    expect(checked.map((radio) => [radio?.getAttribute('name'), radio?.getAttribute('value')]))
      .toEqual([['sep-kind-new-1', 'outsource'], ['sep-kind-new-2', 'outsource']]);
  });

  it('목록이 없는 추가 단추는 눌러도 아무 일이 없다', async () => {
    const { steps } = await setupScene({
      markup: screenWith((screen) => screen.querySelector('#list-site_extra')?.remove()),
      act: (watch) => add(watch, 'site_extra'),
    });
    expect(steps[1]).toBe(steps[0]);
  });
});

describe('쉬는 날 달력', () => {
  const WORKER = '#list-construction_workers > li:first-child';
  const day = (date: string): string => `${WORKER} [data-date="${date}"]`;
  const seenDays = (html: string | undefined): unknown[] => {
    const [row] = rowsOf(html, 'construction_workers');
    return [
      row?.querySelector('.worker-cal-label')?.textContent,
      row?.querySelector('.worker-off-count')?.textContent,
      [...row?.querySelectorAll('.is-off') ?? []].map((cell) => cell.getAttribute('data-date')),
    ];
  };
  const withOffDates = (dates: string): string => screenWith((screen) => write(screen, '.setting-worker-off-dates', dates));

  it('이번 달부터 보이고, 앞뒤로 넘기면 해가 바뀐다', async () => {
    vi.setSystemTime(new Date(2026, 0, 15));
    const { steps } = await setupScene({
      markup: withOffDates('2026-01-03, 2025-12-31'),
      act: async (watch) => {
        await watch.press(`${WORKER} .btn-cal-prev`);
        await watch.press(`${WORKER} .btn-cal-next`);
        for (let month = 2; month <= 13; month += 1) await watch.press(`${WORKER} .btn-cal-next`);
      },
    });
    expect(seenDays(steps[0])).toEqual(['2026-01', '휴무 1일', ['2026-01-03']]);
    expect(seenDays(steps[1])).toEqual(['2025-12', '휴무 1일', ['2025-12-31']]);
    expect(seenDays(last(steps))).toEqual(['2027-01', '휴무 0일', []]);
  });

  it.each([[2026, 1], [2028, 1], [2026, 7]])('%i년 달력(0부터 센 달 %i)의 빈칸과 날수가 맞다', async (year, month) => {
    vi.setSystemTime(new Date(year, month, 1));
    const { html } = await setupScene({ act: async () => undefined });
    const [row] = rowsOf(html, 'construction_workers');
    expect(row?.querySelectorAll('.is-empty')).toHaveLength(new Date(year, month, 1).getDay());
    expect(row?.querySelectorAll('[data-date]')).toHaveLength(new Date(year, month + 1, 0).getDate());
  });

  it('날짜를 누르면 쉬는 날로 넣고 다시 누르면 뺀다. 겹쳐 적힌 날짜는 하나로 본다', async () => {
    vi.setSystemTime(new Date(2026, 4, 10));
    const { steps } = await setupScene({
      markup: withOffDates('2026-05-03,2026-05-03, ,2026-04-30'),
      act: async (watch) => {
        const kept = (): void => watch.note(watch.find<HTMLInputElement>('.setting-worker-off-dates').value);
        await watch.press(day('2026-05-07'));
        kept();
        await watch.press(day('2026-05-03'));
        kept();
      },
    }).then((seen) => {
      expect(seen.calls.filter((call) => call.length === 1)).toEqual([
        ['2026-05-03, 2026-04-30, 2026-05-07'], ['2026-04-30, 2026-05-07'],
      ]);
      return seen;
    });
    expect(steps.map((html) => seenDays(html)[1])).toEqual(['휴무 1일', '휴무 2일', '휴무 1일']);
  });

  it('새로 더한 시공자에게도 달력이 있고, 넘기고 고를 수 있다', async () => {
    vi.setSystemTime(new Date(2026, 11, 20));
    const added = '#list-construction_workers > li:nth-child(2)';
    const { html } = await setupScene({
      act: async (watch) => {
        await add(watch, 'construction_workers');
        await watch.press(`${added} .btn-cal-next`);
        await watch.press(`${added} [data-date="2027-01-01"]`);
        watch.note(watch.find<HTMLInputElement>(`${added} .setting-worker-off-dates`).value);
      },
    });
    const row = rowsOf(html, 'construction_workers')[1];
    expect(row?.querySelector('.worker-cal-label')?.textContent).toBe('2027-01');
    expect(row?.querySelector('.is-off')?.textContent).toBe('1');
  });

  it('달력 자리가 하나라도 없으면 그리지 않고, 나머지는 그대로 돈다', async () => {
    const { html } = await setupScene({
      markup: screenWith((screen) => {
        screen.querySelector('.worker-off-count')?.remove();
        screen.querySelector('.btn-cal-prev')?.remove();
      }),
      act: (watch) => add(watch, 'site_extra'),
    });
    expect(rowsOf(html, 'construction_workers')[0]?.querySelector('.worker-cal-cell')).toBeNull();
    expect(rowsOf(html, 'site_extra')).toHaveLength(2);
  });
});
