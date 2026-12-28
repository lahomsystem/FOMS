/** 시공시간 · 도면담당자 · 시공자 칸 고치기와 저장된 값 목록. */
import { describe, expect, test } from 'vitest';
import { json } from '../../support/server';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { bodies, MENU, mousePress, play, screen, SETTINGS, type } from './scenes';

useHandClock();

const ORDER = { id: 1, time: '10:00', managers: ['김철수', '이영희'], workers: ['홍길동'] };
const MARKUP = screen([ORDER, { id: 2, workers: ['김철수'] }]);
const TIME = '#row-1 .time input';
const WORKER = '#row-1 .worker input';
const WORKER_LOAD = '#row-1 .worker .shipment-btn-load-saved-text-row';

const classOf = (watch: Watch, selector: string): string => watch.find(selector).closest('li')?.className ?? '';

describe('칸에 적기', () => {
  test('글을 누르면 입력 칸이 열리고 떠나면 저장한다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await mousePress(watch, '#row-1 .time .shipment-text-view');
        watch.note(document.activeElement === watch.find(TIME), classOf(watch, TIME));
        await type(watch, TIME, ' 오후 2시 ');
        watch.note(classOf(watch, TIME));
      },
    });
    expect(seen.calls).toContainEqual([true, 'shipment-text-row editing']);
    expect(seen.calls).toContainEqual(['fetch', '/api/erp/shipment/update/1', 'POST', undefined, false,
      { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }, '{"construction_time":"오후 2시"}']);
    expect(seen.calls.slice(-1)[0]).toEqual(['kept', { erp_shipment_construction_time_list: '["오후 2시"]' }]);
  });

  test.each([
    ['오전 11시', 'am'], ['11:59', 'am'], ['12:00', 'pm'], ['23 : 00', 'pm'], ['24:00', ''], ['9시', 'am'], ['종일', ''], ['오후 오전', 'pm'], ['0시', 'am'],
  ])('시간 %s 의 색은 "%s" 다', async (time, tone) => {
    const seen = await play({
      markup: screen([{ id: 1, time }]),
      act: async (watch) => {
        watch.note(watch.find('.time .shipment-text-view').dataset.timeTone);
        await type(watch, TIME, '');
        await type(watch, TIME, time);
        watch.note(watch.find('.time .shipment-text-view').dataset.timeTone);
      },
    });
    expect(seen.calls.filter((call) => call.length === 1)).toEqual([[tone], [tone]]);
  });

  test('비우면 시간 칸은 빈 자리로, 이름 칸은 입력 칸으로 남는다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await type(watch, TIME, ' ');
        await type(watch, '#row-1 .manager input', '');
        watch.note(classOf(watch, TIME), classOf(watch, '#row-1 .manager input'));
      },
    });
    expect(seen.calls).toContainEqual(['shipment-text-row is-empty', 'shipment-text-row editing']);
    expect(bodies(seen)).toEqual([{ construction_time: '' }, { drawing_managers: ['이영희'] }]);
  });

  test('시공자를 고치면 이름 옆 횟수와 줄 차례가 바뀐다', async () => {
    const seen = await play({
      markup: MARKUP,
      kept: { construction_workers: ['김철수'] },
      act: async (watch) => { await type(watch, WORKER, '김철수'); await watch.wait(5); },
    });
    expect(bodies(seen)).toEqual([{ construction_workers: ['김철수'] }]);
    expect(seen.html).toContain('김철수 2');
    expect(seen.html.indexOf('row-1')).toBeLessThan(seen.html.indexOf('row-2'));
  });

  test('줄을 더하고 적고 지운다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        for (const name of ['manager', 'worker']) {
          await mousePress(watch, `#row-1 .${name} .btn-add-shipment-text-row`);
          watch.note((document.activeElement as HTMLElement).dataset.field);
          await watch.step(() => { (document.activeElement as HTMLInputElement).value = '새 "이름"'; });
          await mousePress(watch, '#outside');
        }
        await mousePress(watch, '#row-1 .manager .btn-remove-shipment-text-row');
        await mousePress(watch, '#row-1 .time .btn-remove-shipment-text-row');
      },
    });
    expect(bodies(seen)).toEqual([
      { drawing_managers: ['김철수', '이영희', '새 "이름"'] }, { construction_workers: ['홍길동', '새 "이름"'] },
      { drawing_managers: ['이영희', '새 "이름"'] }, { construction_time: '' },
    ]);
  });

  test('목록에 적힌 자리 표시 글을 새 줄에도 쓰고, 고르는 목록이 없으면 잇지 않는다', async () => {
    const plain = MARKUP.replace('data-datalist-id="datalist-drawing-manager" data-placeholder', 'data-empty-placeholder="없음 &lt;" data-placeholder');
    const seen = await play({ markup: plain, act: (watch) => watch.press('#row-1 .manager .btn-add-shipment-text-row') });
    const row = document.createElement('div');
    row.innerHTML = seen.html;
    expect(row.querySelector<HTMLElement>('#row-1 .manager .editing .shipment-text-view')?.dataset.emptyPlaceholder).toBe('없음 <');
    expect(row.querySelector('#row-1 .manager .editing input')?.hasAttribute('list')).toBe(false);
  });

  test('적던 줄을 지우면 한 번만 저장한다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await watch.step(() => { watch.find<HTMLInputElement>(TIME).focus(); watch.find<HTMLInputElement>(TIME).value = '11:00'; });
        await mousePress(watch, '#row-1 .time .btn-remove-shipment-text-row');
        await type(watch, TIME, '12:00');
      },
    });
    expect(bodies(seen)).toEqual([{ construction_time: '' }, { construction_time: '12:00' }]);
  });

  test('다른 줄에 있다가 지우면 다음에 고친 값을 저장한다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await watch.step(() => watch.find(WORKER).focus());
        await mousePress(watch, '#row-1 .time .btn-remove-shipment-text-row');
        await type(watch, TIME, '12:00');
      },
    });
    expect(bodies(seen)).toEqual([{ construction_workers: ['홍길동'] }, { construction_time: '' }, { construction_time: '12:00' }]);
  });

  test('고칠 수 없는 화면에서는 글을 눌러도 그대로다', async () => {
    const seen = await play({
      markup: screen([{ ...ORDER, canEdit: false }]),
      act: (watch) => mousePress(watch, '#row-1 .worker .worker-view'),
    });
    expect(seen.html).not.toContain('editing');
  });
});

