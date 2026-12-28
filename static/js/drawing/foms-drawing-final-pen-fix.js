/* 생산 · 시공 단계에서 고친 도면을 펜 화면에서 바로 공장에 보내기(2026-12-28 승인 시안 docs/design/mockups/production-pen-continue.html).
 * [저장하고 공장에 보내기]를 누르면 묻는 창 하나 — 작업 중인 도면이면 빨간 줄, 공장에 남길 메모(꼭 적기), [계속 고치기] · [보내기].
 * 빨간 줄 글은 서버가 전달할 때와 같은 셈으로 준다(FomsFixSend.preview). 그사이 작업이 또 나아가 서버가 되물으면(409 warnings)
 * 그 글로 창을 다시 연다. 물어본 도면 열쇠는 mine.fixAck, 적던 메모는 mine.fixNote 에 들고 있는다(펜 화면을 닫으면 버린다).
 * foms-drawing-final-pen.js 가 펜 엔진과 같이 받는다(data-js-fix — 고치는 때만). */
(function () {
  'use strict';
  if (window.FomsFinalPenFix) { return; }

  var MEMO_ID = 'dw-fp-fix-memo';
  var TEXT = { title: '고친 도면을 공장에 보낼까요?', label: '공장에 남길 메모', must: '꼭 적기', hint: '예: 우측 EP 깊이를 600으로 바꿨습니다',
    empty: '공장에 남길 메모를 적어 주세요.', note: '보내면 영업 확인 없이 바로 최종 도면이 되고, 생산팀에 알림이 갑니다. 되돌릴 수 없습니다.',
    keep: '계속 고치기', go: '보내기', sent: '공장에 보냈습니다. 화면을 새로 읽습니다.' };

  function node(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) { el.className = cls; }
    if (text) { el.textContent = text; }
    return el;
  }
  function button(cls, text) {
    var el = node('button', 'dfx-btn ' + cls, text);
    el.type = 'button';
    return el;
  }
  function build(warnings, draft) { // 시안 dialog#memo 와 같은 차례
    var dialog = node('dialog', 'dfx-dialog');
    dialog.setAttribute('aria-label', TEXT.title);
    dialog.appendChild(node('div', 'dfx-dialog__head', TEXT.title));
    var body = dialog.appendChild(node('div', 'dfx-dialog__body'));
    warnings.forEach(function (w) {
      var box = body.appendChild(node('div', 'dfx-warn'));
      box.appendChild(node('div', 'dfx-warn__text', w.short || w.text));
      if (w.line && !w.short) { box.appendChild(node('div', 'dfx-warn__line', w.line)); }
    });
    var label = body.appendChild(node('label', 'dfx-tablet-memo', TEXT.label));
    label.htmlFor = MEMO_ID;
    label.appendChild(node('span', 'dfx-must', TEXT.must));
    var memo = body.appendChild(node('textarea', 'dfx-tablet-note'));
    memo.id = MEMO_ID;
    memo.placeholder = TEXT.hint;
    memo.value = draft || '';
    var error = body.appendChild(node('div', 'dfx-error', TEXT.empty));
    error.setAttribute('role', 'alert');
    error.hidden = true;
    body.appendChild(node('div', 'dfx-dialog__note', TEXT.note));
    var foot = dialog.appendChild(node('div', 'dfx-dialog__foot'));
    return { dialog: dialog, memo: memo, error: error, keep: foot.appendChild(button('dfx-btn--cancel', TEXT.keep)), go: foot.appendChild(button('dfx-btn--go', TEXT.go)) };
  }
  function show(mine, warnings) { // [보내기] = true. 메모가 비었으면 보내지 않고 창에 남는다
    var ui = build(warnings, mine.fixNote);
    if (typeof ui.dialog.showModal !== 'function') { // <dialog> 를 모르는 브라우저 — 같은 글을 브라우저 창으로 묻는다
      var typed = window.prompt(warnings.map(function (w) { return w.short || w.text; }).concat(TEXT.note, TEXT.label).join('\n\n'), mine.fixNote || '');
      mine.fixNote = String(typed || '').trim();
      return Promise.resolve(!!mine.fixNote);
    }
    document.body.appendChild(ui.dialog);
    return new Promise(function (resolve) {
      var going = false;
      ui.keep.addEventListener('click', function () { ui.dialog.close(); });
      ui.go.addEventListener('click', function () {
        going = !!ui.memo.value.trim();
        ui.error.hidden = going;
        if (going) { ui.dialog.close(); } else { ui.memo.focus(); }
      });
      ui.dialog.addEventListener('close', function () {
        mine.fixNote = ui.memo.value.trim();
        ui.dialog.remove();
        resolve(going);
      });
      ui.dialog.showModal();
      ui.memo.focus();
    });
  }
  function warningsOf(mine, key) { // 못 받으면 빨간 줄 없이 묻는다 — 보낼 때 서버가 되묻는다
    var fix = window.FomsFixSend;
    return fix ? fix.preview(mine.order, { picks: [key] }).then(function (plan) { return (plan && plan.warnings) || []; }) : Promise.resolve([]);
  }
  /** 보내기 전에 묻는다. 보내겠다고 하면 저장에 함께 실을 {note, ack_worked, ack_order_made}, 아니면 null. asked = 서버가 되물은 글. */
  function ask(mine, key, asked) {
    if (mine.fixAsking) { return Promise.resolve(null); }
    mine.fixAsking = true;
    return (asked ? Promise.resolve(asked) : warningsOf(mine, key)).then(function (warnings) {
      return show(mine, warnings).then(function (going) {
        mine.fixAsking = false;
        if (!going) { return null; }
        var ack = mine.fixAck = mine.fixAck || { idents: [], made: false };
        warnings.forEach(function (w) {
          if (w.ident && ack.idents.indexOf(w.ident) < 0) { ack.idents.push(w.ident); }
          if (w.order_made) { ack.made = true; }
        });
        return { note: mine.fixNote, ack_worked: ack.idents, ack_order_made: ack.made };
      });
    });
  }

  window.FomsFinalPenFix = { ask: ask, SENT: TEXT.sent };
})();
