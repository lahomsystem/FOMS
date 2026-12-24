/**
 * 새 승인 대기 화면 — 결정 보내기(설계서 2026-11-14-foms-graft 5.4 · 옛 brain-inbox.js 의 결정 흐름 그대로).
 * POST /api/brain/proposals/<id>/apply · reject · bulk-apply(fetch 는 brain-dom.js 한 곳 — try/catch + data.success).
 *
 * - 승인: 기준 판 · 카드를 본 시간(ds-inbox-clock.js — 잰 값이 있을 때만) · 등급 B 확인 글을 같이 보낸다(서버가 다시 본다 —
 *   결정한 사람은 서버가 로그인 사용자로만 정한다). 확인 칸을 안 눌렀으면 보내지 않는다.
 * - 고쳐서 승인: 누르면 고칠 칸이 열리고 단추가 '고치기 닫기'로(다시 누르면 닫힘 — F08), '고친 값으로 승인'이 넣는다.
 * - 합치기 카드 승인 바로 뒤에도 ds-inbox-undo.js 가 같은 줄에 [합치기 되돌리기]를 보인다(설계 글 2026-11-29 6절).
 * - 거절: 거절 칸을 열고, 까닭 칩 하나를 고르고(눌림 표시만) 한 줄을 적어 [거절 보내기](카드 다듬기 1단계 5 — 연결 카드는 한 줄만 ·
 *   코드 other). 바로 뒤 ds-inbox-undo.js 가 [되돌리기]를 보인다. 나중에 · PC 에서 볼게요: 이 화면에서만 접는다(서버 쓰기 없음).
 * - ⑥ 고르기(ds-inbox-linkpick.js): POST …/<번호>/pick — 다른 곳을 고른 뒤에도 [되돌리기](같이 넣은 연결을 뺀다). 다시 보기
 *   '틀려요 — 빼기'는 거절 칸과 같은 한 줄(꼭 적는다).
 * - 표: 체크한 줄만, 확인 창 한 번 뒤(F24) — 안 고친 줄은 50개씩 한꺼번에, 이름을 고친 줄은 하나씩 '고쳐서 승인'. 표가 보인
 *   시간을 줄 수로 나눠 보낸다(한꺼번에 승인 몫 — 1단계 3).
 * - 등급 A 모두 승인: 확인 창 한 번 뒤 한꺼번에.
 * 오류 글은 서버가 정한 말 그대로(BRAIN_DOC_SYNC 지식 문서 엇갈림 · 기준 판 바뀜 …) 그 제안 줄에 적는다.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var review = window.FOMS_BRAIN_REVIEW;
  var iv = window.FOMS_DS_INBOX_VIEW;
  var tableKit = window.FOMS_DS_INBOX_TABLE;
  var clock = window.FOMS_DS_INBOX_CLOCK;
  var cardKit = window.FOMS_DS_INBOX_CARD;
  var pickKit = window.FOMS_DS_INBOX_LINKPICK;
  var RECHECK = 'link_recheck';  // 다시 보기 카드 액션 이름(ds-inbox-kit.js RECHECK 와 같은 값)
  if (!dom || !review || !iv) return;

  /**
   * deps: { urls, findView(id), reload(), defer(cardId), status(text, kind) }.
   * 돌려주는 것: { onAct(button), applyTable(button), bulk(ids) }.
   */
  function create(deps) {
    function propStatus(box, text, kind) {
      dom.setStatus(box.querySelector('[data-ds-prop-status]'), text, kind);
    }

    function busy(box, on) {
      Array.prototype.slice.call(box.querySelectorAll('[data-ds-act]')).forEach(function (b) { b.disabled = on; });
      if (!on && cardKit && cardKit.syncGate) cardKit.syncGate(box);  // 확인이 필요한 카드는 체크 전까지 [승인] 잠금
    }

    async function send(box, url, body, undo) {
      busy(box, true);
      propStatus(box, '보내는 중…');
      var res = await dom.postJson(url, body);
      if (!res.ok) {
        busy(box, false);
        propStatus(box, res.error, 'error');
        return;
      }
      if (clock && clock.done) clock.done(box.getAttribute('data-change-id'));  // 정한 카드는 더 세지 않는다
      propStatus(box, (res.data && res.data.message) || '처리했습니다.');
      await deps.reload();
      if (typeof undo === 'function') undo = undo(res.data || {});
      if (undo && window.FOMS_DS_INBOX_UNDO) window.FOMS_DS_INBOX_UNDO.offer(undo);
    }

    /** 이 카드를 본 시간(밀리초 — 못 쟀으면 0, 보내는 쪽이 싣지 않는다). */
    function viewMs(box) {
      return clock && clock.ms ? clock.ms(box.getAttribute('data-change-id')) : 0;
    }

    function titleOf(box) {
      var head = (box.closest('[data-card-id]') || box).querySelector('.f-strong');
      return head ? head.textContent : '';
    }

    /** [거절 보내기] — 연결 카드는 코드 other, 다시 보기 카드는 빼기(pick drop). */
    function sendReject(box, prop, button) {
      var rbox = button.closest('[data-ds-reject-box]');
      if (!cardKit || !cardKit.rejectReady(rbox)) { propStatus(box, '거절 사유를 고르고 한 줄로 적어 주세요.', 'error'); return; }
      var note = rbox.querySelector('[data-ds-reject-note]').value.trim();
      var url = deps.urls.proposals + '/' + prop.id;
      if (prop.action === RECHECK && pickKit) {
        send(box, url + '/pick', pickKit.bodyOf(prop, 'drop', { note: note, viewMs: viewMs(box) }), null);
        return;
      }
      var chip = rbox.querySelector('[data-reject-code][aria-pressed="true"]');
      var body = { code: chip ? chip.getAttribute('data-reject-code') : 'other', note: note };
      var ms = viewMs(box);
      if (ms >= 1) body.view_ms = ms;
      send(box, url + '/reject', body, { id: prop.id, title: titleOf(box) });
    }

    /** ⑥ 고르기 단추 — 다른 곳을 골랐으면 되돌리기에 같이 넣은 연결 번호를 넘긴다. */
    function sendPick(box, prop, button) {
      var pick = button.getAttribute('data-pick');
      var when = box.querySelector('[data-ds-pick-when]');
      var body = pickKit.bodyOf(prop, pick, { to: button.getAttribute('data-pick-to'), viewMs: viewMs(box),
                                              when: pick === 'both' && when ? when.value.trim() : '' });
      var title = titleOf(box);
      send(box, deps.urls.proposals + '/' + prop.id + '/pick', body, pick === 'other' && prop.action !== RECHECK
        ? function (data) { return { id: prop.id, link: data.added, title: title }; } : null);
    }

    var asker = window.FOMS_DS_INBOX_ASK ? window.FOMS_DS_INBOX_ASK.create(deps, { sendReject: sendReject, propStatus: propStatus }) : null;  // 질문 카드(되묻기 · 까닭 문장 · 모르겠음)

    function confirmed(box) {
      var input = box.querySelector('[data-ds-confirm]');
      if (!input) return !!box.querySelector('[data-ds-ask-yes]');  // 질문 카드는 확인란이 없다 — [예] 를 누른 것이 확인
      return !!input.checked;
    }

    function readEdits(box, prop) {
      var values = {};
      Array.prototype.slice.call(box.querySelectorAll('[data-ds-edit]')).forEach(function (input) {
        values[input.getAttribute('data-ds-edit')] = input.value;
      });
      return review.editsFrom(prop, values);
    }

    function apply(box, prop, edits) {
      if (prop.confirm && !confirmed(box)) {
        propStatus(box, '중요한 값이 바뀌는 제안입니다. 바뀌는 값을 확인하고 확인란에 체크해 주세요.', 'error');
        return;
      }
      var body = review.applyBody(prop, { viewMs: viewMs(box), confirmed: confirmed(box), edits: edits });
      var owner = prop.merge || prop.bundle;  // 합치기 · 묶음 · 결정 기록 — 바로 뒤 [되돌리기](그 카드 되돌리기 주소)
      var head = owner && (box.closest('[data-card-id]') || box).querySelector('.f-strong');
      send(box, deps.urls.proposals + '/' + prop.id + '/apply', body, owner ? { id: prop.id, title: head ? head.textContent : '', merge: !!prop.merge, bundle: !!prop.bundle } : null);
    }

    /** [수정 후 승인] — 자세히 보기 표의 바뀔 글 칸을 그 자리에서 입력 칸으로 열고 닫는다(F08). */
    function toggleEdit(box, start) {
      var table = box.querySelector('[data-ds-side]');
      if (!table) return;
      var open = !start.hasAttribute('data-ds-editing');
      if (!start.hasAttribute('data-ds-label')) start.setAttribute('data-ds-label', start.textContent);
      var drawer = table.closest('details');
      if (open && drawer) drawer.open = true;
      Array.prototype.slice.call(table.querySelectorAll('[data-ds-edit]')).forEach(function (input) { input.hidden = !open; });
      Array.prototype.slice.call(table.querySelectorAll('[data-ds-side-view]')).forEach(function (view) {
        view.hidden = open && !!view.parentNode.querySelector('[data-ds-edit]');
      });
      Array.prototype.slice.call(table.querySelectorAll('[data-ds-extra]')).forEach(function (row) { row.hidden = !open; });
      start.removeChild(start.childNodes[start.childNodes.length - 1]);  // 아이콘은 두고 글만 바꾼다
      start.appendChild(document.createTextNode(open ? '수정 닫기' : start.getAttribute('data-ds-label')));
      start.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) start.setAttribute('data-ds-editing', '1'); else start.removeAttribute('data-ds-editing');
      var first = open ? table.querySelector('[data-ds-edit]') : null;
      if (first) first.focus();
    }

    function onAct(button) {
      var box = button.closest('[data-change-id]');
      var prop = box && deps.findView(box.getAttribute('data-change-id'));
      if (!prop) return;
      var act = button.getAttribute('data-ds-act');
      if (asker && asker.onAct(act, button, box, prop)) return;
      if (act === 'apply') apply(box, prop, readEdits(box, prop));
      else if (act === 'edit') toggleEdit(box, button);
      else if (act === 'reject' || act === 'pick-both') {
        var open = box.querySelector(act === 'reject' ? '[data-ds-reject-box]' : '[data-ds-pick-both-box]');
        if (open) open.hidden = !open.hidden;
        button.setAttribute('aria-expanded', open && !open.hidden ? 'true' : 'false');
        var field = open && !open.hidden ? open.querySelector('input') : null;
        if (field) field.focus();
      } else if (act === 'reject-code' && cardKit) {
        cardKit.pickChip(button);
      } else if (act === 'reject-send') {
        sendReject(box, prop, button);
      } else if (act === 'pick' && pickKit) {
        sendPick(box, prop, button);
      } else if (act === 'later') {
        var card = button.closest('[data-card-id]');
        if (card) deps.defer(card.getAttribute('data-card-id'));
      }
    }

    /** 표의 체크한 줄 승인. */
    async function applyTable(button) {
      var list = button.closest('[data-ds-inbox-cards]') || deps.root;
      var tableStatus = list.querySelector('[data-ds-table-status]');
      var pick = tableKit.collect(list);
      if (!pick.ids.length && !pick.edits.length) { dom.setStatus(tableStatus, '체크한 항목이 없습니다.', 'error'); return; }
      var total = pick.ids.length + pick.edits.length;
      if (!window.confirm(iv.confirmTableText(total))) return;  // 취소면 안 보낸다(F24)
      var spent = clock && clock.ms ? clock.ms('table:' + button.getAttribute('data-ds-table-apply')) : 0;  // 표가 보인 시간
      button.disabled = true;
      dom.setStatus(tableStatus, '승인하는 중…');
      var done = 0;
      var failed = 0;
      for (var i = 0; i < pick.ids.length; i += 50) {
        var part = pick.ids.slice(i, i + 50);
        var share = Math.round(spent * part.length / total);  // 서버가 줄 수로 다시 나눈다(줄마다 ms_share)
        var res = await dom.postJson(deps.urls.bulk, share >= 1 ? { ids: part, view_ms: share } : { ids: part });
        if (!res.ok) { failed += part.length; continue; }
        done += res.data.applied.length;
        failed += (res.data.failed || []).length;
      }
      for (var j = 0; j < pick.edits.length; j += 1) {
        var view = deps.findView(pick.edits[j].id);
        var edits = {};
        edits[tableKit.prefField] = pick.edits[j].name;
        var one = view && await dom.postJson(deps.urls.proposals + '/' + view.id + '/apply',
                                             review.applyBody(view, { viewMs: spent / total, confirmed: true, edits: edits }));
        if (one && one.ok) done += 1; else failed += 1;
      }
      await deps.reload();
      deps.status(iv.doneText(done, failed), failed ? 'error' : undefined);
    }

    /** 등급 A 모두 승인 — 확인 창 한 번 뒤. */
    async function bulk(button, ids) {
      if (!ids.length || !window.confirm('간단한 제안 ' + ids.length + '건을 한 번에 승인할까요?')) return;
      button.disabled = true;
      var res = await dom.postJson(deps.urls.bulk, { ids: ids });
      button.disabled = false;
      if (!res.ok) {
        deps.status(res.error, 'error');
        return;
      }
      await deps.reload();
      deps.status(iv.doneText(res.data.applied.length, (res.data.failed || []).length));
    }

    return { onAct: onAct, applyTable: applyTable, bulk: bulk };
  }

  window.FOMS_DS_INBOX_ACT = { create: create };
})();
