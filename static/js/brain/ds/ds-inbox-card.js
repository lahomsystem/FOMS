/**
 * 새 승인 대기 화면 — PC 지식 고침 카드 하나(설계서 2026-11-14-foms-graft 5.4 · 판 ⑥ · 옛 brain-inbox-card.js 와 같은 차례).
 *
 * 머리 → 승인의 뜻 → (⑥ 연결 카드: 물음 — ds-inbox-linkpick.js) → 기준 판 바뀜 경고 → (② 문장 · 금액) 바뀌는 칸 → 이유 →
 * 근거 한 줄(카드 다듬기 2단계 2) → 자세히 보기 → 걸린 자동 검사 → 등급 B 확인 → 고칠 칸(처음엔 숨김) → 결정 단추(승인 ·
 * 고쳐서 승인 · 거절 · 나중에 — 판정은 review.actionsFor, ⑥ 연결 · 다시 보기 카드는 끝 이름이 적힌 고르기 단추) → 거절 칸(처음엔
 * 숨김 — 까닭 칩 하나 고르기 + 한 줄 + [거절 보내기], 연결 카드는 한 줄만 · ③ 질문 답 까닭은 뺀다) → 알림 줄 → 같은 지식에
 * 붙은 제안. 카드를 본 시간은 ds-inbox-clock.js 가 잰다(제안 번호). 단추 이름은 이름 있는 액션 목록에서(review.actionLabel).
 * 글은 textContent 만 · 인라인 스타일 없음. 누름은 ds-inbox-act.js 가 받는다.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var review = window.FOMS_BRAIN_REVIEW;
  var kit = window.FOMS_DS_INBOX_KIT;
  if (!dom || !review || !kit) return;
  var el = dom.el;
  /** ③ 질문 카드의 답 까닭 — 보통 거절 칩에는 안 보인다(ds-inbox-question.js 와 같은 값). */
  var ANSWER_CODES = ['knowledge_right', 'outside_right', 'both_right'];

  /** 고칠 칸 하나 — 자료형(속성 틀)에 맞는 입력(글 · 날짜 · 수 · 고르기 · 쉼표 목록). 고르기 글은 이름표(값은 그대로). */
  function editInput(row, display) {
    var kind = row.datatype || 'text';
    var input;
    if (kind === 'enum') {
      input = el('select', { cls: 'f-select', attrs: { 'data-ds-edit': row.field } });
      [''].concat(row.choices || []).forEach(function (choice) {
        input.appendChild(el('option', { text: choice ? review.valueText(row.field, choice, display) : '(없음)',
                                         attrs: { value: choice } }));
      });
    } else {
      var type = { date: 'date', int: 'number', number: 'number' }[kind] || (row.field === 'text' ? null : 'text');
      input = el(row.field === 'text' ? 'textarea' : 'input', { cls: 'f-input', attrs: {
        'data-ds-edit': row.field, rows: row.field === 'text' ? 4 : null, type: type, step: kind === 'number' ? 'any' : null } });
    }
    var after = row.after;
    input.value = after === null || after === undefined ? '' : (Array.isArray(after) ? after.join(', ') : String(after));
    return input;
  }

  var EDIT_LABEL = '고친 값으로 승인';

  /** 바뀔 글 칸의 글 — 바뀐 낱말만 색(빠지는 글 빨강 · 들어가는 글 초록, 회색 아님). 글이 아니거나 한쪽이 비면 통째로. */
  function afterCell(row) {
    var cell = el('div', { cls: 'fb-side__view', attrs: { 'data-ds-side-view': '1' } });
    var iv = window.FOMS_DS_INBOX_VIEW;
    if (iv && iv.textDiff && !kit.isEmpty(row.before) && row.before !== row.after) {
      iv.textDiff(row.before, row.after).forEach(function (part) {
        if (part.kind === 'del') return;  // 빠지는 글은 왼쪽 칸에 있다
        cell.appendChild(el(part.kind === 'add' ? 'ins' : 'span', { cls: part.kind === 'add' ? 'fb-change__add' : null, text: part.text }));
      });
    } else {
      cell.appendChild(el('span', { cls: row.before === row.after ? null : 'fb-change__add', text: row.after }));
    }
    return cell;
  }

  function beforeCell(row) {
    var cell = el('div');
    var iv = window.FOMS_DS_INBOX_VIEW;
    if (iv && iv.textDiff && !kit.isEmpty(row.before) && !kit.isEmpty(row.after) && row.before !== row.after) {
      iv.textDiff(row.before, row.after).forEach(function (part) {
        if (part.kind === 'add') return;
        cell.appendChild(el(part.kind === 'del' ? 'del' : 'span', { cls: part.kind === 'del' ? 'fb-change__del' : null, text: part.text }));
      });
    } else {
      cell.appendChild(el('span', { text: row.before }));
    }
    return cell;
  }

  /** 자세히 보기 안 표 — 항목 · 지금 글 · 바뀔 글(지금 글이 모두 비면 '새로 생김' 한 칸). 고칠 수 있는 칸은 바뀔 글 칸에 입력이 숨어 있다가
   *  [수정 후 승인]을 누르면 그 자리에서 열린다. 고치지 않은 내용 칸(edit_extra)도 그때만 줄이 생긴다. */
  function sideTable(prop, c, canEdit) {
    var shown = kit.shownFields(prop);
    var rows = review.diffRows(shown, c.display);
    var extra = canEdit ? (prop.edit_extra || []).filter(function (r) { return r.editable !== false; }) : [];
    if (!rows.length && !extra.length) return null;
    var withBefore = shown.some(function (row) { return !kit.isEmpty(row.before); });
    var table = el('table', { cls: 'f-table f-table-compact fb-diff fb-side', attrs: { 'data-ds-side': '1' } });
    table.appendChild(el('caption', { cls: 'f-sr', text: '바뀌는 항목' }));
    var titles = withBefore ? ['항목', '지금 글', '바뀔 글'] : ['항목', '새로 생김'];
    table.appendChild(el('thead', { children: [el('tr', { children: titles.map(function (t) { return el('th', { text: t, attrs: { scope: 'col' } }); }) })] }));
    var body = el('tbody');
    var editable = {};
    review.editRows(prop).forEach(function (r) { editable[r.field] = r; });
    function addRow(row, label, hidden) {
      var cell = el('td', { cls: 'f-strong fb-diff__after' });
      var shownRow = { before: row.before || '', after: row.after || '' };
      cell.appendChild(afterCell(shownRow));
      var tds = [el('th', { cls: 'f-muted', text: label, attrs: { scope: 'row' } })];
      if (withBefore) tds.push(el('td', { children: [beforeCell(shownRow)] }));
      if (canEdit && editable[row.field]) {
        var input = editInput(editable[row.field], c.display);
        input.hidden = true;
        input.setAttribute('aria-label', '수정할 ' + label);
        cell.appendChild(input);
      }
      tds.push(cell);
      var tr = el('tr', { children: tds });
      if (hidden) { tr.hidden = true; tr.setAttribute('data-ds-extra', '1'); }
      body.appendChild(tr);
    }
    rows.forEach(function (r) { addRow({ field: r.field, before: r.before, after: r.after }, r.label, false); });
    var shownNames = rows.map(function (r) { return r.field; });
    var extraRows = review.diffRows(extra, c.display);
    extra.forEach(function (row, i) {
      if (shownNames.indexOf(row.field) >= 0) return;
      addRow({ field: row.field, before: extraRows[i].after, after: extraRows[i].after }, extraRows[i].label, true);
    });
    table.appendChild(body);
    return el('div', { cls: 'f-section fb-diff-wrap', children: [table] });
  }

  /** 고친 값 — 입력 칸이 처음 제안과 다르면 그 값들, 아니면 null. */
  function editsOf(box, prop) {
    var values = {};
    Array.prototype.slice.call(box.querySelectorAll('[data-ds-edit]')).forEach(function (input) {
      values[input.getAttribute('data-ds-edit')] = input.value;
    });
    return review.editsFrom(prop, values);
  }

  /** [승인] 한 단추 — 고친 값이 있으면 이름이 '고친 값으로 승인'. */
  function syncApply(box, prop) {
    var button = box.querySelector('[data-ds-act="apply"]');
    if (!button) return;
    if (!button.hasAttribute('data-ds-label')) button.setAttribute('data-ds-label', button.textContent);
    var text = editsOf(box, prop) ? EDIT_LABEL : button.getAttribute('data-ds-label');
    var tail = button.childNodes[button.childNodes.length - 1];
    if (tail && tail.nodeType === 3) tail.data = text;
  }

  /** 확인이 필요한 제안은 확인란에 체크해야 [승인]이 눌린다. */
  function syncGate(box) {
    var need = box.querySelector('[data-ds-confirm]');
    var button = box.querySelector('[data-ds-act="apply"]');
    if (!need || !button) return;
    button.disabled = !need.checked;
    if (need.checked) button.removeAttribute('title');
    else button.setAttribute('title', '바뀌는 값을 확인하고 확인란에 체크하면 눌러집니다.');
  }

  /** 거절 보내기가 켜지는가 — 칩이 있으면 하나 골랐고, 한 줄을 MIN_NOTE 자 넘게(서버와 같은 2자) 적었을 때. */
  var MIN_NOTE = 2;
  var LINK_HEAD = '연결하지 않는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';
  var DROP_HEAD = '연결을 해제하는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';

  function rejectReady(box) {
    var input = box && box.querySelector('[data-ds-reject-note]');
    var chips = box ? Array.prototype.slice.call(box.querySelectorAll('[data-reject-code]')) : [];
    var picked = !chips.length || chips.some(function (chip) { return chip.getAttribute('aria-pressed') === 'true'; });
    return !!input && picked && input.value.trim().length >= MIN_NOTE;
  }

  function syncReject(box) {
    var send = box && box.querySelector('[data-ds-act="reject-send"]');
    if (send) send.disabled = !rejectReady(box);
  }

  /** 까닭 칩 하나 고르기 — 누르면 눌림 표시만(바로 보내지 않는다). */
  function pickChip(chip) {
    var box = chip.closest('[data-ds-reject-box]');
    Array.prototype.slice.call(box.querySelectorAll('[data-reject-code]')).forEach(function (one) {
      one.setAttribute('aria-pressed', one === chip ? 'true' : 'false');
    });
    syncReject(box);
  }

  /** 거절 칸 — ② 같은 내용 카드는 칩 하나 고르기 + 한 줄, 연결 · 다시 보기 카드는 한 줄만(코드 other · 빼기). */
  function rejectBox(c, prop) {
    var link = !!(prop && prop.link);
    var recheck = !!(prop && prop.action === kit.RECHECK);
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-reject-box': '1' } });
    box.hidden = true;
    var id = 'fb-reject-' + (prop ? prop.id : 'x');
    if (link) {
      box.appendChild(el('label', { cls: 'f-h6', text: recheck ? DROP_HEAD : LINK_HEAD, attrs: { 'for': id } }));
    } else {
      box.appendChild(el('span', { cls: 'f-h6', text: '거절 사유를 고르고 한 줄로 적어 주세요.' }));
      var row = el('div', { cls: 'f-row f-gap4 fb-reject-chips', attrs: { role: 'group', 'aria-label': '거절 사유' } });
      review.actionChoices(c.actions, 'reject', 'code').filter(function (choice) {
        return ANSWER_CODES.indexOf(choice.value) < 0;
      }).forEach(function (choice) {
        var chip = kit.button(choice.label, 'reject-code', 'f-btn-small f-btn-outlined');
        chip.setAttribute('data-reject-code', choice.value);
        chip.setAttribute('aria-pressed', 'false');
        row.appendChild(chip);
      });
      box.appendChild(row);
    }
    var input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-reject-note': '1',
                                                       'aria-label': link ? null : '거절 사유 한 줄' } });
    input.addEventListener('input', function () { syncReject(box); });
    var send = kit.button(recheck ? '연결 해제 확정' : '거절 확정', 'reject-send', '');
    send.disabled = true;
    box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, send] }));
    return box;
  }

  /** 결정 단추 줄 — PC 판정(review.actionsFor(prop, false)). */
  function actions(prop, c) {
    var allowed = review.actionsFor(prop, false);
    var bar = el('div', { cls: 'f-actions' });
    if (allowed.apply) bar.appendChild(kit.button(review.actionLabel(c.actions, 'apply'), 'apply', 'f-btn-primary', 'tick'));
    if (allowed.edit) {
      bar.appendChild(kit.button(review.actionLabel(c.actions, 'edit_apply'), 'edit', '', 'edit'));
    }
    if (allowed.reject) bar.appendChild(kit.button(review.actionLabel(c.actions, 'reject'), 'reject', 'f-btn-minimal', 'cross'));
    if (allowed.later) bar.appendChild(kit.button('보류', 'later', 'f-btn-minimal', 'time'));
    var wrap = el('div', { cls: 'f-col', children: [bar] });
    if (allowed.reject) wrap.appendChild(rejectBox(c, prop));
    return wrap;
  }

  /** 계산기 금액 한 줄(값을 볼 수 없는 사람에게는 이름만). */
  function priceLine(price) {
    if (price.exists === false) return '금액: 견적 계산기에서 이 옵션을 찾지 못했습니다. 견적 계산기의 옵션 이름을 확인해 주세요.';
    var value = price.hidden ? '(금액은 가격 재량 권한이 있는 사람에게만 보입니다)' : '현재 ' + (price.value || '금액 없음');
    return "금액: 견적 계산기 '" + (price.label || '') + "', " + value;
  }

  /** ② 문장 카드 — AI · 직원이 알게 될 글 · 금액 줄. */
  function sentenceBlock(prop) {
    if (prop.merge && window.FOMS_DS_INBOX_MERGE) return window.FOMS_DS_INBOX_MERGE.block(prop);  // 합치기 카드 줄
    if (prop.bundle && window.FOMS_DS_INBOX_BUNDLE) return window.FOMS_DS_INBOX_BUNDLE.block(prop);  // 묶음 · 결정 기록 카드 줄
    var box = el('div', { cls: 'f-col f-gap4' });
    if (prop.sentence) {
      box.appendChild(el('span', { cls: 'f-h6', text: 'AI와 직원이 참고할 내용' }));
      box.appendChild(el('p', { cls: 'f-quote', text: prop.sentence }));
    }
    var prices = prop.prices || [];
    prices.forEach(function (price) { box.appendChild(el('p', { cls: 'f-small', text: priceLine(price) })); });
    if (prices.length) box.appendChild(el('p', { cls: 'f-help', text: '견적 계산기의 금액을 바꾸면 이 금액도 함께 바뀝니다.' }));
    return box;
  }

  /** 제안 하나(카드의 첫 제안 또는 붙은 제안). */
  function proposal(prop, card, c, primary) {
    var box = el('div', { cls: 'f-col fb-prop' + (primary ? '' : ' fb-prop--attached'), attrs: { 'data-change-id': prop.id } });
    var clock = window.FOMS_DS_INBOX_CLOCK;
    if (clock && clock.watch) clock.watch(box, prop.id);  // 본 시간 — 제안 번호로(다시 그려도 이어 간다)
    var pick = window.FOMS_DS_INBOX_LINKPICK;
    pick = primary && (card.bin === 'rules' || (prop.choices || []).length) && prop.link && pick ? pick : null;  // ⑥ · 고를 곳이 있는 ② 연결
    if (!primary) box.appendChild(el('p', { cls: 'f-strong', text: review.summary({ main: prop, type: card.type, name: card.name }, c.display) }));
    kit.linkLines(prop, !!pick && prop.action !== kit.RECHECK).forEach(function (n) { box.appendChild(n); });  // 무엇을 어디에 잇는지
    if (primary && prop.meaning) box.appendChild(el('p', { cls: 'f-small f-muted', text: prop.meaning }));
    if (pick) box.appendChild(pick.question(prop));
    var warn = review.conflictText(prop);
    if (warn) {
      box.appendChild(el('div', { cls: 'f-callout f-callout-warning', attrs: { role: 'note' },
                                  children: [kit.icon('warning-sign'), el('span', { text: warn })] }));
    }
    var sentence = primary && card.bin === 'content';  // ② 문장 카드
    var names = primary && (card.bin === 'names' || card.bin === 'mark');  // 묶음 줄이 이유를 대신한다
    if (!pick) box.appendChild(sentence ? sentenceBlock(prop) : kit.diffTable(prop, c));
    if (!names && prop.action !== kit.RECHECK && kit.reasonShown(prop)) box.appendChild(kit.reasonLine(prop));  // 다시 보기는 뜻 줄과 같은 말
    var proof = kit.proofLine(prop);
    if (proof) box.appendChild(proof);
    var detail = el('details', { cls: 'fb-drawer' });
    detail.appendChild(el('summary', { cls: 'f-small', text: '자세히 보기' }));
    var side = pick ? ((prop.fields || []).length ? kit.diffTable(prop, c) : null) : sideTable(prop, c, review.actionsFor(prop, false).edit);
    if (side) detail.appendChild(side);
    detail.appendChild(kit.detailBits(prop, card, c, primary));
    box.appendChild(detail);
    var failed = kit.gates(prop, c);
    if (failed) box.appendChild(failed);
    if (prop.confirm && !(prop.base && prop.base.changed)) box.appendChild(kit.confirmBox(prop, c));
    box.appendChild(pick ? pick.actions(prop, c) : actions(prop, c));
    box.appendChild(kit.statusLine());
    box.addEventListener('change', function (e) { if (e.target && e.target.hasAttribute && e.target.hasAttribute('data-ds-confirm')) syncGate(box); });
    box.addEventListener('input', function (e) { if (e.target && e.target.hasAttribute && e.target.hasAttribute('data-ds-edit')) syncApply(box, prop); });
    syncGate(box);
    var drawer = kit.adminDrawer(prop, card);
    if (drawer) box.appendChild(drawer);
    return box;
  }

  /** 카드 하나 — li(data-card-id). */
  function build(card, c) {
    var li = el('li', { cls: 'f-card f-card-compact f-col fb-icard', attrs: { 'data-card-id': card.id } });
    li.appendChild(kit.headOf(card, c));
    li.appendChild(proposal(card.main, card, c, true));
    if (card.attached.length) {
      var more = el('details', { cls: 'fb-drawer' });
      more.appendChild(el('summary', { cls: 'f-small', text: '같은 지식에 대한 다른 제안 ' + card.attached.length + '건' }));
      card.attached.forEach(function (prop) { more.appendChild(proposal(prop, card, c, false)); });
      li.appendChild(more);
    }
    return li;
  }

  window.FOMS_DS_INBOX_CARD = { build: build, rejectBox: rejectBox, rejectReady: rejectReady, pickChip: pickChip,
                                 syncGate: syncGate, syncApply: syncApply, editsOf: editsOf };
})();
