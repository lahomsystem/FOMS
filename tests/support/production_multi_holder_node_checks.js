// 생산 도면 판 — 여러 명이 같이 작업(M2) JS 를 서버가 그린 진짜 판(argv[2]) 위에서 Node 로 돌린다(설계서 2026-11-25 multi-holder §11 M2).
// tests/domains/test_production_multi_holder_board.py 가 부른다. want = argv[3] {steps: [...], posts: [서버 답…], gets: [서버 답…]}.
// 판 JS 아홉(viewer → claim → modal → cancel → crew → give → finish → near → parts, 받아 오기 sync 는 want.sync 일 때)을 차례로 싣고 steps 를 차례로 한다:
//   {do:'parity'} 모든 카드의 서버 단추 칸 ↔ JS 가 다시 그린 단추 칸 · {do:'click', key, act} 카드 단추 · {do:'modal'} 창 모습 ·
//   {do:'notice', key} 넘김 말풍선 누름 · {do:'plan', key, act} 창 글 계획만(FomsPartsModal.plan — 창은 안 연다) ·
//   {do:'run'} 실행 단추 · {do:'choice', text} 관리자 고르기 · {do:'who', index} 사람 고르기 · {do:'card', key} 카드 모습 · {do:'sync'} 받아 오기 한 번 ·
//   {do:'timers'} 미뤄 둔 일(창 잠금 풀기 등)을 지금 돌림 · {do:'answer'} 붙잡아 둔 미리 보기 답을 지금 보냄 ·
//   {do:'bulk'} 판 머리 일괄 단추([남은 N장 모두 기본] · 조립 [… 모두 조립 없음]) · {do:'head'} 판 머리 글("안 본 도면 3장" · "미정 도면 없어요").
//   {do:'status'} 알림 칸 글 · class(2026-11-29 D7 — 누른 카드 가까이 .is-near · 6초 뒤 .is-out).
// [시작 취소] 창 미리 보기(GET …/part-marks/cancel-preview, 2026-11-27)는 쓰기 · 받아 오기 기록(calls)과 따로 previews 에 주소를 적고
// want.previews 의 답을 차례로 준다(없으면 run_cancelled:false). 답이 '__hang' 이면 안 옴, {__hold: 답} 이면 {do:'answer'} 때 온다.
// '__reject' 는 약속이 거절되고 '__throw' 는 fetch 가 바로 던진다(끊긴 통신).
// 카드 단추를 누른 step 은 창 모습을 적은 뒤 한 박자 기다린다(사람 손처럼 — 미리 보기 답이 온 뒤 다음 step).
// "누구에게 줄까요?" 창의 받을 사람 목록(GET …/part-marks/receivers, 2026-11-28)은 다른 GET 처럼 want.gets 의 답을 차례로 받고 calls 에 남는다.
// 서버 답(posts · gets)은 파이썬이 진짜 API 로 받은 JSON 이다(가짜 글 없음). 결과는 stdout JSON {out: [...], calls: [...]}.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const html = fs.readFileSync(process.argv[2], 'utf8');
const want = JSON.parse(process.argv[3]);
const D = fakeDom();
// 가짜 DOM 은 조합자가 없다 — 판 JS 가 쓰는 자손 고르기("[data-pp-other=\"cut\"] i" · "[data-pp-actbox] [data-pp-act]")만 더한다
function parts(sel) { return sel.trim().match(/(?:[^\s"'[\]]+|\[[^\]]*\])+/g) || []; }
function under(n, scope) { for (let p = n.parentNode; p; p = p.parentNode) { if (p === scope) { return true; } } return false; }
function matchDesc(n, list) {
  if (!n.matches(list[list.length - 1])) { return false; }
  let i = list.length - 2;
  for (let p = n.parentNode; p && p.tag && i >= 0; p = p.parentNode) { if (p.matches(list[i])) { i -= 1; } }
  return i < 0;
}
function all(scope, sel) {
  const out = [];
  (function walk(node) { node.children.forEach((c) => { if (c.tag) { out.push(c); walk(c); } }); })(scope);
  const groups = sel.split(',').map(parts);
  return out.filter((n) => under(n, scope) && groups.some((g) => matchDesc(n, g)));
}
function deep(n) {
  if (!n || !n.tag || n.__deep) { return n; }
  n.__deep = true;
  n.querySelectorAll = (sel) => all(n, sel);
  n.querySelector = (sel) => all(n, sel)[0] || null;
  const add = n.appendChild.bind(n);
  n.appendChild = (c) => { // 브라우저처럼 textContent 로 넣은 글은 글 마디로 남기고 그 뒤에 붙인다
    if (n.text) { n.children.unshift({ tag: null, children: [], parentNode: n, textContent: n.text }); n.text = null; }
    add(c); deep(c); (c.children || []).forEach(deep); return c;
  };
  const ins = n.insertBefore.bind(n);
  n.insertBefore = (c, ref) => { ins(c, ref); deep(c); return c; };
  n.children.forEach(deep);
  return n;
}
const body = deep(D.parse(html));
const calls = [];
const posts = (want.posts || []).slice();
const gets = (want.gets || []).slice();
const previews = [];
const previewReplies = (want.previews || []).slice();
const held = [];
const PREVIEW_URL = '/api/production/part-marks/cancel-preview';
const docListeners = {};
const document = {
  body, visibilityState: 'visible',
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => deep(D.makeEl(t.toLowerCase())), createTextNode: (t) => ({ tag: null, children: [], parentNode: null, textContent: String(t) }),
  addEventListener(t, f) { (docListeners[t] = docListeners[t] || []).push(f); }, dispatchEvent() { return true; },
  contains: (n) => body.contains(n),
};
const timers = [];
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, Error, isNaN, document,
  navigator: { onLine: true },
  CustomEvent: function CustomEvent(type, init) { this.type = type; this.detail = (init || {}).detail; },
  setTimeout: (f, ms) => { timers.push({ f, ms }); return timers.length; }, clearTimeout: () => {},
  setInterval: () => 0,
  fetch: (url, opts) => {
    const isGet = !opts || !opts.method || opts.method === 'GET';
    if (isGet && String(url).indexOf(PREVIEW_URL) === 0) {
      previews.push(String(url));
      const reply = previewReplies.length ? previewReplies.shift() : { success: true, data: { run_cancelled: false } };
      const answer = (r) => ({ ok: !(r && r.__status >= 400), status: (r && r.__status) || 200, json: () => Promise.resolve(r && r.__status ? r.body : r) });
      if (reply === '__hang') { return new Promise(() => {}); }
      if (reply === '__reject') { return Promise.reject(new Error('net')); }  // 끊긴 통신 — 약속이 거절됨
      if (reply === '__throw') { throw new Error('net'); }  // fetch 가 바로 던짐
      if (reply && reply.__hold) { return new Promise((resolve) => { held.push(() => resolve(answer(reply.__hold))); }); }
      return Promise.resolve(answer(reply));
    }
    calls.push({ url, method: isGet ? 'GET' : opts.method, body: isGet ? null : JSON.parse(opts.body) });
    const next = isGet ? gets.shift() : posts.shift();
    if (next === '__hang') { return new Promise(() => {}); }  // 저장 답을 붙들어 둔다 — 저장 중인 창 모습(D14 잠금)
    const status = next && next.__status ? next.__status : 200;
    const data = next && next.__status ? next.body : next;
    return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(data || { success: true, data: {} }) });
  },
};
ctx.window = ctx;
// 텍스트 노드 — appendChild 가 받는 꼴(fake DOM 의 textNode 와 같은 모양)
vm.createContext(ctx);
// finish · near(2026-11-29 UI 평가 D14 · D7)는 화면과 같은 차례(give 뒤 · parts 앞) — 옛 코드(파일 없음)로 시험을 돌릴 때는 건너뛴다
const files = ['viewer', 'claim', 'modal', 'cancel', 'crew', 'give', 'finish', 'near', ''].concat(want.sync ? ['sync'] : []);
files.forEach((n) => {
  const f = path.join(root, 'static/js/production/foms-production-parts' + (n ? '-' + n : '') + '.js');
  if ((n === 'finish' || n === 'near') && !fs.existsSync(f)) { return; }
  vm.runInContext(fs.readFileSync(f, 'utf8'), ctx, { filename: f });
});

const modal = body.querySelector('[data-pp-modal]');
const click = (el) => D.dispatch(el, 'click');
const tick = () => new Promise((r) => setTimeout(r, 0));
const text = (n) => (n ? n.textContent.replace(/\s+/g, ' ').trim() : '');
const cardOf = (key) => body.querySelectorAll('[data-pp-card]').find((c) => c.getAttribute('data-key') === key);
function shape(n) {
  return { tag: n.tag, cls: n.getAttribute('class') || '', act: n.getAttribute('data-pp-act'), text: text(n),
    kids: n.children.filter((k) => k.tag).map(shape) };
}
function actbox(card) {
  return card.querySelector('[data-pp-actbox]').children.filter((k) => k.tag && !(k.getAttribute('class') || '').includes('pp-why')).map(shape);
}
function cardState(card) {
  const tag = card.querySelector('[data-pp-tag]');
  const why = card.querySelector('[data-pp-actbox] .pp-why');
  const note = card.querySelector('[data-pp-notice]');
  return { key: card.getAttribute('data-key'), state: card.getAttribute('data-state'), cls: card.getAttribute('class'),
    in_need: card.getAttribute('data-in-need'), in_done: card.getAttribute('data-in-done'),
    picked_me: card.getAttribute('data-picked-me'), done_me: card.getAttribute('data-done-me'),
    crew: JSON.parse(card.getAttribute('data-pp-crew') || '{}'), act: actbox(card),
    tag: tag ? text(tag) : null, tag_aria: tag ? tag.getAttribute('aria-label') : null,
    why: why && !why.hidden ? text(why) : null, notice: note && !note.hidden ? text(note) : null,
    notice_in_img: !!(note && note.parentNode && (note.parentNode.getAttribute('class') || '').split(' ').includes('pp-img')) };
}
function modalState() {
  const q = (s) => modal.querySelector(s);
  const run = q('[data-pp-modal-run]');
  const choices = q('[data-pp-modal-choices]');
  const label = modal.querySelector('.foms-prod-change-modal__alert-label');
  const fin = q('[data-pp-finish]'); // 검수 마지막 장 [제작 완료도 같이](2026-11-29 D14) — 없는 판(옛 겉틀)은 null
  return { hidden: modal.hidden, finish: fin ? { hidden: fin.hidden, text: text(fin), disabled: !!fin.disabled } : null, title: text(q('[data-pp-modal-title]')), note: q('[data-pp-modal-note]').hidden ? '' : text(q('[data-pp-modal-note]')),
    line: label ? text(label) : '', body: q('[data-pp-modal-body]').hidden ? '' : text(q('[data-pp-modal-body]')), err: q('[data-pp-modal-err]').hidden ? '' : text(q('[data-pp-modal-err]')),
    run: { text: text(run), hidden: run.hidden, locked: run.getAttribute('aria-disabled') === 'true' },
    close: text(q('[data-pp-modal-close]')), choices_cls: choices.getAttribute('class'), choices_hidden: choices.hidden,
    choices: choices.children.filter((b) => b.tag).map((b) => ({ text: text(b), choice: b.getAttribute('data-pp-choice'),
      target: b.getAttribute('data-pp-target'), next: b.hasAttribute('data-pp-next'), who: b.getAttribute('data-pp-who'),
      pressed: b.getAttribute('aria-pressed'), cls: b.getAttribute('class') })),
    lost: (modal.getAttribute('class') || '').includes('is-lost') };
}
function counts() {
  const out = {};
  body.querySelectorAll('[data-pp-count]').forEach((n) => { out[n.getAttribute('data-pp-count')] = (out[n.getAttribute('data-pp-count')] || []).concat(text(n)); });
  return out;
}

(async () => {
  const out = [];
  for (const s of want.steps) {
    if (s.do === 'parity') { // 서버가 그린 단추 칸 ↔ 같은 카드를 JS 가 다시 그린 단추 칸
      const diffs = [];
      body.querySelectorAll('[data-pp-card]').forEach((card) => {
        const before = JSON.stringify(actbox(card));
        const tagBefore = card.querySelector('[data-pp-tag]') ? text(card.querySelector('[data-pp-tag]')) : null;
        ctx.FomsPartsCards.render(card);
        const after = JSON.stringify(actbox(card));
        const tagAfter = card.querySelector('[data-pp-tag]') ? text(card.querySelector('[data-pp-tag]')) : null;
        if (before !== after || tagBefore !== tagAfter) { diffs.push({ key: card.getAttribute('data-key'), before, after, tagBefore, tagAfter }); }
      });
      out.push({ do: 'parity', cards: body.querySelectorAll('[data-pp-card]').length, diffs });
    } else if (s.do === 'click') {
      const btn = cardOf(s.key).querySelector('[data-pp-actbox] [data-pp-act="' + s.act + '"]');
      if (!btn) { throw new Error('no button ' + s.act + ' on ' + s.key); }
      click(btn);
      out.push({ do: 'click', modal: modalState() });
      await tick(); await tick();
    } else if (s.do === 'modal') {
      out.push({ do: 'modal', modal: modalState() });
    } else if (s.do === 'run') {
      const before = calls.length;
      click(modal.querySelector('[data-pp-modal-run]'));
      await tick(); await tick(); await tick();
      out.push({ do: 'run', sent: calls.length - before, modal: modalState(), status: text(body.querySelector('[data-foms-home-status]')), status_cls: body.querySelector('[data-foms-home-status]').getAttribute('class') });
    } else if (s.do === 'choice') {
      const btn = modal.querySelector('[data-pp-modal-choices]').children.find((b) => text(b) === s.text);
      if (!btn) { throw new Error('no choice ' + s.text); }
      const before = calls.length;
      click(btn);
      await tick(); await tick(); await tick();
      out.push({ do: 'choice', sent: calls.length - before, modal: modalState(), status: text(body.querySelector('[data-foms-home-status]')) });
    } else if (s.do === 'direct') { // 창 안 바로 완료 글 단추(2026-11-28 흐름 §3-7, [data-pp-direct]) 모습 — 없으면 null(파트 계정 창) · 창 목록 줄 글
      const d = modal.querySelector('[data-pp-direct]');
      out.push({ do: 'direct', direct: d ? { hidden: d.hidden, text: text(d), disabled: !!d.disabled } : null, list: text(modal.querySelector('[data-pp-modal-list]')) });
    } else if (s.do === 'press') { // 창 안 단추 하나를 고르개(sel)로 누름 — 바로 완료 글 단추 등(누른 뒤 요청 수 · 창 · 알림)
      const btn = modal.querySelector(s.sel);
      if (!btn) { throw new Error('no ' + s.sel); }
      const before = calls.length;
      click(btn);
      await tick(); await tick(); await tick();
      out.push({ do: 'press', sent: calls.length - before, modal: modalState(), status: text(body.querySelector('[data-foms-home-status]')), status_cls: body.querySelector('[data-foms-home-status]').getAttribute('class') });
    } else if (s.do === 'who') {
      click(modal.querySelectorAll('[data-pp-who]')[s.index]);
      out.push({ do: 'who', modal: modalState() });
    } else if (s.do === 'bulk') {
      click(body.querySelector('[data-pp-act="bulk"]'));
      out.push({ do: 'bulk', modal: modalState() });
    } else if (s.do === 'bulkword') { // 판 머리 일괄 단추 — 보이는 글('모두'는 한 장이면 숨김, 2026-11-29 D6 ①)
      const b = body.querySelector('[data-pp-act="bulk"]');
      const all = b && b.querySelector('[data-pp-all]');
      out.push({ do: 'bulkword', hidden: b ? b.hidden : null, count: b ? text(b.querySelector('[data-pp-count="unseen"]')) : null, all_hidden: all ? all.hidden : null });
    } else if (s.do === 'elsewhere') { // 남의 공장 카드의 글 한 줄씩(받아 오기가 다시 그린 것까지)
      out.push({ do: 'elsewhere', lines: body.querySelectorAll('[data-pp-elsewhere-text]').map(text) });
    } else if (s.do === 'head') {
      out.push({ do: 'head', text: text(body.querySelector('[data-pp-unseen-text]')) });
    } else if (s.do === 'wait') { // 받을 사람 목록 같은 읽기 답이 창에 그려질 때까지 한 박자
      await tick(); await tick(); await tick();
      out.push({ do: 'wait', modal: modalState() });
    } else if (s.do === 'card') {
      out.push({ do: 'card', card: cardState(cardOf(s.key)), counts: counts() });
    } else if (s.do === 'apply') { // 받아 오기와 같은 고치기(FomsPartsCards.apply)에 서버 표시 한 장
      ctx.FomsPartsCards.apply(cardOf(s.key), s.mark);
      out.push({ do: 'apply', card: cardState(cardOf(s.key)) });
    } else if (s.do === 'sync') {
      ctx.__FOMS_PROD_PARTS_BOUND.syncTick();
      await tick(); await tick(); await tick(); await tick();
      out.push({ do: 'sync' });
    } else if (s.do === 'notice') { // 넘김 말풍선을 누름 — 바로 닫히고 그림 열기(크게 보기)로 안 넘어간다
      const note = cardOf(s.key).querySelector('[data-pp-notice]');
      const ev = D.dispatch(note, 'click');
      const viewer = body.querySelector('[data-pp-viewer]');
      out.push({ do: 'notice', hidden: note.hidden, stopped: ev.stopped, viewer_open: viewer ? !viewer.hidden : null });
    } else if (s.do === 'timers') {
      timers.splice(0).forEach((t) => t.f());
      out.push({ do: 'timers' });
    } else if (s.do === 'answer') {
      held.splice(0).forEach((f) => f());
      await tick(); await tick();
      out.push({ do: 'answer', modal: modalState() });
    } else if (s.do === 'locks') { // 창 안에 보이는 단추마다 [글, 잠김] — 저장하는 동안 잠기는지(D14)
      out.push({ do: 'locks', locks: [].slice.call(modal.querySelectorAll('button')).filter((b) => !b.hidden).map((b) => [text(b), !!b.disabled]) });
    } else if (s.do === 'status') { // 알림 칸 글 · 꼴(누른 카드 가까이 · 6초 뒤 숨김 — 2026-11-29 D7)
      const box = body.querySelector('[data-foms-home-status]');
      out.push({ do: 'status', status: text(box), status_cls: box.getAttribute('class') });
    } else if (s.do === 'plan') { // 창 글 계획만(창은 안 연다) — 판에 누를 단추가 없는 계획(남의 장 [시작 취소] 창 제목, 2026-12-02 답 212)
      out.push({ do: 'plan', plan: ctx.FomsPartsModal.plan(s.act, cardOf(s.key)) });
    } else if (s.do === 'close') {
      click(modal.querySelector('[data-pp-modal-close]'));
      out.push({ do: 'close', hidden: modal.hidden });
    }
  }
  process.stdout.write(JSON.stringify({ out, calls, previews }));
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
