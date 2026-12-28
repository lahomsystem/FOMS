import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { needed } from '../../../frontend/order_detail/panel/needed';
import { asked, Reply, same, type Server, settle } from './d3b-both';

const ID = 7;
const PAYLOAD = `/api/orders/${ID}/detail-payload`;
const FILES = `/api/orders/${ID}/attachments`;
const BOX = `<div id="order-detail-content-${ID}"></div>`;

interface Me { team?: string; name?: string; role?: string; edit?: boolean }
const screen = ({ team = 'SALES', name = '홍길동', role = 'STAFF', edit = true }: Me = {}): string =>
  `<div class="erp-dashboard" data-can-edit-erp="${edit}" data-user-team="${team}" data-user-name="${name}" data-user-role="${role}"></div>${BOX}`;

const payload = (sd: unknown, attachments: unknown = []) => ({ success: true, structured_data: sd, attachments });
const later = (sd: unknown) => ({ success: true, structured_data: sd });
const show = (sd: unknown, me?: Me, server: Server = {}) =>
  same(screen(me), (page) => page.call('loadOrderDetail', ID), { server: { [PAYLOAD]: payload(sd), ...server } });

const photo = (id: number, item: number | null, more = {}) => ({
  id, item_index: item, filename: `사진 <${id}>.jpg`, file_type: 'image', category: 'measurement', view_url: `/files/${id}`, download_url: `/files/${id}?down`, ...more,
});
const FULL = {
  parties: { customer: { name: '김철수 <b>', phone: '010-0000-0000' }, orderer: { name: '가나다 가구' }, manager: { name: '홍길동' } },
  site: { address_main: '서울시', address_detail: '101호' },
  schedule: { measurement: { date: '2026-01-02', time: '10:00' }, construction: { date: '2026-02-03', time: '14:00' } },
  notes: { phone_note: ' 오전만 ', address_note: '', measurement_note: '<급함>' },
  items: [
    { product_name: '붙박이장', spec_width: 2400, spec_depth: 600, spec_height: 2300, price: 1200000, internal: '흰색', color: '회색', option_detail: '서랍', handle: '매립', misc: '안방', extra_input: '첫 줄\n둘째 줄' },
    { name: '신발장', spec: ' 1200 x 350*2300 ', price: '협의', options: '거울' },
  ],
};

beforeEach(() => { vi.stubGlobal('innerWidth', 1400); });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('상세 내용 받기', () => {
  it('받는 동안 글을 보이고 한 번 받은 것은 다시 받지 않는다', async () => {
    const end = await same(screen(), async (page, shot) => {
      const going = page.call('loadOrderDetail', ID);
      shot();
      await going;
      shot();
      await page.call('loadOrderDetail', ID);
      page.swap(screen());
      const again = page.call('loadOrderDetail', ID);
      shot();
      await again;
    }, { server: { [PAYLOAD]: payload(FULL, [photo(1, 0)]) } });
    expect(end.shots[0]?.html).toContain('로딩 중...');
    expect(end.shots[2]?.html).not.toContain('로딩 중...');
    expect(asked(end)).toEqual([PAYLOAD]);
    expect(end.html).toContain('붙박이장');
  });

  it('실패한 답과 JSON 이 아닌 답은 안내로 바꾸고 다음에 다시 받는다', async () => {
    const bad = [new Reply('<html>', 200, 'text/html'), new Reply('{}', 500), new Reply('{깨짐'), { success: false }, null];
    for (const given of bad) {
      const end = await same(screen(), async (page, shot) => {
        await page.call('loadOrderDetail', ID);
        shot();
        await page.call('loadOrderDetail', ID);
      }, { server: { [PAYLOAD]: (times: number) => (times === 1 ? given : payload(FULL)) } });
      expect(end.shots[0]?.html).toContain('상세 정보를 불러올 수 없습니다');
      expect(asked(end)).toEqual([PAYLOAD, PAYLOAD]);
    }
  });

  it('서버에 닿지 못하거나 그리다 넘어지면 로드 실패로 보인다', async () => {
    const lost = await same(screen(), (page) => page.call('loadOrderDetail', ID), { server: { [PAYLOAD]: new Error('끊김 <1>') } });
    expect(lost.html).toContain('로드 실패: 끊김 &lt;1&gt;');
    expect((await show({ workflow: { stage: 'DRAWING' }, drawing_assignees: [null] })).html).toContain('로드 실패');
  });

  it('펼칠 자리가 없으면 아무것도 하지 않는다', async () => {
    const end = await same(screen(), (page) => page.call('loadOrderDetail', 99));
    expect(asked(end)).toEqual([]);
  });

  it('있어야 할 것이 없으면 이름을 알리며 멈춘다', () => {
    for (const none of [null, undefined]) expect(() => needed(none, '도우미')).toThrow('도우미 is not defined');
    expect(needed(0, '수')).toBe(0);
  });

  it('JSON 이 아니면 대신 쓸 값을 준다', async () => {
    const end = await same(screen(), async (page) => {
      document.body.append(JSON.stringify([
        await page.call('safeJsonFetch', '/a', { 대신: 1 }), await page.call('safeJsonFetch', '/b', '대신'), await page.call('safeJsonFetch', '/c', null),
      ]));
    }, { server: { '/a': new Reply('x', 404), '/b': new Reply('{', 200), '/c': { 값: 3 } } });
    expect(end.html).toContain('[{"대신":1},"대신",{"값":3}]');
  });
});

