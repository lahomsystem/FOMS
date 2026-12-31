/** 지사로 정산하는 분의 내역 창이 옛것과 같은지 견준다. 이름과 주소와 금액은 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { json } from '../support/server';
import type { Reply } from '../support/server';
import { need, settled } from '../support/screen';
import { DIALOG, PANEL, busy, expectSame, giveRows, openPerson, panelNow, plain, pressText, replies } from './detail-support';
import { bad, fixToday, good, openNew, openOld } from './support';
import type { Opened, Setup } from './support';

fixToday();

const API = '/api/installer-pay/branch';
const NAME = '한빛지사';
const RULE = { free_km: 80, base: 20000, step_km: 10, step_pay: 7000 };
const RECORD = { created_by: '이영희', created_at: '2026-11-20 10:20', reason: '길이 달랐음' };

const house = (order: number, extra: object = {}): object => ({
  day: '2026-11-05', order_id: order, customer_name: `손님 ${order}`, address: `나루시 지어낸로 ${order}`, km: 12.3, amount: 20000, base: 20000, step: 0,
  auto_amount: 20000, auto_km: 12.3, status: 'ok', mode: null, added: false, entry_id: null, record: null, ...extra,
});
const NO_KM = { km: null, amount: null, step: null, auto_amount: null, auto_km: null };
/** 줄마다 생김새가 다른 집들. */
const HOUSES = [
  house(61), house(62, { km: 79.96 }), house(63, { km: 85.6 }), house(64, { km: 96.3, step: 7000, amount: 27000 }),
  house(65, { km: 124.2, step: 28000, amount: 48000, day: '2026-11-08', cancelled: true }),
  house(66, { trashed: true, same_house: true, same_order: true, customer_name: '', address: null }),
  house(67, { ...NO_KM, status: 'no_distance', distance_reason: '주소를 찾지 못했습니다.' }), house(68, { ...NO_KM, status: 'no_distance' }),
  house(69, { ...NO_KM, status: 'before', day: '2026-11-28' }),
  house(70, { ...NO_KM, status: 'moved', mode: 'amt', entry_id: 501, record: RECORD }),
  house(71, { mode: 'km', km: 90, amount: 27000, step: 7000, entry_id: 502, record: RECORD }),
  house(72, { mode: 'amt', amount: 55000, entry_id: 503, record: { ...RECORD, reason: '' } }),
  house(73, { mode: 'off', amount: 0, entry_id: 504, record: RECORD }),
  house(74, { mode: 'amt', amount: 33000, added: true, auto_amount: null, auto_km: null, entry_id: 505, record: RECORD }),
];

const branchOf = (extra: object = {}): object => ({
  origin_state: 'ok', origin_address: '꾸민시 거점로 1', rule: RULE, measures: HOUSES, measure_total: 290000, measure_count: 10,
  monthly: { day: '2026-11-30', amount: 500000, auto_amount: 500000, entry_id: null, record: null, reason: '처음 정한 금액' }, monthly_total: 500000,
  notes: ['직접 넣은 줄에 실측비로 보이는 금액이 있습니다.'], install_total: 300000,
  after_tax: { construction: 1199000, extras: 0, freight: 66000, adjustment: 0 }, ...extra,
});
const branchPerson = (branch: object = {}, person: object = {}): object => plain(NAME, {
  construction: 1090000, extras: 0, freight: 60000, total: 1150000, pay: 1265000, pay_after_advance: 1265000, tax: { vat: 115000 }, branch: branchOf(branch), ...person,
});

interface Shown { branch?: object; person?: object; month?: object; search?: string; more?: Setup['replies'] }
const setup = ({ branch, person, month, search, more }: Shown = {}) => (): Setup => ({
  isAdmin: true, search, replies: replies({ people: [branchPerson(branch, person)], ...month }, more),
});

/** 지사의 창을 열어 일을 시키고, 창과 화면과 보낸 요청이 모두 같은지 견준다. */
async function same(shown: Shown, act: (opened: Opened) => Promise<unknown> | void = () => undefined): Promise<string> {
  const { seen } = await expectSame(setup(shown), async (opened) => {
    await openPerson(opened, NAME);
    const answer = await act(opened);
    return [panelNow(opened), need(opened.root, DIALOG).outerHTML, answer];
  });
  return JSON.stringify(seen);
}

const EMPTY = { origin_state: 'empty', measures: [house(61, { ...NO_KM, status: 'no_origin' })], measure_total: 0, measure_count: 0 };

