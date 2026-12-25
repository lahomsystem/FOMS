/** 지식 상세 화면 — 옛 스크립트를 켠 화면과 새 코드를 켠 화면이 켠 뒤 · 누른 뒤마다 같은지, 계산 함수가 같은 값을 내는지 견준다. */
import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, test, vi } from 'vitest';

import * as graph from '../../../frontend/knowledge/item/graph-view';
import { DISPLAY, fakeFetch, fakeGraph, log, pageHtml, replies, settle, taps } from './item-page';
import { oldFunctions, Picker } from './old-screen';

const OLD = ['brain-view.js', 'brain-dom.js', 'brain-review-view.js', 'ds/ds-search-view.js', 'ds/ds-item.js',
             'brain-item-actions.js', 'brain-graph-view.js', 'brain-neighbours.js'];

/** `new Function` 안에서는 import() 를 못 쓰므로, 옛 그림 파일의 그 한 군데만 시험이 대신 불러 준다. */
function runOld(): void {
  oldFunctions('FOMS_BRAIN_GRAPH', ...OLD.filter((file) => file !== 'brain-neighbours.js'));
  const source = readFileSync('static/js/brain/brain-neighbours.js', 'utf8').replace('await import(', 'await globalThis.oldImport(');
  new Function('module', source)(undefined);
}

interface Setup { usage: boolean; save: string; hash: string; answers?: { status: number; body: unknown }[] }

const one = <T extends Element = HTMLElement>(selector: string) => document.querySelector<T>(selector)!;
const press = (selector: string) => () => { document.querySelector<HTMLElement>(selector)?.click(); };
const type = (name: string, value: string) => () => { one<HTMLInputElement>(`[name="${name}"]`).value = value; };
const send = () => { one<HTMLFormElement>('form').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })); };
const key = (name: string) => () => {
  one('[data-ds-item-tabs]').dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
};
const tap = (name: string, at: number, id: string | null) => () => {
  const found = taps.filter((given) => given[0] === name)[at];
  const api = (globalThis as { lastGraph?: { getElementById(id: string): unknown } }).lastGraph;
  if (!found) return;
  (found[found.length - 1] as (e: unknown) => void)({ target: id === null ? api : api!.getElementById(id) });
};
const answer = (body: unknown, status = 200) => () => { replies.push({ status, body }); };
const ok = (data: unknown) => ({ success: true, data, error: null });
const no = (error: string, data: unknown = null) => ({ success: false, data, error });

function snapshot(): unknown {
  const values = Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea')).map((box) => box.value);
  const at = document.activeElement;
  return { html: document.body.innerHTML, values, focus: at ? at.id + '/' + at.getAttribute('name') : '', log: log.splice(0) };
}

async function walk(start: () => unknown, setup: Setup, steps: (() => void)[]): Promise<unknown[]> {
  delete (window as unknown as Record<string, unknown>).__FOMS_DS_ITEM_BOUND;
  delete (window as unknown as Record<string, unknown>).__FOMS_BRAIN_ITEM_ACTIONS_BOUND;
  delete (window as unknown as Record<string, unknown>).__FOMS_BRAIN_NB_BOUND;
  window.location.hash = setup.hash;
  document.body.innerHTML = pageHtml(setup.usage, setup.save);
  log.length = 0;
  taps.length = 0;
  replies.length = 0;
  replies.push(...(setup.answers || []));
  const heard = (event: Event) => { log.push([event.type, (event.target as Element).id]); };
  document.addEventListener('shown.bs.tab', heard);
  document.addEventListener('hidden.bs.tab', heard);
  await start();
  await settle();
  const seen = [snapshot()];
  for (const step of steps) {
    step();
    await settle();
    seen.push(snapshot());
  }
  document.removeEventListener('shown.bs.tab', heard);
  document.removeEventListener('hidden.bs.tab', heard);
  return seen;
}

