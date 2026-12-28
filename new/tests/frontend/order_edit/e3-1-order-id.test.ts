/** 주문 번호와 초안이 옛 스크립트와 똑같이 도는지 견준다. */
import { beforeEach, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { asked, loadNew, loadOld, clean, same, answer, reset, type Step } from './old-shared';

beforeEach(reset);

const CONFIG = (attrs: string) => `<div class="card" data-order-id="31" data-erp-order-id="31" data-erp-order-enabled="true"><div id="erp-order-config" ${attrs}></div></div>`;
const DRAFT = `${CONFIG('data-order-id="0" data-erp-order-enabled="true" data-erp-order-draft-mode="true"')}
  <div id="erp-draft-banner" style="display: none"></div><b id="erp-draft-order-id"></b><a id="erp-draft-edit-link" style="display: none"></a>
  <input id="erp-attachments-input" value="고른 파일"><p id="erp-status-text"></p>`;

it('화면에 적힌 주문 번호와 초안 여부를 읽는다', async () => {
  const screens = [
    CONFIG('data-order-id="52" data-erp-order-enabled="false" data-use-direct-upload="true" data-erp-order-draft-mode="true"'),
    CONFIG('data-erp-order-id="53" data-use-direct-upload="false" data-erp-order-draft-mode="false"'),
    CONFIG(''), '<div id="erp-order-config"></div>', '<i data-erp-order-enabled="true" data-order-id="8"></i>', '',
  ];
  const seen: unknown[] = [];
  for (const html of screens) {
    seen.push((await same(html, (api, page) => {
      Object.assign(page, { USE_DIRECT_UPLOAD: '그대로', __ERP_ORDER_DRAFT_MODE: true });
      const found = api.syncErpOrderGlobalsFromDom();
      return [found, api.erpResolveCurrentOrderId(), api.isErpOrderDraftMode(), api.getErpOrderConfigElement()?.outerHTML,
        page.ORDER_ID || 0, !!page.ERP_ORDER_ENABLED, page.USE_DIRECT_UPLOAD, page.__ERP_ORDER_DRAFT_MODE];
    })).result);
  }
  expect(seen[0]).toMatchObject([true, 52, true, {}, 52, false, true, true].map((one) => (typeof one === 'object' ? expect.any(String) : one)));
});

it('window 에 먼저 적힌 번호와 켜짐 표시로 시작한다', async () => {
  clean();
  Object.assign(window, { ORDER_ID: '12', ERP_ORDER_ENABLED: 'true' });
  const api = await loadNew();
  expect([api.ORDER_ID, api.ERP_ORDER_ENABLED]).toEqual([12, true]);
  clean();
  const empty = await loadNew();
  expect([empty.ORDER_ID, empty.ERP_ORDER_ENABLED]).toEqual([0, false]);
});

it('초안을 만드는 주소와 표를 준다', async () => {
  vi.spyOn(Date, 'now').mockReturnValue(1700000000000);
  vi.spyOn(Math, 'random').mockReturnValue(0.25);
  const twice: Step = (api, page) => [api.erpGetDraftEndpoint(), api.erpGetDraftRequestToken(), api.erpGetDraftRequestToken(), page.__ERP_DRAFT_REQUEST_TOKEN];
  let made = 0;
  vi.stubGlobal('crypto', { randomUUID: () => { made += 1; return '표'; } });
  expect((await same('', twice)).result).toEqual(['/api/orders/erp/draft', '표', '표', '표']);
  expect(made).toBe(2);
  vi.stubGlobal('crypto', undefined);
  expect((await same('', twice)).result).toEqual(['/api/orders/erp/draft', '1700000000000-25', '1700000000000-25', '1700000000000-25']);
  await same('', (api, page) => { page.__ERP_DRAFT_ENDPOINT = '/다른/주소'; return api.erpGetDraftEndpoint(); });
});

it('번호가 정해지면 안내 줄을 보이고 고른 파일을 비운다', async () => {
  for (const id of [77, '78', 0, null, '글']) {
    await same(DRAFT, (api) => { api.erpSetOrderId(id); return api.erpResolveCurrentOrderId(); });
    await same('', (api) => { api.erpSetOrderId(id); return api.erpResolveCurrentOrderId(); });
  }
  const { cells, html } = await same(DRAFT, (api) => api.erpSetOrderId(77));
  expect(cells).toEqual([['erp-attachments-input', '', false, false]]);
  expect(html).toContain('href="/edit/77"');
  await same(DRAFT, (api) => { api.erpSetOrderId(5); api.erpSetDraftBanner(0); });
});

it('처음 저장할 때 초안을 한 번만 만든다', async () => {
  vi.stubGlobal('crypto', { randomUUID: () => '표' });
  vi.stubGlobal('fetch', answer({ success: true, order_id: 91, mutation_version: 4 }));
  const listen = vi.spyOn(window, 'addEventListener');
  const { result, asked: sent } = await same(DRAFT, async (api, page) => {
    listen.mockClear();
    api.syncErpOrderGlobalsFromDom();
    const ids = [await api.erpEnsureDraftOrderId(), await api.erpEnsureDraftOrderId()];
    api.erpSetOrderId(0);
    ids.push(await api.erpRequireOrderIdOrWarn('저장:'));
    const leaving = listen.mock.calls.filter(([type]) => type === 'beforeunload').map(([, listener]) => listener as (event: unknown) => void);
    const tell = () => {
      const event = { returnValue: '', stopped: 0, preventDefault() { this.stopped += 1; } };
      leaving.forEach((listener) => listener(event));
      return [event.returnValue, event.stopped];
    };
    const told = [tell()];
    api.setErpOrderDraftMode(false);
    told.push(tell());
    return { ids, told, count: leaving.length, version: page.__erpLastMutationVersion };
  });
  expect(result).toEqual({
    ids: [91, 91, 91], count: 1, version: 4,
    told: [['작성 중인 주문이 저장되지 않았습니다. 페이지를 떠나시겠습니까?', 1], ['', 0]],
  });
  expect(sent).toHaveLength(2);
});

it('초안을 만들지 않아도 되거나 만들지 못하면 그대로 알린다', async () => {
  vi.stubGlobal('crypto', { randomUUID: () => '표' });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const ask: Step = async (api) => { api.syncErpOrderGlobalsFromDom(); return api.erpRequireOrderIdOrWarn('저장:'); };
  for (const [body, status] of [[{ success: false, message: '안 됩니다' }, 400], [{ success: false }, 500], [null, 502], [{ success: true, order_id: 0 }, 200]] as const) {
    vi.stubGlobal('fetch', answer(body, status));
    await same(DRAFT, ask);
    await same(DRAFT, async (api) => { api.syncErpOrderGlobalsFromDom(); return api.erpEnsureDraftOrderId(); });
  }
  expect((await same(DRAFT, ask)).html).toContain('저장: 주문번호 생성 실패');
  for (const broken of [new TypeError('끊김'), '글로 던짐', null]) {
    vi.stubGlobal('fetch', vi.fn(async () => { throw broken; }));
    await same(DRAFT, ask);
    await same(DRAFT, async (api) => { api.syncErpOrderGlobalsFromDom(); return api.erpRequireOrderIdOrWarn(); });
  }
  vi.stubGlobal('fetch', answer({ success: true, order_id: 91 }));
  await same(DRAFT, (api) => api.erpEnsureDraftOrderId());
  await same(CONFIG('data-order-id="6"'), async (api) => { api.syncErpOrderGlobalsFromDom(); return api.erpEnsureDraftOrderId(); });
  expect(asked).toEqual([]);
});

it('저장하지 않은 주문이면 막고 알린다', async () => {
  const use: Step = (api, page) => {
    api.syncErpOrderGlobalsFromDom();
    const calls = [api.erpCanUsePersistedOrderAction('도면은'), api.erpCanUsePersistedOrderAction()];
    page.__erpLastStructuredData = { meta: { draft: true } };
    return [...calls, api.erpIsDraftBackedOrder(), api.erpCanUsePersistedOrderAction('도면은')];
  };
  const { alerts: told } = await same(DRAFT, use);
  expect(told).toEqual(['도면은 주문 저장 후 사용할 수 있습니다.', '이 작업은 주문 저장 후 사용할 수 있습니다.', '도면은 주문 저장 후 사용할 수 있습니다.']);
  expect((await same(CONFIG(''), use)).result).toEqual([true, true, true, false]);
  await same('', use);
});

it('이 화면이 본 번호일 때만 새 번호를 이어받는다', async () => {
  const cases = [[31, 5, 6], ['31', 5, 6], [30, 5, 6], [31, 4, 6], [31, null, 6], [31, 5, undefined]] as const;
  const seen: unknown[] = [];
  for (const [id, from, to] of cases) {
    seen.push((await same(CONFIG(''), (api, page) => {
      const followed: unknown[] = [];
      api.syncErpOrderGlobalsFromDom();
      Object.assign(page, { __erpLastMutationVersion: 5, fomsErpAutosave: { followRecordVersion: (...step: unknown[]) => { followed.push(step); } } });
      api.erpFollowRecordVersion(id, { base_mutation_version: from, mutation_version: to });
      return [page.__erpLastMutationVersion, followed];
    })).result);
  }
  expect(seen).toEqual([[6, [[5, 6]]], [6, [[5, 6]]], [5, []], [5, [[4, 6]]], [5, []], [5, []]]);
});

it('옛 스크립트가 window 의 주문 번호를 바꾸면 새 코드도 같은 번호를 본다', async () => {
  clean();
  const api = await loadNew();
  api.offerOrderId();
  api.erpSetOrderId(44);
  expect(window.ORDER_ID).toBe(44);
  window.ORDER_ID = 45;
  expect(api.erpResolveCurrentOrderId()).toBe(45);
});

it('옛 스크립트가 걸던 전역 이름을 하나도 빠뜨리지 않는다', async () => {
  clean();
  const names = Object.keys(await loadNew()).filter((name) => name !== 'offerOrderId');
  const hung = Object.keys(loadOld(names).page).filter((name) => names.includes(name) && name !== 'ERP_ORDER_ENABLED');
  expect(hung.length).toBeGreaterThan(25);
  const { offerOrderEditNames } = await import('../../../frontend/order_edit/shared/global-names');
  offerOrderEditNames();
  await nextTurn();
  expect(hung.filter((name) => !(name in window))).toEqual([]);
});
