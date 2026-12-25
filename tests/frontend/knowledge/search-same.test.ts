/** 찾기 화면을 옛 스크립트와 새 코드로 각각 켜고, 누를 때마다 화면 · 보낸 요청 · 주소가 같은지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as view from '../../../frontend/knowledge/search/view';
import { oldFunctions, Picker } from './old-screen';

const DISPLAY = {
  type_order: ['build_rule', 'brand', 'glossary'],
  types: { build_rule: { label: '제작 조건' }, brand: { label: '브랜드 지식' } },
  links: { applies_to: { out: '적용 대상', in: '적용되는 규칙' } },
  layers: { common: '공통 바탕' }, brands: { COMMON: '공통' }, statuses: { active: '사용 중', draft: '초안' },
  confidences: { confirmed: '확정', observed: '관찰' }, grades: { A: '낮음', B: '높음' }, sorts: { used: '사용 횟수 많은 순' },
};
const attr = (value: unknown) => JSON.stringify(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;');

function screen(mode: string, query: string, startType: string, admin: boolean, usage: boolean): string {
  const select = (name: string, options: string) => `<select data-ds-filter="${name}">${options}</select>`;
  return `<nav data-ds-search-tree><a href="#" data-ds-search-all aria-current="page" class="is-selected">전체 유형</a>
    <details><a href="#" data-ds-type="build_rule">제작 조건</a></details><a href="#" data-ds-type="brand">브랜드 지식</a></nav>
  <div data-ds-search-page data-ds-search-mode="${mode}" data-start-type="${startType}" data-start-query="${query}"
    data-display="${attr(DISPLAY)}" data-type-icons="${attr({ build_rule: 'build' })}" data-type-counts="{}"
    data-search-url="/api/brain/search" data-table-url="/api/brain/table" ${admin ? 'data-export-url="/api/brain/table.csv"' : ''}
    data-page-url="/brain" data-item-base="/brain/items/" data-item-api="/api/brain/items/" ${usage ? 'data-usage="1"' : ''}>
    ${admin ? '<a data-ds-export hidden>내보내기</a>' : ''}
    <form data-ds-search-form><input data-ds-search-input value="${query}"><button>검색</button></form>
    <div><a href="#" class="f-chip" data-ds-search-all>전체</a><a href="#" class="f-chip" data-ds-type="glossary" data-ds-chip-more hidden>용어</a>
      <button type="button" aria-expanded="false" data-ds-chip-toggle>다른 유형</button></div>
    <form data-ds-search-filters>${select('type', '<option value="" data-label="전체 유형">전체 유형</option><option value="build_rule">제작 조건</option><option value="brand">브랜드 지식</option>')}
      ${select('sort', '<option value="used">사용</option>')}${select('status', '<option value="">전체</option><option value="active">사용 중</option>')}</form>
    <p data-ds-search-status></p><table><tbody data-ds-search-body></tbody></table>
    <div data-ds-search-pager><span data-ds-page-text></span><button data-ds-page-prev>앞</button><button data-ds-page-next>뒤</button></div>
  </div>
  <aside data-ds-search-aside><span data-ds-preview-pos></span><button data-ds-preview-step="-1" disabled></button>
    <button data-ds-preview-step="1" disabled></button><div data-ds-preview></div></aside>`;
}

const row = (key: string, extra: Record<string, unknown> = {}) => ({
  key, name: '합성 ' + key, type: 'build_rule', layer: 'common', brand: 'COMMON', status: 'active', confidence: 'confirmed',
  grade: 'A', usage_count: 3, checked_at: '2026-10-28', checked_by: '합성인', stale_after: null, ...extra,
});

/** 주소마다 정한 답. 'fail' 이 든 물음은 거절한다. */
function answer(url: string): unknown {
  if (url.includes('fail') || url.includes('common/broken')) return { success: false, error: '거절했습니다.' };
  if (url.startsWith('/api/brain/search')) {
    if (url.includes('none')) return { success: true, data: { total: 0, groups: [] } };
    return { success: true, data: { total: 1200, groups: [
      { type: 'build_rule', count: 9, items: [row('common/a', { open_changes: 2, conflicts: 1 }), row('common/broken')] },
      { type: 'zzz', count: 1, items: [row('common/c', { type: 'zzz', needs_check: true })] }] } };
  }
  if (url.startsWith('/api/brain/table')) {
    const empty = url.includes('status=active');
    const rows = empty ? [] : [row('common/a', { stale: true, stale_after: '2026-11-12' }), row('common/b', { grade: null, confidence: 'x' })];
    return { success: true, data: { rows, page: url.includes('page=2') ? 2 : 1, pages: 3, total: empty ? 0 : 60, per_page: 25,
                                    type_counts: { build_rule: 1204 } } };
  }
  if (url.endsWith('/usage')) {
    return { success: true, data: { days: url.includes('common/a') ? 14 : 7, by_reader: { cs_draft: 4, chatbot: 1 },
                                    erp_links: [{ rel: 'at_step', type_label: '주문', label: '합성 재단', note: '단계' }, { label: '합성장' }] } };
  }
  const full = url.includes('common/a');
  return { success: true, data: {
    item: { key: decodeURIComponent(url.split('/items/')[1]!), name: '합성', type: full ? 'build_rule' : 'zzz', layer: 'common', status: 'active',
            open_changes: full ? 2 : 0, stale: full, text: full ? '합성 설명' : '', risk_grade: full ? 'B' : null,
            confidence: 'observed', checked_at: full ? '2026-10-01' : null, stale_after: null },
    labels: full ? { pref: '합성 이름표' } : {}, key_fields: full ? [{ path: 'payload.min', label: '깊이', shown: '' }] : [],
    links: full ? [{ kind: 'applies_to', direction: 'out', count: 2 }] : [] } };
}

