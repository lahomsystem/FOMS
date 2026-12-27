// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 머리 줄과 알림 — wizard-as. */

let cfg = {};

const asd = cfg && cfg.as_drawing;

const round = asd.round || null;
const locked = {};

let core = null;
let asked = false;

function isLocked(sheet) { return !!(sheet && locked[String(sheet.id)]); }

function isAsSheet(sheet) { return !!(round && sheet && !isLocked(sheet)); }

function shortDate(v) {
  const s = String(v || '');
  return s.length >= 10 ? s.slice(5, 10) : s;
}

function decorateTabs() {
  const bar = core.tabbar && core.tabbar();
  if (!bar) return;
  const sheets = core.state().sheets || [];
  const tabs = bar.querySelectorAll('.dws-tab');
  Array.prototype.forEach.call(tabs, function (tab, i) {
    const sheet = sheets[i];
    if (!sheet || tab.querySelector('.dws-tab-lock, .dws-tab-asmark')) return;   // 탭을 다시 안 그리고 부를 때(V2) 두 번 붙지 않게
    if (isLocked(sheet)) {
      tab.classList.add('dws-tab-locked');
      tab.title = '원래 도면 — 고칠 수 없어요. ⧉ 로 복제하면 AS 시트가 돼요.';
      const lock = document.createElement('span');
      lock.className = 'dws-tab-lock';
      lock.textContent = '잠금';
      tab.insertBefore(lock, tab.firstChild);
    } else if (isAsSheet(sheet)) {
      tab.classList.add('dws-tab-as');
      // 이름이 이미 'AS N' 으로 시작하면 빨간 표를 또 붙이지 않는다(같은 말 두 번 — 스테이징 실화면 11-12).
      if (String(sheet.name || '').replace(/\s+/g, '').indexOf('AS' + round.no) === 0) return;
      const mark = document.createElement('span');
      mark.className = 'dws-tab-asmark';
      mark.textContent = 'AS ' + round.no;
      tab.insertBefore(mark, tab.firstChild);
    }
  });
}

function stampEl() {
  const stage = document.getElementById('dws-stage');
  if (!stage) return null;
  let el = document.getElementById('dws-as-stamp');
  if (!el) {
    el = document.createElement('div');
    el.id = 'dws-as-stamp';
    el.className = 'dws-as-stamp';
    el.setAttribute('aria-hidden', 'true');
    stage.appendChild(el);
  }
  return el;
}

function updateStamp() {
  const el = stampEl();
  if (!el) return;
  const sheet = core.sheet && core.sheet();
  if (!isAsSheet(sheet)) {
    el.hidden = true;
    return;
  }
  const lines = ['AS ' + round.no + '차'];
  const sub = [];
  if (asd.as_received_date) sub.push('AS 접수 ' + shortDate(asd.as_received_date));
  if (asd.original_construction_date) sub.push('원래 시공 ' + shortDate(asd.original_construction_date));
  el.textContent = '';
  const head = document.createElement('strong');
  head.textContent = lines[0];
  el.appendChild(head);
  if (sub.length) {
    const small = document.createElement('span');
    small.textContent = sub.join(' · ');
    el.appendChild(small);
  }
  el.hidden = false;
}

function closeDialog(box) { if (box && box.parentNode) box.parentNode.removeChild(box); }

function makeAsSheet(fromIndex) {
  const before = (core.state().sheets || []).length;
  if (typeof fromIndex === 'number' && fromIndex >= 0) {
    core.duplicateSheet(fromIndex);
  } else {
    core.addSheet();
  }
  const sheets = core.state().sheets || [];
  if (sheets.length === before) return;   // 시트 10장 한도 등으로 못 만들었다(엔진이 알렸다)
  const sheet = core.sheet();
  if (sheet && String(sheet.name || '').indexOf('AS' + round.no) !== 0) {
    // 복제 이름 끝의 ' 복사' 는 뺀다 — 앞의 'AS N' 이 원래 시트와 가른다.
    const base = String(sheet.name || '').replace(/ 복사( \d+)?$/, '');
    sheet.name = ('AS' + round.no + ' ' + base).slice(0, 50);
    core.markDirty();
    core.renderTabs();
  }
  core.toast('AS 시트를 만들었어요. 바뀌는 곳만 고치고 [저장]을 눌러 주세요.');
}