let waiting: Promise<unknown> = Promise.resolve();

describe('늦게 오는 첨부', () => {
  it('자리를 먼저 보이고 첨부가 오면 채운다', async () => {
    const end = await same(screen(), async (page, shot) => {
      let send: (value: unknown) => void = () => undefined;
      waiting = new Promise((resolve) => { send = resolve; });
      const going = page.call('loadOrderDetail', ID);
      for (let i = 0; i < 5; i += 1) await nextTurn();
      shot();
      await page.call('loadOrderDetail', ID);
      send({ success: true, attachments: [photo(1, 0), photo(2, 1), photo(3, null)] });
      await going;
    }, { server: { [PAYLOAD]: later(FULL), [FILES]: () => waiting } });
    expect(end.shots[0]?.html).toContain('불러오는 중…');
    expect(end.shots[0]?.files).toEqual({ [ID]: [] });
    expect(end.shots[0]?.filesKept).toEqual([]);
    expect(end.html).toContain('3개');
    expect(asked(end)).toEqual([PAYLOAD, FILES]);
  });

  it('첨부만 못 받았으면 다시 펼칠 때 첨부만 다시 받는다', async () => {
    const end = await same(screen(), async (page, shot) => {
      await page.call('loadOrderDetail', ID);
      shot();
      const again = page.call('loadOrderDetail', ID);
      shot();
      await again;
    }, { server: { [PAYLOAD]: later(FULL), [FILES]: (times: number) => (times === 1 ? new Error('끊김') : [photo(1, 1)]) } });
    expect(end.shots[0]?.html).toContain('첨부를 불러오지 못했습니다');
    expect(end.shots[0]?.html).toContain('data-attach-error');
    expect(end.shots[1]?.html).not.toContain('data-attach-error');
    expect(end.html).toContain('data-loaded="1"');
    expect(end.html).toContain('1개');
    expect(end.groups[0]).toEqual({ [ID]: [[], [photo(1, 1)]] });
    expect(asked(end)).toEqual([PAYLOAD, FILES, FILES]);
  });

  it('첨부를 받는 동안 다른 화면으로 갔다가 돌아와도 새 화면이 채워진다', async () => {
    const end = await same(screen(), async (page) => {
      let send: (value: unknown) => void = () => undefined;
      waiting = new Promise((resolve) => { send = resolve; });
      const first = page.call('loadOrderDetail', ID);
      for (let i = 0; i < 5; i += 1) await nextTurn();
      page.swap(screen());
      const second = page.call('loadOrderDetail', ID);
      for (let i = 0; i < 5; i += 1) await nextTurn();
      send([photo(1, 0)]);
      await Promise.all([first, second]);
    }, { server: { [PAYLOAD]: later(FULL), [FILES]: () => waiting } });
    expect(asked(end)).toEqual([PAYLOAD, FILES, FILES]);
    expect(end.html).toContain('1개');
  });

  it('잇달아 펼치면 먼저 보낸 첨부 요청이 늦게 와도 나중 것을 덮지 않는다', async () => {
    const end = await same(screen(), async (page) => {
      let send: (value: unknown) => void = () => undefined;
      waiting = new Promise((resolve) => { send = resolve; });
      const both = [page.call('loadOrderDetail', ID), page.call('loadOrderDetail', ID)];
      await settle();
      send([photo(1, 0)]);
      await Promise.all(both);
    }, { server: { [PAYLOAD]: later(FULL), [FILES]: (times: number) => (times === 1 ? waiting : [photo(2, 0), photo(3, 1)]) } });
    expect(asked(end).filter((url) => url === FILES)).toHaveLength(2);
    expect(end.html).toContain('2개');
  });

  it('함께 온 첨부는 꼴이 달라도 읽는다', async () => {
    const forms: [unknown, string][] = [
      [null, '0개'], [[], '0개'], [[photo(1, 0), photo(2, 0, { file_type: 'file', filename: '견적.pdf' }), photo(3, 1, { file_type: 'video' })], '3개'],
      [{ success: true, attachments: [photo(1, 1)] }, '1개'], [{ success: false, message: '막힘' }, '0개'],
    ];
    for (const [attachments, count] of forms) {
      const end = await same(screen(), (page) => page.call('loadOrderDetail', ID), { server: { [PAYLOAD]: payload(FULL, attachments) } });
      expect(end.html).toContain(count);
      expect(end.filesKept).toEqual([String(ID)]);
    }
  });
});

