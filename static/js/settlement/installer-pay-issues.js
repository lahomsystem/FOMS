/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 확인 필요 목록(설계서 §5.1.7 · §5.1.9 · §5.6.2 2-C).
 *
 * 서버가 준 '셈에서 빠진 것'을 종류별로 묶어 보이고, 종류에 맞는 처리 단추를 단다.
 *   · 시공비 없음으로 확정(dismissable 인 줄만 · 까닭 필수) · 짝 잃은 고침 지우기 · AS 줄 확인(안 갔음 포함)
 *   · 거리 못 잰 곳은 km 를 직접 넣거나 다음 밤에 다시 재기.
 * 돈 셈 · 판정은 서버가 한다 — 여기서는 서버가 준 글과 값을 그리고, 입력은 그대로 보낸다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var LEFT_OUT = { LINE: '이 줄이 빠졌습니다', ITEM: '이 품목이 빠졌습니다', FILL: '5자 채움이 빠졌습니다', FREIGHT: '운임이 빠졌습니다',
    OVERRIDE: '고친 금액이 빠졌습니다', PAY: '지급액에서 빠졌습니다' };

  function btn(text, handler, cls, title) {
    var b = el('button', 's-ops-btn s-ops-btn--xs ' + (cls || ''), text);
    b.type = 'button';
    if (title) b.title = title;
    b.addEventListener('click', handler);
    return b;
  }

  /** 시공비 없음으로 확정. 서버가 준 품목 이름 · 자수(글)를 그대로 snapshot 으로 보낸다(자수가 없으면 단추를 막는다). */
  function dismiss(ctx, kind, it) {
    var units = it.item_units != null && it.item_units !== '' ? it.item_units : null;
    var b = btn('시공비 없음으로 확정', function () {
      P.askReason(ctx, {
        title: '시공비 없음으로 확정', sub: P.shortDay(it.day) + ' · ' + (it.item_name || '품목') + ' (주문 #' + it.order_id + ')', okText: '확정',
        line: '이 품목은 시공비를 드리지 않는 것으로 확정합니다. 품목 이름이나 자수가 바뀌면 다시 확인 필요로 올라옵니다.',
        run: function (reason) {
          var payload = { kind: 'DISMISS', work_date: it.day, issue_kind: kind.reason, order_id: it.order_id, item_ref: it.item_ref,
            snapshot: { item_name: it.item_name, item_units: units }, reason: reason };
          if (it.worker) payload.worker_name = it.worker;
          return P.request('POST', ctx.urls.entries, payload);
        },
      });
    });
    if (units == null) { b.disabled = true; b.title = '자수를 알 수 없어 지금은 확정할 수 없습니다.'; }
    return b;
  }

  /** AS 줄 확인 창. o = { day, order_id, slot, entryId }. 실제 간 기사님과 AS 항목(또는 금액)을 적거나 '안 갔음'으로 확정한다. */
  P.openAsConfirm = async function (ctx, o) {
    var cat = { as_items: [] }, f = {};
    try { cat = await P.loadCatalog(ctx, o.day); } catch (err) { /* 설정을 못 읽어도 금액 직접 적기는 된다 */ }
    function base(extra) {
      var name = f.who.value.trim();
      if (!name) throw new Error('실제로 간 기사님 이름을 적어 주세요.');
      var p = Object.assign({ kind: 'AS_VISIT', work_date: o.day, order_id: o.order_id, worker_name: name, slot_worker: o.slot || '' }, extra);
      if (o.entryId) p.replaces = o.entryId;
      return p;
    }
    P.openDialog(ctx, {
      title: 'AS 줄 확인', sub: P.shortDay(o.day) + ' · 주문 #' + o.order_id + (o.slot ? ' · 원래 ' + o.slot : ''),
      okText: '확인 저장', altText: '안 갔음',
      build: function (body) {
        f.who = P.input('text', o.who || o.slot || '', '기사님 이름');
        f.who.setAttribute('list', 'foms-settle-ip-names');
        var dl = el('datalist'); dl.id = 'foms-settle-ip-names';
        (ctx.state.names || []).forEach(function (n) { var op = el('option'); op.value = n; dl.appendChild(op); });
        f.item = el('select', 's-ip-in s-ip-in--text');
        cat.as_items.forEach(function (x, i) { var op = el('option', '', x.label + ' (' + P.won(x.amount) + '원)'); op.value = String(i); f.item.appendChild(op); });
        var own = el('option', '', '금액만 직접 적기'); own.value = 'own'; f.item.appendChild(own);
        f.item.value = cat.as_items.length ? '0' : 'own';
        f.amount = P.input('num', '', ''); f.amountRow = P.field('금액', f.amount, '원');
        function sync() { f.amountRow.hidden = f.item.value !== 'own'; }
        f.item.addEventListener('change', sync);
        add(body, P.field('실제로 간 기사님', f.who), dl, P.field('AS 항목', f.item), f.amountRow,
          el('p', 's-ip-hint', '가지 않았다면 [안 갔음]을 누르세요. 금액 0원으로 확정되고 운임도 붙지 않습니다.'));
        sync();
      },
      onOk: async function () {
        var x = f.item.value === 'own' ? null : cat.as_items[Number(f.item.value)], p;
        if (x) p = base({ as_item_key: x.key });
        else {
          var a = P.parseWon(f.amount.value);
          if (a === null || Number.isNaN(a)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
          p = base({ amount: a });
        }
        await P.request('POST', ctx.urls.entries, p);
      },
      onAlt: async function () { await P.request('POST', ctx.urls.entries, base({ absent: true, amount: 0 })); },
    });
  };

  /** 거리 못 잰 하루의 현장 번호들. 이슈 줄에 주문 번호가 없으면 달 화면의 그날 현장에서 찾는다. */
  function orderIdsFor(ctx, it) {
    var ids = [], d = ctx.state.data || {}, dist = d.distances || {};
    if (it.order_id) ids.push(it.order_id);
    (d.people || []).forEach(function (p) {
      if (it.worker && p.worker !== it.worker) return;
      (p.days || []).forEach(function (x) {
        if (x.day !== it.day) return;
        (x.sites || []).forEach(function (s) { var id = s && typeof s === 'object' ? s.order_id : s; if (id != null && ids.indexOf(id) < 0) ids.push(id); });
      });
    });
    var open = ids.filter(function (id) { var r = dist[id]; return !r || r.km == null; });
    return open.length ? open : ids;
  }

  function openDistance(ctx, it) {
    var ids = orderIdsFor(ctx, it), f = { km: {} };
    P.openDialog(ctx, {
      title: '거리 확인', sub: P.shortDay(it.day) + (it.worker ? ' · ' + it.worker : ''), okText: 'km 직접 넣기', altText: '다음 밤에 다시 재기',
      build: function (body) {
        if (!ids.length) add(body, el('p', 's-ip-hint', '이 날의 현장 번호를 찾지 못했습니다. 위의 날짜 · 시공자 거르기를 풀고 다시 열어 주세요.'));
        ids.forEach(function (id) { f.km[id] = P.input('num', '', ''); add(body, P.field('주문 #' + id, f.km[id], 'km')); });
        f.reason = P.input('text', '', '까닭(km 를 직접 넣을 때 꼭)'); f.reason.classList.add('s-ip-in--wide');
        add(body, P.field('까닭', f.reason), el('p', 's-ip-hint', '비워 둔 현장은 건너뜁니다. 다시 재기는 다음 밤 자동 계산에 맡깁니다.'));
      },
      onOk: async function () {
        var reason = f.reason.value.trim(), sent = 0;
        if (!reason) throw new Error('km 를 직접 넣는 까닭을 적어 주세요.');
        for (var i = 0; i < ids.length; i += 1) {
          var v = P.parseNum(f.km[ids[i]].value);
          if (v === null) continue;
          if (Number.isNaN(v)) throw new Error('주문 #' + ids[i] + ' 의 km 를 숫자로 적어 주세요.');
          await P.request('POST', ctx.urls.distances + '/manual', { order_id: ids[i], km: v, reason: reason });
          sent += 1;
        }
        if (!sent) throw new Error('넣을 km 를 한 곳 이상 적어 주세요.');
      },
      onAlt: function () { return P.request('POST', ctx.urls.distances + '/refresh', { order_ids: ids }); },
    });
  }

  function actions(ctx, kind, it) {
    var out = [];
    if (it.dismissable === true) out.push(dismiss(ctx, kind, it));
    if (kind.code === 'ORPHAN_OVERRIDE' && it.entry_id) {
      out.push(btn('고친 것 지우기', function () {
        P.askReason(ctx, { title: '짝 잃은 고침 지우기', sub: P.shortDay(it.day) + ' · ' + (it.item_name || ''), okText: '지우기',
          line: '품목이 바뀌어 맞지 않는 고침입니다. 지워도 기록은 남습니다.',
          run: function (r) { return P.request('POST', ctx.urls.entries + '/' + it.entry_id + '/void', { reason: r }); } });
      }));
    }
    if (kind.code === 'AS_CHECK') out.push(btn('AS 확인', function () { P.openAsConfirm(ctx, { day: it.day, order_id: it.order_id, slot: it.worker || '', entryId: it.entry_id }); }));
    if (kind.code === 'NO_DISTANCE') out.push(btn('거리 넣기', function () { openDistance(ctx, it); }));
    return out;
  }

  function itemRow(ctx, kind, it) {
    var r = el('div', 's-ip-issue-item');
    add(r, el('span', 's-ip-issue-what', [P.shortDay(it.day), it.worker, it.order_id ? '주문 #' + it.order_id : '', it.item_name].filter(Boolean).join(' · ')));
    if (P.canWrite(ctx)) actions(ctx, kind, it).forEach(function (b) { r.appendChild(b); });
    return r;
  }

  /** 한 종류가 길면 앞 FOLD 줄만 보이고 나머지는 [나머지 N건 더 보기]로 펼친다(다시 그리면 접힌 채로 돌아온다). */
  var FOLD = 5;
  function moreButton(rest) {
    var more = '나머지 ' + rest.length + '건 더 보기';
    var b = btn(more, function () {
      var open = b.getAttribute('aria-expanded') !== 'true';
      rest.forEach(function (r) { r.hidden = !open; });
      b.setAttribute('aria-expanded', String(open));
      b.textContent = open ? '접기' : more;
    }, 's-ip-issue-more');
    b.setAttribute('aria-expanded', 'false');
    return b;
  }

  function render(ctx, data) {
    var box = ctx.els.issues, kinds = (data.kinds || []).filter(function (k) { return k.count > 0; });
    box.textContent = '';
    if (!kinds.length) { box.hidden = true; return; }
    add(box, el('h3', 's-ip-issues-title', '확인 필요 ' + data.total + '건'));
    kinds.forEach(function (k) {
      var sec = el('div', 's-ip-issue');
      add(sec, add(el('div', 's-ip-issue-head'), P.chip(k.reason + ' ' + k.count + '건', k.core ? 'bad' : 'warn'),
        el('span', 's-ip-small', ' ' + (LEFT_OUT[k.left_out] || '') + (k.how ? ' · ' + k.how : ''))));
      var rows = (k.items || []).map(function (it, i) { var r = itemRow(ctx, k, it); r.hidden = i >= FOLD; sec.appendChild(r); return r; });
      if (rows.length > FOLD) sec.appendChild(moreButton(rows.slice(FOLD)));
      box.appendChild(sec);
    });
    box.hidden = false;
  }

  /** 달 화면을 그린 뒤 부른다. 마감한 달 · 읽기 실패면 목록을 감춘다(달 화면은 그대로). */
  P.loadIssues = async function (ctx) {
    var box = ctx.els.issues, st = ctx.state, seq = (st.issueSeq = (st.issueSeq || 0) + 1);
    if (!box) return;
    if (!P.canWrite(ctx) || !ctx.urls.issues) { box.hidden = true; return; }
    try {
      var body = await P.request('GET', ctx.urls.issues + '?month=' + encodeURIComponent(st.month));
      if (seq === st.issueSeq && P.canWrite(ctx)) render(ctx, body.data || {});
    } catch (err) {
      if (seq === st.issueSeq) box.hidden = true;
    }
  };

  P.issues = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
