/** 주문서 올리기 · 보낼 글 · 채널톡 전송 · 실측 일정이 옛 스크립트와 같은지 본다. */
import './company-words';
import { expect, it, vi } from 'vitest';
import { asked } from './old-shared';
import { alone, calendarOf, el, oldParts, paper, press, put, same, tell, tick, type Desk, type World } from './e3-8-both';

const last = <T>(all: T[]): T | undefined => all[all.length - 1];
const sheet = (more: Record<string, unknown> = {}) => ({
  parties: { orderer: { name: '라홈' }, customer: { name: '홍길동', phone: '010-0000-0000' }, manager: { name: '김철수' } },
  site: { address_full: '서울 어딘가 1' }, workflow: { stage: 'MEASURE' },
  schedule: { measurement: { date: '2026-03-10', time: '09:00' }, construction: { date: '2026-03-20' } },
  items: [{ product_name: '붙박이장', spec_width: '2400', spec_depth: '600', spec_height: '2300', price: 1000000 }],
  payment: { deposit_amount: 100000 },
  ...more,
});
const answer = (more: Record<string, unknown> = {}) => ({ success: true, mutation_version: 3, structured_data: sheet(more) });
const UPLOAD = { fomsUploadOrderAttachmentsBatch: async (given: object) => { asked.push(['올림', Object.keys(given).sort()]); return { successCount: 1, failures: [] }; } };
const LOADED: World = { answers: { '/structured': answer() } };
/** 옛 화면은 뒤이어 실을 스크립트가 많아 주문을 다 채운 뒤에야 문서를 다 읽었다는 알림이 온다. */
const opened = async (desk: Desk) => { await desk.settle(); desk.ready(); await desk.settle(); desk.shot('열림'); };
/** 화면을 연 다음에 할 일만 적는다. */
const then = (step: (desk: Desk) => unknown) => async (desk: Desk) => { await opened(desk); asked.length = 0; await step(desk); };

it('저장된 주문을 열면 옛것과 같은 차례로 같은 것을 묻고 채운다', async () => {
  const { text, names, oldNames } = await same(paper(), opened, LOADED);
  expect(text).toContain('홍길동');
  expect(oldNames.filter((name) => !names.includes(name))).toEqual([]);
});

it('서버가 화면에 넣어 둔 주문은 다시 받지 않는다', async () => {
  const boot = `<script type="application/json" id="erp-order-bootstrap">${JSON.stringify(answer())}</script>`;
  await same(paper({ more: boot }), opened, LOADED);
});

it('새 주문 · 탭이 닫힌 주문 · 주문서를 쓰지 않는 화면 · 주문서가 없는 화면', async () => {
  for (const html of [paper({ id: 0, draft: true }), paper({ id: 0 }), paper({ tab: '' }), paper({ enabled: false }), '<p>다른 화면</p>',
    '<div id="erp-order-config" data-order-id="7" data-erp-order-enabled="true" data-erp-order-draft-mode="false"></div>']) {
    await same(html, opened, LOADED);
  }
});

it('탭 단추 없이 주문서만 펴져 있어도 받는다', async () => {
  for (const shown of ['active', 'show', '']) await same(paper({ tab: '' }).replace('<div id="erp-order">', `<div id="erp-order" class="${shown}">`), opened, LOADED);
});

it('문서를 읽는 중이면 다 읽은 뒤에 붙인다', async () => {
  const { shots } = await same(paper(), opened, { ...LOADED, loading: true });
  expect(shots[0]?.html).not.toContain('data-erp-order-mounted');
});

it('답이 오지 않아도 주문서는 보인다', async () => {
  const world: World = { answers: { '/structured': () => new Promise(() => undefined) } };
  const { shots } = await same(paper(), async (desk) => { await desk.settle(3100); desk.ready(); await desk.settle(1100); desk.shot('기다림'); }, world);
  expect(last(shots)?.html).toContain('data-erp-ready="1"');
});

const back = then(async (desk) => {
  put('#erp-customer-name', '적던 이름');
  tell('#erp-order-tab', 'shown.bs.tab');
  await desk.settle();
});

it('주문 탭으로 돌아오면 다시 받고, 고치던 것이 있으면 그대로 둔다', async () => {
  for (const dirty of [true, false]) {
    const page = { fomsErpAutosave: { isDirty: () => dirty, recaptureBaseline: () => { asked.push(['기준 다시 잡음']); } } };
    const { text } = await same(paper(), back, { ...LOADED, page });
    expect(text.includes('기준 다시 잡음')).toBe(!dirty);
  }
  await same(paper(), back, LOADED);
});

it('새 주문 탭으로 돌아오면 접수 시각을 지금으로 맞춘다', async () => {
  const later = then(async (desk) => { await desk.settle(3600000); tell('#erp-order-tab', 'shown.bs.tab'); await desk.settle(); });
  const { shots } = await same(paper({ id: 0, draft: true }), later);
  expect(last(shots)?.cells.find(([id]: unknown[]) => id === 'erp-received-date')?.[1]).toBe('2026-03-05');
  await same(paper({ id: 0, draft: true }), then(async (desk) => {
    el('#erp-workflow-stage').value = 'HAPPYCALL';
    tell('#erp-order-tab', 'shown.bs.tab');
    await desk.settle();
  }));
});