describe('카드', () => {
  it('손님 정보와 일정을 넓은 화면과 휴대폰에서 옛것과 같게 보인다', async () => {
    for (const width of [1400, 993, 992, 390]) {
      vi.stubGlobal('innerWidth', width);
      const { html } = await show(FULL);
      expect(html.includes('기본 정보')).toBe(width > 992);
      expect(html).toContain('오전만');
    }
  });

  it('주소는 있는 것만 잇는다', async () => {
    const sites = [{ address_full: '한 줄 주소', address_main: '큰' }, { address_main: '큰' }, { address_detail: '상세' }, {}, null, undefined];
    for (const site of sites) await show({ site, parties: {} });
    expect((await show(FULL)).html).toContain('서울시 101호');
  });

  it('제품이 없거나 하나거나 여럿일 때', async () => {
    expect((await show({})).html).toContain('제품 항목 없음');
    expect((await show({ items: [FULL.items[0]] })).html).toContain('항목 1');
    const { cells } = await show(FULL);
    const values = cells.map((one) => one[1]);
    expect(values).toContain('1,200,000');
    expect(values).toContain('350');
    expect(values).toContain('첫 줄\n둘째 줄');
  });

  it('목록 도우미가 없으면 카드를 쌓는다', async () => {
    const end = await same(screen(), (page) => {
      Reflect.deleteProperty(window, 'FomsOrderItemsMD');
      return page.call('loadOrderDetail', ID);
    }, { server: { [PAYLOAD]: payload(FULL) } });
    expect(end.html).toContain('항목 2');
  });

  it('규격과 가격의 여러 꼴', async () => {
    const items = [
      { spec: '100×200' }, { spec: '100X200x300x400' }, { spec: 500 }, { spec_width: ' 10 ', spec: '1x2x3' }, { spec_width: 0, spec_height: '7' },
      { price: 0 }, { price: '' }, { price: null }, { price: '1500' }, { price: '1,500' }, { extra_input: null, options: ' 옵 ', option_detail: '' }, { options: '옵', option_detail: '상세' }, { name: '"따옴표"' },
    ];
    for (const item of items) await show({ items: [item] });
    await show({ items });
    expect((await show({ items: [{ spec: '100×200' }] })).cells.map((one) => one[1])).toEqual(expect.arrayContaining(['100', '200']));
  });

  it('금액은 저장된 꼴이 달라도 같게 셈한다', async () => {
    const items = [{ price: 1000 }, { price: '2,000원' }];
    const amounts = [
      {}, { payment: { deposit: '500' } }, { payments: { deposit: { amount: 700 } } }, { payments: { deposit: { raw: '8백 800' } } }, { totals: { deposit_amount: 900.6 } },
      { payment: { discount: 100, free_input: '배송비: 30,000\r\n설치 2000\n없음' } }, { payment: { discount: 999999 } }, { totals: { discount_amount: 50, free_input_amount: 60 } },
      { payments: { free_input: { value: '사다리: 70' } } }, { payments: { free_input: { raw: '2층 사다리：80' } } },
      { totals: { items_total: 5000, shipping_price: 4000, final_amount: 3000 } }, { totals: { balance_amount: 2500 } }, { payment: { deposit: -5 } }, { payment: { deposit: { amount: null } } },
      { payment: { deposit: Number.MAX_VALUE } }, { payment: { deposit: true } },
    ];
    for (const amount of amounts) await show({ items, ...amount });
    await show({ items: [{ price: 0 }] });
    const { html, cells } = await show({ items, payment: { deposit: '500', discount: 100 } });
    expect(html).toContain('2,900원');
    expect(html).toContain('2,400원');
    expect(cells.map((one) => one[1])).toContain('500원');
  });
});