describe('저장된 값 목록', () => {
  const kept = { construction_workers: ['김철수', '박 & 이'], construction_time: ['10:00'] };

  test('누르기 시작할 때 열고, 고르면 그 값을 저장한다', async () => {
    const seen = await play({
      markup: MARKUP,
      kept,
      act: async (watch) => {
        await watch.step(() => watch.find(WORKER).focus());
        await mousePress(watch, WORKER_LOAD);
        await watch.wait(20);
        watch.note([...watch.find(MENU).children].map((item) => item.innerHTML));
        await mousePress(watch, `${MENU} a:nth-child(2)`);
        watch.note(document.querySelector(MENU), document.activeElement === watch.find(WORKER));
        await watch.wait(5);
      },
    });
    expect(seen.calls).toContainEqual([['김철수 <span class="text-primary">1</span>', '박 &amp; 이']]);
    expect(seen.calls).toContainEqual([null, true]);
    expect(bodies(seen)).toEqual([{ construction_workers: ['박 & 이'] }]);
  });

  test('키보드로 눌러도 열린다', async () => {
    await play({ markup: MARKUP, kept, act: async (watch) => { await watch.press(WORKER_LOAD); expect(watch.find(MENU)).toBeTruthy(); } });
  });

  test('바깥을 누르면 닫히고 목록 안을 누르면 남는다', async () => {
    const seen = await play({
      markup: MARKUP,
      kept,
      act: async (watch) => {
        await mousePress(watch, WORKER_LOAD);
        await watch.wait(20);
        await watch.step(() => watch.find(`${MENU} a`).dispatchEvent(new MouseEvent('mousedown', { bubbles: true })));
        watch.note('열림', Boolean(document.querySelector(MENU)));
        await mousePress(watch, '#outside');
        watch.note('열림', Boolean(document.querySelector(MENU)));
      },
    });
    expect(seen.calls.filter(([name]) => name === '열림')).toEqual([['열림', true], ['열림', false]]);
  });

  test('다른 단추를 누르면 그 목록으로 바뀌고, 같은 단추를 또 누르면 다시 열린다', async () => {
    await play({
      markup: MARKUP,
      kept,
      act: async (watch) => {
        for (const button of [WORKER_LOAD, '#row-1 .time .shipment-btn-load-saved-text-row', '#row-1 .time .shipment-btn-load-saved-text-row']) {
          await mousePress(watch, button);
          await watch.wait(20);
          expect(document.querySelectorAll(MENU)).toHaveLength(1);
        }
      },
    });
  });

  test('저장된 값이 없으면 알리고 저절로 사라진다', async () => {
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        await mousePress(watch, WORKER_LOAD);
        watch.note('글', watch.find(MENU).textContent);
        await watch.wait(2400);
        watch.note('열림', Boolean(document.querySelector(MENU)));
        await watch.wait(150);
        watch.note('열림', Boolean(document.querySelector(MENU)));
        await mousePress(watch, WORKER_LOAD);
        await watch.wait(20);
        await mousePress(watch, '#outside');
        watch.note('열림', Boolean(document.querySelector(MENU)));
      },
    });
    expect(seen.calls).toContainEqual(['글', '저장된 값이 없습니다.']);
    expect(seen.calls.filter(([name]) => name === '열림')).toEqual([['열림', true], ['열림', false], ['열림', false]]);
  });

  test('설정의 값이 앞에 나오고 기억은 스무 개까지 한다', async () => {
    const seen = await play({
      markup: MARKUP,
      kept: { construction_time: Array.from({ length: 20 }, (_, hour) => `${hour}:30`) },
      answers: (server) => server.on(SETTINGS, () => json({ success: true, settings: { construction_time: ['종일'] } })),
      act: async (watch) => {
        await type(watch, TIME, '5:30');
        await type(watch, TIME, '새 시간');
        await mousePress(watch, '#row-1 .time .shipment-btn-load-saved-text-row');
        watch.note([...watch.find(MENU).children].slice(0, 3).map((item) => item.textContent));
      },
    });
    expect(seen.calls).toContainEqual([['종일', '새 시간', '5:30']]);
    const [, all] = seen.calls.slice(-1)[0] as [string, Record<string, string>];
    expect(JSON.parse(all.erp_shipment_construction_time_list ?? '')).toHaveLength(20);
  });
});

describe('[+] 단추 펴기', () => {
  test('한 칸만 펼치고, 다시 누르거나 바깥을 누르면 접는다', async () => {
    const opened = (): string[] => [...document.querySelectorAll('.show-add-actions')].map(({ className }) => className);
    const seen = await play({
      markup: MARKUP,
      act: async (watch) => {
        const presses = ['#row-1 .manager', '#row-1 .worker', '#row-1 .worker', '#row-1 .shipment-address-text', '#row-1 .worker input', '#row-2 .manager', '#outside'];
        for (const place of presses) {
          await watch.press(place);
          watch.note('펼침', opened().length);
        }
        await watch.press('#row-1 .manager');
        await watch.press('#row-1 .manager .btn-add-shipment-text-row');
        watch.note('펼침', opened().length);
      },
    });
    expect(seen.calls.filter(([name]) => name === '펼침').map(([, count]) => count)).toEqual([1, 1, 0, 1, 0, 1, 0, 1]);
  });
});