it('첨부를 고르거나 올리기 단추를 누른다', async () => {
  await same(paper(), then(async (desk) => {
    press('#erp-attachments-upload-btn');
    await desk.settle();
    for (const id of ['#erp-attachments-input', '#erp-attachments-gallery-input']) {
      tell(id, 'change');
      Object.defineProperty(el(id), 'files', { configurable: true, value: [new File(['글'], '도면.png', { type: 'image/png' })] });
      tell(id, 'change');
      await desk.settle();
      desk.shot(id);
    }
  }), { ...LOADED, page: UPLOAD });
});

it('품목을 더하고 저장하고 다시 불러온다', async () => {
  const steps = then(async (desk) => {
    press('#erp-add-item-btn');
    desk.shot('더함');
    for (const kind of ['mouse', 'touch']) {
      const down = Object.assign(new Event('pointerdown', { cancelable: true }), { pointerType: kind });
      el('#erp-save-btn').dispatchEvent(down);
      asked.push(['막음', kind, down.defaultPrevented]);
    }
    press('#erp-save-btn');
    await desk.settle();
    desk.shot('저장');
    press('#erp-load-btn');
    await desk.settle();
  });
  await same(paper(), steps, LOADED);
  const desk = { isActive: () => true, selectItem: (at: number) => { asked.push(['품목 고름', at]); }, init: () => { asked.push(['품목 준비']); }, refresh: () => { asked.push(['품목 다시 그림']); } };
  const { text } = await same(paper(), steps, { ...LOADED, page: { ErpItemsMasterDetail: desk } });
  expect(text).toContain('품목 고름');
  await same(paper().replace('id="erp-items"', 'id="other"'), async (d) => { d.ready(); press('#erp-add-item-btn'); await d.settle(); }, { answers: { '/structured': { success: false } } });
});

it('이미 그려진 품목이 있으면 빈 줄을 더하지 않는다', async () => {
  await same(paper({ id: 0, draft: true, items: '<div class="erp-item-row"></div>' }), opened);
});

it('발주사를 고르거나 직접 적는다', async () => {
  for (const html of [paper(), paper({ id: 0, draft: true })]) {
    await same(html, then((desk) => {
      el('#erp-orderer').addEventListener('input', () => { asked.push(['글 적음']); });
      put('#erp-orderer-select', '다른곳', 'change'); desk.shot('고름');
      put('#erp-orderer-select', '라홈', 'change'); desk.shot('되돌림');
      tick('#erp-orderer-direct', true); desk.shot('직접');
      put('#erp-orderer', '새 발주사'); desk.shot('적음');
      put('#erp-orderer', '라홈', 'change');
    }), { ...LOADED, page: { ErpSpecCalc: { refreshForOrderer: () => { asked.push(['규격 셈 다시']); } } } });
  }
});

const PAGE = {
  erpInvalidateEstimateCache: () => { asked.push(['견적 버림']); },
  erpApplyEstimateFactory2Variant: (on: boolean) => { asked.push(['견적 회사', on]); },
};

it('견적 회사와 지방주문을 켜고 끌 때 묻고, 아니라고 하면 되돌린다', async () => {
  for (const say of [[true, true, true, true], [false, false], [true, false, true, true], [true, true, false]]) {
    await same(paper(), then((desk) => {
      for (const on of [true, false]) {
        tick('#erp-factory2', on); desk.shot(`회사 ${on}`);
        tick('#erp-regional-order', on); desk.shot(`지방 ${on}`);
      }
      tick('#erp-orderer-direct', true);
      tell('#erp-customer-name', 'change');
    }), { ...LOADED, say, page: PAGE });
  }
  await same(paper(), then(() => { tick('#erp-factory2', true); }), LOADED);
});

it('지방주문을 켤 때 담당자가 이미 양산지사면 묻지 않는다', async () => {
  const { text } = await same(paper(), then((desk) => {
    el('#erp-manager').value = '김철수, 양산지사';
    tick('#erp-regional-order', true);
    desk.shot('그대로');
  }), LOADED);
  expect(text).not.toContain('담당자를 양산지사로');
  await same(paper().replace('id="erp-manager"', 'id="other"'), then(() => { tick('#erp-regional-order', true); }), { answers: { '/structured': { success: false } } });
});

it('협력사 시공을 고르면 시공 담당자에 양산지사를 더한다', async () => {
  await same(paper(), then((desk) => {
    const kinds = (name: string) => {
      put('#erp-regional-construction-type', '협력사 시공', 'change'); desk.shot(name);
      put('#erp-regional-construction-type', '하우드 시공', 'change'); desk.shot(`${name} 끔`);
    };
    document.addEventListener('input', (event) => { asked.push(['고침', (event.target as Element).id]); }, { once: true });
    kinds('빈 칸');
    kinds('이미 있음');
    el('#erp-construction-workers').value = '이영희'; kinds('한 사람');
    el('#erp-construction-workers').value = '이영희';
    el('#erp-construction-workers').readOnly = true; kinds('잠김');
  }), LOADED);
});

it('금액을 적으면 남은 금액을 다시 셈한다', async () => {
  const coin = '<button class="erp-payment-confirm-btn" data-payment-type="deposit" data-confirmed="1"><img class="erp-custom-payment-icon"></button>';
  await same(paper({ more: coin }), then((desk) => {
    for (const id of ['deposit', 'discount']) { put(`#erp-${id}-amount`, '250000'); tell(`#erp-${id}-amount`, 'blur'); desk.shot(id); }
  }), LOADED);
});

