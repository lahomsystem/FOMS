// workbench-transfer-fix.js 를 작은 가짜 작업실 전달 창에서 실제로 돌린다(node — tests/domains/test_drawing_fix_send_js.py).
// 시나리오(argv[3]): remove · same · dropped · reopen · targets. 출력(stdout JSON): 단계마다 고르기 줄 모습 · 미리 보기 질의 · 붙인 replace_of.
'use strict';
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const scenario = process.argv[3];
const picksSrc = fs.readFileSync(process.argv[4], 'utf8');   // 공용 고르기 조각(drawing-fix-picks.js)

function el(tag, extra) {
  const node = Object.assign({
    tagName: tag, className: '', textContent: '', hidden: false, disabled: false, type: '', id: '', value: '',
    children: [], listeners: {}, attrs: {},
    appendChild(child) { node.children.push(child); return child; },
    setAttribute(k, v) { node.attrs[k] = v; },
    addEventListener(name, fn) { (node.listeners[name] = node.listeners[name] || []).push(fn); },
    click() { if (!node.disabled) { (node.listeners.click || []).forEach((fn) => fn({ target: node })); } },
    classList: { toggle() {}, contains() { return false; } },
    closest() { return null; },
  }, extra || {});
  Object.defineProperty(node, 'textContent', {
    // 진짜 화면처럼 자식 글자를 이어 붙인다 — 작은 그림 칸(dfx-thumb)은 빼고 읽는다(단추 이름만 맞대 본다)
    get() { return node._text || node.children.filter((c) => c.className !== 'dfx-thumb').map((c) => c.textContent).join(''); },
    set(v) { node._text = v; if (v === '') { node.children = []; } },
  });
  return node;
}

const rows = el('div');
const picksWrap = el('div', { querySelector: (sel) => (sel === '[data-dfx-pick-rows]' ? rows : null) });
const changed = el('div');
const noteErr = el('div');
const modal = el('div', {
  id: 'dwTransferModal',
  querySelector: (sel) => ({ '[data-dfx-changed]': changed, '[data-dfx-picks]': picksWrap, '[data-dfx-note-error]': noteErr })[sel] || null,
});
let cfg = { order_id: 77, drawing_status: 'CONFIRMED', drawing_files: [
  { key: 'k/d1.png', sheet_id: 's1' }, { key: 'k/d2.png', sheet_id: 's2' }, { key: 'k/d3.png' }] };
const configEl = el('script');
Object.defineProperty(configEl, 'textContent', { get() { return JSON.stringify(cfg); } });
const fileInput = el('input', { id: 'dw-transfer-files', files: [] });
const modeEl = el('select', { id: 'dw-transfer-mode', value: 'APPEND' });
const noteEl = el('textarea', { id: 'dw-transfer-note', value: '' });
const targetWrap = el('div', { id: 'dw-transfer-target-wrap', style: { display: 'block' } });
const byId = { dwTransferModal: modal, 'erp-drawing-workbench-config': configEl, 'dw-transfer-files': fileInput,
  'dw-transfer-mode': modeEl, 'dw-transfer-note': noteEl, 'dw-transfer-target-wrap': targetWrap };
let targetsNeeded;   // 미리 보기의 targets_needed(없으면 칸을 안 건드리던 옛 응답)
const docListeners = {};
let pendingChecked = [];
global.window = global;
global.document = {
  getElementById: (id) => byId[id] || null,
  querySelectorAll: (sel) => (sel.indexOf('dw-pending-checkbox') < 0 ? [] : sel.indexOf(':checked') >= 0
    ? pendingChecked.map((v) => ({ value: v }))
    // 체크 칸 그대로 — 풀면(checked=false) 대기 목록에서 빠지고, change 를 내면 문서 듣개가 받는다(releaseSheet)
    : pendingChecked.map((v) => ({ value: v,
      get checked() { return pendingChecked.indexOf(v) >= 0; },
      set checked(x) { if (!x) { pendingChecked = pendingChecked.filter((p) => p !== v); } },
      dispatchEvent() { fire('change', { id: 'x', classList: { contains: (c) => c === 'dw-pending-checkbox' } }); return true; } }))),
  createElement: (tag) => el(tag),
  createTextNode: (text) => { const t = el('#text'); t.textContent = text; return t; },
  addEventListener(name, fn, capture) { (docListeners[name] = docListeners[name] || []).push({ fn, capture: !!capture }); },
};
function fire(name, target) { (docListeners[name] || []).forEach((l) => l.fn({ target })); }
const previews = [];
global.FomsFixSend = {
  NOTE_MSG: '공장에 남길 메모를 적어 주세요.', PICK_MSG: '바꿀 도면을 골라 주세요.', HOTFIX_TEXT: 'H',
  preview: (id, plan) => { previews.push(plan); return Promise.resolve({ changed_line: 'L', sheet_taken: scenario === 'dropped' ? ['k/d3.png'] : [], targets_needed: targetsNeeded }); },
  setChanged: () => {},
  gate: (id, plan, text) => Promise.resolve({ ok: true, ack: { idents: [], orderMade: false }, plan, text: text({ changed_line: 'L' }) }),
  post: () => Promise.resolve({ success: true }),
};

eval(picksSrc);   // eslint-disable-line no-eval — 시험 전용: 실제 파일을 그대로 돌린다
eval(src);   // eslint-disable-line no-eval