const tick = () => new Promise((done) => setTimeout(done, 5));

async function walk(start: () => unknown, setup: string): Promise<string[]> {
  const log: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => { log.push('요청 ' + url); return new Response(JSON.stringify(answer(url))); }));
  const replace = vi.spyOn(window.history, 'replaceState').mockImplementation((_s, _t, url) => { log.push('주소 ' + String(url)); });
  document.body.innerHTML = setup;
  await start();
  const at = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector<T>(selector);
  const note = async (name: string) => {
    await tick();
    const values = [...document.querySelectorAll<HTMLInputElement>('input, select')].map((n) => n.value).join('|');
    log.push(name, document.body.innerHTML, values, String(at('[data-ds-export]')?.getAttribute('href')));
  };
  const click = async (selector: string) => { at(selector)?.click(); await note('누름 ' + selector); };
  const change = async (name: string, value: string) => {
    const select = at<HTMLSelectElement>(`[data-ds-filter="${name}"]`)!;
    select.value = value;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    await note('거름 ' + name + value);
  };
  const submit = async (text: string) => {
    at<HTMLInputElement>('[data-ds-search-input]')!.value = text;
    const event = new Event('submit', { cancelable: true });
    at('[data-ds-search-form]')!.dispatchEvent(event);
    log.push(String(event.defaultPrevented));
    await note('찾기 ' + text);
  };
  const press = async (key: string) => {
    const target = at('[data-ds-row-key]');
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
    target?.dispatchEvent(event);
    log.push(String(event.defaultPrevented));
    await note('글쇠 ' + key);
  };
  await note('켬');
  for (const key of ['x', 'Enter', ' ']) await press(key);
  await click('[data-ds-row-key] td:nth-child(2)');
  await click('[data-ds-preview-step="1"]');
  await click('[data-ds-preview-step="1"]');
  await click('[data-ds-preview-step="-1"]');
  await click('[data-ds-page-next]');
  await click('[data-ds-page-prev]');
  await click('[data-ds-page-prev]');
  await change('type', 'brand');
  await change('status', 'active');
  await change('status', '');
  await submit(' 문짝 ');
  await click('tbody [data-ds-row-key]:nth-of-type(3)');
  await click('[data-ds-preview-step="1"]');
  await click('tbody [data-ds-type]');
  await submit('none');
  await submit('fail');
  await submit('  ');
  await click('nav [data-ds-type="build_rule"]');
  await click('[data-ds-chip-toggle]');
  await click('[data-ds-type="glossary"]');
  await click('[data-ds-chip-toggle]');
  await click('nav [data-ds-search-all]');
  await change('sort', 'fail');
  replace.mockRestore();
  return log;
}