it('달력에 건수를 붙이고 단추로 연다', async () => {
  const counts = '/erp/dashboard/construction-day-counts';
  const day = { success: true, data: { days: { '2026-03-05': 2 }, measure_days: { '2026-03-05': 4 } } };
  const failing = () => Promise.reject(new Error('끊김'));
  const steps = then(async (desk) => {
    for (const id of ['erp-measurement-date', 'erp-construction-date']) {
      const calendar = calendarOf(id);
      for (const name of ['onReady', 'onOpen', 'onMonthChange', 'onYearChange']) { calendar.options?.[name]?.([], '', calendar); await desk.settle(); }
      calendar.currentMonth = 10;
      calendar.options?.onOpen?.([], '', calendar);
      await desk.settle();
      for (const at of [5, 6]) {
        const cell = Object.assign(document.createElement('i'), { dateObj: new Date(2026, 2, at) });
        calendar.options?.onDayCreate?.([], '', calendar, cell);
        document.body.append(cell);
      }
      press(`#${id}-open`);
      desk.shot(id);
      el(`#${id}`).value = '2026-03-12';
      calendar.options?.onChange?.();
      desk.shot(`${id} 고름`);
      put(`#${id}`, ''); desk.shot(`${id} 비움`);
      put(`#${id}`, '2026-03-12', 'change');
    }
    tell('#erp-order-tab', 'shown.bs.tab');
    await desk.settle();
    press('#erp-measurement-date-open');
  });
  for (const given of [[day], [{ success: false }, day], [failing, day], [null, day], [{ success: true }]]) {
    await same(paper(), steps, { answers: { '/structured': answer(), [counts]: given } });
  }
  await same(paper({ id: 0, draft: true }), steps, { answers: { [counts]: day } });
});

it('달력을 쓸 수 없거나 칸이 없어도 멈추지 않는다', async () => {
  for (const page of [{ flatpickr: undefined }, { ErpDateMulti: undefined }, { ErpDateMulti: { attach: () => undefined } }]) {
    await same(paper(), then((desk) => {
      press('#erp-measurement-date-open'); put('#erp-measurement-date', '2026-03-12');
      desk.shot('적음');
    }), { ...LOADED, page });
  }
  await same(paper({ id: 0, draft: true }).replace('id="erp-measurement-date"', 'id="other"'), opened);
});

it('품목 줄의 날짜 칸에도 달력을 붙인다', async () => {
  const row = (page?: World['page']) => same(paper(), then(() => {
    const line = document.createElement('div');
    line.innerHTML = '<input class="erp-item-date-multiple"><input class="erp-item-date-multiple"><input>';
    (Reflect.get(window, 'erpInitFlatpickrForItemRow') as (one: Element) => void)(line);
  }), page ? { ...LOADED, page } : LOADED);
  await row();
  await row({ flatpickr: undefined });
});

const CASES = [
  { scope_label: '지방', region_label: '부산', time: '09:00', customer_name: '홍길동', address: '부산 <1>' },
  { scope_label: '지방', region_label: '부산' }, { scope_label: '지방', region_label: '대구', customer_name: '이영희' },
  { region_label: '대구' }, {}, { scope_label: '수도권', region_label: '서울', time: '10:00' },
];
const DAYS = {
  success: true, panel_dates: [
    { date: '2026-03-05', day_label: '목', count: 6, count_regional: 4, count_metro: 2, is_today: true, cases: CASES },
    { date: '2026-03-07', day_label: '토', is_weekend: true, cases: [] }, { date: '2026-03-08', day_label: '일', is_weekend: true, is_holiday: true },
    { date: '', day_label: '<없음>' },
  ],
};
const row = (at: number) => `.measurement-panel-item:nth-child(${at}) .erp-scheduler-panel-row`;
const key = (name: string) => new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });

it('실측 일정을 그리고 날짜를 누르면 그날 목록을 창으로 띄운다', async () => {
  const { text } = await same(paper(), then((desk) => {
    document.addEventListener('keydown', (event) => { asked.push(['막음', event.key, event.defaultPrevented]); });
    press(row(1)); desk.shot('띄움');
    press('.erp-measure-day-modal__dialog'); desk.shot('안쪽');
    press('.erp-measure-day-modal .btn-close'); desk.shot('닫음');
    el(row(2)).dispatchEvent(key('Tab')); desk.shot('다른 글쇠');
    el(row(2)).dispatchEvent(key('Enter')); desk.shot('빈 날');
    document.addEventListener('keydown', (event) => { asked.push(['글쇠', event.key]); });
    document.body.dispatchEvent(key('a')); document.body.dispatchEvent(key('Escape')); document.body.dispatchEvent(key('Escape')); desk.shot('글쇠로 닫음');
    el(row(3)).dispatchEvent(key(' ')); press('.erp-measure-day-modal__backdrop'); desk.shot('바깥');
    press(row(4));
  }), { answers: { '/structured': answer(), '/measurement/summary': DAYS } });
  expect(text).toContain('시간미정');
});

