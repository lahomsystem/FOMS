/** 틀 화면과 함께 쓰는 요소가 옛 화면과 똑같이 만들어지고 똑같이 움직이는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Display, Item } from '../../../frontend/knowledge/lib/types';
import { itemRow, typeChip } from '../../../frontend/knowledge/shell/dom';
import { startFrame } from '../../../frontend/knowledge/shell/frame';
import { details } from '../../../frontend/knowledge/shell/words';
import { oldFunctions } from './old-screen';

const old = oldFunctions('FOMS_BRAIN_DOM', 'brain-view.js', 'brain-dom.js');
const words = oldFunctions('FOMS_DS_WORDS', 'ds/ds-words.js');
const DISPLAY: Display = { types: { door: { label: '문짝', color: '#111', icon: 'fa-door' } }, statuses: { retired: '사용 중지' }, confidences: { confirmed: '확정' } };
const html = (node: unknown): string | null => (node ? (node as HTMLElement).outerHTML : null);

const FRAME = `<div data-ds-shell data-ds-uid="7" data-ds-section="inbox" data-badge-url="/count">
  <nav data-ds-tabs><a data-ds-tab="inbox">승인 대기 <b data-ds-count="inbox">0</b></a><a data-ds-tab="ask" aria-current="page" class="is-active">물어보기</a></nav>
  <form data-ds-search><input name="q"></form>
  <button data-ds-me-toggle>나</button><div data-ds-me-panel hidden><i>이름</i></div><p>바깥</p></div>`;

/** 옛 스크립트나 새 코드로 틀을 한 번 켜고, 누를 때마다 화면이 어떻게 됐는지 적는다. */
async function walk(start: () => void): Promise<string[]> {
  document.body.innerHTML = FRAME;
  delete (window as unknown as Record<string, unknown>).__FOMS_DS_SHELL_BOUND;
  start();
  await new Promise((done) => setTimeout(done));
  const seen = [document.body.innerHTML];
  const at = (selector: string): HTMLElement => document.querySelector<HTMLElement>(selector)!;
  const note = (): void => {
    seen.push(`${at('[data-ds-me-panel]').hidden} ${at('[data-ds-me-toggle]').outerHTML} ${document.activeElement?.outerHTML}`);
  };
  at('[data-ds-me-toggle]').click(); note();
  at('[data-ds-me-panel] i').click(); note();
  at('p').click(); note();
  at('[data-ds-me-toggle]').click(); note();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); note();
  const input = at('input') as HTMLInputElement;
  for (const text of ['  ', ' 문짝 ', '가'.repeat(120)]) {
    input.value = text;
    const submit = new Event('submit', { cancelable: true });
    at('form').addEventListener('submit', (event) => { seen.push(String(event.defaultPrevented)); event.preventDefault(); }, { once: true });
    at('form').dispatchEvent(submit);
    seen.push(input.value); note();
  }
  return seen.map((line) => line.replace(' data-ds-shell-ready="1"', ''));
}

afterEach(() => vi.unstubAllGlobals());

describe('화면 틀', () => {
  it('탭 · 찾기 · 나 창 · 승인 대기 수가 옛 화면과 같게 움직인다', async () => {
    for (const total of [0, 12, 1200, '글']) {
      vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ success: true, data: { total } }))));
      const before = await walk(() => { oldFunctions('FOMS_DS_SHELL', 'ds/ds-shell.js'); });
      const after = await walk(() => startFrame(document.querySelector<HTMLElement>('[data-ds-shell]')!));
      expect(after).toEqual(before);
      expect(after.join()).toContain('aria-expanded="true"');
    }
  });

  it('다른 화면에서 맞춘 화면 크기를 옛 화면과 같게 받는다', () => {
    const start = (run: () => void, kept: string): string => {
      const root = document.documentElement;
      for (const name of root.getAttributeNames()) root.removeAttribute(name);
      for (const kind of ['pc', 'touch']) localStorage.setItem(`foms-ui-zoom:7:${kind}`, kept);
      document.body.innerHTML = '<div data-ds-shell data-ds-uid="7"></div>';
      delete (window as unknown as Record<string, unknown>).__FOMS_DS_SHELL_BOUND;
      run();
      return root.getAttributeNames().map((name) => `${name}=${root.getAttribute(name)}`).join(' ');
    };
    const seen = new Set<string>();
    for (const kept of ['80', '100', '125', '10', '900', '글', '']) {
      const before = start(() => { oldFunctions('FOMS_DS_SHELL', 'ds/ds-shell.js'); }, kept);
      const after = start(() => startFrame(document.querySelector<HTMLElement>('[data-ds-shell]')!), kept);
      expect(after).toBe(before);
      seen.add(after);
    }
    expect([...seen].join()).toContain('data-foms-ui-zoom=0.8');
    localStorage.clear();
  });

  it('승인 대기 수를 받는 주소가 없으면 묻지 않는다', () => {
    const fetching = vi.fn();
    vi.stubGlobal('fetch', fetching);
    document.body.innerHTML = '<div data-ds-shell></div>';
    startFrame(document.querySelector<HTMLElement>('[data-ds-shell]')!);
    expect(fetching).not.toHaveBeenCalled();
  });
});

describe('함께 쓰는 요소', () => {
  it('유형 칩이 같다', () => {
    for (const type of ['door', 'none']) for (const href of [undefined, '', '/brain/items/k']) {
      expect(html(typeChip(DISPLAY, type, href))).toBe(html(old.typeChip?.(DISPLAY, type, href)));
    }
  });

  it('지식 한 줄이 같다', () => {
    const items: Partial<Item>[] = [
      {}, { snippet: '앞부분' }, { status: 'retired', confidence: 'confirmed' }, { status: 'draft', confidence: 'none' }];
    for (const more of items) for (const opts of [undefined, { chip: true }, { tag: 'div' as const }]) {
      const item = { key: 'a/b', name: '이름', type: 'door', status: 'active', ...more } as Item;
      const ctx = { display: DISPLAY, itemBase: '/brain/items/' };
      expect(html(itemRow(ctx, item, opts))).toBe(html(old.itemRow?.(ctx, item, opts)));
    }
  });

  it('자세히 칸이 같다', () => {
    const rows: [string, string | null][][] = [[], [['이름', null]], [['이름', 'schema:Brand'], ['빈칸', ''], ['도구', 'risk.check']]];
    for (const list of rows) expect(html(details(list))).toBe(html(words.details?.(list)));
  });
});