describe('내역 창', () => {
  it('갖가지 실측 줄과 합계표', async () => {
    const seen = await same({});
    for (const text of ['실측 10건', '80.0km · 80km 미만', '85.6km · 80km 이상, 기본 금액', '96.3km · 80km 이상, 기본 + 7,000', '124.2km', '취소된 주문', '휴지통 주문',
      '같은 날 같은 집', '거리 확인 필요', '실측 예정', '실측일이나 담당자가 바뀜', '직접 고침', '직접 더한 실측', '금액을 직접 넣었습니다', '주지 않기로 했습니다',
      '거리 지금 재기', '운영비용', '1,265,000', '제품 · 거리']) expect(seen).toContain(text);
  });
  it.each<[string, Shown, string]>([
    ['거점 주소가 빈 달', { branch: EMPTY }, '거점 주소 넣기'],
    ['거점의 위치를 못 찾은 달', { branch: { ...EMPTY, origin_state: 'unlocated' } }, '거점 주소 고치기'],
    ['실측이 없는 달', { branch: { measures: [], notes: [] } }, '실측한 집이 없습니다'],
    ['요금 없이 운영비용만', { branch: { rule: null, origin_state: '', measures: [], notes: [] } }, '정한 금액 그대로'],
    ['운영비용을 정하지 않음', { branch: { monthly: null, monthly_total: 0 } }, '아직 정하지 않았습니다'],
    ['이 달만 고친 운영비용', { branch: { monthly: { amount: 0, entry_id: 601, record: RECORD } } }, '이 달만 고침'],
    ['지난달 조정이 있는 달', { person: { adjustment: 20000 }, branch: { after_tax: { construction: 1, extras: 2, freight: 3, adjustment: 22000 } } }, '지난달 조정'],
    ['세후를 나누지 않는 지급 방식', { person: { tax_type: 'NONE', pay: null }, branch: { after_tax: null } }, '세후'],
    ['시공이 하나도 없는 달', { person: { days: [] } }, '시공 · AS 0건'],
  ])('%s', async (_name, shown, text) => { expect(await same(shown)).toContain(text); });
  it('마감한 달은 고칠 수 없다', async () => {
    const seen = await same({ month: { closed: true }, branch: EMPTY });
    for (const text of ['거점 주소 넣기', '+ 실측 더하기', 's-ipp-amtlink']) expect(seen).not.toContain(text);
    await same({ month: { closed: true }, branch: { monthly: null } });
  });
  it('날을 고르면 그날 실측만 보이고 합계는 감춘다', async () => {
    const seen = await same({ search: '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-08' });
    expect(seen).toContain('실측 1건');
    for (const text of ['s-ipb-total', 's-ipb-sum', '+ 실측 더하기']) expect(seen).not.toContain(text);
  });
  it('지사가 아닌 분의 창은 그대로다', async () => {
    const { seen } = await expectSame(() => ({ isAdmin: true, replies: replies({ people: [busy()] }) }), async (opened) => {
      await openPerson(opened);
      return panelNow(opened);
    });
    expect(seen).not.toContain('s-ipb-');
  });
  it('지난달 조정의 실측비와 운영비용', async () => {
    const line = (kind: string): object => ({ source_month: '2026-10', kind, day: '2026-10-07', order_id: 61, before: 0, after: 20000, amount: 20000 });
    const seen = await same({ person: { adjustments: [line('measure'), line('monthly')], adjustment: 40000 } });
    expect(seen).toContain('<td>실측비</td>');
  });
});

it('보기 단추는 고른 묶음만 남기고, 다시 그려도 그대로다', async () => {
  const seen = await same({}, async (opened) => {
    const looks: unknown[] = [];
    for (const text of ['실측만', '시공 · AS만', '모두', '실측만']) {
      await pressText(opened.root, text);
      looks.push(Array.from(opened.root.querySelectorAll<HTMLElement>('[data-ipb-part]'), (part) => [part.getAttribute('data-ipb-part'), part.hidden]));
    }
    return looks;
  });
  expect(seen).toContain('["install",true]');
});