async function compare(setup: Setup, steps: (() => void)[]): Promise<unknown[]> {
  const old = await walk(runOld, setup, steps);
  const now = await walk(async () => { vi.resetModules(); await import('../../../frontend/knowledge/item/main'); }, setup, steps);
  expect(now.length).toBe(steps.length + 1);
  now.forEach((screen, i) => expect(screen, `${i}번째 화면`).toEqual(old[i]));
  return now;
}

beforeEach(() => {
  fakeFetch();
  vi.stubGlobal('fakeGraph', fakeGraph);
  vi.stubGlobal('oldImport', (url: string) => import(/* @vite-ignore */ url));
  Element.prototype.scrollIntoView = function (this: Element) { log.push(['scroll', this.getAttribute('data-brain-nb-key')]); };
});

describe('지식 상세 화면', () => {
  test('탭 · 화살표 · 쓰인 곳 · 되돌리기 목록이 옛 화면과 같다', async () => {
    const steps = [press('#brain-card-history-btn'), press('#brain-card-main-btn'), press('[data-ds-item-open]'), key('ArrowRight'),
                   key('ArrowRight'), key('ArrowLeft'), key('Enter'), press('#brain-card-brain3d-btn'),
                   press('[data-ds-item-rollback-toggle]'), press('[data-ds-item-rollback-toggle]')];
    await compare({ usage: true, save: '저장', hash: '' }, steps);
    await compare({ usage: false, save: '저장', hash: '#history' }, [press('#brain-card-main-btn')]);
    await compare({ usage: true, save: '저장', hash: '', answers: [{ status: 200, body: ok({ by_reader: {}, recent: [], erp_links: [] }) }] }, []);
    await compare({ usage: true, save: '저장', hash: '', answers: [{ status: 500, body: no('서버가 답하지 않았습니다.') }] }, []);
    await compare({ usage: true, save: '저장', hash: '', answers: [{ status: 200, body: ok({}) }] }, []);
  });

  test('제안 단추 · 보내기 · 경고 · 되돌리기가 옛 화면과 같다', async () => {
    const edit = press('[data-brain-propose-open="propose_edit"]');
    const sent = await compare({ usage: false, save: '승인 요청', hash: '' }, [
      edit, send, type('reason', '치수 바로잡기'), send, type('text', '문이 옆으로 열립니다.'), type('width', '650'), type('tags', '문, 방'),
      answer(ok({ message: '확인해 주세요.', ask: true, warnings: ['전화번호처럼 보이는 글'] })), send, send,
      edit, type('reason', '다시'), type('name', ''), answer(no('보낼 수 없습니다.', { problems: ['width: 너무 큽니다'] }), 400), send,
      answer(no('권한이 없습니다.'), 403), send, send,
      press('[data-brain-propose-open="propose_retire"]'), type('reason', '안 씀'), send,
      press('[data-brain-propose-open="propose_delete"]'), press('[data-brain-propose-cancel]'),
      press('[data-ds-item-rollback-toggle]'), press('[data-brain-rollback-to]'),
      answer(no('버전이 바뀌었습니다.'), 409), press('[data-brain-rollback-to]'),
    ]);
    for (const seen of ['그래도 저장', '\\"ack\\":true', '승인 대기에서 보기', '바뀐 항목이 없습니다.', 'item_rollback']) {
      expect(JSON.stringify(sent)).toContain(seen);
    }
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => { log.push('reload'); });
    const screens = await compare({ usage: false, save: '저장', hash: '#brain-card-propose' }, [
      type('reason', '바로 반영'), type('text', '새 글'), answer(ok({ message: '저장했습니다.', applied: true })), send,
    ]);
    await new Promise((done) => setTimeout(done, 700));
    expect(screens.length).toBe(5);
    expect(reload).toHaveBeenCalledTimes(2);
    reload.mockRestore();
  });

  test('연결된 지식 — 그림 · 목록 · 단계 · 종류 칩 · 고르기가 옛 화면과 같다', async () => {
    const pick = (id: string) => press(`[data-brain-nb-select="${id}"]`);
    const chip = (kind: string) => press(`[data-brain-nb-kind="${kind}"]`);
    const screens = await compare({ usage: false, save: '저장', hash: '' }, [
      press('#brain-card-neighbours-btn'), pick('common/fit'), tap('tap', 0, 'common/fit'), tap('tap', 1, null),
      press('[data-brain-nb-depth="2"]'), pick('common/slide'), chip('applies_to'), chip('requires'), chip('applies_to'),
      press('[data-brain-nb-depth="1"]'), tap('dbltap', 0, 'common/door'), press('#brain-card-main-btn'), press('#brain-card-neighbours-btn'),
      pick('common/fit'), answer(no('연결을 불러오지 못했습니다.'), 500), press('[data-brain-nb-depth="2"]'),
    ]);
    for (const seen of ['layout', 'is-selected', 'is-lit', '"resize"', '연결을 불러오지 못했습니다.', 'kinds=']) {
      expect(JSON.stringify(screens)).toContain(seen.split('"').join(''));
    }
    await compare({ usage: false, save: '저장', hash: '#neighbours' }, []);
    vi.stubGlobal('fakeGraph', undefined);
    await compare({ usage: false, save: '저장', hash: '' }, [press('#brain-card-neighbours-btn'), pick('common/fit')]);
  });
});

