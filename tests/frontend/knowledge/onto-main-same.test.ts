/** 온톨로지 화면을 통째로 켜서, 켠 뒤와 누른 뒤마다 옛 화면과 HTML · 주소 · 보낸 요청이 같은지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { oldFunctions } from './old-screen';

const OLD_SCREEN = ['ds/ds-words.js', 'ds/ds-onto-view.js', 'ds/ds-onto-kit.js', 'ds/ds-onto-detail.js',
  'ds/ds-onto-linking.js', 'ds/ds-onto.js'];

const DISPLAY = { types: { spec: { label: '규격', tone: 'spec', icon: 'x' } }, links: {} };
const KINDS = { types: ['spec'], links: ['odrl:requires'] };

const CQ = {
  covered: 1, total: 3, covered_before: 0, linked_pct: 50, answered: 1, untested: 1, short: 1, human: 1,
  exam_info: { run_at: '2026-01-02T03:04:00', tagged: 2, untagged: 1 },
  rows: [
    { id: 'q1', domain: '제품', question: '무엇이 있나요', basis: 'knowledge', covered: false, state: 'short',
      exam: { right: 1, judged: 2 },
      needs: [{ type: 'spec', label: '규격', erp: false, count: 0, have: false }],
      links: [{ kind: 'odrl:requires', label: '필요', count: 0, have: false }] },
    { id: 'q2', domain: '주문', question: '언제 나가나요', basis: 'erp', covered: true, state: 'answered',
      needs: [{ type: 'spec', label: '규격', erp: true, count: 3, have: true }], links: [] },
    { id: 'q3', domain: '상담', question: '값을 깎을 수 있나요', basis: 'human', human: true, covered: false, needs: [],
      links: [{ kind: 'x', label: '보임', count: 2, have: true }] },
  ],
};

const ERP_ACTION = { name: 'a', label: '일정 바꾸기', wraps: 'w', wraps_label: '일정 저장', wraps_code: 'order.save',
  target: 'order', target_label: '주문', level_label: '제안', mode: 'approve', where: '주문 화면' };

const SUMMARY = {
  groups: [{ key: 'g', label: '제품', types: [{ type: 'product_line', label: '제품 라인', count: 2 },
    { type: 'spec', label: '규격', count: 0 }] }],
  links: [{ kind: 'odrl:requires', label: '필요', standard: 'odrl:requires', from: [{ group: 'g' }], to: [{ type: 'spec' }],
    count: 1, open: true },
  { kind: 'no', label: '막힘', standard: '', from: [], to: [], count: 0, open: false }],
  actions: [{ name: 'approve', label: '승인', summary: '지식을 받아들임', stage: 'now', agent: false },
    { name: 'tag', label: '꼬리표', summary: '자동으로 붙임', stage: 'later', agent: true }],
  cq: CQ, health: { unlinked: 2, violations: { a: 1 }, violations_total: 1 }, total: 2,
  group_labels: { g: '제품' },
  erp: { types: [{ type: 'erp:order', label: '주문', sub: '주문 한 건', icon: 'i-order' },
    { type: 'erp:customer', label: '고객', sub: '', icon: '' }], actions: [ERP_ACTION], cq_erp: 1 },
};

function typeDetail(type: string): object {
  return { type, label: type === 'spec' ? '규격' : '제품 라인', count: 2, standard: 'schema:Product', layers: ['공통'],
    schema: true,
    props: type === 'spec' ? [] : [{ path: 'w', label: '너비', datatype: 'number', required: 'always', unit: 'mm', low: 1,
      high: 9, choices: [{ value: 'a', label: '가' }], standard: 'schema:width', filled: 1, total: 2 }],
    links: type === 'spec' ? [] : [{ kind: 'odrl:requires', label: '필요', direction: 'out', phrase: '필요로 함',
      ends: [{ type: 'spec' }], min: 0, max: null, count: 1, standard: 'odrl:requires', external: [] }],
    examples: type === 'spec' ? [] : [{ key: 'a/b c', name: '예시 지식', brand: null, status: 'active' }],
    cq: type === 'spec' ? [] : ['q1', 'q3'] };
}

function erpDetail(kind: string): object {
  const order = kind === 'order';
  return { type: 'erp:' + kind, label: order ? '주문' : '고객', sub: '', icon: order ? 'i-order' : '',
    read_note: '읽기 설명', hidden: order ? 1 : 0, source: order ? { table: 'orders', text: '주문 표', history: '남김' } : { text: '고객 칸' },
    knowledge: order ? [{ type: 'product_line', label: '제품 라인' }] : [],
    props: order ? [{ key: 'd', name: '출고일', column: 'ship_date', shape: '날짜', access: 'read', access_label: '읽기',
      via: '업무로', note: '메모' }] : [],
    links: order ? [{ rel: '주문한 사람', direction: 'out', type: 'erp:customer', label: '고객' }] : [],
    actions: order ? [ERP_ACTION] : [], cq: order ? ['q2'] : [] };
}

const LINKING = {
  unlinked: 12,
  same_day_split: { 'agent:cs_handoff_learning': {
    steady_auto: { new: 40, linked: 30, pct: 75 }, steady_human: { new: 10, linked: 6, pct: 60 },
    batch: { new: 0, linked: 0, pct: null }, old: { new: 70, linked: 20, pct: 28.6 } } },
  day_link_effect: { 'agent:cs_handoff_learning': {
    human: { before: { new: 53, linked: 0, pct: 0 }, after: { new: 7, linked: 3, pct: 42.9 } },
    auto: { before: { new: 80, linked: 60, pct: 75 }, after: { new: 12, linked: 9, pct: 75 } } } },
};

interface Options {
  view?: string;
  admin?: boolean;
  fill?: boolean;
  erp?: boolean;
  fail?: string[];
  search?: string;
}

function page(o: Options): string {
  const attrs = [o.admin ? 'data-quality-url="/api/quality"' : '',
    o.fill ? `data-fill-url="/brain?tab=inbox" data-fill-kinds='${JSON.stringify(KINDS)}'` : ''].join(' ');
  return `
<nav class="f-side" data-ds-onto-side><button type="button" data-ds-onto-side-toggle aria-expanded="false">목록 보기</button>
  <div><input type="search" data-ds-onto-find><div data-ds-onto-nav></div></div></nav>
<div data-ds-onto data-ds-onto-view="${o.view || 'onto'}" data-onto-url="/api/ontology" data-page-url="/brain"
  data-item-base="/brain/items/" data-display='${JSON.stringify(DISPLAY)}' ${attrs}>
  <p data-ds-onto-status></p><div data-ds-onto-detail><p>골라 주세요</p></div></div>
<aside data-ds-onto-aside><div data-ds-onto-cq><p>불러오는 중입니다…</p></div><section data-ds-onto-source hidden></section></aside>`;
}

function answer(url: string, o: Options): [number, unknown] {
  const ok = (data: unknown): [number, unknown] => [200, { success: true, data }];
  if ((o.fail || []).includes(url)) return [500, { success: false, error: '서버가 정한 말 ' + url, data: null }];
  if (url === '/api/ontology') return ok(o.erp === false ? { ...SUMMARY, erp: undefined } : SUMMARY);
  if (url === '/api/quality') return ok({ linking: LINKING });
  if (url.startsWith('/api/ontology/erp/')) return ok(erpDetail(url.split('/').pop()!));
  return ok(typeDetail(decodeURIComponent(url.split('/').pop()!)));
}

const cleanups: (() => void)[] = [];

/** 켜는 동안 문서 · 창에 건 귀를 적어 두었다가 끝나면 걷는다. */
function remember(target: Document | Window): void {
  const listen = target.addEventListener.bind(target);
  const spy = vi.spyOn(target, 'addEventListener').mockImplementation(
    (type: string, listener: EventListenerOrEventListenerObject) => {
      listen(type, listener);
      cleanups.push(() => target.removeEventListener(type, listener));
    });
  cleanups.push(() => spy.mockRestore());
}

