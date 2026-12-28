// [제작 완료]가 거절되거나 끊겼을 때 사람이 보는 글 — 서버가 그린 진짜 작업 시트(argv[2]) 위에서 Node 로.
// tests/domains/test_production_complete_inspect_screens.py 가 부른다. want = argv[3] {order_id, cases: [{scripts, role, replies, reason}]}.
// replies 는 요청 차례대로 쓰는 서버 답([상태, 몸]) 이고, null 이면 연결이 끊긴 것이다. reason 이 있으면 관리자 사유 창에 적어 낸다.
// 결과(stdout JSON) = 경우마다 {alerts: 뜬 알림 글, posts: 보낸 몸, reload: 다시 읽은 횟수, asked: 사유 창 제목 | null}.
// write 가 있으면 공용 쓰기 래퍼(foms-write.js)가 그 답들에서 고른 글도 함께 낸다.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(process.argv[3]);
const html = fs.readFileSync(process.argv[2], 'utf8');
const flush = async () => { for (let i = 0; i < 12; i += 1) { await new Promise((r) => setImmediate(r)); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function page(scripts, role, replies) {
  const D = fakeDom();
  const body = D.parse(html);
  const seen = { alerts: [], posts: [], reload: 0, asked: null };
  const answer = (reply) => (reply === null ? Promise.reject(new TypeError('Failed to fetch'))
    : Promise.resolve({ ok: reply[0] === 200, status: reply[0], json: () => Promise.resolve(reply[1]) }));
  const ctx = {
    console: { log() {}, warn() {}, error() {} }, URL, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, RegExp, Error, TypeError, Set, Map,
    setTimeout, clearTimeout, MY_ROLE: role, navigator: { onLine: true },
    location: { pathname: '/erp/production', search: '', reload() { seen.reload += 1; } },
    document: {
      body, readyState: 'complete', referrer: '',
      querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
      getElementById: (id) => body.querySelector('#' + id), createElement: (t) => D.makeEl(t.toLowerCase()),
      addEventListener(t, f) { (D.docListeners[t] = D.docListeners[t] || []).push(f); },
      removeEventListener() {}, contains: (n) => body.contains(n), dispatchEvent() { return true; },
    },
    history: { state: null, replaceState() {} },
    matchMedia: () => ({ matches: false, addEventListener() {}, addListener() {} }),
    getComputedStyle: () => ({ getPropertyValue: () => '' }),
    confirm: () => true,
    alert: (msg) => { seen.alerts.push(msg); },
    fetch: (url, opts) => {
      seen.posts.push(opts && opts.body ? JSON.parse(opts.body) : null);
      return answer(replies[seen.posts.length - 1]);
    },
  };
  ctx.window = ctx;
  ctx.addEventListener = () => {};
  vm.createContext(ctx);
  scripts.forEach((rel) => vm.runInContext(fs.readFileSync(path.join(root, rel), 'utf8'), ctx, { filename: rel }));
  return { D, body, ctx, seen };
}

async function press(c) {
  const p = page(c.scripts, c.role, c.replies);
  const btn = p.body.querySelector('[data-tablet-sheet-action="production-complete"][data-order-id="' + want.order_id + '"]');
  p.D.dispatch(btn, 'click');
  await flush();
  const sheet = p.body.querySelector('[data-foms-reason-sheet]');
  if (sheet && !sheet.hidden) {
    p.seen.asked = sheet.querySelector('[data-foms-reason-title]').textContent;
    await sleep(450);
    sheet.querySelector('[data-foms-reason-detail]').value = c.reason;
    p.D.dispatch(sheet.querySelector('[data-foms-reason-submit]'), 'click');
    await flush();
  }
  return p.seen;
}

(async () => {
  const out = { pressed: [], write: [] };
  for (const c of want.cases) { out.pressed.push(await press(c)); }
  for (const reply of want.write) {
    const p = page(['static/js/foms/foms-write.js'], '', [reply]);
    out.write.push((await p.ctx.fomsMutationFetch('/x', { method: 'POST' })).message);
  }
  process.stdout.write(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