describe('연결 그림 계산', () => {
  test('값을 섞어도 옛 함수와 같은 것을 낸다', () => {
    const old = oldFunctions('FOMS_BRAIN_GRAPH', 'brain-graph-view.js');
    const pick = new Picker(7);
    const keys = ['', 'common/a', 'calc:a b', '가/나'];
    const kinds = ['applies_to', 'requires', 'excludes', 'unknown'];
    const types = ['product_line', 'build_rule', 'none'];
    const point = () => ({ key: pick.one(keys), name: pick.one(['', '하', '가', 'b']), type: pick.one(types),
                           status: pick.one([undefined, 'draft', 'retired', 'active']), stale: pick.one([true, false, undefined]) });
    for (let i = 0; i < 300; i += 1) {
      const items = Array.from({ length: pick.number(4) }, () => ({ ...point(), depth: 1 + pick.number(2), via: [] }));
      const edges = Array.from({ length: pick.number(4) }, () => ({ kind: pick.one(kinds), from: pick.one(keys), to: pick.one(keys) }));
      const counts = pick.one([null, {}, { applies_to: pick.number(3), requires: 1 }, { unknown: 2 }]);
      const active = pick.one([null, [], pick.some(kinds, 3)]);
      const order = pick.one([null, undefined, kinds, ['requires']]);
      const display = pick.one([DISPLAY, {}]) as unknown as Parameters<typeof graph.aroundElements>[1];
      const query = { key: pick.one(keys), kinds: active, depth: pick.one([undefined, 0, 1, 2, 5]), limit: pick.one([0, 1.7, 60, -3]) };
      const data = { start: point(), items, edges };
      const kind = pick.one(kinds);
      const available = pick.some(kinds, 4);
      expect(graph.aroundParams(query)).toEqual(old.aroundParams!(query));
      expect(graph.aroundElements(data, display)).toEqual(old.aroundElements!(data, display));
      const tally = counts as Record<string, number> | null;
      expect(graph.chipModel(tally, display, active, order)).toEqual(old.chipModel!(counts, display, active, order));
      expect(graph.toggleKind(active, kind, available)).toEqual(old.toggleKind!(active, kind, available));
      const at = pick.one(keys);
      expect(graph.related(edges, at)).toEqual(old.related!(edges, at));
      expect(graph.listRows(data)).toEqual(old.listRows!(data));
      const font = pick.one([null, '', 'serif']);
      expect(graph.graphStyle(font)).toEqual(old.graphStyle!(font));
    }
  });
});
