/** 알림 글 · 알림 띠 · 더 보기 메뉴 · 끌어 놓는 칸 · 화면 크기가 옛 스크립트와 같은지 본다. */

import { describe, expect, test } from 'vitest';
import type { Plan } from '../../../frontend/drawing_wizard/v2/types';
import type { View } from '../../../frontend/drawing_wizard/v2/parts';
import { picture } from './part-kit';
import { fakeApi, sameV2, SETTINGS, sheetWith, type Kit } from './v2-kit';

const PAGE = `<div id="dws-v2-banner" hidden></div><span id="dws-save-status"></span><div id="dws-v2-tabstatus"></div><b id="dws-customer"></b>
<button data-v2-mode="free"></button><button data-v2-mode="auto"></button><button id="target"></button><button id="locked" disabled></button>
<div class="dws-v2-more"><button id="dws-v2-more"></button><div id="dws-v2-more-menu" hidden><button data-v2-for="target"><i>가</i></button><button data-v2-for="locked"></button><button data-v2-for="없음"></button></div></div>
<button id="dws-v2-drop"></button><div class="dws-v2-legend"></div><div id="dws-stage-wrap"></div>
<select id="dws-v2-zoom"><option value="cur"></option><option value="fit"></option><option value="50"></option><option value="100"></option></select>`;
const REASONS = ['button', 'mode', 'banner', 'unpin', 'unpick', 'style', 'size', 'removed', 'added', 'batch', 'late', 'trimmed', 'moved', 'text', 'pin', 'template', 'open', 'setting', 'labels', '모름'];

function open(kit: Kit, page = PAGE) {
  document.body.innerHTML = page;
  const sheet = sheetWith([picture('a', { part: { label: '정면·내부', src: 'user' } }), picture('p', { part: { label: '사진', src: 'user' } })], { product_name: ' 몰딩 ', construction_date: '2026-01-02' }), fake = fakeApi(sheet);
  Object.defineProperty(document.getElementById('dws-stage-wrap') ?? {}, 'offsetWidth', { value: 640 });
  kit.chrome.init(fake.api);
  const plan = (more: Partial<Plan> = {}): Plan => ({ ...kit.plan.build(sheet, { items: (imgs) => imgs.map((o, order) => ({ id: o.id, nw: 900, nh: 700, tx: 20, order })), baseline: () => ({}), productText: '', settings: SETTINGS }), laid: true, ...more });
  const view = (more: Partial<View> = {}): View => ({ sheet, plan: plan(), pct: { a: 1.2 }, minId: 'a', minPct: 1.2, autoPhoto: {}, sheets: 1, mode: 'auto', settings: SETTINGS, arrangedOn: '', layer: null, badges: null, pageTotal: null, ...more });
  const at = (id: string): HTMLElement => document.getElementById(id)!;
  return { ...fake, sheet, plan, view, at };
}

test('배치 결과를 알리는 글', async () => {
  const seen = await sameV2((kit) => {
    const { plan } = open(kit), out: Record<string, string> = {};
    for (const reason of REASONS) for (const fixed of [0, 2]) for (const stay of [0, 3]) for (const pick of ['', 'column'] as const) {
      const made = plan({ stay, pick });
      made.g = { ...made.g, fixed: fixed ? { a: true, b: true } : {} };
      for (const d of [null, { n: 0, any: false }, { n: 0, any: true }, { n: 4, any: true }]) for (const [removed, freed] of [[0, 0], [2, 1]] as const) {
        out[[reason, fixed, stay, pick, d && `${d.n}${d.any}`, removed].join()] = kit.chrome.arrangeText(reason, d as Parameters<Kit['chrome']['arrangeText']>[1], made, removed, freed);
      }
    }
    return out;
  });
  expect(seen['button,2,3,,4true,2']).toBe('그림 4장을 칸에 맞춰 다시 놓았어요 · 되돌리기 Ctrl+Z · 서로 겹친 고정 그림 1장은 풀어 다시 놓았어요 · 고정된 그림 2장은 그 자리에 두었어요([고정 풀고 모두 다시]) · 그림 밖 메모 3개는 비켜 놓았어요');
  expect(seen['added,0,0,,4true,0']).toBe('');
});

