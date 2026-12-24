/**
 * 도면 작업실 [도면 전달]/[수정본 전달] 창 — 생산 · 시공 단계 수정본 화면(설계서 docs/specs/2026-11-25-production-stage-drawing-revision_SPEC.md
 * §2-3, D2). 창 안 [data-dfx-changed] 가 있을 때만(생산 · 시공 단계 — 템플릿이 그때만 그린다) 움직인다.
 *
 * - '바뀐 도면' 줄: 고른 전달 대기 시트 · 방식 · 교체 대상 · 파일 고르기가 바뀔 때마다 R1 미리 보기(drawing-fix-send.js)로 다시 그린다.
 * - 파일로 올린 도면: 파일마다 [도면 1 … n] [새 도면] 고르기(공용 drawing-fix-picks.js — 고름은 파일마다, 다른 파일이 고른 도면 ·
 *   고른 전달 대기 시트의 새 판이 바꾸는 도면은 단추 꺼짐). 창을 열 때마다 · 주문이 바뀌면 고름을 비운다(D2 검토 A · B · D).
 * - 확인 글은 '바뀐 도면' 계산(R1 = 서버 계획) 하나로만 말한다(검토 C).
 * - '교체 대상 도면 선택' 칸은 R1 이 쓰인다고 할 때만 보인다(targets_needed — 같은 시트 자리를 못 찾은 마법사 시트뿐). 직접 올린
 *   파일은 아래 고르기 한 곳에서만 고른다(2026-12-15 사장님 "위에서 이미 고르는데 아래 단추는 왜 있냐").
 * - 인라인 submitTransfer 가 check(메모 · 고르기) · confirmSend(확인 한 번) · attachPicks · send(409 안전띠)를 부른다.
 * 자료(주문 · 확정 도면 · 도면 상태)는 지금 페이지의 #erp-drawing-workbench-config 를 읽는다.
 */
