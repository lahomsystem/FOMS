/** 유형 지도를 옛 화면과 새 화면에 같은 가짜 그림 라이브러리 · 가짜 서버로 돌려 보고, 화면 · 요청 · 그림에 시킨 일을 견준다. */
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';

type Handler = (event: { target: unknown }) => void;

let log: string[] = [];
let handlers: Record<string, Handler> = {};

/** 그림 라이브러리의 묶음 하나. 시킨 일을 이름으로 적는다. */
function set(name: string, external = false): Record<string, unknown> {
  const note = (what: string): void => { log.push(name + ' ' + what); };
  const self: Record<string, unknown> = {
    name,
    removeClass: (c: string) => { note('-' + c); return self; },
    addClass: (c: string) => { note('+' + c); return self; },
    union: (o: { name: string }) => set(name + '|' + o.name),
    difference: (o: { name: string }) => set(name + '-' + o.name),
    ancestors: () => set(name + '^'),
    connectedNodes: () => set(name + '.nodes'),
    connectedEdges: () => set(name + '.edges'),
    parent: () => set(name + '.parent'),
    empty: () => name === 't:none',
    data: (key?: string) => {
      const data: Record<string, unknown> = { external, label: '바깥 값', type: name };
      return key ? data[key] : data;
    },
  };
  return self;
}

/** 칸 차례는 뜻이 없으니 이름순으로 맞춰 견준다. */
const sorted = (_: string, value: unknown): unknown => value && typeof value === 'object' && !Array.isArray(value)
  ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b))) : value;

function fakeCytoscape(options: Record<string, unknown>): unknown {
  log.push('draw ' + (options.container as Element).outerHTML.length + JSON.stringify({ ...options, container: null }, sorted));
  return {
    elements: () => set('all'),
    getElementById: (id: string) => set(id),
    nodes: (selector: string) => ({ filter: (keep: (n: unknown) => boolean) =>
      [set(selector, false), set(selector, true), set(selector, false)].filter(keep) }),
    on: (events: string, second: string | Handler, third?: Handler) => {
      handlers[third ? events + ' ' + second : events] = (third || second) as Handler;
    },
    resize: () => log.push('resize'),
    fit: (_: unknown, padding: number) => log.push('fit ' + padding),
  };
}

const CYTOSCAPE = 'data:text/javascript,export default Object.assign((o) => globalThis.fakeCy(o), {use: (p) => globalThis.fakeUse(p)})';
const BROKEN = 'data:text/javascript,export default 1';
const DAGRE = 'data:text/javascript,export default function dagre() {}';

const MAP = { groups: [{ key: 'g', label: '묶음', types: [{ type: 'spec', count: 2, external: false }] }], links: [] };
const DISPLAY = { types: { spec: { label: '규격', tone: 'spec', icon: 'x' } }, links: {} };

function frame(cytoscape: string): string {
  return `<div data-ds-onto data-page-url="/brain" data-display='${JSON.stringify(DISPLAY)}'>
    <div data-ds-onto-map data-type-map-url="/type-map" data-cytoscape-url="${cytoscape}" data-dagre-url="${DAGRE}">
      <p data-brain-map-status></p><div data-brain-map-canvas></div>
      <ul><li class="brain-map__type" data-brain-map-type="spec"><a href="#">규격</a></li>
        <li class="brain-map__type" data-brain-map-type="none">없음</li></ul>
    </div></div>`;
}

async function startOld(): Promise<void> {
  const holder = window as unknown as Record<string, unknown>;
  for (const key of ['FOMS_BRAIN_CTX', '__FOMS_DS_ONTO_MAP_BOUND', '__FOMS_BRAIN_MAP_BOUND', '__FOMS_BRAIN_DAGRE_USED']) delete holder[key];
  for (const file of ['brain-view.js', 'brain-dom.js', 'ds/ds-onto-map.js', 'brain-map.js']) {
    // `new Function` 안에서는 import() 를 못 쓰므로 시험이 대신 불러 준다.
    const source = readFileSync(`static/js/brain/${file}`, 'utf8').replace(/\bimport\(ctx/g, 'globalThis.oldImport(ctx');
    new Function('module', source)(undefined);
  }
}

async function startNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/knowledge/ontology/map');
}

