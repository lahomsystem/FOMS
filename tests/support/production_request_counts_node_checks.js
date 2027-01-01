// 도면 수정을 요청한 뒤 판 머리 '안 본 도면 N장'과 일괄 단추 숫자가 같이 바뀌는지 본다 — 서버가 그린 진짜 판(argv[2]) 위에서 돌린다.
// want = argv[3] {steps: [{key: 도면 열쇠, no: 도면 번호}]}. 도면마다 요청 창을 열어 보내고, 그때의 머리 글과 단추를 적는다.
// 결과는 stdout JSON {out: [{head, count, hidden, all_hidden}]}. 서버 답은 '도면 고치는 중' 하나로 정해 두고, 카드 다시 그리기는 하지 않는다.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { fakeDom } = require('./production_fake_dom.js');

const root = path.resolve(__dirname, '..', '..');
const want = JSON.parse(process.argv[3]);
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[2], 'utf8'));
const textNode = (t) => ({ tag: null, children: [], parentNode: null, textContent: String(t) });
const document = {
  body,
  querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => D.makeEl(t.toLowerCase()), createTextNode: textNode,
  addEventListener() {}, contains: (n) => body.contains(n),
};
let now = null; // 지금 요청하는 {card, key, no}
const block = { kind: 'revise', text: '도면 고치는 중', why: '도면팀이 고치고 있어요.' };
const ctx = {
  console, JSON, Promise, Date, Math, Object, Array, String, Number, Boolean, Error, setTimeout, clearTimeout, document,
  crypto: { randomUUID: () => 'key-' + now.no },
  fetch: () => Promise.resolve({ status: 200, json: () => Promise.resolve({ success: true, data: { keys: [now.key], block, request: { id: 'fr_x', numbers: [now.no] } } }) }),
  FomsPartsBoard: { cfg: JSON.parse(body.querySelector('[data-foms-parts-config]').getAttribute('data-foms-parts-config')), current: () => now.card },
};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'static/js/production/foms-production-drawing-request.js'), 'utf8'), ctx);

const text = (n) => n.textContent.replace(/\s+/g, ' ').trim();
const tick = () => new Promise((r) => setTimeout(r, 0));
const head = body.querySelector('[data-pp-unseen-text]');
const pane = head.closest('[data-pp-pane]');
const findIn = pane.querySelectorAll.bind(pane);
pane.querySelectorAll = (sel) => { // 가짜 DOM 은 "[바깥] [안]" 꼴로 못 찾아 한 단계씩 찾는다
  assert.ok(!/[>,+~]/.test(sel), '빈칸으로 잇는 꼴만 볼 줄 안다: ' + sel);
  const [outer, ...inner] = sel.split(' ');
  return inner.reduce((found, s) => found.flatMap((n) => n.querySelectorAll(s)), findIn(outer));
};
const add = head.appendChild.bind(head);
head.appendChild = (c) => { // 브라우저처럼 textContent 로 넣은 글을 글 마디로 남기고 그 뒤에 붙인다
  if (head.text) { head.children.unshift(textNode(head.text)); head.text = null; }
  return add(c);
};

(async () => {
  const modal = body.querySelector('[data-pp-rq]');
  const out = [];
  for (const s of want.steps) {
    now = Object.assign({ card: body.querySelectorAll('[data-pp-card]').find((c) => c.getAttribute('data-key') === s.key) }, s);
    D.dispatch(body.querySelector('[data-pp-v-req]'), 'click');
    assert.ok(!modal.hidden, '요청 창이 열린다');
    modal.querySelector('[data-pp-rq-note]').value = '측판 길이';
    D.dispatch(modal.querySelector('[data-pp-rq-send]'), 'click');
    await tick(); await tick();
    assert.ok(modal.hidden, '보내면 창이 닫힌다');
    const bulk = body.querySelector('[data-pp-act="bulk"]');
    out.push({ head: text(head), count: text(bulk.querySelector('[data-pp-count="unseen"]')), hidden: bulk.hidden,
      all_hidden: bulk.querySelector('[data-pp-all]').hidden });
  }
  process.stdout.write(JSON.stringify({ out }));
})().catch((e) => { console.error((e && e.stack) || e); process.exit(1); });