it('고른 날짜를 일정에 표시한다', async () => {
  const world: World = { answers: { '/measurement/summary': DAYS } };
  const html = paper({ id: 0, draft: true });
  await same(html.replace('id="erp-order-measurement-panel"', 'id="erp-order-measurement-panel" data-selected-date=" 2026-03-07 "'), opened, world);
  const pick = then(async (desk) => {
    calendarOf('erp-measurement-date').selectedDates = [new Date(2026, 2, 8)];
    tell('#erp-order-tab', 'shown.bs.tab');
    await desk.settle();
  });
  const { shots } = await same(html, pick, world);
  expect(last(shots)?.html).toMatch(/is-selected" data-date="2026-03-08"/);
  const both = await same(html.replace('id="erp-order-measurement-panel"', 'id="erp-order-measurement-panel" data-selected-date="2026-03-07"'), pick, world);
  expect(last(both.shots)?.html).toMatch(/is-selected" data-date="2026-03-07"/);
});

it('실측 일정이 먼저 그려져도, 값을 채우면 그 주문의 실측일에 고른 표시를 한다', async () => {
  const late = () => new Promise((done) => { setTimeout(() => done(answer({ schedule: { measurement: { date: '2026-03-08' } } })), 500); });
  const calendars = {
    ErpDateMulti: {
      attach: (input: HTMLElement) => {
        const picker = { selectedDates: [] as Date[], clear: () => undefined, setDate: () => { picker.selectedDates = [new Date(2026, 2, 8)]; } };
        Reflect.set(input, '_flatpickr', picker);
        return picker;
      },
    },
  };
  const seen = await alone(paper(), async (desk) => {
    desk.ready();
    await desk.settle();
    desk.shot('목록만 옴');
    await desk.settle(600);
  }, { answers: { '/structured': late, '/measurement/summary': DAYS }, page: calendars });
  expect(seen.map((shot) => /is-selected" data-date="2026-03-08"/.test(shot.html))).toEqual([false, false, true]);
});

it('문서를 먼저 다 읽어도 빈 품목 줄을 만들지 않고, 값을 채운 뒤에 품목 목록을 준비한다', async () => {
  const rows = () => asked.push(['품목 준비', document.querySelectorAll('.erp-item-row').length]);
  const world = { ...LOADED, page: { ErpItemsMasterDetail: { init: rows } } };
  const seen = await alone(paper(), async (desk) => { desk.ready(); desk.shot('문서를 다 읽음'); await desk.settle(); }, world);
  expect(seen[1]?.html).not.toContain('erp-item-row');
  expect(JSON.stringify(seen[1]?.asked)).not.toContain('품목 준비');
  expect(JSON.stringify(last(seen)?.asked)).toContain('["품목 준비",1]');
});

it('주문을 받지 못하면 빈 품목 줄을 펴 둔다', async () => {
  const never: World = { answers: { '/structured': () => new Promise(() => undefined) } };
  const failed: World = { answers: { '/structured': { success: false } } };
  for (const world of [never, failed]) {
    const seen = await alone(paper(), async (desk) => { desk.ready(); await desk.settle(1100); }, world);
    expect(last(seen)?.html.match(/class="[^"]*erp-item-row[^"]*"/g)?.length).toBeGreaterThan(0);
  }
});

it('실측 일정을 받지 못하면 그렇다고 적는다', async () => {
  for (const given of [{ success: false }, { success: true }, null, () => Promise.reject(new Error('끊김'))]) {
    await same(paper(), opened, { answers: { '/structured': answer(), '/measurement/summary': given } });
  }
  await same(paper().replace('id="erp-order-measurement-panel"', 'id="other"'), then((desk) => desk.settle(61000)), LOADED);
});

it('30초마다 다시 받고 가려진 탭에서는 받지 않는다', async () => {
  const { shots } = await same(paper(), then(async (desk) => {
    const hidden = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    await desk.settle(30000); desk.shot('가림');
    document.dispatchEvent(new Event('visibilitychange')); desk.shot('가려짐');
    hidden.mockReturnValue('visible');
    document.dispatchEvent(new Event('visibilitychange')); await desk.settle(); desk.shot('돌아옴');
    await desk.settle(30000); desk.shot('30초');
    document.querySelector('#erp-order-measurement-panel')?.remove();
    document.dispatchEvent(new Event('visibilitychange'));
    await desk.settle(90000);
  }), { answers: { '/structured': answer(), '/measurement/summary': DAYS } });
  expect(last(shots)?.asked).toHaveLength(2);
});

const FULL = sheet({
  notes: { phone_note: '문자만', address_note: '뒷문', measurement_note: '오전', construction_note: '사다리' }, flags: { factory2: true },
  items: [
    { product_name: '붙박이장', spec_width: '2400', spec_depth: '600', spec_height: '2300', internal: '선반', color: '흰색', option_detail: '거울', handle: '은색', misc: '없음', price: 1000000, extra_input: '첫 줄\n\n둘째 줄' },
    {}, { product_name: '화장대', price: 300000 },
  ],
  payment: { deposit_amount: 100000, discount_amount: 50000, balance_note: '현장', cash_receipt: '010-0000-0000', balance_confirmed: true, free_input: '배송비 30000' },
});
const say = (id: string, value: string) => { el(id).value = value; };

it('주문을 보낼 글로 바꾼다', async () => {
  const { shots } = await same(paper(), then((desk) => {
    press('#erp-gen-text-btn'); desk.shot('처음');
    say('#erp-measurement-date', '2026-03-10, 2026-03-11, 미정'); say('#erp-construction-date', ''); say('#erp-partner-load-date', '2026-03-19');
    el('#erp-regional-order').checked = true; say('#erp-regional-construction-type', '협력사 시공');
    say('#erp-orderer-select', ''); say('#erp-cash-receipt', '');
    press('#erp-gen-text-btn'); desk.shot('고침');
    for (const id of ['erp-measurement-date', 'erp-measurement-note', 'erp-manager', 'erp-deposit-amount']) say(`#${id}`, '');
    el('#erp-factory2').checked = false; say('#erp-measurement-time-select', ''); say('#erp-measurement-time', '');
    press('#erp-gen-text-btn');
  }), { answers: { '/structured': { success: true, structured_data: FULL } } });
  expect(JSON.stringify(shots[2]?.cells)).toContain('★★');
  await same(paper(), then(() => press('#erp-gen-text-btn')), LOADED);
  await same(paper({ id: 0, draft: true }), then(() => press('#erp-gen-text-btn')));
});

it('잔금 단추가 켜져 있으면 확인됐다고 적는다', async () => {
  const button = (inside: string) => paper({ more: `<button class="erp-payment-confirm-btn" data-payment-type="balance" ${inside}</button>` });
  for (const inside of ['data-confirmed="1">', '><img class="erp-custom-payment-icon erp-custom-payment-confirmed">', '><img class="erp-custom-payment-icon">', '>']) {
    await same(button(inside), then(() => press('#erp-gen-text-btn')), LOADED);
  }
});

it('보낼 글을 복사한다', async () => {
  const pasted = (work: unknown) => { Object.defineProperty(navigator, 'clipboard', { configurable: true, value: work }); };
  const copies: [string, unknown, () => boolean][] = [
    ['새 방법', { writeText: async (text: string) => { asked.push(['복사', text]); } }, () => true],
    ['새 방법 막힘', { writeText: () => Promise.reject(new Error('막힘')) }, () => true],
    ['둘 다 막힘', { writeText: () => Promise.reject(new Error('막힘')) }, () => { throw new Error('없음'); }],
    ['옛 방법', undefined, () => true], ['옛 방법 안 됨', undefined, () => false], ['옛 방법 터짐', undefined, () => { throw new Error('없음'); }],
  ];
  for (const [name, clip, old] of copies) {
    pasted(clip);
    document.execCommand = (word) => { asked.push(['명령', word, el('#erp-conversion-text').selectionEnd]); return old(); };
    const { shots } = await same(paper(), then(async (desk) => {
      press('#erp-copy-text-btn'); await desk.settle(); desk.shot('빈 글');
      say('#erp-conversion-text', '보낼 글'); press('#erp-copy-text-btn'); await desk.settle();
    }), LOADED);
    expect(last(shots)?.alerts, name).toHaveLength(1);
  }
  pasted(undefined);
});

const PUSH = '/api/channel/push-manual';
const SENT = { success: true, base_mutation_version: 3, mutation_version: 4 };
const BUTTONS = ['', '-drawing', '-measure', '-as'].map((name) => `#erp-channeltalk-push${name}-btn`);
const pushing = (ids = BUTTONS, more?: (desk: Desk) => unknown) => then(async (desk) => {
  for (const id of ids) {
    press(id); desk.shot(`${id} 누름`);
    await desk.settle(); desk.shot(`${id} 답`);
    await more?.(desk);
    await desk.settle(3100); desk.shot(`${id} 뒤`);
  }
});
const world = (push: unknown, more: World = {}, order: Record<string, unknown> = {}): World =>
  ({ ...more, answers: { '/structured': answer(order), [PUSH]: push as World['answers'] extends infer T ? T[keyof T] : never, ...more.answers } });

it('채널톡으로 보내면 단추가 잠깐 바뀌었다가 돌아온다', async () => {
  const asPush = async (given: unknown) => { asked.push(['AS 확인', given]); return SENT; };
  const { text } = await same(paper(), pushing(), world(SENT, { page: { fomsConfirmAndSendAsPush: asPush } }));
  expect(text).toContain('전송완료');
  const pale = paper().replace('class="btn btn-primary"', 'class="btn"').replace('class="btn btn-warning"', 'class="erp-push-btn--drawing btn-warning"');
  await same(pale, pushing(), world(SENT));
});

it('보내지 못하면 까닭을 알리고 단추를 되돌린다', async () => {
  for (const push of [{ success: false, error: '방이 없습니다' }, { success: false, message: '쉬는 중' }, { success: false }, null, () => Promise.reject(new Error('끊김'))]) {
    await same(paper(), pushing([BUTTONS[0]!]), world(push));
  }
  for (const result of [{ cancelled: true }, null, { success: false, error: '방이 없습니다' }, { success: false }]) {
    await same(paper(), pushing([BUTTONS[3]!]), world(SENT, { page: { fomsConfirmAndSendAsPush: async () => result } }));
  }
  await same(paper(), pushing([BUTTONS[3]!]), world(SENT, { page: { fomsConfirmAndSendAsPush: () => Promise.reject(new Error('끊김')) } }));
});

const NOTE = { success: false, error: '재전송 시 변경 내용을 입력해주세요.' };
const writeNote = (text: string) => async (desk: Desk) => {
  say('#erp-channel-push-resend-note', text);
  press('#erp-channel-push-resend-send-btn');
  await desk.settle();
  desk.shot('적음');
};
const SENT_BEFORE = { channeltalk_push: { pushed: true } };

it('다른 사람이 먼저 보냈으면 바뀐 내용을 받아 한 번만 다시 보낸다', async () => {
  const { text } = await same(paper(), pushing([BUTTONS[0]!, BUTTONS[0]!], writeNote('문 색을 바꿈')), world([NOTE, SENT]));
  expect(text).toContain('change_note');
  await same(paper(), pushing([BUTTONS[0]!], writeNote('문 색을 바꿈')), world(NOTE));
  await same(paper(), pushing([BUTTONS[0]!], () => { el('#erpChannelPushResendModal').dispatchEvent(new Event('hidden.bs.modal')); }), world(NOTE));
  await same(paper(), pushing([BUTTONS[0]!], writeNote('문 색을 바꿈')), world(SENT, {}, SENT_BEFORE));
});

// 저장 요청은 누른 그 자리가 아니라 조금 뒤에 나가므로, 누른 자리에서는 알림 글과 단추만 견준다.
const saving = then(async (desk) => {
  press(BUTTONS[0]!);
  const pressed = document.createElement('p');
  pressed.textContent = `누름: ${el('#erp-status-text').textContent} ${el(BUTTONS[0]!).outerHTML}`;
  document.body.append(pressed);
  await desk.settle(); desk.shot('답');
  await desk.settle(3100);
});

it('저장하지 않은 것이 있으면 저장한 다음에 보낸다', async () => {
  for (const saved of [{ success: true, mutation_version: 5 }, { success: false, error: '저장 안 됨' }]) {
    const page = { fomsErpAutosave: { isDirty: () => true } };
    const { text } = await same(paper(), saving, world(SENT, { page, answers: { '/structured': [answer(), saved] } }));
    expect(text).toContain('누름: 저장 중...');
    expect(text.includes('push-manual')).toBe(saved.success);
  }
  await same(paper({ id: 0, draft: true }), saving, world(SENT));
  await same(paper({ id: 7, draft: true }), saving, world(SENT));
});

it('저장한 것으로 보고 이어 보낼 때도 저장된 주문이어야 한다', async () => {
  const again = (html: string, hide = false) => same(html, then(async (desk) => {
    if (hide) el('#erp-conversion-text').remove();
    const run = Reflect.get(window, 'erpRunChannelPush') as (...given: unknown[]) => Promise<unknown>;
    for (const state of [{}, { changeNote: '문 색' }, { resendRecoveryUsed: true }]) {
      void run(el('#erp-channeltalk-push-btn'), 'measurement', state).then((sent) => { asked.push(['돌려줌', sent]); });
      await desk.settle(3100);
      await writeNote('문 색을 바꿈')(desk);
      await desk.settle(3100);
    }
  }), world(SENT));
  await again(paper());
  await again(paper({ id: 0, draft: true }));
  await again(paper(), true);
});

it('휴대폰에서는 어디로 보낼지 먼저 고른다', async () => {
  const pick = (choose: () => void) => pushing(['#erp-channeltalk-push-picker-btn'], async (desk) => { choose(); await desk.settle(); desk.shot('고름'); });
  await same(paper(), pick(() => press('[data-erp-push-kind="drawing"]')), world(SENT));
  await same(paper(), pick(() => { el('#erpChannelPushPickerModal').dispatchEvent(new Event('hidden.bs.modal')); }), world(SENT));
});

it('본문을 새것으로 바꾸면 새 주문서를 한 번만 묶는다', async () => {
  const { shots } = await same(paper(), then(async (desk) => {
    press(row(1));
    await desk.swap(paper({ id: 8 })); desk.shot('새 본문');
    press('#erp-gen-text-btn'); press('#erp-channeltalk-push-btn'); await desk.settle(); desk.shot('보냄');
    press(row(2)); desk.shot('일정');
    tick('#erp-factory2', true);
    await desk.settle(30000); desk.shot('30초');
    await desk.swap('<p>다른 화면</p>'); await desk.settle(60000); desk.shot('떠남');
    await desk.swap(paper()); await desk.settle(31000);
  }), world(SENT, { answers: { '/measurement/summary': DAYS } }));
  expect(last(shots)?.html).toContain('홍길동');
});

it('떠 있는 실측 창은 본문을 바꿔도 남아서 닫힌다', async () => {
  await same(paper(), then(async (desk) => {
    press(row(1));
    const open = el('#erp-measurement-day-modal');
    const waiting = desk.swap(paper({ id: 8 }));
    document.body.append(open);
    await waiting;
    desk.shot('남음');
    press('.erp-measure-day-modal .btn-close'); desk.shot('닫음');
    press(row(1)); desk.shot('다시');
    document.body.dispatchEvent(key('Escape'));
  }), { answers: { '/structured': answer(), '/measurement/summary': DAYS } });
});

it('보내는 중에 다른 주문으로 갔다가 돌아온다', async () => {
  let finish: () => void = () => undefined;
  const slow = () => new Promise<void>((done) => { finish = done; });
  await same(paper(), then(async (desk) => {
    press(BUTTONS[0]!); await desk.settle();
    await desk.swap(paper({ id: 8 })); desk.shot('다른 주문');
    finish(); await desk.settle(); desk.shot('늦은 답');
    await desk.swap(paper()); await desk.settle(3100);
    press(BUTTONS[0]!); await desk.settle(); finish();
  }), world(slow));
});

it('품목이 둘인데 하나만 적었거나, 규격을 한 칸에 적었거나, 잔금이 없을 때의 보낼 글', async () => {
  const { text } = await same(paper(), then((desk) => {
    press('#erp-add-item-btn'); press('#erp-gen-text-btn'); desk.shot('둘째는 빈 줄');
    document.querySelectorAll('.erp-item-row')[1]?.querySelectorAll('input, select, textarea').forEach((cell) => { (cell as HTMLInputElement).value = ''; });
    press('#erp-gen-text-btn'); desk.shot('둘째를 모두 지움');
    put('#erp-cash-receipt', '010-0000-0000'); put('#erp-deposit-amount', '1000000'); press('#erp-gen-text-btn'); desk.shot('잔금 없음');
    put('#erp-deposit-amount', '900000'); press('#erp-gen-text-btn');
  }), LOADED);
  expect(text).toContain('1.\\n제품명 : 붙박이장');
  const { shots } = await same(paper(), then(() => {
    el<HTMLElement>('.erp-item-row').insertAdjacentHTML('beforeend', '<input data-erp="spec" value="3자 반">');
    press('#erp-gen-text-btn');
  }), LOADED);
  expect(JSON.stringify(last(shots)?.cells)).toContain('규 격 : 3자 반');
});

it('화면이 두 번 그려진 다음에 주문을 받는다', async () => {
  const { shots } = await same(paper(), async (desk) => {
    for (const ms of [0, 10, 10, 10, 10, 10]) { await desk.settle(ms); desk.shot(`${ms}`); }
    desk.ready();
  }, LOADED);
  const at = shots.map((shot) => JSON.stringify(shot.asked).includes('/structured'));
  expect(at.slice(1, 7)).toEqual([false, false, false, false, true, true]);
});

it('붙이다가 멈춰도 3초 뒤에는 주문서를 보여 준다', async () => {
  const page = { ErpDateMulti: { attach: () => { throw new Error('달력 고장'); } } };
  const { shots } = await same(paper(), async (desk) => {
    try { desk.ready(); } catch (error) { asked.push(['터짐', String(error)]); }
    for (const ms of [2900, 200]) { await desk.settle(ms); desk.shot(`${ms}`); }
  }, { ...LOADED, page, loading: true });
  expect(shots.slice(1, 3).map((shot) => shot.html.includes('data-erp-ready="1"'))).toEqual([false, true]);
});

it('첨부를 받으면 품목 줄에도 사진을 넣는다', async () => {
  const attachments = [{ id: 5, category: 'measurement', filename: '실측.png', file_type: 'image', view_url: '/가짜/5', item_index: 0 }];
  const { shots } = await same(paper(), opened, { answers: { ...LOADED.answers, '/attachments': { success: true, attachments } } });
  expect(last(shots)?.html).toContain('실측.png');
  const late = () => new Promise((done) => { setTimeout(() => done({ success: true, attachments }), 2000); });
  const slow = await same(paper(), async (desk) => { await opened(desk); await desk.settle(2500); }, { answers: { ...LOADED.answers, '/attachments': late } });
  expect(last(slow.shots)?.html).toContain('실측.png');
});

it('새 주문 탭으로 돌아오면 고른 파일은 비우고 고른 단계는 둔다', async () => {
  for (const stage of ['MEASURE', 'HAPPYCALL', 'RECEIVED', '']) {
    await same(paper({ id: 0, draft: true }), then(async (desk) => {
      say('#erp-orderer-select', '라홈');
      say('#erp-workflow-stage', stage);
      Object.defineProperty(el('#erp-attachments-input'), 'value', { configurable: true, get: () => '도면.png', set: (next: string) => { asked.push(['파일 칸', next]); } });
      tell('#erp-order-tab', 'shown.bs.tab');
      await desk.settle();
    }));
  }
});

it('여러 줄 칸은 처음부터 글 길이에 맞춘다', async () => {
  const { shots } = await same(paper({ id: 0, draft: true }).replace('id="erp-free-input"', 'id="erp-free-input" class="erp-autosize-textarea"'), opened);
  expect(last(shots)?.html).toContain('data-erp-autosize-bound="1"');
});

it('글 조각을 다루는 일은 옛것과 같은 답을 준다', async () => {
  const parts = await import('../../../frontend/order_edit/shared/message-parts');
  const names = ['erpHasConversionTextValue', 'erpSliceConversionTextForChannelPush', 'erpFormatConversionDateToKorean'] as const;
  const old = oldParts([...names, 'erpAppendConversionFreeInputBlock', 'erpAppendConversionTextLine']);
  const texts = [null, undefined, '', '  ', '\n', '★★', '★★\n실측일 : 3월 1일\n시   간 : 09:00', '실측일: 1\n시 간 : 오전\n시간 : 오후\n고객명 : 홍길동',
    ' ★★ \n\n고객명 : 홍길동\n주소 특이사항 : 뒷문\n시공시간 : 09:00', '2026-03-10', '2026-03-10,, 미정', ',', '첫 줄\r\n\r\n 둘째 줄 \r셋째', '배송비 30000\n\n사다리'];
  for (const text of texts) {
    for (const name of names) expect([name, text, parts[name](text)]).toEqual([name, text, old[name]?.(text)]);
    expect(parts.erpAppendConversionFreeInputBlock('앞\n', text)).toBe(old.erpAppendConversionFreeInputBlock?.('앞\n', text));
    expect(parts.erpAppendConversionTextLine('앞\n', '이름', text)).toBe(old.erpAppendConversionTextLine?.('앞\n', '이름', text));
  }
});

it('저장된 주문을 열면 발주사에 맞춰 규격 셈을 다시 한다', async () => {
  const page = { ErpSpecCalc: { refreshForOrderer: () => { asked.push(['규격 셈 다시']); } } };
  const { text } = await same(paper({ tab: '' }), opened, { page });
  expect(text).toContain('규격 셈 다시');
});

it('지방주문을 끄면 시공 방법을 지우고 상차일 칸을 숨긴다', async () => {
  const html = paper({ more: '<div id="erp-partner-load-date-field"></div>' });
  const { shots } = await same(html, then((desk) => {
    tick('#erp-regional-order', true);
    put('#erp-regional-construction-type', '협력사 시공', 'change'); desk.shot('협력사');
    put('#erp-regional-construction-type', '하우드 시공', 'change'); desk.shot('하우드');
    put('#erp-regional-construction-type', '협력사 시공', 'change');
    tick('#erp-regional-order', false); desk.shot('끔');
  }), LOADED);
  const kinds = shots.map(({ cells }) => cells.find(([id]: unknown[]) => id === 'erp-regional-construction-type')?.[1]);
  expect(kinds.slice(-3)).toEqual(['하우드 시공', '', '']);
});

it('전화번호와 미리 그려진 품목의 값은 적는 대로 꼴을 맞춘다', async () => {
  const items = '<div class="erp-item-row"><input data-erp="price" id="price"></div>';
  const { shots } = await same(paper({ id: 0, draft: true, items }), then((desk) => {
    put('#erp-customer-phone', '01000000000'); desk.shot('전화');
    put('#price', '1200000'); tell('#price', 'blur');
  }));
  expect(JSON.stringify(last(shots)?.cells)).toContain('010-0000-0000');
});

it('품목을 더하면 첨부 칸도 다시 그린다', async () => {
  await same(paper({ more: '<div id="erp-attachments-gallery"></div>' }), then((desk) => {
    el<HTMLElement>('#erp-attachments-gallery').innerHTML = '옛 그림';
    press('#erp-add-item-btn'); desk.shot('더함');
  }), LOADED);
});

it('AS 를 전에 보냈어도 이 자리에서는 바뀐 내용을 묻지 않는다', async () => {
  const before = { channeltalk_push_as: { pushed: true } };
  const page = { fomsConfirmAndSendAsPush: async () => { asked.push(['AS 확인']); return SENT; } };
  const { text } = await same(paper(), pushing([BUTTONS[3]!]), world(SENT, { page }, before));
  expect(text).toContain('AS 확인');
});

it('AS 접수 창을 묶는다', async () => {
  const modal = '<div id="asReceiveModal"><textarea id="as-receive-content"></textarea><button id="as-receive-submit-btn"></button></div><button id="as-open" data-erp-as-receive-open data-order-id="7">AS 접수</button>';
  await same(paper({ more: modal }), then(async (desk) => {
    press('#as-open'); await desk.settle(); desk.shot('열림');
    press('#as-receive-submit-btn'); await desk.settle(); desk.shot('빈 접수');
    put('#as-receive-content', '문이 뻑뻑함'); press('#as-receive-submit-btn'); await desk.settle();
  }), LOADED);
});

it('같은 화면을 두 번 묶으라고 해도 묻는 말과 듣는 일은 한 번이다', async () => {
  await same(paper(), then(async (desk) => {
    desk.ready(); await desk.settle(); asked.length = 0;
    tick('#erp-factory2', true);
    expect(asked.filter((given) => Array.isArray(given) && given[0] === '물음')).toHaveLength(1);
    el('#erp-measurement-date').addEventListener = (kind: string) => { asked.push(['또 들음', kind]); };
    tell('#erp-order-tab', 'shown.bs.tab');
    await desk.settle(); desk.shot('탭');
  }), LOADED);
});

/** 옛 화면은 이때 누르면 늘린 줄이 사라지기도 해서 새것만 본다. 값이 들어오면서 품목 줄을 다시 그리기 때문이다. */
it('값을 채우기 전에 누른 [항목 추가]도 남는다', async () => {
  const shots = await alone(paper(), (desk) => { desk.ready(); press('#erp-add-item-btn'); }, LOADED);
  expect(last(shots)?.html.match(/class="[^"]*erp-item-row(?=[\s"])/g)).toHaveLength(2);
});

it('번호가 생긴 새 주문도 탭으로 돌아오면 빈 접수 시각을 채운다', async () => {
  const page = { fomsErpAutosave: { isDirty: () => true } };
  const { shots } = await same(paper({ draft: true }), then(async (desk) => {
    for (const id of ['date', 'time']) say(`#erp-received-${id}`, '');
    tell('#erp-order-tab', 'shown.bs.tab');
    await desk.settle();
  }), { ...LOADED, page });
  expect(last(shots)?.cells.find(([id]: unknown[]) => id === 'erp-received-date')?.[1]).toBe('2026-03-05');
});
