/** 지식 상세 시험이 함께 쓰는 것 — 화면 HTML · 지어낸 답 · 가짜 그림 라이브러리 · 요청 기록. */
import { vi } from 'vitest';

export const log: unknown[] = [];

export const DISPLAY = {
  types: { product_line: { label: '제품 라인', color: '#1d4ed8', icon: 'fa-box' },
           build_rule: { label: '제작 기준', color: '#7c3aed', icon: 'fa-ruler' } },
  links: { applies_to: { label: '적용', color: '#2563eb', out: '적용 대상', in: '적용받음' },
           requires: { label: '필요', color: '#059669', out: '필요한 것', in: '필요로 함' } },
  choices: {}, fields: { name: '이름', text: '내용', width: '폭', 'payload.lead_days': '제작 기간' }, statuses: {},
};

const CURRENT = { name: '여닫이', text: '문이 앞으로 열립니다.', width: 600, tags: ['문', '장'], valid_from: null, valid_to: '' };

const attr = (value: unknown) => JSON.stringify(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;');

export function pageHtml(usage: boolean, save: string): string {
  return `
<div data-ds-item${usage ? ' data-usage-url="/usage?key=common%2Fdoor" data-onto-url="/knowledge?tab=onto"' : ''}>
 <div role="tablist" data-ds-item-tabs>
  <button id="brain-card-main-btn" data-ds-item-tab="main" aria-selected="true">기본 정보</button>
  <button id="brain-card-history-btn" data-ds-item-tab="history" aria-selected="false" tabindex="-1">변경 이력</button>
  <button id="brain-card-neighbours-btn" data-ds-item-tab="neighbours" aria-selected="false" tabindex="-1">연결된 지식</button>
  <button id="brain-card-brain3d-btn" data-ds-item-tab="brain3d" aria-selected="false" hidden tabindex="-1">뇌 보기</button>
 </div>
 <section data-ds-item-panel="main"><button data-ds-item-open="history">이력 보기</button>
  <div data-ds-item-usage-body><p>불러오는 중</p></div><p data-ds-item-usage-status></p></section>
 <section data-ds-item-panel="history" hidden></section>
 <section data-ds-item-panel="neighbours" hidden>
  <div data-brain-nb data-around-url="/around" data-cytoscape-url="data:text/javascript,export default (o) => globalThis.fakeGraph(o)"
       data-link-order="${attr(['applies_to', 'requires', 'excludes'])}">
   <button data-brain-nb-depth="1" aria-pressed="true">1단계</button><button data-brain-nb-depth="2" aria-pressed="false">2단계</button>
   <div data-brain-nb-chips></div><p data-brain-nb-status>처음 글</p><div data-brain-nb-canvas></div><ol data-brain-nb-list></ol>
  </div></section>
 <section data-ds-item-panel="brain3d" hidden></section>
</div>
<aside data-brain-card data-brain-key="common/door" data-brain-version="3" data-current="${attr(CURRENT)}"
       data-proposals-url="/proposals" data-inbox-page="/knowledge?tab=inbox" data-rollback-action="item_rollback"
       data-display="${attr(DISPLAY)}" data-item-base="/knowledge/items/">
 <button data-ds-item-rollback-toggle aria-expanded="false">되돌리기</button>
 <div data-ds-item-rollback hidden><button data-brain-rollback-to="2">버전 2</button></div>
 <p data-brain-rollback-status></p>
 <button data-brain-propose-open="propose_edit">수정</button>
 <button data-brain-propose-open="propose_retire">사용 중지</button>
 <button data-brain-propose-open="propose_delete">삭제</button>
 <form data-brain-propose-form hidden>
  <p data-brain-propose-title></p>
  <div data-brain-propose-fields>
   <input name="name" data-brain-field="name" data-datatype="text">
   <textarea name="text" data-brain-field="text" data-datatype="text"></textarea>
   <input name="valid_from" type="date" data-brain-field="valid_from" data-datatype="date">
   <input name="valid_to" type="date" data-brain-field="valid_to" data-datatype="date">
   <input name="width" type="number" data-brain-field="width" data-datatype="int">
   <input name="tags" data-brain-field="tags" data-datatype="list">
  </div>
  <textarea name="reason"></textarea>
  <button type="submit" data-brain-propose-submit data-save-label="${save}">${save}</button>
  <button type="button" data-brain-propose-cancel>취소</button>
 </form>
 <p data-brain-propose-status></p>
</aside>`;
}

export const USAGE = {
  by_reader: { staff: 4, agent: 1, cs: 0 },
  recent: [{ day: '2026-03-05', agent_label: '상담 도우미', text: '문 여는 쪽', state: '사용', tone: 'success' },
           { day: '2026-03-04', agent_label: '상담 도우미', state: '보류', tone: 'warning' }],
  erp_links: [{ rel: 'applies_to', type: 'door', type_label: '문', label: '여닫이 장', note: '지어낸 설명' },
              { rel: 'at_step', label: '재단' }, { rel: 'applies_to', label: '장식장' }],
};

function around(url: string) {
  const depth = url.includes('depth=2') ? 2 : 1;
  const items = [{ key: 'common/slide', name: '미닫이', type: 'product_line', status: 'retired', depth: 2, via: ['requires'] },
                 { key: 'common/fit', name: '맞춤', type: 'build_rule', status: 'draft', stale: true, depth: 1, via: ['applies_to'] }]
    .filter((item) => item.depth <= depth);
  return { start: { key: 'common/door', name: '문짝', type: 'product_line', status: 'active' }, items,
           edges: [{ kind: 'applies_to', from: 'common/fit', to: 'common/door' }, { kind: 'requires', from: 'common/fit', to: 'common/slide' }],
           counts: url.includes('kinds=') ? { requires: 1 } : { applies_to: depth, requires: 1 }, total: items.length, truncated: depth === 2 };
}

/** 다음 요청에 돌려줄 것. 비우면 주소에 맞는 기본 답을 준다. */
export const replies: { status: number; body: unknown }[] = [];

export function fakeFetch(): void {
  vi.stubGlobal('fetch', async (input: unknown, init?: { method?: string; body?: unknown; headers?: unknown }) => {
    const url = String(input);
    log.push(['fetch', init?.method || 'GET', url, init?.body ?? null, JSON.stringify(init?.headers ?? null)]);
    const data = url.startsWith('/usage') ? USAGE : url.startsWith('/around') ? around(url) : { message: '보냈습니다.' };
    const given = replies.shift() || { status: 200, body: { success: true, data, error: null } };
    return new Response(JSON.stringify(given.body), { status: given.status, headers: { 'Content-Type': 'application/json' } });
  });
}

export const taps: unknown[][] = [];

class FakeNode {
  classes = new Set<string>();
  constructor(public fields: Record<string, unknown>) {}
  id() { return String(this.fields.id ?? ''); }
  data(name: string) { return this.fields[name]; }
  addClass(name: string) { this.classes.add(name); log.push(['class', this.id(), name]); }
  empty() { return !this.fields.id; }
}

/** 부른 것을 모두 적는 가짜 그림 라이브러리. */
export function fakeGraph(options: { style: unknown }) {
  let nodes: FakeNode[] = [];
  log.push(['graph', JSON.stringify(options, (name, value: unknown) => (name === 'container' ? 'canvas' : value))]);
  const graph = {
    elements: () => ({ remove: () => { nodes = []; log.push('remove'); }, removeClass: (names: string) => { log.push(['unclass', names]); } }),
    add: (els: { group: string; data: Record<string, unknown> }[]) => {
      log.push(['add', JSON.stringify(els)]);
      nodes = els.map((e) => new FakeNode({ ...e.data, group: e.group }));
    },
    layout: (plan: { concentric: (n: FakeNode) => number; levelWidth: () => number }) => {
      log.push(['layout', JSON.stringify(plan), nodes.filter((n) => n.fields.group === 'nodes').map(plan.concentric), plan.levelWidth()]);
      return { run: () => { log.push('run'); } };
    },
    nodes: () => nodes.filter((n) => n.fields.group === 'nodes'),
    edges: () => nodes.filter((n) => n.fields.group === 'edges'),
    getElementById: (id: string) => nodes.find((n) => n.id() === id) || new FakeNode({}),
    resize: () => { log.push('resize'); },
    fit: (_: unknown, padding: number) => { log.push(['fit', padding]); },
    on: (...given: unknown[]) => { taps.push(given); },
  };
  (globalThis as { lastGraph?: unknown }).lastGraph = graph;
  return graph;
}

/** 기다리는 일(요청 · import)이 끝날 때까지 조금 쉰다. */
export const settle = () => new Promise((done) => setTimeout(done, 30));
