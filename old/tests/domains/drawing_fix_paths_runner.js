// 태블릿 갤러리 '시트 전달'(tablet-drawing-gallery.js + 공용 조각)을 작은 가짜 화면에서 실제로 돌린다
// (node — tests/domains/test_drawing_fix_other_paths.py). 설계서 2026-11-25 D2 · 지휘 M.
// argv: [2]=drawing-fix-send.js [3]=tablet-drawing-gallery.js [4]=시나리오
// 시나리오: tablet_no_memo · tablet_send · tablet_refused
'use strict';
const fs = require('fs');
const [sendSrc, tabletSrc, scenario] = process.argv.slice(2).map((a, i) => (i < 2 ? fs.readFileSync(a, 'utf8') : a));

function el(tag, extra) {
  const node = Object.assign({ tagName: tag, className: '', hidden: false, disabled: false, value: '', id: '', type: '',
    children: [], listeners: {}, attrs: {}, style: {},
    appendChild(c) { node.children.push(c); return c; },
    setAttribute(k, v) { node.attrs[k] = String(v); },
    getAttribute(k) { return k in node.attrs ? node.attrs[k] : null; },
    hasAttribute(k) { return k in node.attrs; },
    addEventListener(n, fn) { (node.listeners[n] = node.listeners[n] || []).push(fn); },
    click() { if (!node.disabled) { (node.listeners.click || []).forEach((fn) => fn({ target: node })); } },
    focus() { node.focused = true; }, remove() {}, closest() { return null; },
    classList: { toggle() {}, contains() { return false; }, add() {}, remove() {} },
    querySelector() { return null; }, querySelectorAll() { return []; } }, extra || {});
  Object.defineProperty(node, 'textContent', { get() { return node._t || node.children.map((c) => c.textContent).join(''); }, set(v) { node._t = v; if (v === '') { node.children = []; } } });
  if (tag === 'dialog') {
    node.showModal = () => { out.dialogs.push(1); setTimeout(() => node.children[2].children[1].click(), 0); };
    node.close = () => (node.listeners.close || []).forEach((fn) => fn());
  }
  return node;
}

const out = { calls: [], dialogs: [], confirms: [], alerts: [] };
const byId = {};
const listeners = {};
global.window = global;
global.document = { readyState: 'complete', body: el('body'),
  getElementById: (id) => byId[id] || null,
  createElement: (t) => el(t),
  createTextNode: (text) => { const n = el('#text'); n.textContent = text; return n; },
  querySelector: (sel) => (sel === '[data-foms-drawing-fix-box]' ? byId.__fixBox || null : null),
  querySelectorAll: () => [],
  addEventListener(n, fn) { (listeners[n] = listeners[n] || []).push(fn); } };
global.localStorage = { getItem: () => null, setItem() {} };
global.matchMedia = () => ({ matches: false, addEventListener() {} });
global.getComputedStyle = () => ({ getPropertyValue: () => '' });
global.confirm = (t) => { out.confirms.push(t); return true; };
global.alert = (t) => { out.alerts.push(t); };
global.location = { reload() { out.reloaded = true; } };
const posts = scenario === 'tablet_refused'
  ? [{ success: false, error: '공장 수정 요청을 [반영 완료]나 [요청 반려]로 처리한 뒤에 보낼 수 있어요.', data: { code: 'FACTORY_REQUEST_OPEN' } }]
  : [{ success: false, error: 'w', data: { code: 'WORKED_DRAWING', warnings: [{ ident: 'sheet:s1', text: '도면 2는 …', line: '' }] } }, { success: true }];
global.fetch = (url, opts) => {
  const method = (opts && opts.method) || 'GET';
  out.calls.push({ method, url, body: opts && opts.body ? JSON.parse(opts.body) : null });
  if (method === 'GET') {
    return Promise.resolve({ json: () => Promise.resolve({ success: true, data: { plan: { changed_line: '바뀐 도면: 도면 2 (고침)', warnings: [] } } }) });
  }
  return Promise.resolve({ status: 200, json: () => Promise.resolve(posts.shift() || { success: true }) });
};
const tick = (ms) => new Promise((r) => setTimeout(r, ms || 260));

eval(sendSrc);   // eslint-disable-line no-eval — 시험 전용: 실제 파일을 그대로 돌린다

(async () => {
  const box = el('div');
  const note = el('textarea', { value: scenario === 'tablet_no_memo' ? '  ' : '문짝 손잡이 위치' });
  const err = el('div', { hidden: true });
  const msg = el('div', { hidden: true });
  box.querySelector = (s) => ({ '[data-foms-drawing-fix-note]': note, '[data-foms-drawing-fix-error]': err,
    '[data-foms-drawing-fix-msg]': msg })[s] || null;
  byId.__fixBox = box;
  eval(tabletSrc);   // eslint-disable-line no-eval
  const btn = el('button', { attrs: { 'data-order-id': '77', 'data-foms-drawing-fix': '', 'data-foms-fix-sheets': 's1,s2' } });
  btn.closest = (s) => (s === '[data-foms-drawing-transfer]' ? btn : null);
  (listeners.click || []).forEach((fn) => fn({ target: btn, preventDefault() {}, stopPropagation() {} }));
  await tick(120);
  out.errorShown = !err.hidden;
  out.message = msg.hidden ? '' : msg.textContent;
  out.focused = !!note.focused;
  await tick(50);
  process.stdout.write(JSON.stringify(out));
})();