const settle = (): Promise<void> => new Promise((done) => setTimeout(done, 30));

/** 화면 하나를 켜고 차례대로 눌러 보며 화면 글 · 요청 · 그림에 시킨 일을 적는다. */
async function walk(start: () => Promise<void>, cytoscape: string, answers: [number, unknown][]): Promise<string[]> {
  log = [];
  handlers = {};
  document.body.innerHTML = frame(cytoscape);
  const seen: string[] = [];
  const queue = [...answers];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    seen.push('fetch ' + url + JSON.stringify(init));
    const [status, body] = queue.length > 1 ? queue.shift()! : queue[0]!;
    return new Response(JSON.stringify(body), { status });
  }));
  vi.stubGlobal('fakeCy', fakeCytoscape);
  vi.stubGlobal('fakeUse', (plugin: { name: string }) => log.push('use ' + plugin.name));
  vi.stubGlobal('oldImport', (url: string) => import(/* @vite-ignore */ url));
  vi.stubGlobal('location', { href: '', origin: 'http://localhost' });
  const loaded: EventListener[] = [];
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, fn: EventListenerOrEventListenerObject, o?: unknown) => {
    if (type === 'DOMContentLoaded') loaded.push(fn as EventListener);
    else listen(type, fn, o as AddEventListenerOptions);
  });
  await start();
  spy.mockRestore();
  const root = document.querySelector('[data-ds-onto-map]')!;
  const note = async (what: string): Promise<void> => {
    await settle();
    seen.push(what, document.body.innerHTML, log.join('\n'), window.location.href);
    log = [];
  };
  const fire = (name: string, detail: object): boolean => root.dispatchEvent(new CustomEvent(name, { detail }));
  loaded.forEach((fn) => fn(new Event('DOMContentLoaded')));
  await note('켬');
  fire('brain:tab', { tab: 'table' });
  fire('brain:tab', { tab: 'map' });
  await note('다시 열기');
  for (const row of root.querySelectorAll('li')) {
    for (const type of ['mouseenter', 'mouseleave', 'focusin', 'focusout']) {
      row.dispatchEvent(new Event(type));
      await note(type);
    }
  }
  for (const key of Object.keys(handlers).sort()) {
    handlers[key]!({ target: set('spec', false) });
    await note(key);
    handlers[key]!({ target: set('spec', true) });
    await note(key + ' 바깥');
  }
  fire('brain:open-table', {});
  await note('표 열기');
  fire('brain:open-table', { type: '가 나' });
  await note('유형 표 열기');
  return seen;
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
});

async function compare(cytoscape: string, answers: [number, unknown][]): Promise<string> {
  const before = await walk(startOld, cytoscape, answers);
  const after = await walk(startNew, cytoscape, answers);
  expect(after).toEqual(before);
  return after.join('\n');
}

describe('유형 지도', () => {
  it('지도를 같게 그리고 같게 움직인다', async () => {
    const all = await compare(CYTOSCAPE, [[200, { success: true, data: { ...MAP, display: DISPLAY } }]]);
    expect(all).toContain('지식 유형 2가지입니다');
    expect(all).toContain('use dagre');
    expect(all).toContain('/brain?tab=table&type=%EA%B0%80%20%EB%82%98');
  });

  it('서버가 거절하면 같은 글을 띄우고 다음에 다시 해 본다', async () => {
    const all = await compare(CYTOSCAPE, [[403, { success: false, error: '권한이 없습니다.' }],
      [200, { success: true, data: MAP }]]);
    expect(all).toContain('권한이 없습니다. 아래 목록을 봐 주세요.');
    expect(all).toContain('지식 유형 2가지입니다');
  });

  it('그림 라이브러리를 못 읽으면 같은 글을 띄운다', async () => {
    const all = await compare(BROKEN, [[200, { success: true, data: MAP }]]);
    expect(all).toContain('그림을 그리지 못했습니다. 아래 목록을 봐 주세요.');
  });
});