const box = (root: HTMLElement, selector: string) => need<HTMLInputElement>(root, `${DIALOG} ${selector}`);
function type(root: HTMLElement, selector: string, value: string): void {
  const input = box(root, selector);
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
function choose(root: HTMLElement, value: string): void {
  const input = box(root, `input[value="${value}"]`);
  for (const other of root.querySelectorAll<HTMLInputElement>(`input[name="${input.name}"]`)) other.checked = other === input;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}
async function openAmount({ root }: Opened, order: number | string): Promise<void> {
  need(root, order === 'monthly' ? '.is-fee .s-ipp-amtlink' : `[data-ipb-measure^="${order}|"] .s-ipp-amtlink`).click();
  await settled();
}
/** 창의 단추를 누르고 답이 올 때까지 기다린 뒤 창에 보이는 글을 준다. */
async function pressIn({ root }: Opened, name: 'dok' | 'dalt'): Promise<unknown> {
  const button = need<HTMLButtonElement>(root, `[data-settlement-ip-${name}]`);
  const before = [button.disabled, button.textContent];
  button.click();
  await settled();
  await settled();
  return [before, need(root, '[data-settlement-ip-dmsg]').textContent, need(root, '[data-settlement-ip-toast]').textContent, need(root, DIALOG).hidden];
}
const waited = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 350); });
const POSTS = {
  [`POST ${API}/measures`]: () => good({ entry: { id: 900 } }), [`POST ${API}/monthly`]: () => good({ entry: { id: 901 } }),
  [`GET ${API}/fee-preview`]: () => good({ rows: [{ km: 124.2, amount: 48000 }] }),
  ...Object.fromEntries([501, 502, 505, 601].map((id) => [`POST ${API}/entries/${id}/void`, () => good({})])),
};

describe('실측비 고치기', () => {
  it.each([61, 64, 67, 70, 71, 72, 73, 74])('%i번 줄의 창', async (order) => {
    expect(await same({ more: POSTS }, (opened) => openAmount(opened, order))).toContain('실측비 고치기');
  });
  it('거점 주소가 비었거나 요금이 없는 지사의 창', async () => {
    expect(await same({ branch: EMPTY, more: POSTS }, (opened) => openAmount(opened, 61))).toContain('거점 주소가 없어 비어 있습니다');
    await same({ branch: { ...EMPTY, rule: null }, more: POSTS }, (opened) => openAmount(opened, 61));
  });
  it.each<[string, string, string, string]>([
    ['거리', 'km', '.s-ip-in--text', '124.2'], ['틀린 거리', 'km', '.s-ip-in--text', '멀다'], ['빈 거리', 'km', '.s-ip-in--text', ''],
    ['금액', 'amt', '.s-ip-in--num', '55,000'], ['틀린 금액', 'amt', '.s-ip-in--num', '오만'], ['주지 않기', 'off', '', ''],
  ])('%s 저장', async (_name, mode, selector, value) => {
    const seen = await same({ more: POSTS }, async (opened) => {
      await openAmount(opened, 64);
      choose(opened.root, mode);
      if (selector) type(opened.root, selector, value);
      const blocked = need<HTMLButtonElement>(opened.root, '[data-settlement-ip-dok]').disabled;
      type(opened.root, 'textarea', ' 지사와 통화함 ');
      const said = await pressIn(opened, 'dok');
      await waited();   // 거리의 금액을 묻는 일이 다음 화면으로 넘어가지 않게 기다린다
      return [blocked, said];
    });
    expect(seen).toContain('[true,');
  });
  it('고친 줄을 다시 고치면 앞 기록의 번호를 함께 보낸다', () => same({ more: POSTS }, async (opened) => {
    const said: unknown[] = [];
    for (const order of [70, 71, 74]) {
      await openAmount(opened, order);
      choose(opened.root, 'off');
      said.push(await pressIn(opened, 'dok'));
    }
    return said;
  }).then((seen) => { expect(seen).toContain('실측비를 고쳤습니다.'); }));
  it('되돌리기와 더한 줄 지우기', () => same({ more: POSTS }, async (opened) => {
    const said: unknown[] = [];
    for (const order of [70, 71, 74]) {
      await openAmount(opened, order);
      said.push(await pressIn(opened, 'dalt'));
    }
    return said;
  }).then((seen) => { expect(seen).toContain('줄을 지웠습니다.'); }));
  it.each([409, 500])('서버가 %i 로 거절하면 까닭을 보인다', async (status) => {
    const seen = await same({ more: { ...POSTS, [`POST ${API}/measures`]: () => bad(status, '그사이 다른 분이 고쳤습니다.') } }, async (opened) => {
      await openAmount(opened, 64);
      type(opened.root, 'textarea', '통화함');
      return pressIn(opened, 'dok');
    });
    expect(seen).toContain('그사이 다른 분이 고쳤습니다.');
  });
  it('거리를 적으면 잠시 뒤 금액을 물어 보인다', async () => {
    const seen = await same({ more: POSTS }, async (opened) => {
      await openAmount(opened, 67);
      type(opened.root, '.s-ip-in--text', '124');
      type(opened.root, '.s-ip-in--text', '124.2');
      await waited();
      await settled();
    });
    expect(seen).toContain('이 거리면 실측비는 48,000원입니다.');
    await same({ more: { ...POSTS, [`GET ${API}/fee-preview`]: () => bad(400, '거리를 다시 봐 주세요.') } }, (opened) => openAmount(opened, 64));
  });
});