function file(name) { return { name, size: name.length * 10, lastModified: 1 }; }
function view() {
  return rows.children.map((row) => ({
    name: row.children[0].textContent,
    chips: row.children[1].children.map((b) => b.textContent + (b.className.indexOf('is-on') >= 0 ? '*' : '') + (b.disabled ? '(off)' : '')),
  }));
}
function chip(rowIndex, label) {
  rows.children[rowIndex].children[1].children.find((b) => b.textContent === label).click();
}
const out = { steps: [] };
const tick = () => new Promise((r) => setTimeout(r, 260));
const W = window.FomsWorkbenchFix;

(async () => {
  fire('show.bs.modal', modal);
  fileInput.files = [file('a.pdf'), file('b.pdf'), file('c.pdf')];
  fire('change', fileInput);
  if (scenario === 'remove') {
    chip(0, '도면 1');
    chip(1, '도면 2');
    chip(2, '새 도면');
    out.steps.push({ at: 'picked', view: view() });
    // 미리 보기 [x] — removeFileFromPreview 는 change 를 안 낸다: 붙잡는 단계 click 만 온다
    const xBtn = el('button', { closest: (sel) => (sel.indexOf('#dw-transfer-preview') === 0 ? {} : null) });
    fire('click', xBtn);
    fileInput.files = [fileInput.files[0], fileInput.files[2]];
    await tick();
    out.steps.push({ at: 'removed', view: view(), check: W.check('메모') });
    out.attached = W.attachPicks([{ key: 'u/a', filename: 'a.pdf' }, { key: 'u/c', filename: 'c.pdf' }], fileInput.files);
    out.lastPreview = previews[previews.length - 1];
    out.confirm = await W.confirmSend();
  } else if (scenario === 'same') {
    chip(0, '도면 1');
    pendingChecked = ['s2'];   // 전달 대기 시트 s2 의 새 판이 도면 2 를 바꾼다
    fire('change', { id: 'x', classList: { contains: (c) => c === 'dw-pending-checkbox' } });
    out.steps.push({ at: 'one_picked', view: view() });
    out.whys = rows.children.map((row) => (row.children[2] ? row.children[2].textContent : ''));
    // 작은 그림(2026-12-15 "도면 미리보기를 보여줘"): 단추마다 지금 도면 그림 주소 · 새 도면은 그림 없음 · 올린 파일 칸
    const thumbOf = (node) => { const t = node.children.find((c) => c.className === 'dfx-thumb'); return t ? (t.children[0] ? t.children[0].src : t.textContent) : null; };
    out.thumbs = rows.children[0].children[1].children.map(thumbOf);
    out.fileThumb = thumbOf(rows.children[0].children[0]);
    chip(1, '도면 1');   // 꺼진 단추 — 눌러도 안 바뀐다(가짜 DOM 도 disabled 면 click 을 안 낸다)
    out.steps.push({ at: 'second_tried', check: W.check('메모') });
    // 대기 시트 s2 자리 도면 2 를 누르면 — s2 를 이번 전달에서 빼고 이 파일로 바꾼다(주문 6385, 2026-12-15)
    chip(1, '도면 2');
    out.steps.push({ at: 'released', view: view(), pending: pendingChecked.slice(), whys: rows.children.map((row) => (row.children[2] ? row.children[2].textContent : '')) });
    await tick();
    out.lastPreview = previews[previews.length - 1];
  } else if (scenario === 'dropped') {
    chip(0, '도면 3');   // 미리 보기 전 — 아직 고를 수 있다
    out.steps.push({ at: 'before_preview', view: view() });
    await tick();       // 미리 보기가 '도면 3 = 이번 시트가 뺌'을 알린다
    out.steps.push({ at: 'after_preview', view: view(), check: W.check('메모') });
  } else if (scenario === 'targets') {
    // 교체 방식 · 미리 보기가 '교체 대상이 안 쓰임'이라 하면 칸을 숨기고, 쓰인다 하면 다시 보인다(2026-12-15)
    modeEl.value = 'REPLACE';
    targetsNeeded = false;
    fire('change', modeEl);
    out.steps.push({ at: 'mode_changed', display: targetWrap.style.display });
    await tick();
    out.steps.push({ at: 'unused', display: targetWrap.style.display });
    targetsNeeded = true;
    pendingChecked = ['s9'];
    fire('change', { id: 'x', classList: { contains: (c) => c === 'dw-pending-checkbox' } });
    await tick();
    out.steps.push({ at: 'used', display: targetWrap.style.display });
    targetsNeeded = undefined;   // 옛 응답 · 미리 보기 실패 — 보인 채
    fire('change', modeEl);
    await tick();
    out.steps.push({ at: 'unknown', display: targetWrap.style.display });
    modeEl.value = 'APPEND';
    targetWrap.style.display = 'none';
    targetsNeeded = true;
    fire('change', modeEl);
    await tick();
    out.steps.push({ at: 'append', display: targetWrap.style.display });   // 교체 방식이 아니면 건드리지 않는다
  } else if (scenario === 'reopen') {
    chip(0, '도면 1');
    chip(1, '도면 2');
    chip(2, '도면 3');
    out.steps.push({ at: 'picked', check: W.check('메모') });
    fire('show.bs.modal', modal);
    out.steps.push({ at: 'reopened', view: view(), check: W.check('메모') });
    chip(0, '도면 1'); chip(1, '도면 2'); chip(2, '도면 3');
    cfg = Object.assign({}, cfg, { order_id: 78 });   // ERP 셸에서 다른 주문 상세로
    out.steps.push({ at: 'other_order', check: W.check('메모'), noteCheck: W.check('  ') });
  }
  await tick();
  process.stdout.write(JSON.stringify(out));
})();
