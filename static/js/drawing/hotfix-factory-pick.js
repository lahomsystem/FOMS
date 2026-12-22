/**
 * 바로 반영(생산·시공 단계) 전달 창에서 보낼 장마다 공장 같이 고르기 — 사장님 2026-12-22 "바로 반영 창에서만 같이 고르게".
 * 창 두 곳이 함께 쓴다.
 * - 작업실 전달 창 #dwTransferModal: 전달 대기 시트 칸은 템플릿 hf_pick(sheet_factory_macros.html)이 그린다.
 *   손으로 올린 파일은 [data-hfp-files] 칸에 파일마다 한 줄을 이 파일이 그린다(기본값 = 바꿀 도면의 공장, 새 도면 1공장).
 *   인라인 submitTransfer 가 collect(창, 올린 결과, 고른 파일)로 값을 모아 sheet_factories 로 보낸다.
 * - 마법사 저장 · 전달 창 [data-savesend-fix] 안 [data-hfp-rows]: 보낼 시트마다 한 줄. save-send.js transfer 가 wizardPicks 를 부른다.
 * 모양 · 글은 공장 칸(.dsf-sel) 그대로지만 data-dsf-sel 이 없어 누르는 즉시 저장하지 않는다 — 보낼 때 함께 간다.
 */