/** 누를 것의 고르개. `!` 로 시작하면 찾기 칸에 넣을 말이다. */
function act(step: string): void {
  if (step.startsWith('!')) {
    const find = document.querySelector<HTMLInputElement>('[data-ds-onto-find]')!;
    find.value = step.slice(1);
    find.dispatchEvent(new Event('input', { bubbles: true }));
    return;
  }
  const node = document.querySelector(step);
  if (!node) throw new Error('누를 것이 없습니다 ' + step);
  node.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
}

function picture(moved: () => string): string {
  return [document.body.innerHTML, window.location.search, moved()].join('\n');
}

/** 지도 보기는 주소를 옮기므로 주소 자리를 가짜로 바꿔 어디로 가려 했는지 본다. */
function fakeAddress(o: Options): () => string {
  if (o.view !== 'map') return () => '';
  const fake = { search: o.search || '', href: '' };
  const real = Object.getOwnPropertyDescriptor(window, 'location')!;
  Object.defineProperty(window, 'location', { configurable: true, value: fake });
  cleanups.push(() => Object.defineProperty(window, 'location', real));
  return () => fake.href;
}

async function walk(start: () => Promise<void> | void, o: Options, steps: string[]): Promise<string[]> {
  document.body.innerHTML = page(o);
  window.history.replaceState(null, '', '/brain' + (o.search || ''));
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push(url + ' ' + JSON.stringify(init));
    const [status, body] = answer(url, o);
    return { status, json: async () => body };
  }));
  const moved = fakeAddress(o);
  remember(document);
  remember(window);
  await start();
  const settle = (): Promise<void> => new Promise((done) => setTimeout(done, 5));
  await settle();
  const seen = [picture(moved)];
  for (const step of steps) {
    act(step);
    await settle();
    seen.push(picture(moved));
  }
  cleanups.splice(0).forEach((undo) => undo());
  return [...seen, ...asked];
}

