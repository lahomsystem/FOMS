/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 창의 품목 줄에 붙는 "시공자 정함" · "분류 정함" 표시와 [되돌리기],
 * 그리고 품목 줄마다 [시공자 바꾸기] · [이 품목 빼기](사장님 12-14 "시공자 바꾸거나, 아예 삭제 하는것도").
 *
 * 확인 필요 카드나 이 창에서 이 한 건만 정한 값은 서버 줄 데이터에
 * workers_picked · worker_pick_entry_id · category_picked · category_pick_entry_id 로 온다.
 * 표시는 installer-pay-detail-cells.js 의 품목 칸이 P.pickMarks 로 붙인다. [되돌리기]는 관리 권한 · 열린 달에만 보인다.
 * 누르면 까닭을 받고(P.askReason) POST /entries/{입력 번호}/void → 달 화면을 다시 읽는다.
 * 시공자를 여러 명 정했으면 입력 하나를 함께 쓰므로, 같은 입력 번호를 쓴 사람 이름을 모두 모아 보여 준다.
 *
 * [시공자 바꾸기]  설정의 기사님을 고르는 창(지금 맡은 사람에 미리 체크) → POST /entries WORKER {workers}.
 *                  이미 정해 둔 값이 있으면 replaces 로 갈아 끼운다. 주문의 시공자 칸은 그대로 두고 이 품목만 바뀐다.
 * [이 품목 빼기]   까닭을 받고 POST /entries WORKER {workers: [], cleared: true} — 이 품목은 시공비 · 운임에서 빠진다.
 *                  빠진 품목은 사람 데이터 cleared[] 로 오고, 원래 맡았던 사람 내역의 그날 자리에
 *                  "시공자 지움: 품목 (원래 누구)" 흐린 줄 + [되돌리기](그 입력을 void)로 보인다(P.clearedRows).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var WORKERS_MAX = 6;   // 서버 entries.WORKERS_MAX 와 같다
  var WHAT = {
    worker: { title: '정한 시공자 되돌리기', line: '이 품목에 정해 둔 시공자를 지웁니다. 주문의 시공자 칸으로 돌아가고, 그 칸이 비어 있으면 다시 확인 필요로 갑니다.' },
    cleared: { title: '뺀 품목 되돌리기', line: '이 품목을 다시 시공비에 넣습니다. 원래 맡았던 시공자로 돌아갑니다.' },
    category: { title: '정한 분류 되돌리기', line: '이 품목에 정해 둔 분류를 지웁니다. 분류를 다시 못 찾은 줄이 되어 확인 필요로 돌아갑니다.' },
  };

  /** 같은 입력 번호로 정해진 시공자 이름들(내역 창에 열린 사람 말고 함께 정한 사람까지). */
  function pickedNames(ctx, p, entryId) {
    var names = [];
    var people = (ctx.state.data && ctx.state.data.people) || [p];
    people.forEach(function (who) {
      (who.days || []).forEach(function (d) {
        (d.lines || []).forEach(function (l) {
          if (l.workers_picked && l.worker_pick_entry_id === entryId && names.indexOf(who.worker) < 0) names.push(who.worker);
        });
      });
    });
    return names.length ? names : [p.worker];
  }

  /** 줄 안의 되돌리기는 [⋯] 에 모여 무엇을 되돌리는지 적는다. 지운 품목 줄은 단추가 하나뿐이라 짧게 쓴다. */
  function undoButton(ctx, p, day, entryId, kind) {
    var b = el('button', 's-ipp-addbtn s-ipp-undo', kind === 'cleared' ? '되돌리기' : WHAT[kind].title);
    b.type = 'button';
    b.setAttribute('aria-label', WHAT[kind].title);
    b.addEventListener('click', function () {
      P.askReason(ctx, {
        title: WHAT[kind].title, sub: p.worker + ' · ' + P.shortDay(day), okText: '되돌리기', line: WHAT[kind].line,
        run: function (reason) { return P.request('POST', ctx.urls.entries + '/' + entryId + '/void', { reason: reason }); },
      });
    });
    return b;
  }

  function markRow(ctx, p, day, text, entryId, kind) {
    var row = el('div', 's-ipp-pickrow');
    row.appendChild(P.chip(text, 'edit', '이 한 건만 정한 값입니다. 주문의 시공자 칸은 그대로입니다.'));
    if (P.canWrite(ctx, day) && entryId) row.appendChild(undoButton(ctx, p, day, entryId, kind));
    return row;
  }

  /** 이 품목(같은 날 · 주문 · 품목)을 맡은 사람 이름 — 여럿이 나눴으면 모두. */
  function itemNames(ctx, p, day, l) {
    var names = [];
    ((ctx.state.data && ctx.state.data.people) || [p]).forEach(function (who) {
      (who.days || []).forEach(function (d) {
        if (d.day !== day) return;
        (d.lines || []).forEach(function (x) {
          if (x.order_id === l.order_id && x.item_ref === l.item_ref && names.indexOf(who.worker) < 0) names.push(who.worker);
        });
      });
    });
    return names.length ? names : [p.worker];
  }

  /** WORKER 몸통 — 정할 때의 품목 이름 · 자수를 같이 보내야 뒤에 품목이 바뀐 것을 서버가 알아챈다. */
  function pickBody(day, l, extra) {
    var body = Object.assign({ kind: 'WORKER', work_date: day, order_id: l.order_id, item_ref: l.item_ref,
      snapshot: { item_name: l.item_name, item_units: l.item_units } }, extra);
    if (l.worker_pick_entry_id) body.replaces = l.worker_pick_entry_id;
    return body;
  }

  function nameBox(names, text) {
    var label = el('label', 's-ipi-who-name'), c = el('input', 's-ipi-who-box');
    c.type = 'checkbox'; c.value = text; c.checked = names.indexOf(text) >= 0;
    add(label, c, el('span', '', text));
    return { label: label, box: c };
  }

  async function changeWorkers(ctx, p, day, l) {
    try { if (P.ipSettings) await P.ipSettings(ctx); } catch (err) { if (P.toast) P.toast(ctx, err.message); return; }
    var now = itemNames(ctx, p, day, l), list = [], roster = ((ctx.state.ipSet || {}).settings || {}).workers || [];
    roster.forEach(function (w) { if (w && w.name && list.indexOf(w.name) < 0) list.push(w.name); });
    now.forEach(function (n) { if (list.indexOf(n) < 0) list.push(n); });
    var picks = list.map(function (n) { return nameBox(now, n); });
    function chosen() { return picks.filter(function (x) { return x.box.checked; }).map(function (x) { return x.box.value; }); }
    var split = el('p', 's-ipi-split');
    P.openDialog(ctx, {
      title: '시공자 바꾸기', okText: '바꾸기',
      sub: [{ b: P.shortDay(day) + ' · ', t: (l.customer_name || '') + ' · ' + (l.item_name || '') }, '지금 시공자: ' + now.join(' · ')],
      build: function (body) {
        var group = el('div', 's-ipi-who s-ipp-whopick');
        group.setAttribute('role', 'group');
        group.setAttribute('aria-label', '시공자 고르기');
        picks.forEach(function (x) { group.appendChild(x.label); });
        if (!roster.length) add(group, el('span', 's-ipi-who-none', '설정에 기사님이 없습니다. 설정에서 먼저 넣어 주세요.'));
        add(body, el('p', 's-ip-hint', '이 품목만 바뀝니다. 주문의 시공자 칸은 그대로 둡니다. 여러 명을 고르면 자수 · 시공비를 똑같이 나눕니다.'), group, split);
      },
      onInput: function () { var n = chosen().length; split.textContent = n > 1 ? '자수 · 시공비를 ' + n + '명이 똑같이 나눕니다' : ''; split.hidden = n < 2; },
      check: function () {
        var n = chosen().length;
        return !n ? '시공자를 한 명 이상 골라 주세요.' : n > WORKERS_MAX ? '시공자는 ' + WORKERS_MAX + '명까지 고를 수 있습니다.' : '';
      },
      onOk: function () { return P.request('POST', ctx.urls.entries, pickBody(day, l, { workers: chosen() })); },
    });
  }

  function dropItem(ctx, p, day, l) {
    var now = itemNames(ctx, p, day, l);
    P.askReason(ctx, {
      title: '이 품목 빼기', okText: '빼기',
      sub: [{ b: P.shortDay(day) + ' · ', t: (l.customer_name || '') + ' · ' + (l.item_name || '') }, '지금 시공자: ' + now.join(' · ')],
      line: '이 품목을 시공비와 운임에서 뺍니다. ' + now.join(' · ') + ' 님 내역에 "시공자 지움"으로 남고, [되돌리기]로 다시 넣을 수 있습니다.',
      run: function (reason) { return P.request('POST', ctx.urls.entries, pickBody(day, l, { workers: [], cleared: true, reason: reason })); },
    });
  }

  function actButton(text, label, fn) {
    var b = el('button', 's-ipp-addbtn s-ipp-undo', text);
    b.type = 'button';
    b.setAttribute('aria-label', label);
    b.addEventListener('click', fn);
    return b;
  }

  /** 품목 줄 l 의 [시공자 바꾸기] · [이 품목 빼기] — 관리 권한 · 열린 달 · 자수를 아는 줄에만. */
  function lineActions(ctx, p, day, l) {
    if (!P.canWrite(ctx, day) || !l.item_ref || l.item_units == null || !l.item_name) return null;
    var label = (l.item_name || '') + ' · ' + P.shortDay(day);
    return add(el('div', 's-ipp-pickrow s-ipp-lineact'),
      actButton('시공자 바꾸기', label + ' 시공자 바꾸기', function () { changeWorkers(ctx, p, day, l); }),
      actButton('이 품목 빼기', label + ' 시공비에서 빼기', function () { dropItem(ctx, p, day, l); }));
  }

  /** 정한 사람 · 시각 작은 글(installer-pay-detail-edited.js)을 표시 줄 목록에 덧붙인다 — 기록이 없으면 아무것도 안 붙인다. */
  function pushNote(out, rec, what) {
    var note = P.editedNote && P.editedNote([{ rec: rec, what: what }]);
    if (note) out.push(note);
  }

  /** 품목 줄 l 의 표시 줄들(없으면 빈 목록). */
  P.pickMarks = function (ctx, p, day, l) {
    var out = [];
    if (l.workers_picked && l.worker_pick_entry_id) {
      out.push(markRow(ctx, p, day, '시공자 정함: ' + pickedNames(ctx, p, l.worker_pick_entry_id).join(' · '), l.worker_pick_entry_id, 'worker'));
      pushNote(out, l.worker_pick_record, '시공자 바꿈');
    }
    if (l.category_picked && l.category_pick_entry_id) {
      out.push(markRow(ctx, p, day, '분류 정함: ' + (l.category || '—'), l.category_pick_entry_id, 'category'));
      pushNote(out, l.category_pick_record, '분류 정함');
    }
    var act = lineActions(ctx, p, day, l);
    if (act) out.push(act);
    return out;
  };

  /* ── 시공자를 지운 품목(흐린 줄 + [되돌리기]) ── */
  function clearedRow(ctx, p, c, ncol) {
    var tr = el('tr', 's-ipp-row s-ipp-cleared'), cell = el('td');
    cell.colSpan = ncol;
    var row = add(el('div', 's-ipp-pickrow'), el('span', 's-ipp-cleared-day', P.shortDay(c.day)),
      P.chip('시공비에서 뺌', 'org', '시공자를 지워 이 품목은 시공비 · 운임에 넣지 않습니다.'),
      el('span', 's-ipp-cleared-what', (c.customer_name ? c.customer_name + ' · ' : '') + '시공자 지움: ' + (c.item_name || '(이름 없음)') +
        ' (원래 ' + ((c.workers || []).join(' · ') || p.worker) + ')'));
    if (P.editedNote) add(row, P.editedNote([{ rec: c.record, what: '품목 뺌' }]));
    if (P.canWrite(ctx, c.day) && c.entry_id) row.appendChild(undoButton(ctx, p, c.day, c.entry_id, 'cleared'));
    return add(tr, add(cell, row));
  }

  /**
   * 이 사람 내역에 끼울 지운 품목 줄. 날을 고른 화면이면 그날 것만.
   * around(날, 그날 줄) → 앞날에 남은 지운 줄 + 그날 줄 + 그날 지운 줄. 날이 null 이면 남은 것을 모두 준다.
   */
  P.clearedRows = function (ctx, p, ncol) {
    var only = ctx.state.mode === 'day' ? ctx.state.day : '';
    var left = (p.cleared || []).filter(function (c) { return !only || c.day === only; })
      .sort(function (a, b) { return a.day < b.day ? -1 : a.day > b.day ? 1 : 0; });
    function take(test) {
      var out = left.filter(test);
      left = left.filter(function (c) { return !test(c); });
      return out.map(function (c) { return clearedRow(ctx, p, c, ncol); });
    }
    return {
      size: left.length,
      around: function (day, rows) {
        if (day == null) return take(function () { return true; });
        return take(function (c) { return c.day < day; }).concat(rows, take(function (c) { return c.day === day; }));
      },
    };
  };

  P.detailPicks = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