describe('알림 띠', () => {
  test('그림 없음 · 예전 그대로 · 작은 그림 · 작은 글자 · 다 됨', async () => {
    const seen = await sameV2((kit) => {
      const page = open(kit), out: string[] = [], plain = page.plan(), res = plain.out[plain.out.best as 'band']!;
      const draw = (view: View): void => {
        const banner = page.at('dws-v2-banner');
        kit.chrome.render(Object.assign(view, { arranged: view.arrangedOn ? { sheetId: view.arrangedOn } : null }));
        out.push(banner.outerHTML);
        banner.querySelectorAll('button').forEach((one) => { one.click(); });
      };
      const scored = (minText: number | null): Plan => ({ ...plain, out: { ...plain.out, band: { ...res, minText }, column: { ...res, minText } } });
      for (const canSave of [true, false]) {
        page.now.canSave = canSave;
        [{}, { arrangedOn: 's1' }, { arrangedOn: 's9' }, { sheet: null, plan: null }, { sheet: { ...page.sheet, objects: [] } }, { plan: page.plan({ laid: false }) }, { minPct: 0.3, pct: { a: 0.3 } }, { minPct: 0.3, pct: { a: 9 } }, { minPct: null },
          { plan: scored(3) }, { plan: scored(3), minPct: 0.3, pct: { a: 0.3 } }, { plan: scored(null) }].forEach((more) => { draw(page.view(more)); });
      }
      return { out, log: page.log };
    });
    const text = seen.out.join();
    ['banner-gray', '예전 화면에서 놓은 그대로예요', '치수 글자가 3px 로 작아요', '가장 작은 그림이 30%예요', '실측 사진 1장', '로 커져요'].forEach((one) => { expect(text).toContain(one); });
    expect(seen.log).toContainEqual(['되돌림']);
    expect(seen.log).toContainEqual(['배치', 'banner', { undo: true, photo: true }]);
  });

  test('손님 이름 옆의 제품과 시공일 · 배치 방식 단추 · 화면 크기', async () => {
    const seen = await sameV2((kit) => {
      const page = open(kit), all: string[] = [];
      [1, 0.5, 0.83].forEach((zoom, n) => {
        page.now.zoom = zoom;
        if (n) Object.assign(page.sheet.form, { product_name: '', construction_date: n === 1 ? '2026-01-02' : '' });
        kit.chrome.render(page.view({ mode: n ? 'free' : 'auto' }));
        all.push(document.body.innerHTML, (page.at('dws-v2-zoom') as HTMLSelectElement).value);
      });
      return all;
    });
    expect([seen[1], seen[3], seen[5]]).toEqual(['100', '50', 'cur']);
    expect(seen[0]).toContain('(CLAUDE-TEST-손님) 몰딩 · 시공 2026-01-02');
  });
});

test('더 보기 메뉴 · 끌어 놓는 칸 · 화면 크기 고르기 · 배치 방식', async () => {
  const { shown, log } = await sameV2((kit) => {
    const page = open(kit), states: unknown[] = [], menu = page.at('dws-v2-more-menu'), state = (): void => { states.push([menu.hidden, page.at('dws-v2-more').getAttribute('aria-expanded'), page.at('dws-v2-drop').className]); };
    const openMenu = (): void => { page.at('dws-v2-more').click(); state(); };
    ['target', 'locked'].forEach((id) => { page.at(id).addEventListener('click', () => { page.log.push([id]); }); });
    openMenu();
    openMenu();
    ['[data-v2-for="target"] i', '[data-v2-for="locked"]', '[data-v2-for="없음"]', '#dws-customer', '#dws-v2-more-menu'].forEach((what) => { if (menu.hidden) openMenu(); document.querySelector<HTMLElement>(what)!.click(); state(); });
    ['Enter', 'Escape'].forEach((key) => { document.dispatchEvent(new KeyboardEvent('keydown', { key })); state(); });
    const drop = page.at('dws-v2-drop');
    drop.click();
    ([['dragover'], ['dragleave'], ['dragover'], ['drop', [1, 2]], ['drop', []], ['drop']] as [string, number[]?][]).forEach(([name, files]) => {
      const event = new Event(name, { bubbles: true, cancelable: true });
      Object.defineProperty(event, 'dataTransfer', { value: files ? { files } : null });
      drop.dispatchEvent(event);
      states.push(event.defaultPrevented);
      state();
    });
    const zoom = page.at('dws-v2-zoom') as HTMLSelectElement;
    ['fit', 'cur', '50'].forEach((value) => { zoom.value = value; zoom.dispatchEvent(new Event('change')); });
    document.querySelectorAll<HTMLElement>('[data-v2-mode]').forEach((one) => { one.click(); });
    return { shown: [states, page.at('dws-v2-tabstatus').innerHTML], log: page.log };
  });
  expect(shown[1]).toContain('dws-save-status');
  expect(log).toEqual([['target'], ['파일 고르기'], ['파일', 2], ['폭 맞춤'], ['새로 그림'], ['새로 그림'], ['확대', 0.5], ['새로 그림'], ['방식', 'free', true], ['방식', 'auto', true]]);
});

test('자리가 없는 화면에서도 멈추지 않는다', async () => {
  expect(await sameV2((kit) => { const page = open(kit, ''); kit.chrome.render(page.view()); return document.body.innerHTML; })).toBe('');
});