(function () {
  'use strict';

  if (window.FomsWorkbenchFix) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만(G4)

  var pickOrder = null;    // 고름이 속한 주문
  var timer = null;
  var sheetTaken = [];     // R1 미리 보기가 준 '이번 시트가 바꾸거나 빼는 도면' — 고르기 단추를 끈다(셋째 판 4)

  function modal() { return document.getElementById('dwTransferModal'); }
  function changedEl() { var m = modal(); return m ? m.querySelector('[data-dfx-changed]') : null; }
  function active() { return !!(changedEl() && window.FomsFixSend && window.FomsFixPicks); }

  function cfg() {
    try {
      var el = document.getElementById('erp-drawing-workbench-config');
      return (el && JSON.parse(el.textContent || '{}')) || {};
    } catch (e) {
      return {};
    }
  }

  function chosenFiles() {
    var input = document.getElementById('dw-transfer-files');
    return input && input.files ? Array.prototype.slice.call(input.files) : [];
  }

  function checkedValues(selector) {
    return Array.prototype.map.call(document.querySelectorAll(selector), function (cb) { return cb.value; });
  }

  var picks = null;
  function pickBox() {
    if (!picks && window.FomsFixPicks) {
      picks = window.FomsFixPicks.create({
        rows: function () { var w = pickWrap(); return w ? w.querySelector('[data-dfx-pick-rows]') : null; },
        wrap: pickWrap,
        files: chosenFiles,
        mode: function () { return (document.getElementById('dw-transfer-mode') || {}).value || ''; },
        currents: function () { return (cfg().drawing_files || []).filter(function (f) { return f && f.key; }); },
        blockedSheets: function () { return checkedValues('#dw-transfer-pending-cards .dw-pending-checkbox:checked'); },
        blockedKeys: function () { return sheetTaken; },
        releaseSheet: releaseSheet,
        onChange: function () { refresh(); }
      });
    }
    if (picks && pickOrder !== cfg().order_id) { picks.reset(); pickOrder = cfg().order_id; }
    return picks;
  }
  /** 그 전달 대기 시트 체크를 푼다 — 다음 미리 보기 전까지 그 도면도 막힌 목록에서 뺀다(주문 6385, 2026-12-15). */
  function releaseSheet(sheetId, key) {
    sheetTaken = sheetTaken.filter(function (k) { return k !== key; });
    Array.prototype.forEach.call(document.querySelectorAll('#dw-transfer-pending-cards .dw-pending-checkbox'), function (box) {
      if (box.value !== sheetId || !box.checked) { return; }
      box.checked = false;
      if (typeof Event === 'function' && box.dispatchEvent) { box.dispatchEvent(new Event('change', { bubbles: true })); }
    });
  }
  function pickWrap() { var m = modal(); return m ? m.querySelector('[data-dfx-picks]') : null; }
  function renderPicks() { if (pickBox()) { picks.render(); } }

  /** 지금 창에서 고른 것 → R1 질의 값(인라인 submitTransfer 가 서버에 보낼 값과 같은 규칙). */
  function sendPlan() {
    var mode = String((document.getElementById('dw-transfer-mode') || {}).value || 'APPEND').toUpperCase();
    return {
      sheets: checkedValues('#dw-transfer-pending-cards .dw-pending-checkbox:checked'),
      picks: pickBox() ? picks.list() : [],
      mode: mode,
      targets: mode === 'REPLACE' ? checkedValues('#dw-transfer-target-cards .drawing-target-checkbox:checked') : [],
      retransfer: String(cfg().drawing_status) === 'RETURNED' || mode === 'REPLACE' || mode === 'REPLACE_ALL'
    };
  }

  /** 교체 대상 칸 — 교체 방식에서도 이번 전달에 쓰일 때만 보인다. 숨기면 고른 것도 비운다(미리 보기를 못 받으면 보인 채). */
  function syncTargets(needed) {
    var wrap = document.getElementById('dw-transfer-target-wrap');
    var mode = String((document.getElementById('dw-transfer-mode') || {}).value || '').toUpperCase();
    if (!wrap || mode !== 'REPLACE') { return; }
    wrap.style.display = needed ? 'block' : 'none';
    if (needed) { return; }
    Array.prototype.forEach.call(document.querySelectorAll('#dw-transfer-target-cards .drawing-target-card'), function (card) {
      card.classList.remove('selected');
      var box = card.querySelector('.drawing-target-checkbox');
      if (box) { box.checked = false; }
    });
  }

  function refresh() {
    if (!active()) { return; }
    window.clearTimeout(timer);
    var modeEl = document.getElementById('dw-transfer-mode');
    if (modeEl && !modeEl.value) { window.FomsFixSend.setChanged(changedEl(), null); return; }   // 방식을 고르기 전에는 바뀔 도면을 모른다
    timer = window.setTimeout(function () {
      window.FomsFixSend.preview(cfg().order_id, sendPlan()).then(function (plan) {
        window.FomsFixSend.setChanged(changedEl(), plan);
        syncTargets(!plan || plan.targets_needed !== false);
        var before = pickBox() ? picks.list().join('|') : '';
        sheetTaken = (plan && plan.sheet_taken) || [];
        renderPicks();
        if (pickBox() && picks.list().join('|') !== before) { refresh(); }   // 못 고르게 된 고름이 지워졌다 — 줄을 다시
      });
    }, 200);
  }

  function noteError(show) {
    var m = modal();
    var err = m ? m.querySelector('[data-dfx-note-error]') : null;
    var note = document.getElementById('dw-transfer-note');
    if (err) { err.hidden = !show; }
    if (note) { note.classList.toggle('dfx-note-invalid', !!show); }
  }

  /** 보내기 전 화면 검사 — 메모 꼭 적기 · 파일마다 바꿀 도면. 막히면 글, 아니면 빈 글. */
  function check(note) {
    if (!String(note || '').trim()) {
      noteError(true);
      return window.FomsFixSend.NOTE_MSG;
    }
    return pickBox() && picks.missing() ? window.FomsFixSend.PICK_MSG : '';
  }

  /** 확인 한 번 — 작업된 도면 · 시공 대기면 보내기 전 확인 창, 아니면 '바뀐 도면' 줄 + 생산 확인 글. 미리 보기를 못 받으면
      지금 확인 글(oldText — 인라인 confirmMsg)로 묻는다(셋째 판 1). {ok, ack}. */
  function confirmSend(oldText, extra) {
    var S = window.FomsFixSend;
    var hotfix = S.HOTFIX_TEXT;
    if (!extra) {
      return S.gate(cfg().order_id, sendPlan(), function (plan) {
        return [plan.changed_line, hotfix].filter(Boolean).join('\n\n');
      }, modal(), oldText);
    }
    // 교체인데 안 바뀌고 남는 도면이 있다 — 안내(extra)를 확인 글 · 확인 창 맨 아래에 한 줄로 더한다.
    return S.preview(cfg().order_id, sendPlan()).then(function (plan) {
      if (!plan) { return { ok: window.confirm(oldText), ack: S.noAck() }; }
      if (plan.error) { return { ok: true, ack: S.noAck() }; }
      var warnings = plan.warnings || [];
      if (warnings.length) {
        return S.ask(warnings, hotfix + '\n\n' + extra, modal()).then(function (ok) { return { ok: ok, ack: ok ? S.ackOf(warnings) : S.noAck() }; });
      }
      return { ok: window.confirm([plan.changed_line, hotfix, extra].filter(Boolean).join('\n\n')), ack: S.noAck() };
    });
  }

  /** 파일마다 고른 도면 열쇠('' · 'NEW' 포함) — 인라인 submitTransfer 의 '남는 도면' 안내가 쓴다. */
  function picked() { return pickBox() ? picks.list() : []; }

  function attachPicks(created, originals) { return pickBox() ? picks.attach(created, originals) : created; }

  function send(url, payload) {
    return window.FomsFixSend.post(url, payload, modal());
  }

  if (!window.__FOMS_DFX_WB_BOUND) {
    window.__FOMS_DFX_WB_BOUND = true;
    document.addEventListener('change', function (e) {
      var t = e.target;
      if (!t || !active()) { return; }
      if (t.id === 'dw-transfer-files' || (t.classList && t.classList.contains('dw-pending-checkbox'))) { renderPicks(); refresh(); }
      else if (t.id === 'dw-transfer-mode') { syncTargets(false); renderPicks(); refresh(); }   // 미리 보기가 쓰인다고 하면 다시 보인다
    });
    document.addEventListener('click', function (e) {
      var t = e.target && e.target.closest ? e.target : null;
      if (!t || !active()) { return; }
      // 미리 보기 [x](removeFileFromPreview)는 change 를 안 낸다 — 붙잡는 단계에서 보고, 지운 뒤 다시 그린다
      if (t.closest('#dw-transfer-preview [data-file-index]')) { window.setTimeout(function () { renderPicks(); refresh(); }, 0); }
      else if (t.closest('#dw-transfer-target-cards .drawing-target-card')) { refresh(); }
    }, true);
    document.addEventListener('input', function (e) {
      if (e.target && e.target.id === 'dw-transfer-note' && String(e.target.value || '').trim()) { noteError(false); }
    });
    document.addEventListener('show.bs.modal', function (e) {
      if (e.target && e.target.id === 'dwTransferModal' && active()) {
        if (pickBox()) { picks.reset(); }
        syncTargets(false);
        renderPicks();
        refresh();
      }
    });
  }

  window.FomsWorkbenchFix = {
    active: active,
    check: check,
    confirmSend: confirmSend,
    attachPicks: attachPicks,
    picked: picked,
    send: send,
    refresh: refresh
  };
})();