function openDialog() {
  const sheets = core.state().sheets || [];
  const sources = [];
  sheets.forEach(function (s, i) { if (isLocked(s)) sources.push({ i: i, name: s.name || ('시트 ' + (i + 1)) }); });
  const box = document.createElement('div');
  box.className = 'dws-as-dialog';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-label', 'AS 시트 만들기');
  let html = '<div class="dws-as-dialog-card"><h3>AS 시트 만들기</h3>'
    + '<p class="dws-as-dialog-note">AS ' + round.no + '차 도면이에요. 원래 도면은 바뀌지 않아요.</p>';
  if (sources.length) {
    html += '<label class="dws-as-opt"><input type="radio" name="dws-as-src" value="copy" checked>'
      + '<span><b>원래 도면 복사해서 시작</b><small>바뀌는 곳만 고치면 돼요.</small>'
      + '<select class="dws-as-src-sel"></select></span></label>';
  }
  html += '<label class="dws-as-opt"><input type="radio" name="dws-as-src" value="blank"' + (sources.length ? '' : ' checked') + '>'
    + '<span><b>빈 시트로 시작</b><small>원래 도면과 모양이 많이 다를 때</small></span></label>'
    + '<div class="dws-as-dialog-actions"><button type="button" class="dws-as-btn" data-as-close>닫기</button>'
    + '<button type="button" class="dws-as-btn dws-as-btn-primary" data-as-make>만들기</button></div></div>';
  box.innerHTML = html;
  const sel = box.querySelector('.dws-as-src-sel');
  sources.forEach(function (src) {
    const opt = document.createElement('option');
    opt.value = String(src.i);
    opt.textContent = src.name;
    if (sel) sel.appendChild(opt);
  });
  box.addEventListener('click', function (ev) {
    if (ev.target.closest('[data-as-close]')) { closeDialog(box); return; }
    if (!ev.target.closest('[data-as-make]')) return;
    const picked = box.querySelector('input[name="dws-as-src"]:checked');
    const copy = picked && picked.value === 'copy' && sel;
    closeDialog(box);
    makeAsSheet(copy ? Number(sel.value) : -1);
  });
  document.body.appendChild(box);
  const first = box.querySelector('[data-as-make]');
  if (first) first.focus();
}

function onLoaded() {
  decorateTabs();
  updateStamp();
  if (asked) return;
  asked = true;
  if (!round) {
    core.toast('시공이 끝난 주문이에요. 원래 도면은 볼 수만 있어요. 도면 작업실 실행판에서 [AS 도면 시작]을 먼저 눌러 주세요.');
    return;
  }
  const sheets = core.state().sheets || [];
  const hasAs = sheets.some(function (s) { return isAsSheet(s); });
  if (!hasAs && core.canSave()) openDialog();
}

function guardRoomPush() {
  // [저장] 창의 "도면방에도 보내기" — 완료 주문은 원래 최종 도면이 아니라 [AS] AS 도면을 보낸다(D4).
  core.pushRoom = function (opts) {
    if (!round || !window.FomsAsRoomPush) {
      core.toast('AS 도면을 먼저 시작해야 도면방으로 보낼 수 있어요.');
      return Promise.resolve(false);
    }
    return window.FomsAsRoomPush.send(core.orderId, { skipConfirm: !!(opts && opts.skipConfirm), toast: core.toast });
  };
}

function init() {
  core = window.FomsWizardCore;
  if (!core || typeof core.on !== 'function') return;
  guardRoomPush();
  core.on('sheet', function () { decorateTabs(); updateStamp(); });
  core.on('loaded', onLoaded);
  if (core.hydrated && core.hydrated()) onLoaded();
}

export {};
