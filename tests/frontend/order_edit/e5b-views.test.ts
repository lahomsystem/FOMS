/** 품목 목록과 견적 계산 화면 나란히 열기가 옛 스크립트와 같게 움직이는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import viewScriptRaw from '../../../static/js/foms/order-items-md.js?raw';
import wdcScriptRaw from '../../../static/js/orders/erp-wdc-split.js?raw';

const viewScript = viewScriptRaw.replace(/\r\n/g, '\n');
const wdcScript = wdcScriptRaw.replace(/\r\n/g, '\n');

const bound: Parameters<EventTarget['addEventListener']>[] = [];
type Seen = (label: string) => void;

function watch(): void {
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
    bound.push(given);
    // 화면 스크립트는 듣기 자리에 늘 함수를 넘긴다.
    real(given[0], given[1]!, given[2]);
  });
}

afterEach(() => {
  for (const [name, heard, options] of bound.splice(0)) document.removeEventListener(name, heard!, options);
  vi.restoreAllMocks();
  for (const name of ['FomsOrderItemsMD', '__fomsOrderItemsMdBound', '__erpWdcSplitBound', 'fomsHub']) Reflect.deleteProperty(window, name);
});

const q = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector<T>(selector)!;

describe('품목 목록', () => {
  interface Md {
    render: (items: unknown[], cards: string[]) => string;
    nav: (idx: number, total: number) => string;
  }
  const items = [
    { product_name: '<장"\'&>', spec_width: 100, spec_depth: '-', spec_height: 3, price: '1,200,000원' },
    { name: '이름만', spec: '10 x 20*30', price: 5000, option_detail: '옵션' },
    { spec: '10', price: '', options: '옵션 둘' },
    { price: 0, spec_width: ' ', spec: '' },
    { price: -5, spec_height: 7 },
    { price: null, spec: 'x×5' },
    { price: '미정' },
  ];

  async function run(kind: 'old' | 'new') {
    watch();
    const open = async () => {
      if (kind === 'old') { new Function(viewScript)(); return; }
      vi.resetModules();
      (await import('../../../frontend/order_edit/items/view')).startOrderItemsView();
    };
    const shots: unknown[] = [];
    const shot: Seen = (label) => shots.push([label, document.body.innerHTML]);
    document.body.innerHTML = '';
    await open();
    await open();
    const md = Reflect.get(window, 'FomsOrderItemsMD') as Md;
    const cards = items.map((_, i) => `<div class="card">${md.nav(i, items.length)}</div>`);
    const draw = () => {
      document.body.innerHTML = `${md.render(items, cards)}${md.render([{ price: '가' }, {}], ['a', 'b'])}<p id="out"></p>`;
    };
    draw();
    shot('그림');
    for (const at of [1, 6, 0]) { q(`[data-od-rail-index="${at}"] span`).click(); shot(`줄 ${at}`); }
    for (const way of ['-1', '1', '1', '-1']) {
      const current = q('[data-od-items-md]').dataset.odCurrent;
      q(`[data-od-card-index="${current}"] [data-od-nav="${way}"] i`).click();
      shot(`넘김 ${way}`);
    }
    q('[data-od-items-md]').insertAdjacentHTML('beforeend', `<button data-od-nav="-1" id="back">뒤</button><button data-od-rail-index="${items.length}" id="far">밖</button>`);
    q('#back').click();
    q('#far').click();
    q('#out').click();
    q('.item-rail__foot').click();
    document.dispatchEvent(new MouseEvent('click'));
    shot('바깥');
    await open();
    draw();
    q('[data-od-nav="1"]').click();
    shot('다시 실음');
    const names = Object.keys(Reflect.get(window, 'FomsOrderItemsMD') as object);
    for (const [name, heard, options] of bound.splice(0)) document.removeEventListener(name, heard!, options);
    Reflect.deleteProperty(window, '__fomsOrderItemsMdBound');
    Reflect.deleteProperty(window, 'FomsOrderItemsMD');
    Reflect.deleteProperty(window, 'fomsHub');
    vi.restoreAllMocks();
    return { shots, names };
  }

  it('그림 · 누름 · 다시 실음이 같다', async () => {
    const before = await run('old');
    const after = await run('new');
    expect(after).toEqual(before);
    expect(JSON.stringify(after.shots)).toContain('1,205,000원');
  });
});

describe('견적 계산 화면 나란히 열기', () => {
  const full = (opt: { close?: boolean; wrap?: boolean; name?: string; src?: string } = {}) => {
    const { close = true, wrap = true, name = ' 홍길동 ', src = 'data-src="/wdc?x=1#a"' } = opt;
    const frame = `<iframe id="erpWdcSplitFrame" ${src}></iframe>`;
    return `<input id="erp-customer-name" value="${name}"><input id="customer_name" value="김철수 "><div id="erpEditShell">`
      + `<button id="erpWdcSplitToggle"><span>계산기 같이 보기</span></button><div id="erpWdcSplitPane" class="d-none">`
      + (close ? '<button id="erpWdcSplitClose">닫기</button>' : '')
      + (wrap ? `<div class="erp-wdc-split-frame-wrap"><div id="erpWdcSplitLoading"></div>${frame}</div>` : frame)
      + '</div></div>';
  };

  async function run(kind: 'old' | 'new', html: string, loading: boolean) {
    watch();
    const told: unknown[] = [];
    let child = true;
    vi.spyOn(HTMLIFrameElement.prototype, 'contentWindow', 'get').mockImplementation(
      () => (child ? { postMessage: (...given: unknown[]) => told.push(given) } : null) as Window | null,
    );
    vi.spyOn(console, 'error').mockImplementation(() => {}); // 안쪽 화면은 싣지 않는다는 알림
    vi.spyOn(document, 'readyState', 'get').mockReturnValue(loading ? 'loading' : 'interactive');
    const open = async () => {
      if (kind === 'old') { new Function(wdcScript)(); return; }
      vi.resetModules();
      (await import('../../../frontend/order_edit/items/wdc-split')).startWdcSplit();
    };
    const shots: unknown[] = [];
    const shot: Seen = (label) => shots.push(structuredClone([label, document.body.innerHTML, told]));
    const press = (selector: string) => document.querySelector<HTMLElement>(selector)?.click();
    const type = () => document.querySelector('#erp-customer-name')?.dispatchEvent(new Event('input'));
    const loaded = () => document.querySelector('#erpWdcSplitFrame')?.dispatchEvent(new Event('load'));
    document.body.innerHTML = html;
    await open();
    await open();
    document.dispatchEvent(new Event('DOMContentLoaded'));
    document.dispatchEvent(new Event('DOMContentLoaded'));
    shot('실음');
    type(); press('#erpWdcSplitToggle'); shot('엶');
    type(); press('#erpWdcSplitToggle'); shot('닫음');
    press('#erpWdcSplitToggle'); shot('다시 엶');
    press('#erpWdcSplitClose'); type(); shot('닫기 단추');
    loaded(); shot('실림');
    child = false;
    press('#erpWdcSplitToggle'); loaded(); shot('안쪽 창 없음');
    document.body.innerHTML = full();
    await open();
    press('#erpWdcSplitToggle'); type(); shot('갈아 끼움');
    for (const [name, heard, options] of bound.splice(0)) document.removeEventListener(name, heard!, options);
    Reflect.deleteProperty(window, '__erpWdcSplitBound');
    vi.restoreAllMocks();
    return shots;
  }

  const cases: [string, string, boolean][] = [
    ['다 있음', full(), false],
    ['읽는 중', full(), true],
    ['닫기 단추 · 감싼 칸 · 주소 없음', full({ close: false, wrap: false, src: '' }), false],
    ['주문 칸이 비어 옛 칸을 읽음', full({ name: '' }), false],
    ['이름이 아예 없음', full({ name: '' }).replace('value="김철수 "', ''), false],
    ['계산기 칸이 없음', full().replace('id="erpWdcSplitPane"', ''), false],
    ['틀이 없음', full().replace('id="erpEditShell"', ''), false],
    ['단추가 없음', full().replace('id="erpWdcSplitToggle"', ''), false],
    ['이름 칸이 없음', full().replace('id="erp-customer-name"', '').replace('id="customer_name"', ''), false],
  ];

  it.each(cases)('%s', async (_name, html, loading) => {
    const before = await run('old', html, loading);
    const after = await run('new', html, loading);
    expect(after).toEqual(before);
  });
});