function startOld(): void {
  const flags = window as unknown as Record<string, unknown>;
  Object.keys(flags).filter((name) => /^__FOMS_DS_/.test(name)).forEach((name) => delete flags[name]);
  oldFunctions('FOMS_BRAIN_DOM', 'brain-view.js', 'brain-dom.js', 'ds/ds-shell.js', ...OLD_SCREEN);
}

async function startNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/knowledge/ontology/main');
}

async function same(o: Options, steps: string[]): Promise<string[]> {
  const before = await walk(startOld, o, steps);
  const after = await walk(startNew, o, steps);
  expect(after).toEqual(before);
  return after;
}

afterEach(() => {
  cleanups.splice(0).forEach((undo) => undo());
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const nav = (kind: string, id = 'all'): string => `[data-ds-onto-nav] [data-onto-kind="${kind}"][data-onto-id="${id}"]`;
const detail = (selector: string): string => `[data-ds-onto-detail] ${selector}`;
const pane = (key: string): string => detail(`[data-onto-pane="${key}"]`);

describe('온톨로지 화면 통째로', () => {
  it('ERP 물건을 처음에 열고 탭과 연결된 항목을 누르는 화면이 옛것과 같다', async () => {
    const seen = await same({ admin: true, fill: true }, [
      pane('props'), pane('links'), pane('actions'), pane('cq'), pane('overview'),
      detail('button.fb-onto-chip[data-onto-id="erp:customer"]'), detail('.fb-onto-crumb'),
      detail('button.fb-onto-chip[data-onto-kind="type"]'), nav('erp', 'erp:order')]);
    expect(seen.join()).toContain('문장으로 채우기');
  });

  it('지식 유형과 묶음 접기 · 찾기 · 목록 접기가 옛것과 같다', async () => {
    await same({ admin: true, fill: true }, [
      '[data-onto-group]', nav('type', 'spec'), nav('type', 'product_line'), pane('links'), pane('examples'), pane('cq'),
      '!규', '!', '[data-ds-onto-side-toggle]', '[data-ds-onto-side-toggle]', '[data-ds-onto-side-toggle]',
      nav('type', 'spec'), '[data-onto-group]']);
  });

  it('연결 종류 · 업무 종류 · 동작 종류 · 점검 질문 · 지식 연결 현황이 옛것과 같다', async () => {
    const seen = await same({ admin: true }, [nav('links'), nav('erp_actions'), nav('actions'), nav('cq'),
      '[data-ds-onto-aside] [data-onto-kind="linking"]', detail('.fb-onto-crumb'), nav('cq')]);
    expect(seen.join()).toContain('지식 연결 현황');
    expect(seen.join()).not.toContain('문장으로 채우기<');
  });

  it('주소에 남긴 것을 다시 여는 화면이 옛것과 같다', async () => {
    const searches = ['?tab=onto&kind=type&id=spec', '?tab=onto&kind=erp&id=erp%3Acustomer', '?tab=onto&kind=linking',
      '?tab=onto&kind=cq', '?tab=onto&kind=home', '?tab=onto&kind=type', '?tab=onto&kind=links'];
    for (const search of searches) await same({ admin: true, search }, []);
    await same({ search: '?tab=onto&kind=linking' }, []);
    await same({ erp: false, search: '?tab=onto&kind=erp_actions' }, [nav('type', 'spec'), nav('cq')]);
  });

  it('못 읽으면 알림 줄에 까닭을 쓰는 화면이 옛것과 같다', async () => {
    const seen = await same({ fail: ['/api/ontology'] }, []);
    expect(seen.join()).toContain('서버가 정한 말 /api/ontology');
    await same({ admin: true, fail: ['/api/ontology/erp/order', '/api/quality', '/api/ontology/types/spec'] },
      [nav('type', 'spec'), '[data-ds-onto-aside] [data-onto-kind="linking"]', nav('links')]);
  });

  it('유형 지도 보기에서는 목록만 그리고 누르면 온톨로지 상세 주소로 가는 것이 옛것과 같다', async () => {
    const seen = await same({ view: 'map', search: '?tab=map' }, ['[data-onto-group]', nav('type', 'spec'), nav('cq')]);
    expect(seen.join()).toContain('/brain?tab=onto&kind=cq');
  });
});