(function () {
  'use strict';

  if (window.FomsHotfixFactory) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만

  var NEW = 'NEW';
  var fileChosen = {};   // 파일 열쇠 → 사람이 고른 공장(누른 줄만 — 안 누른 줄은 기본값을 따라간다)

  function safeJsonParse(val, fb) {
    try { return val ? JSON.parse(val) : fb; } catch (e) { return fb; }
  }

  function pressed(group) {
    var on = group.querySelector('[data-fac][aria-pressed="true"]');
    return on && on.getAttribute('data-fac') === '2' ? 2 : 1;
  }

  function setPressed(group, fac) {
    Array.prototype.forEach.call(group.querySelectorAll('[data-fac]'), function (btn) {
      btn.setAttribute('aria-pressed', btn.getAttribute('data-fac') === String(fac) ? 'true' : 'false');
    });
  }

  /** [1공장 | 2공장] 한 벌 — 템플릿 hf_pick 과 같은 모양. */
  function makeSel(fac, attrs) {
    var group = document.createElement('div');
    group.className = 'dsf-sel';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', '공장 지정');
    group.setAttribute('data-hfp', '');
    Object.keys(attrs || {}).forEach(function (k) { group.setAttribute(k, attrs[k]); });
    [1, 2].forEach(function (n) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dsf-sel__b is-' + n;
      btn.setAttribute('data-fac', String(n));
      btn.textContent = n + '공장';
      group.appendChild(btn);
    });
    setPressed(group, fac);
    return group;
  }

  function row(name, group) {
    var line = document.createElement('div');
    line.className = 'hfp-row';
    var label = document.createElement('span');
    label.className = 'hfp-name';
    label.textContent = name;
    label.title = name;
    line.appendChild(label);
    line.appendChild(group);
    return line;
  }

  function fileKey(f, seen) {
    var base = [f.name, f.size, f.lastModified].join('|');
    seen[base] = (seen[base] || 0) + 1;
    return base + '#' + seen[base];
  }

  // ---- 작업실 전달 창: 손으로 올린 파일 줄 ----
  function filesBox() {
    var m = document.getElementById('dwTransferModal');
    return m ? m.querySelector('[data-hfp-files]') : null;
  }

  function renderFiles() {
    var box = filesBox();
    var rows = box && box.querySelector('[data-hfp-file-rows]');
    if (!rows) { return; }
    var input = document.getElementById('dw-transfer-files');
    var files = input && input.files ? Array.prototype.slice.call(input.files) : [];
    var byKey = safeJsonParse(box.getAttribute('data-by-key'), {}) || {};
    var fix = window.FomsWorkbenchFix;
    var picked = fix && fix.picked ? fix.picked() : [];
    var seen = {};
    var keep = {};
    rows.textContent = '';
    files.forEach(function (f, i) {
      var k = fileKey(f, seen);
      keep[k] = true;
      var target = picked[i];
      var fac = fileChosen[k] || (target && target !== NEW && byKey[target] === 2 ? 2 : 1);
      rows.appendChild(row(f.name, makeSel(fac, { 'data-file-index': String(i), 'data-file-key': k })));
    });
    Object.keys(fileChosen).forEach(function (k) { if (!keep[k]) { delete fileChosen[k]; } });
    box.hidden = !files.length;
  }

  /**
   * 작업실 전달 창 값 모으기 — 고른 대기 시트는 sheet_id 로, 올린 파일은 올라간 뒤의 key 로. 고르기 칸이 없으면 null.
   * 사람이 누른 줄만 보낸다: 안 누른 줄은 서버가 지금 공장(바꿀 도면의 공장)을 이어받아, 그사이 남이 바꾼 값을 덮지 않는다.
   */
  function collect(root, created, originals) {
    if (!root || !root.querySelector('[data-hfp]')) { return null; }
    var out = [];
    Array.prototype.forEach.call(root.querySelectorAll('[data-hfp][data-sheet-id]'), function (group) {
      var col = group.closest('.col-6');
      var box = col && col.querySelector('.dw-pending-checkbox');
      if ((box && !box.checked) || !group.hasAttribute('data-touched')) { return; }
      out.push({ sheet_id: group.getAttribute('data-sheet-id'), factory: pressed(group) });
    });
    var orig = Array.prototype.slice.call(originals || []);
    var made = created || [];
    var used = {};
    Array.prototype.forEach.call(root.querySelectorAll('[data-hfp][data-file-index]'), function (group) {
      var i = parseInt(group.getAttribute('data-file-index'), 10);
      var f = made.length === orig.length ? made[i] : null;
      if (!f && orig[i]) {
        f = made.find(function (m, j) { return !used[j] && m && m.filename === orig[i].name; }) || null;
        if (f) { used[made.indexOf(f)] = true; }
      }
      if (f && f.key && fileChosen[group.getAttribute('data-file-key')]) { out.push({ key: f.key, factory: pressed(group) }); }
    });
    return out;
  }

  // ---- 마법사 저장 · 전달 창: 보낼 시트 줄 ----
  function wizardRows() { return document.querySelector('#dws-savesend [data-hfp-rows]'); }

  function renderWizard() {
    var rows = wizardRows();
    var core = window.FomsWizardCore;
    if (!rows || !core || !core.state) { return; }
    var bySheet = safeJsonParse(rows.getAttribute('data-by-sheet'), {}) || {};
    var head = document.getElementById('dws-savesend-head');
    var all = !!(head && /^모든/.test(head.textContent || ''));
    var sheets = core.state().sheets || [];
    if (all) { sheets = window.FomsBlankSheet ? window.FomsBlankSheet.keep(sheets) : sheets; }
    else { sheets = core.sheet() ? [core.sheet()] : []; }
    rows.textContent = '';
    sheets.forEach(function (s, i) {
      rows.appendChild(row(s.name || ('시트 ' + (i + 1)), makeSel(bySheet[s.id] === 2 ? 2 : 1, { 'data-sheet-id': s.id })));
    });
    rows.hidden = !sheets.length;
  }

  /**
   * save-send.js transfer 가 부른다 — 보내는 시트 중 공장을 바꾼 줄만. 안 바꿨거나 바로 반영 창이 아니면 undefined(요청에 안 실린다).
   * 화면을 연 뒤 다른 사람이 공장을 바꿨어도 안 누른 줄이 그 값을 덮지 않는다.
   */
  function wizardPicks(sheetIds) {
    var rows = wizardRows();
    if (!rows) { return undefined; }
    var bySheet = safeJsonParse(rows.getAttribute('data-by-sheet'), {}) || {};
    var want = {};
    (sheetIds || []).forEach(function (id) { want[String(id)] = true; });
    var out = [];
    Array.prototype.forEach.call(rows.querySelectorAll('[data-hfp][data-sheet-id]'), function (group) {
      var id = group.getAttribute('data-sheet-id');
      if (want[id] && pressed(group) !== (bySheet[id] === 2 ? 2 : 1)) { out.push({ sheet_id: id, factory: pressed(group) }); }
    });
    return out.length ? out : undefined;
  }

  /** 전달이 끝나면 save-send.js 가 부른다 — 새로고침 없이 또 보낼 때 방금 바꾼 공장이 보이게 기억한 값을 고친다. */
  function wizardSent(picks) {
    var rows = wizardRows();
    if (!rows || !picks) { return; }
    var bySheet = safeJsonParse(rows.getAttribute('data-by-sheet'), {}) || {};
    picks.forEach(function (p) {
      if (p.factory === 2) { bySheet[p.sheet_id] = 2; } else { delete bySheet[p.sheet_id]; }
    });
    rows.setAttribute('data-by-sheet', JSON.stringify(bySheet));
  }

  // ---- 이벤트 ----
  document.addEventListener('click', function (e) {
    var btn = e.target && e.target.closest ? e.target.closest('[data-hfp] [data-fac]') : null;
    if (btn) {
      var group = btn.closest('[data-hfp]');
      setPressed(group, btn.getAttribute('data-fac'));
      group.setAttribute('data-touched', '');
      var k = group.getAttribute('data-file-key');
      if (k) { fileChosen[k] = pressed(group); }
    }
  });

  function bind() {
    var preview = document.getElementById('dw-transfer-preview');
    if (preview && filesBox() && !preview.__hfpBound) {
      preview.__hfpBound = true;   // 끌어 놓기 · 붙여넣기 · 지우기 모두 미리 보기를 다시 그리므로 그것을 본다
      new MutationObserver(function () { renderFiles(); }).observe(preview, { childList: true });
      // 바꿀 도면을 고르면 안 누른 파일 줄의 기본 공장이 따라간다. drawing-fix-picks.js 가 누르는 즉시 줄을 새로 그려
      // 누른 단추가 화면에서 빠지므로 누름이 아니라 다시 그린 것을 본다
      var pickRows = document.querySelector('#dwTransferModal [data-dfx-pick-rows]');
      if (pickRows) { new MutationObserver(function () { renderFiles(); }).observe(pickRows, { childList: true }); }
    }
    var pop = document.getElementById('dws-savesend');
    var fixBox = pop && pop.querySelector('[data-savesend-fix]');
    if (fixBox && wizardRows() && !pop.__hfpBound) {
      pop.__hfpBound = true;
      var watch = new MutationObserver(function () { if (!pop.hidden && !fixBox.hidden) { renderWizard(); } });
      watch.observe(pop, { attributes: true, attributeFilter: ['hidden'] });
      watch.observe(fixBox, { attributes: true, attributeFilter: ['hidden'] });
    }
  }

  document.addEventListener('show.bs.modal', function (e) {
    if (e.target && e.target.id === 'dwTransferModal') { fileChosen = {}; bind(); renderFiles(); }
  });
  document.addEventListener('change', function (e) {
    if (e.target && e.target.id === 'dw-transfer-mode') { window.setTimeout(renderFiles, 0); }
  });
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', bind); } else { bind(); }

  window.FomsHotfixFactory = { collect: collect, wizardPicks: wizardPicks, wizardSent: wizardSent, renderFiles: renderFiles };
})();
