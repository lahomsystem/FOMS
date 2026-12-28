// 생산 줄로 돌아오기(static/js/production/foms-production-row-return.js)를 작은 가짜 화면에서 돌린다 — 누른 줄 기록 → 시트의 '생산' → 첫 화면 복귀.
// tests/domains/test_production_row_return_1222.py 가 부른다. stdout JSON {opening, scrolled, rowTop, kept}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const want = JSON.parse(process.argv[2]); // {home: 생산 첫 화면 주소, back: '생산'을 눌러 돌아왔나, pressedTop: 누른 때 줄 높이, freshTop: 새로 뜬 첫 화면의 줄 높이}
if (!want.home) throw new Error('want.home(생산 첫 화면 주소)을 넘겨야 합니다');
const code = fs.readFileSync(path.resolve(__dirname, '..', '..', 'static/js/production/foms-production-row-return.js'), 'utf8');
const SHEET = '/erp/production/sheet/7';
const HOME = want.home;
const store = {};
const storage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; }, removeItem: (k) => { delete store[k]; } };

function load(pathname, search, rowTop) {
  const page = { top: rowTop, scrolled: 0, on: {}, backOn: null, back: null };
  const set = new Set();
  // 줄 넷 — 주문 5 · 6 · 7 · 7(같은 주문이 두 묶음에 선 꼴). 누르는 것은 맨 끝 줄이고 앞 줄들은 90px 씩 위에 있다
  const links = [5, 6, 7, 7].map((id, i, all) => {
    const mine = i === all.length - 1;
    const row = { getBoundingClientRect: () => ({ top: page.top - (all.length - 1 - i) * 90 }),
      classList: { add: (c) => { if (mine) { set.add(c); } }, remove: (c) => { if (mine) { set.delete(c); } }, contains: (c) => mine && set.has(c) } };
    // 링크는 제 상자가 0 (display: contents) — 줄 상자로 재지 않으면 높이가 어긋난다
    const a = { pathname: '/erp/production/sheet/' + id, origin: 'http://x', target: '', getBoundingClientRect: () => ({ top: 0 }),
      closest: (s) => (s === 'a[href]' ? a : s.indexOf('.fph-dr') === 0 ? row : null) };
    return a;
  });
  const link = links[links.length - 1];
  const root = { contains: () => true, querySelectorAll: () => links };
  const isHome = pathname === HOME;
  if (!isHome) { page.back = { pathname: HOME, href: HOME, setAttribute: (k, v) => { page.back[k] = v; }, addEventListener: (n, f) => { page.backOn = f; } }; }
  const doc = {
    referrer: '', readyState: 'complete', contains: () => true, querySelectorAll: () => [],
    querySelector: (s) => (s === '[data-foms-prod-home]' && isHome ? root : s === '[data-foms-prod-back]' ? page.back : null),
    addEventListener: (n, f) => { page.on[n] = f; },
  };
  const win = { sessionStorage: storage, location: { pathname, search, origin: 'http://x' }, setTimeout: (f, ms) => { if (ms < 1000) { f(); } }, addEventListener: () => {},
    requestAnimationFrame: (f) => f(), scrollBy: (o) => { if (o.behavior !== 'instant') { throw new Error('미끄러지면 안 된다'); } page.scrolled += o.top; page.top -= o.top; } };
  vm.runInNewContext(code, { window: win, document: doc, URL, Date, JSON, Math, performance: undefined });
  page.press = () => page.on.click({ target: link, button: 0, preventDefault: () => {} });
  page.opening = () => set.has('is-opening');
  return page;
}

// 손가락이 작은 단추로 끌려간 누름: 줄 상자 y 0 ~ 87, 단추 x 300 ~ 350 · y 57 ~ 78. at = 정말 닿은 자리(under = 그 자리에 있는 것)
function pulled(at, under) {
  const doc = { referrer: '', readyState: 'complete', contains: () => true, querySelectorAll: () => [], addEventListener: () => {} };
  const on = {};
  const out = { opened: 0, stopped: false };
  const rowLink = { click: () => { out.opened += 1; } };
  const row = { matches: () => false, querySelector: () => rowLink, contains: () => true };
  const btn = { closest: () => btn, contains: (x) => x === btn, getBoundingClientRect: () => ({ left: 300, right: 350, top: 57, bottom: 78 }) };
  const blank = { closest: () => row };
  btn.closest = (s) => (s.indexOf('button') === 0 ? btn : row);
  doc.querySelector = (s) => (s === '[data-foms-prod-home]' ? { contains: () => true, querySelectorAll: () => [] } : null);
  doc.elementFromPoint = () => (under === 'btn' ? btn : blank);
  const win = { sessionStorage: { getItem: () => null }, location: { pathname: HOME, search: '', origin: 'http://x' }, addEventListener: (n, f) => { on[n] = f; } };
  vm.runInNewContext(code, { window: win, document: doc, URL, Date, JSON, Math, performance: undefined });
  if (at) { on.touchstart({ touches: [{ clientX: at[0], clientY: at[1] }] }); }
  on.click({ target: btn, preventDefault: () => {}, stopImmediatePropagation: () => { out.stopped = true; } });
  return out;
}
if (want.pull) { process.stdout.write(JSON.stringify(pulled(want.pull.at, want.pull.under))); process.exit(0); }

const first = load(HOME, '?day=2026-12-24', want.pressedTop);
first.press();
const sheet = load(SHEET, '', 0);
if (want.back) { sheet.backOn(); }
const again = load(HOME, '?day=2026-12-24', want.freshTop);
process.stdout.write(JSON.stringify({ opening: first.opening(), backHref: sheet.back.href, scrolled: again.scrolled, rowTop: again.top }));