function startOld(): void {
  const globals = window as unknown as Record<string, unknown>;
  delete globals.__FOMS_DS_SEARCH_BOUND;
  delete globals.FOMS_DS_SEARCH_PREVIEW;
  oldFunctions('FOMS_DS_SEARCH_PREVIEW', 'brain-view.js', 'brain-dom.js', 'ds/ds-search-view.js', 'ds/ds-search-rows.js',
               'ds/ds-search-preview.js', 'ds/ds-search.js');
}

async function startNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/knowledge/search/main');
}

afterEach(() => vi.unstubAllGlobals());

describe('찾기 화면', () => {
  it('켠 뒤와 누른 뒤마다 옛 화면과 같다', async () => {
    const setups = [screen('table', '', '', true, true), screen('table', '', 'build_rule', false, false),
                    screen('search', '문짝', '', true, false), screen('search', '', '', false, true),
                    screen('search', 'fail', '', false, false)];
    for (const setup of setups) {
      const before = await walk(startOld, setup);
      const after = await walk(startNew, setup);
      expect(after).toEqual(before);
      expect(after.join()).toContain('요청 /api/brain/items/common/');
    }
  });

  it('계산이 옛것과 같다', () => {
    const old = oldFunctions('FOMS_DS_SEARCH_VIEW', 'ds/ds-search-view.js');
    const pick = new Picker(7);
    const words = [undefined, null, '', 'active', 'draft', 'retired', 'confirmed', 'observed', 'A', 'B', 'common', 'build_rule', 'x', 0, 3, '2026-11-12'];
    const names = ['key', 'name', 'type', 'layer', 'brand', 'status', 'confidence', 'grade', 'usage_count', 'checked_at', 'stale_after',
                   'stale', 'needs_check', 'open_changes', 'conflicts'];
    const same = view as unknown as Record<string, (...given: unknown[]) => unknown>;
    for (let i = 0; i < 400; i += 1) {
      const item = Object.fromEntries(names.map((n) => [n, pick.one(words)]));
      const icons = pick.one([undefined, { build_rule: 'build' }]);
      expect(same.rowModel!(item, DISPLAY, icons)).toEqual(old.rowModel!(item, DISPLAY, icons));
      const [a, b, c] = [pick.one(words), pick.one(words), pick.one(words)];
      for (const [name, given] of [['num', [a]], ['shortDay', [a]], ['toneCls', [a]], ['label', [DISPLAY, 'layers', a]],
                                   ['pagerText', [a, b, c, 'x']], ['pageQuery', [pick.one(['table', 'search']), a]],
                                   ['previewPos', [a, b]], ['stepIndex', [a, b, c]], ['dueText', [item]]] as [string, unknown[]][]) {
        expect(same[name]!(...given)).toEqual(old[name]!(...given));
      }
      const counts = pick.one([null, {}, { cs_draft: a, erp_action: b, chatbot: c }]);
      expect(same.usageBars!(counts)).toEqual(old.usageBars!(counts));
    }
    for (const nothing of [null, undefined]) {
      expect(same.rowModel!(nothing, nothing, nothing)).toEqual(old.rowModel!(nothing, nothing, nothing));
    }
  });
});
