/**
 * 정산 대시보드 · 탭 "설치 시공비" — 기사님 내역 표에 직접 넣는 줄(사장님 12-22 "주문번호 매칭 + 제품, 자수, 시공비, 운임을 직접 입력").
 *
 * ERP 가 셈하지 못하는 옛 기록(반씩 나눈 재시공 등)을 회계팀이 줄로 넣는다. installer-pay-detail.js 가 창을 그린 직후 부른다.
 *   - 표 맨 아래에 늘 있는 입력 줄: 날짜 · 주문 번호 · 제품 · 자수 · 시공비 · 운임 · [저장](Enter 로도 저장)
 *   - 저장한 줄은 그 날짜 자리에 '직접 넣은 줄' 알약 + [고치기] [지우기]. 고치기는 그 자리에서 같은 입력 칸으로 바뀐다.
 *   - 마감한 달은 저장한 줄만 보인다.
 * 주문 번호를 적으면 고객 · 주소를 찾아 칸 밑에 보이고, 없는 번호면 저장하지 않는다.
 * 창은 다시 읽을 때마다 통째로 새로 그려지므로 쓰던 값은 ctx.man 에 두고, 저장에 성공했을 때만 비운다.
 * 돈은 적은 그대로다 — 자수 × 단가로 다시 셈하지 않는다. 합계는 서버가 더해서 준다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var URL_BASE = '/api/installer-pay/manual-lines';
  var LOOKUP_MS = 350;
  var COL_COUNT = 8;

  /** 그날 직접 넣은 줄의 합(key: 'units' · 'work' · 'freight'). 그래프 · 표 · 머리 줄이 함께 쓴다. */
  P.manualSum = function (d, key) {
    return ((d && d.manuals) || []).reduce(function (s, m) { return s + (Number(m[key]) || 0); }, 0);
  };

  function url(ctx) { return (ctx.root && ctx.root.getAttribute('data-settlement-ip-manual-api')) || URL_BASE; }
  function tell(ctx, text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }
  function small(text) { return el('span', 's-ipp-small', text); }
  function monthOf(ctx) { return typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month; }
  function shownDay(ctx) { return ctx.state.mode === 'day' ? String(ctx.state.day || '') : ''; }
  function dayText(day) { return P.shortDay(day) + '(' + P.weekday(day) + ')'; }
  async function reload(ctx) { try { await ctx.reload(); } catch (err) { tell(ctx, err.message); } }

  /* ═══════════════ 쓰던 값 ═══════════════ */

  /** 입력 줄 하나의 값. asked = 주문 찾기 결과, msg = 줄 밑 안내, paint = 지금 화면에 있는 줄을 다시 칠하는 함수. */
  function draft(day, m) {
    m = m || {};
    var has = m.id != null;
    return {
      id: has ? m.id : null, date: day || '', order: has ? String(m.order_id) : '', item: m.item_name || '',
      units: has ? String(m.units) : '', work: has ? String(m.work) : '', freight: has ? String(m.freight) : '',
      asked: has ? { no: String(m.order_id), done: true, who: m, bad: '' } : null, msg: '', busy: false, paint: null,
    };
  }

  /** 이 기사님 · 이 달(일 보기면 그날)의 입력 상태 — 넣는 줄(add)과 고치는 줄(edit)을 따로 둔다. */
  function stateOf(ctx, p) {
    var all = ctx.man = ctx.man || {}, key = [p.worker_key, monthOf(ctx), shownDay(ctx)].join('|');
    if (!all[key]) all[key] = { add: draft(shownDay(ctx)), edit: null };
    return all[key];
  }

  /* ═══════════════ 주문 찾기 ═══════════════ */

  function orderNo(text) {
    var t = String(text || '').replace(/[\s#]/g, '');
    return /^\d+$/.test(t) ? String(parseInt(t, 10)) : '';
  }

  /** 번호 하나에 한 번만 묻는다. 그 사이 번호를 바꾸면 늦게 온 답은 버려진다(s.asked 가 이미 다른 것). */
  function findOrder(ctx, s) {
    var no = orderNo(s.order);
    if (s.asked && s.asked.no === no && !s.asked.retry) return s.asked.job || Promise.resolve();
    var ask = s.asked = { no: no, done: false, who: null, bad: '', retry: false };
    ask.job = (async function () {
      try {
        ask.who = (await P.request('GET', url(ctx) + '/order/' + encodeURIComponent(no))).data || {};
      } catch (err) {
        ask.bad = err.message;
        ask.retry = err.status !== 404;   // 연결이 끊긴 것이면 저장할 때 다시 찾아본다
      }
      ask.done = true;
      if (s.asked === ask && s.paint) s.paint();
    })();
    if (s.paint) s.paint();
    return ask.job;
  }

  function whoBox(s) {
    var box = el('div', 's-ipm-who'), a = s.asked;
    if (!a || a.no !== orderNo(s.order)) return box;
    if (!a.done) return add(box, small('주문을 찾는 중입니다…'));
    if (a.bad) return add(box, el('span', 's-ipm-bad', a.bad));
    return add(box, small(a.who.customer_name || '고객 이름 없음'), small(a.who.address || '주소 없음'));
  }

  /* ═══════════════ 저장 · 지우기 ═══════════════ */

  /** 보낼 값. 빠졌거나 틀린 칸이 있으면 { key, text }. 비운 자수 · 운임은 0. */
  function read(p, s) {
    var units = P.parseNum(s.units), work = P.parseWon(s.work), freight = P.parseWon(s.freight), item = s.item.trim();
    if (!s.date) return { key: 'date', text: '날짜를 골라 주세요.' };
    if (!orderNo(s.order)) return { key: 'order', text: s.order.trim() ? '주문 번호는 숫자로 적어 주세요.' : '주문 번호를 적어 주세요.' };
    if (!item) return { key: 'item', text: '제품을 적어 주세요.' };
    if (Number.isNaN(units)) return { key: 'units', text: '자수는 2.5처럼 숫자로 적어 주세요.' };
    if (work === null) return { key: 'work', text: '시공비를 적어 주세요. 드릴 돈이 없으면 0을 적어 주세요.' };
    if (Number.isNaN(work)) return { key: 'work', text: '시공비는 원 단위 숫자로 적어 주세요.' };
    if (Number.isNaN(freight)) return { key: 'freight', text: '운임은 원 단위 숫자로 적어 주세요.' };
    var body = { work_date: s.date, worker_name: p.worker, order_id: Number(orderNo(s.order)), item_name: item,
      units: units === null ? 0 : Number(units), work_amount: work, freight_amount: freight === null ? 0 : freight };
    if (s.id != null) body.replaces = s.id;
    return { body: body };
  }

  async function save(ctx, p, s) {
    if (s.busy) return;
    var got = read(p, s), st = stateOf(ctx, p), adding = s.id == null;   // 저장하는 사이 달을 바꿔도 처음 자리를 비운다
    if (got.key) { s.msg = got.text; s.paint(got.key); return; }
    s.busy = true;
    s.msg = '';
    s.paint();
    await findOrder(ctx, s);
    if (s.asked.bad) { s.busy = false; s.msg = s.asked.bad; s.paint('order'); return; }
    try {
      await P.request('POST', url(ctx), got.body);
    } catch (err) {
      s.busy = false;
      s.msg = err.message;   // 쓰던 값은 그대로 둔다
      if (err.status === 409) { tell(ctx, err.message); await reload(ctx); }   // 그 사이 마감됐거나 남이 고친 줄 — 지금 상태를 다시 보인다
      if (s.paint) s.paint();
      return;
    }
    if (st.add === s) st.add = draft(s.date);   // 이어서 넣기 쉽게 날짜만 남긴다
    if (st.edit === s) st.edit = null;
    await reload(ctx);
    tell(ctx, dayText(got.body.work_date) + (adding ? ' 줄을 넣었습니다.' : ' 줄을 고쳤습니다.'));
    var next = adding && ctx.state.panelKey === p.worker_key && ctx.els.panel.querySelector('.s-ipm-form.is-new [data-ipm="order"]');
    if (next) next.focus();
  }

  function askDrop(ctx, p, d, m) {
    P.openDialog(ctx, {
      title: '직접 넣은 줄 지우기',
      sub: [{ b: dayText(d.day), t: ' · #' + m.order_id + ' · ' + m.item_name }, '시공자 ' + p.worker],
      okText: '지우기',
      build: function (body) { add(body, el('p', 's-ip-hint', '이 줄을 지우면 ' + won(m.total) + '원이 합계에서 빠집니다. 지울까요?')); },
      onOk: async function () {
        try {
          await P.request('POST', url(ctx) + '/' + encodeURIComponent(m.id) + '/void', {});
        } catch (err) {
          if (err.status === 409) await reload(ctx);
          throw err;
        }
        tell(ctx, '직접 넣은 줄을 지웠습니다.');
      },
    });
  }

  /* ═══════════════ 입력 줄 ═══════════════ */

  function dateSelect(ctx, value) {
    var pick = el('select', 's-ip-in'), span = P.dayRange(monthOf(ctx)), days = [], i;
    if (span) {
      for (i = Number(span.min.slice(8)); i <= Number(span.max.slice(8)); i += 1) days.push(span.min.slice(0, 8) + (i < 10 ? '0' : '') + i);
    }
    if (value && days.indexOf(value) < 0) days.push(value);
    [''].concat(days).forEach(function (day) {
      var o = el('option', '', day ? dayText(day) : '날짜');
      o.value = day;
      pick.appendChild(o);
    });
    pick.value = value;
    return pick;
  }

  function button(cls, text, onClick) {
    var b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }

  /** 입력 줄 + 그 밑 안내 줄. onCancel 이 있으면 [취소]도 둔다(고치기). */
  function formRows(ctx, p, s, onCancel) {
    var tr = el('tr', 's-ipm-form' + (onCancel ? '' : ' is-new')), note = el('tr', 's-ipm-note'), say = el('td', 's-ipm-bad');
    var f = {
      date: dateSelect(ctx, s.date), order: P.input('num', s.order, '주문 번호', true), item: P.input('text', s.item, '제품'),
      units: P.input('num', s.units, '자수'), work: P.input('num', s.work, '시공비'), freight: P.input('num', s.freight, '운임'),
    };
    var names = { date: '날짜', order: '주문 번호', item: '제품', units: '자수', work: '시공비', freight: '운임' };
    var timer = 0, who = el('div');
    f.order.maxLength = 12;
    f.item.maxLength = 200;
    f.units.inputMode = 'decimal';
    var go = button('s-ipa-btn s-ipa-btn--p s-ipm-save', '저장', function () { save(ctx, p, s); });
    var no = onCancel && button('s-ipa-btn s-ipm-save', '취소', onCancel);

    s.paint = function (focusKey) {
      var next = whoBox(s);
      who.replaceWith(next);
      who = next;
      say.textContent = s.msg;
      say.setAttribute('role', 'alert');
      note.hidden = !s.msg;
      Object.keys(f).forEach(function (k) { f[k].disabled = s.busy; });
      go.disabled = s.busy;
      if (no) no.disabled = s.busy;
      if (focusKey) f[focusKey].focus();
    };
    Object.keys(f).forEach(function (k) {
      var i = f[k];
      i.setAttribute('aria-label', names[k]);
      i.setAttribute('data-ipm', k);
      i.addEventListener('input', function () {
        s[k] = i.value;
        s.msg = '';
        s.paint();
        if (k !== 'order') return;
        clearTimeout(timer);
        if (orderNo(s.order)) timer = setTimeout(function () { findOrder(ctx, s); }, LOOKUP_MS);
      });
      if (k !== 'date') i.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;   // 한글을 짜맞추는 중에 누른 Enter 는 저장이 아니다
        e.preventDefault();
        save(ctx, p, s);
      });
    });
    add(tr, add(el('td', 's-ipp-date'), f.date), add(el('td'), f.order, who), add(el('td'), f.item), add(el('td'), f.units),
      add(el('td'), f.work), el('td'), add(el('td'), f.freight), add(el('td', 's-ipm-act'), go, no));
    say.colSpan = COL_COUNT;
    add(note, say);
    tr.ipWide = true;   // 체크 칸이 붙으면 날짜 칸이 그 자리까지 쓴다(installer-pay-detail-check.js)
    s.paint();
    if (orderNo(s.order) && !s.asked) findOrder(ctx, s);
    return [tr, note];
  }

  /* ═══════════════ 저장된 줄 ═══════════════ */

  function savedRow(ctx, p, d, m, st) {
    var tr = el('tr', 's-ipm-row'), act = el('td'), units = Number(m.units) || 0;
    var order = add(el('td'), m.order_id ? P.orderLink(m.order_id, 's-ipp-oid') : null, small(m.customer_name || '—'), small(m.address || '—'));
    var prod = add(el('td'), el('div', '', m.item_name || '(이름 없음)'), add(el('div', 's-ipp-chiprow'), P.chip('직접 넣은 줄', 'manual')),
      P.editedNote ? P.editedNote([{ rec: m.record, what: '넣음' }]) : null);
    if (P.canWrite(ctx, d.day) && m.id != null) {
      add(act, add(el('div', 's-ipm-btns'),
        button('s-ipa-btn s-ipa-btn--sm', '고치기', function () {
          st.edit = draft(d.day, m);
          P.renderPanel(ctx);
          var first = ctx.els.panel.querySelector('.s-ipm-form:not(.is-new) [data-ipm="work"]');
          if (first) first.focus();
        }),
        button('s-ipa-btn s-ipa-btn--sm', '지우기', function () { askDrop(ctx, p, d, m); })));
    }
    return add(tr, add(el('td', 's-ipp-date'), el('b', '', P.shortDay(d.day)), small('(' + P.weekday(d.day) + ')')), order, prod,
      el('td', 's-ipp-num', units ? (P.unitsExact || P.units)(units) + '자' : '—'), el('td', 's-ipp-num', won(m.work)), act,
      el('td', 's-ipp-num', Number(m.freight) ? won(m.freight) : '—'), el('td', 's-ipp-num s-ipp-tot', won(m.total)));
  }

  /** installer-pay-detail.js 가 가불 줄을 끼운 뒤, 체크 칸을 붙이기 전에 부른다. */
  P.manualPanel = function (ctx, p, panel, body) {
    var write = P.canWrite(ctx), st = stateOf(ctx, p), editing = false, list = [];
    (p.days || []).forEach(function (d) { (d.manuals || []).forEach(function (m) { list.push({ d: d, m: m }); }); });
    if (!list.length && !write) return;
    var tbody = (P.detTable(body) || P.ownDetTable(body)).querySelector('tbody');
    list.forEach(function (x) {
      if (write && P.canWrite(ctx, x.d.day) && st.edit && st.edit.id === x.m.id) {
        editing = true;
        formRows(ctx, p, st.edit, function () { st.edit = null; P.renderPanel(ctx); }).forEach(function (tr) { P.placeRow(tbody, tr, x.d.day); });
      } else {
        P.placeRow(tbody, savedRow(ctx, p, x.d, x.m, st), x.d.day);
      }
    });
    if (!editing && st.edit && !st.edit.busy) st.edit = null;   // 고치던 줄을 다른 사람이 지웠다
    if (write) formRows(ctx, p, st.add).forEach(function (tr) { tbody.appendChild(tr); });
  };

  P.detailManual = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
