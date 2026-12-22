// 생산 줄로 돌아오기(static/js/production/foms-production-row-return.js)를 작은 가짜 화면에서 돌린다 — 누른 줄 기록 → 시트의 '생산' → 첫 화면 복귀.
// tests/domains/test_production_row_return_1222.py 가 부른다. stdout JSON {opening, scrolled, rowTop, kept}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const want = JSON.parse(process.argv[2]); // {back: '생산'을 눌러 돌아왔나, pressedTop: 누른 때 줄 높이, freshTop: 새로 뜬 첫 화면의 줄 높이}
const code = fs.readFileSync(path.resolve(__dirname, '..', '..', 'static/js/production/foms-production-row-return.js'), 'utf8');
const SHEET = '/erp/production/sheet/7';
const HOME = '/erp/production/home';
const store = {};
const storage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; }, removeItem: (k) => { delete store[k]; } };

function load(pathname, search, rowTop) {
  const page = { top: rowTop, scrolled: 0, on: {}, backOn: null, back: null };
  const set = new Set();
  const row = { getBoundingClientRect: () => ({ top: page.top }), classList: { add: (c) => set.add(c), remove: (c) => set.delete(c), contains: (c) => set.has(c) } };
  // 링크는 제 상자가 0 (display: contents) — 줄 상자로 재지 않으면 높이가 어긋난다
  const link = { pathname: SHEET, origin: 'http://x', target: '', getBoundingClientRect: () => ({ top: 0 }), closest: (s) => (s === 'a[href]' ? link : s.indexOf('.fph-dr') === 0 ? row : null) };
  const root = { contains: () => true, querySelectorAll: () => [link] };
  const isHome = pathname === HOME;
  if (!isHome) { page.back = { pathname: HOME, href: HOME, setAttribute: (k, v) => { page.back[k] = v; }, addEventListener: (n, f) => { page.backOn = f; } }; }
  const doc = {
    referrer: '', readyState: 'complete', contains: () => true, querySelectorAll: () => [],
    querySelector: (s) => (s === '[data-foms-prod-home]' && isHome ? root : s === '[data-foms-prod-back]' ? page.back : null),
    addEventListener: (n, f) => { page.on[n] = f; },
  };
  const win = { sessionStorage: storage, location: { pathname, search, origin: 'http://x' }, setTimeout: (f, ms) => { if (ms < 1000) { f(); } }, addEventListener: () => {},
    requestAnimationFrame: (f) => f(), scrollBy: (x, y) => { page.scrolled += y; page.top -= y; } };
  vm.runInNewContext(code, { window: win, document: doc, URL, Date, JSON, Math, performance: undefined });
  page.press = () => page.on.click({ target: link, button: 0, preventDefault: () => {} });
  page.opening = () => set.has('is-opening');
  return page;
}

const first = load(HOME, '?day=2026-12-24', want.pressedTop);
first.press();
const sheet = load(SHEET, '', 0);
if (want.back) { sheet.backOn(); }
const again = load(HOME, '?day=2026-12-24', want.freshTop);
process.stdout.write(JSON.stringify({ opening: first.opening(), backHref: sheet.back.href, scrolled: again.scrolled, rowTop: again.top }));