describe('도면 카드', () => {
  const people: Me[] = [
    { team: 'SALES' }, { team: 'DRAWING', name: '김철수' }, { team: 'CS', name: '홍길동' }, { team: 'CS', name: '이영희' }, { team: 'CS', name: '이영희', role: 'ADMIN' },
    { team: 'SALES', edit: false }, { team: 'DRAWING', name: '김철수', edit: false }, { team: 'CS', name: '이영희', edit: false }, { team: 'CS', name: '이영희', role: 'ADMIN', edit: false },
  ];
  const drawing = (more: object) => ({ ...FULL, workflow: { stage: 'DRAWING' }, ...more });

  it('도면 단계의 단추는 보는 사람마다 옛것과 같다', async () => {
    const shown: boolean[] = [];
    for (const me of people) shown.push((await show(drawing({ drawing_assignees: [{ id: 1, name: '이영희' }] }), me)).html.includes('담당자 지정'));
    expect(shown).toEqual([true, true, true, false, true, false, true, false, true]);
  });

  it('컨펌이 끝난 도면의 수정 요청 단추도 보는 사람마다 같다', async () => {
    const shown: boolean[] = [];
    for (const me of people) shown.push((await show({ ...FULL, workflow: { stage: 'CONFIRM' }, drawing_status: 'CONFIRMED' }, me)).html.includes('openRevisionRequestModal'));
    expect(shown).toEqual([true, false, true, false, true, false, false, false, false]);
    expect((await show({ workflow: { stage: 'CONFIRM' }, drawing_status: 'RETURNED' })).html).not.toContain('도면 완료');
  });

  it('담당자는 이름, 사람 수, 미지정 차례로 보인다', async () => {
    const forms = [
      {}, { drawing_assignees: [] }, { drawing_assignees: [{ id: 1 }] }, { drawing_assignees: [{ name: '홍길동' }, { name: '이<영>희' }] }, { drawing_assignees: '글' },
      { assignments: { drawing_assignee_user_ids: [1, '2', 'x'] } }, { drawing_assignees: [{ id: 1 }], assignments: { drawing_assignee_user_ids: [1] } }, { assignments: { drawing_assignee_user_ids: '1' } },
    ];
    for (const status of ['', 'PENDING', 'TRANSFERRED', 'RETURNED', 'CONFIRMED', '모름']) {
      for (const form of forms) await show(drawing({ ...form, drawing_status: status }));
    }
    expect((await show(drawing(forms[5] ?? {}))).html).toContain('2명 지정');
    expect((await show(drawing({}))).html).toContain('도면 담당자를 먼저 지정해야 합니다.');
  });

  it('마지막 일과 남은 수정 요청 수를 보인다', async () => {
    const ask = (checked?: boolean) => ({ action: 'REQUEST_REVISION', by_user_name: '홍<길>동', at: '2026-01-01', review_check: checked === undefined ? undefined : { checked } });
    const histories = [
      [], '글', [null], [ask()], [ask(true)], [ask(false), ask(true), null, ask()], [{ action: 'TRANSFER', transferred_at: '2026-01-02', at: '2026-01-01' }],
      [{ action: 'CANCEL_TRANSFER' }], [{ action: 'REVISION_CANCELLED' }], [{ action: 'CONFIRM_RECEIPT' }], [{ action: 'ERP_ORDER_CHANGED' }], [{ action: 'ETC' }],
      [{ action: 'TRANSFER', by_user_name: '김철수' }, { action: 'CANCEL_TRANSFER', by_user_name: '이영희' }],
    ];
    for (const history of histories) await show(drawing({ drawing_transfer_history: history }));
    expect((await show(drawing({ drawing_transfer_history: histories[5] }))).html).toContain('미완료 요청 2건');
  });

  it('담당자가 여럿이면 대표를 맨 앞에 두고 내 이름을 찾는다', async () => {
    const managers = [
      { name: '이영희, 홍길동' }, { name: '이영희/홍길동\n김철수' }, { name: '이영희', names: ['홍길동', '이영희'] }, { name: '이영희', names: ['홍길동'] }, { name: '이영희', names: '홍길동' },
      '홍길동', null, undefined, { name: '' }, { name: '', names: ['홍길동'] }, { name: '이영희, 김철수', names: ['이영희', '홍길동'] },
    ];
    const mine: boolean[] = [];
    for (const manager of managers) mine.push((await show(drawing({ parties: { manager } }), { team: 'CS' })).html.includes('담당자 지정'));
    expect(mine).toEqual([true, true, true, false, false, true, false, false, false, false, false]);
  });
});