describe('실측 더하기', () => {
  it.each<[string, string, string, string]>([
    ['넣는다', '2026-11-12', ' #88 ', '실측을 더했습니다.'], ['날이 비었다', '', '88', '실측한 날을 골라 주세요.'],
    ['주문 번호가 아니다', '2026-11-12', '팔십팔', '주문 번호를 숫자로 적어 주세요.'], ['이미 있는 집이다', '2026-11-05', '061', '이미 실측 목록에 있는 집입니다.'],
  ])('%s', async (_name, day, order, text) => {
    const seen = await same({ more: POSTS }, async (opened) => {
      await pressText(opened.root, '+ 실측 더하기');
      const { root } = opened;
      const first = need(root, DIALOG).outerHTML;
      type(root, '.s-ip-in--date', day);
      type(root, '.s-ip-in--num', order);
      choose(root, 'off');
      type(root, 'textarea', '담당자가 본사로 적혀 있음');
      return [first, await pressIn(opened, 'dok')];
    });
    expect(seen).toContain(text);
  });
});

describe('운영비용 바꾸기', () => {
  it.each(['this', 'from_this', 'from_next'])('%s', async (scope) => {
    const seen = await same({ more: POSTS }, async (opened) => {
      await openAmount(opened, 'monthly');
      const first = need(opened.root, DIALOG).outerHTML;
      type(opened.root, '.s-ip-in--num', '600,000');
      choose(opened.root, scope);
      type(opened.root, 'textarea', '올리기로 함');
      return [first, await pressIn(opened, 'dok')];
    });
    expect(seen).toContain(scope === 'from_next' ? '2026년 12월부터 새 금액을 씁니다.' : '운영비용을 바꿨습니다.');
  });
  it('빈 금액은 막고, 이 달만 고친 것은 되돌린다', async () => {
    await same({ branch: { monthly: null }, more: POSTS }, async (opened) => {
      await openAmount(opened, 'monthly');
      type(opened.root, 'textarea', '까닭');
      return pressIn(opened, 'dok');
    });
    const seen = await same({ branch: { monthly: { amount: 1000, entry_id: 601, record: RECORD } }, more: POSTS }, async (opened) => {
      await openAmount(opened, 'monthly');
      return pressIn(opened, 'dalt');
    });
    expect(seen).toContain('정한 금액으로 되돌렸습니다.');
  });
});

describe('거리 지금 재기', () => {
  it.each<[string, Reply, string]>([
    ['모두 쟀다', () => good({ measured: { ok: [67, 68] } }), '2곳의 거리를 쟀습니다.'],
    ['일부만 쟀다', () => good({ measured: { ok: [67], later: [68], route_fail: [69] } }), '1곳을 재고 2곳은 재지 못했습니다.'],
    ['실패했다', () => json({ success: false, data: null, error: '지도에 연결하지 못했습니다.' }, 502), '지도에 연결하지 못했습니다.'],
  ])('%s', async (_name, reply, text) => {
    const seen = await same({ more: { [`POST ${API}/distances`]: reply } }, async (opened) => {
      await pressText(opened.root, '거리 지금 재기');
      await settled();
      return need(opened.root, '[data-settlement-ip-toast]').textContent;
    });
    expect(seen).toContain(text);
  });
});

it.each(['거점 주소 넣기', '거점 · 요금 기준'])('%s 단추는 창을 닫고 설정을 연다', async (text) => {
  giveRows();
  for (const open of [openOld, openNew]) {
    const opened = await open(setup({ branch: EMPTY })());
    await openPerson(opened, NAME);
    await pressText(opened.root, text);
    expect([need(opened.root, PANEL).getAttribute('aria-hidden'), opened.root.classList.contains('is-ip-settings')]).toEqual(['true', true]);
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  }
});
