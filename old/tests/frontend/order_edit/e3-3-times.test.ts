/** 시각 칸과 긴급 사유가 옛 스크립트와 똑같이 돌고, 화면을 갈아 끼워도 같은지 견준다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { add, type Api, el, loadNew, oldApi, PC, run, same, stopClock, type } from './e3-3-both';
import { clean, reset } from './old-shared';

beforeEach(reset);
afterEach(() => { vi.useRealTimers(); });

const RECEIVED = `<div class="erp-mobile-time-inline"><select id="erp-received-time-select"><option value="">시각</option><option value="__direct__">직접 입력</option></select>
  <input id="erp-received-time" class="d-none"></div><input id="erp-received-date">`;

it('시각을 30분 단위로 맞춘다', async () => {
  const clock = [[9, 0], [9, 14], [9, 15], [9, 44], [9, 45], [23, 50], [0, 5]];
  const { result } = await same('', (api) => clock.map(([h, m]) => api.erpFormatHalfHourTime(new Date(2026, 0, 1, h, m))));
  expect(result).toEqual(['09:00', '09:00', '09:30', '09:30', '10:00', '00:00', '00:00']);
});

it('접수 시각을 목록에서 고르거나 직접 적는다', async () => {
  await same(RECEIVED, (api, shot) => {
    for (const value of ['09:30', '09:17', '', null, ' 23:30 ', undefined]) { api.erpSetReceivedTimeControlValue(value); shot(); }
    api.erpBindReceivedTimeControl();
    api.erpBindReceivedTimeControl();
    for (const value of ['__direct__', '10:00', '__direct__', '']) { type('#erp-received-time-select', value, 'change'); shot(); }
    el('#erp-received-time-select').value = '11:00';
    type('#erp-received-time', '11:11');
    shot();
    type('#erp-received-time-select', '__direct__', 'change');
    el('#erp-received-time-select').value = '11:00';
    type('#erp-received-time', '11:12');
    expect(el('#erp-received-time-select').value).toBe('__direct__');
  });
});

it('접수 시각 칸이 하나만 있거나 이미 시각이 들어 있어도 같다', async () => {
  const filled = '<select id="erp-received-time-select"><option value="00:00">자정</option></select>';
  for (const html of ['', '<input id="erp-received-time" value="09:17">', filled, `${filled}<input id="erp-received-time" value="09:17">`,
    RECEIVED.replace('class="d-none"', 'value="09:17"')]) {
    await same(html, (api) => {
      api.erpSetReceivedTimeControlValue('00:00');
      if (html.includes('09:17')) el('#erp-received-time').value = '09:17';
      api.erpBindReceivedTimeControl();
    });
  }
});

it('실측 · 시공 시각을 고르거나 직접 적고 읽는다', async () => {
  const html = `<div class="erp-mobile-time-inline"><select id="s"><option value="">-</option><option>오전</option><option>오후</option><option>종일</option><option value="__direct__">직접</option></select>
    <textarea id="t" class="d-none"></textarea></div><select id="alone"><option value="__direct__">직접</option></select>`;
  const { result } = await same(html, (api, shot) => {
    const read = [];
    for (const value of ['오전', '오후', '종일', ' 2시쯤 ', '', null, undefined]) {
      api.erpSetScheduleTimeControlValue('s', 't', value);
      shot();
      read.push(api.erpReadScheduleTimeValue('s', 't'));
    }
    api.erpBindScheduleTimeControl('s', 't');
    api.erpBindScheduleTimeControl('s', 't');
    type('#s', '__direct__', 'change');
    el('#t').value = ' 세 시 ';
    read.push(api.erpReadScheduleTimeValue('s', 't'));
    shot();
    type('#s', '오후', 'change');
    api.erpSetScheduleTimeControlValue('s', '없음', '오전');
    api.erpBindScheduleTimeControl('없음', 't');
    return [...read, api.erpReadScheduleTimeValue('없음', 't'), api.erpReadScheduleTimeValue('alone', '없음')];
  });
  expect(result).toEqual(['오전', '오후', '종일', '2시쯤', '', '', '', '세 시', '', '']);
});

it('긴급을 켜면 사유 칸을 열고 끄면 비운다', async () => {
  for (const checked of ['', 'checked']) {
    const html = `<input type="checkbox" id="erp-urgent-flag" ${checked}><div id="erp-urgent-reason-field"><input id="erp-urgent-reason" value="급함"></div>`;
    await same(html, (api, shot) => {
      api.erpSyncUrgentReasonVisibility({ clear: false });
      shot();
      api.erpBindUrgentReasonControl();
      api.erpBindUrgentReasonControl();
      shot();
      el('#erp-urgent-reason').value = '내일';
      el('#erp-urgent-flag').click();
      shot();
      el('#erp-urgent-flag').click();
      shot();
      el('#erp-urgent-reason').value = '모레';
      api.erpSyncUrgentReasonVisibility();
    });
  }
  await same('<input type="checkbox" id="erp-urgent-flag" checked>', (api) => api.erpBindUrgentReasonControl());
  await same('', (api) => api.erpBindUrgentReasonControl());
});

it('비어 있는 접수 날짜와 시각만 지금으로 채운다', async () => {
  const { shots } = await same(RECEIVED, (api, shot) => {
    api.fillErpDateTime();
    shot();
    el('#erp-received-date').value = '2026-01-01';
    el('#erp-received-time').value = '07:07';
    api.fillErpDateTime();
  });
  expect(shots[0]).toMatchObject({ cells: expect.arrayContaining([['erp-received-date', '2026-03-05', false, false], ['erp-received-time', '09:30', false, false]]) });
  await same('', (api) => api.fillErpDateTime());
});

it('화면을 갈아 끼우면 새 칸에 한 번씩만 묶인다', async () => {
  const html = RECEIVED + '<input type="checkbox" id="erp-urgent-flag"><div id="erp-urgent-reason-field"><input id="erp-urgent-reason"></div>' + PC;
  const visit = (api: Api) => {
    api.erpBindReceivedTimeControl();
    api.erpBindUrgentReasonControl();
    add(api, { spec: '1x2x3' });
    api.erpRefreshItemRowIndices();
  };
  const use = (shot: () => void) => {
    type('#erp-received-time-select', '__direct__', 'change');
    el('#erp-urgent-flag').click();
    el('.erp-add-spec-row-btn').click();
    expect(document.querySelectorAll('.erp-spec-row')).toHaveLength(2);
    shot();
  };
  // 옛 스크립트는 한 번 실린 채 남고, 새 묶음은 화면마다 처음부터 다시 돈다.
  const visits = async (again: (first: Api) => Promise<Api>) => {
    clean();
    const first = await again({} as Api);
    return run(html, async (_, shot) => {
      visit(first);
      use(shot);
      vi.useRealTimers();
      const second = await again(first);
      stopClock();
      document.body.innerHTML = html;
      visit(second);
      visit(second);
      expect(document.querySelectorAll('.erp-item-row')).toHaveLength(2);
      shot();
      el('.erp-item-row').remove();
      use(shot);
    }, first);
  };
  const old = oldApi(Object.keys(await loadNew()));
  const before = await visits(async () => old);
  expect(await visits(loadNew)).toEqual(before);
});

it('불러오기만 해서는 화면을 건드리지 않는다', async () => {
  clean();
  document.body.innerHTML = RECEIVED;
  const before = document.body.innerHTML;
  await loadNew();
  expect(document.body.innerHTML).toBe(before);
});
