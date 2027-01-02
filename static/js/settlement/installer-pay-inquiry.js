/**
 * 정산 대시보드 · 탭 "설치 시공비" — 기사님 문의에 회계팀이 답하는 화면(시안 pc8 · installer-pay-dashboard.html 480~500줄).
 *
 * 내역 창이 그려진 뒤 installer-pay-detail.js 가 P.inquiryPanel 을 부른다(창은 매번 통째로 다시 그려지므로 멱등).
 *   - 창 머리 아래 '기사님 문의 N건' 띠 · 문의가 달린 날짜 줄은 노랗게 · 그 줄 바로 아래에 문의 상자
 *   - 답을 기다리는 문의만 그린다. 답한 문의는 기록만 남고 창에서는 사라진다(2027-01-01 사장님 "답한 문의는 안보이기").
 *   - 상자: 물은 날 · 주문 · 고객 · 제품 · 기사님 글 · 보낸 때 · [답 보내기](PUT /api/installer-pay/inquiries/<id>) · [이 시공비로 가기](installer-pay-url.js) ·
 *     [자수 고치기](직접 고치기 창) · [기사님께 전화]
 *   - 알림에서 온 주소의 ip_ask(문의 번호)는 그 상자로 내려가 눈에 띄게 한다.
 * 표 위의 '답을 기다리는 문의' 띠와 이름 옆 알약은 installer-pay-url.js 가 받아 둔 ctx.inqWaiting 으로 그린다.
 * P.inquiryGuard 는 [확인 끝] 직전에 답 안 한 문의가 있는지 묻는다(installer-pay-close.js 가 부른다). 돈 셈은 하지 않는다. 문의 자료는 서버 GET /api/installer-pay/inquiries?month= 가 준 그대로.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var FRESH_MS = 5000;
  var SEND_OK = '기사님 폰으로 답을 보냈습니다.';

  function apiUrl(ctx) { return ctx.root.getAttribute('data-settlement-ip-inquiries-api') || '/api/installer-pay/inquiries'; }
  function monthOf(ctx) { return typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month; }

  /** 그 달 문의 전부를 받아 ctx.inq 에 둔다. 같은 달을 받는 중이면 그 요청을 같이 기다린다. */
  function refresh(ctx, month) {
    var c = ctx.inq && ctx.inq.month === month ? ctx.inq : (ctx.inq = { month: month, list: null, at: 0, promise: null });
    if (c.promise) return c.promise;
    c.promise = P.request('GET', apiUrl(ctx) + '?month=' + encodeURIComponent(month)).then(function (body) {
      c.list = ((body.data || {}).inquiries) || [];
      c.at = Date.now();
      c.promise = null;
      ctx.inqWaiting = (body.data || {}).waiting || [];
      if (P.drawWaiting) P.drawWaiting(ctx);
      return c;
    }, function (err) { c.promise = null; throw err; });
    return c.promise;
  }

  /** 그 기사님이 물었고 아직 답하지 않은 문의 — 먼저 온 것부터. */
  function mine(c, p) {
    return ((c && c.list) || []).filter(function (q) { return q.worker_key === p.worker_key && q.status === 'OPEN'; })
      .sort(function (a, b) { return String(a.created_at).localeCompare(String(b.created_at)) || a.id - b.id; });
  }

  /** 서버 글 "YYYY-MM-DD HH:MM"(한국 시각) → 오늘이면 "오늘 14:02", 아니면 "12/16 14:02". */
  function when(stamp) {
    var m = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})/.exec(String(stamp || ''));
    if (!m) return '';
    var today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
    return (m[1] === today ? '오늘' : P.shortDay(m[1])) + ' ' + m[2];
  }

  function icon(cls) { var i = el('i', cls); i.setAttribute('aria-hidden', 'true'); return i; }
  function say(box, text, bad) { box.textContent = text || ''; box.hidden = !text; box.classList.toggle('is-bad', !!bad); }

  /* ═══════════════ 줄 찾기 ═══════════════ */

  /** 문의가 가리키는 날짜 · 주문 · 품목에 맞는 표 줄. 못 찾으면 null(상자는 표 위 목록에 놓는다). */
  function findRow(tbody, ref) {
    var rows = [].slice.call(tbody.querySelectorAll('tr.s-ipp-row')), day = P.shortDay(ref.day), start = -1, i;
    for (i = 0; i < rows.length && start < 0; i += 1) {
      var b = rows[i].classList.contains('is-dstart') ? rows[i].querySelector('td.s-ipp-date b') : null;
      if (b && b.textContent === day) start = i;
    }
    if (start < 0) return null;
    var end = start + 1;
    while (end < rows.length && !rows[end].classList.contains('is-dstart')) end += 1;
    var cand = rows.slice(start, end), pick;
    if (ref.order_id) {
      pick = cand.filter(function (r) { return r.querySelector('a[href^="/edit/' + encodeURIComponent(ref.order_id) + '?"]'); });
      if (pick.length) cand = pick;
    }
    if (ref.item_name) {
      pick = cand.filter(function (r) { return r.textContent.indexOf(ref.item_name) >= 0; });
      if (pick.length) cand = pick;
    }
    return cand[0];
  }

  /** 문의가 가리키는 품목 줄 자료(직접 고치기 창에 넘긴다). */
  function findLine(p, ref) {
    var days = (p.days || []).filter(function (d) { return d.day === ref.day; }), lines = [];
    days.forEach(function (d) { (d.lines || []).forEach(function (l) { lines.push({ day: d.day, line: l }); }); });
    function by(fn) { var f = lines.filter(fn); return f.length ? f[0] : null; }
    var hit = null;
    if (ref.order_id && ref.item_ref) hit = by(function (x) { return x.line.order_id === ref.order_id && x.line.item_ref === ref.item_ref; });
    if (!hit && ref.order_id) hit = by(function (x) { return x.line.order_id === ref.order_id; });
    if (!hit && ref.item_name) hit = by(function (x) { return x.line.item_name === ref.item_name; });
    return hit || (!ref.order_id && !ref.item_name && lines.length === 1 ? lines[0] : null);
  }

  /** 기사님 전화번호 — 월 자료에 칸이 있을 때만(지금 서버는 주지 않는다). */
  function phoneOf(p) {
    var raw = String(p.phone || p.worker_phone || p.tel || '').replace(/[^0-9+\-]/g, '');
    return raw.replace(/[^0-9]/g, '').length >= 8 ? raw : '';
  }

  /* ═══════════════ 문의 상자 ═══════════════ */

  function redrawNow(ctx) {
    var panel = ctx.els.panel, p = ctx.state.panelKey ? P.findPerson(ctx, ctx.state.panelKey) : null;
    var body = panel && panel.querySelector('.s-ipp-panelbody');
    if (p && body && ctx.inq && ctx.inq.month === monthOf(ctx)) draw(ctx, p, panel, body, ctx.inq);
  }

  async function send(ctx, p, q, ta, btns, msg) {
    var text = ta.value.trim();
    if (!text) { say(msg, '답을 적어 주세요.', true); ta.focus(); return; }
    btns.forEach(function (b) { b.disabled = true; });
    say(msg, '보내는 중입니다…');
    try {
      await P.request('PUT', apiUrl(ctx) + '/' + encodeURIComponent(q.id), { answer: text });
      delete ctx.inqDraft[q.id];
      document.dispatchEvent(new CustomEvent('foms:pay-inquiry-answered'));   // '내 할 일' 서랍이 이 문의를 바로 뺀다
      await refresh(ctx, monthOf(ctx));   // 답 응답에는 기사님 이름 · 답한 사람이 없어 목록을 다시 받는다
      redrawNow(ctx);
      if (P.toast) P.toast(ctx, SEND_OK);
    } catch (err) {
      say(msg, err.message, true);
      btns.forEach(function (b) { b.disabled = false; });
      if (err.status === 409) { await refresh(ctx, monthOf(ctx)).catch(function () {}); redrawNow(ctx); }
    }
  }

  function fixButton(ctx, p, q) {
    var b = el('button', 's-ipq-btn', '자수 고치기'), hit = findLine(p, q.line_ref || {});
    b.type = 'button';
    if (!hit || !P.openFix || !P.canWrite(ctx, hit.day)) {
      b.disabled = true;
      b.title = !P.canWrite(ctx, null) ? '마감한 달은 고칠 수 없습니다.' : hit ? '일 마감한 날은 고칠 수 없습니다. 일 마감을 먼저 풀어 주세요.' : '이 문의의 시공 줄을 표에서 찾지 못했습니다.';
      return b;
    }
    b.addEventListener('click', function () {
      var l = hit.line;
      P.openFix(ctx, { target: 'ITEM', person: p, day: hit.day, line: l, auto: l.auto_amount, current: l.amount,
        entryId: l.override_entry_id, mode: l.override_mode });
    });
    return b;
  }

  /** 무엇을 물었는지 한 줄 — '12/14 (월) · #주문 번호 고객 · 제품 · 금액'. 줄을 고르지 않은 문의는 '12월 전체'. */
  function about(ctx, q) {
    var ref = q.line_ref || {}, line = el('div', 's-ipq-about');
    if (!ref.day) return add(line, Number(monthOf(ctx).slice(5, 7)) + '월 전체');
    add(line, P.shortDay(ref.day) + ' (' + P.weekday(ref.day) + ')');
    if (ref.order_id) add(line, ' · ', P.orderLink(ref.order_id), q.customer_name ? ' ' + q.customer_name + ' 고객님' : null);
    if (ref.item_name) add(line, ' · ' + ref.item_name);
    if (ref.amount != null) add(line, ' · ' + P.won(ref.amount) + '원');
    return line;
  }

  function buildBox(ctx, p, q) {
    var box = el('div', 's-ipq' + (ctx.state.askId === q.id ? ' is-ask' : ''));
    box.setAttribute('data-inquiry', String(q.id));
    var head = add(el('div', 's-ipq-head'), add(el('span', 's-ipq-who'), icon('far fa-comment-dots'), ' ' + p.worker + ' 기사님 문의 · ' + when(q.created_at)));
    if (q.reason_label) head.appendChild(document.createTextNode(' · ' + q.reason_label));
    add(box, head, about(ctx, q));
    if (q.message) box.appendChild(el('div', 's-ipq-msg', '"' + q.message + '"'));
    var ta = el('textarea', 's-ipq-ta'), msg = el('div', 's-ipq-say'), phone = phoneOf(p);
    ta.placeholder = '답을 적으면 기사님 폰 알림으로 갑니다';
    ta.maxLength = 1000;
    ta.value = ctx.inqDraft[q.id] || '';
    ta.addEventListener('input', function () { ctx.inqDraft[q.id] = ta.value; });
    msg.hidden = true;
    var go = el('button', 's-ipq-btn s-ipq-btn--p', '답 보내기'), fix = fixButton(ctx, p, q), btns = [go, fix];
    go.type = 'button';
    go.addEventListener('click', function () { send(ctx, p, q, ta, btns, msg); });
    var row = add(el('div', 's-ipq-btns'), go), jump = el('button', 's-ipq-btn', '이 시공비로 가기');
    jump.type = 'button';
    jump.addEventListener('click', function () { P.goInquiry(ctx, q); });
    if ((q.line_ref || {}).day && p.days) row.appendChild(jump);   // 표에 없는 기사님이면 갈 줄이 없다
    row.appendChild(fix);
    if (phone) {
      var tel = el('a', 's-ipq-btn');
      tel.href = 'tel:' + phone;
      add(tel, icon('fas fa-phone'), ' 기사님께 전화');
      row.appendChild(tel);
    }
    return add(box, ta, row, msg);
  }

  /* ═══════════════ 띠 · 줄 강조 · 상자 끼우기 ═══════════════ */

  function clear(panel, body) {
    [].slice.call(panel.querySelectorAll('.s-ipq-bar, .s-ipq-row, .s-ipq-list')).forEach(function (n) { n.remove(); });
    [].slice.call(body.querySelectorAll('.s-ipq-hl')).forEach(function (n) { n.classList.remove('s-ipq-hl', 's-ipq-go'); });
  }

  /** 알림을 눌러 왔는데 그사이 누가 답했으면 상자가 없다. 왜 없는지 한 번 알린다. */
  function sayAnswered(ctx, c) {
    var q = c.list.filter(function (x) { return x.id === ctx.state.askId; })[0];
    if (!q || q.status === 'OPEN' || ctx.inqSeen) return;
    ctx.inqSeen = true;
    if (P.toast) P.toast(ctx, '이미 답한 문의입니다.');
  }

  function draw(ctx, p, panel, body, c) {
    clear(panel, body);
    sayAnswered(ctx, c);
    var list = mine(c, p);
    if (!list.length) return;
    var bar = add(el('div', 's-ipq-bar'), P.chip('답을 기다리는 문의 ' + list.length + '건', 'rose', ''),
      el('span', 's-ipq-barhelp', "답하지 않고 이 기사님 '확인 끝'을 누르면 한 번 더 묻습니다."));
    bar.firstChild.insertBefore(icon('far fa-comment-dots'), bar.firstChild.firstChild);
    panel.insertBefore(bar, body);

    var tbl = body.querySelector('table.s-ipp-det'), tbody = tbl && tbl.querySelector('tbody'), loose = null, last = new Map(), ask = null;
    list.forEach(function (q) {
      var box = buildBox(ctx, p, q), tr = tbody ? findRow(tbody, q.line_ref || {}) : null;
      if (q.id === ctx.state.askId) { ask = tr || box; if (tr) tr.classList.add('s-ipq-go'); }
      if (!tr) {
        if (!loose) { loose = el('div', 's-ipq-list'); body.insertBefore(loose, body.firstChild); }
        loose.appendChild(box);
        return;
      }
      tr.classList.add('s-ipq-hl');
      var anchor = last.get(tr) || tr, cell = el('td'), row = el('tr', 's-ipq-row');
      cell.colSpan = tr.cells.length;
      row.appendChild(cell).appendChild(box);
      anchor.parentNode.insertBefore(row, anchor.nextSibling);
      last.set(tr, row);
    });
    if (ask && !ctx.inqSeen) {
      // 알림이나 [이 시공비로 가기]로 온 한 번만 그 줄로 내려간다(줄을 못 찾았으면 상자로). 화면에 붙어 있는 줄에 닿았을 때만 '봤다'로 친다
      // (곧 다시 그려지면 이 줄은 떨어져 나가므로, 그때는 다음 그리기가 다시 건다).
      window.setTimeout(function () {
        if (ctx.inqSeen || !ask.isConnected) return;
        ctx.inqSeen = true;
        ask.scrollIntoView({ block: 'center' });
        if (ctx.inqGo && ask.tagName !== 'TR' && P.toast) P.toast(ctx, '그날 시공비 줄을 찾지 못해 문의만 보여 드립니다.');
        ctx.inqGo = false;
      }, 0);
    }
  }

  P.inquiryBox = buildBox;   // 표에 없는 기사님의 문의는 installer-pay-url.js 가 표 위에 그린다
  /** installer-pay-detail.js 가 내역 창을 그린 직후 부른다. 받아 둔 문의가 있으면 바로, 없거나 묵었으면 받아 와서 다시 꾸민다. */
  P.inquiryPanel = function (ctx, p, panel, body) {
    var month = monthOf(ctx), c = ctx.inq && ctx.inq.month === month ? ctx.inq : null, key = p.worker_key;
    ctx.inqDraft = ctx.inqDraft || {};
    if (ctx.state.askId && ctx.inq && ctx.inq.list) {
      var hit = ctx.inq.list.filter(function (q) { return q.id === ctx.state.askId; })[0];
      if (hit && hit.worker_key !== key) ctx.state.askId = null;
    }
    if (c && c.list) draw(ctx, p, panel, body, c);
    if (c && c.list && Date.now() - c.at < FRESH_MS) return;
    refresh(ctx, month).then(function (fresh) {
      if (ctx.state.panelKey !== key || ctx.els.panel !== panel) return;
      var now = P.findPerson(ctx, key), cur = panel.querySelector('.s-ipp-panelbody');
      if (!now || !cur) return;
      if (ctx.state.askId) {
        var q = fresh.list.filter(function (x) { return x.id === ctx.state.askId; })[0];
        if (q && q.worker_key !== key) ctx.state.askId = null;
      }
      draw(ctx, now, panel, cur, fresh);
    }).catch(function () { /* 문의를 못 받아도 내역 창은 그대로 쓴다 */ });
  };

  /* ═══════════════ [확인 끝] 직전 — 답 안 한 문의가 있으면 한 번 더 ═══════════════ */

  /** 물었으면 true(그 뒤는 창의 [그래도 확인 끝]이 proceed 로 잇는다). 문의를 못 읽으면 막지 않고 false. */
  P.inquiryGuard = async function (ctx, p, proceed, box) {
    var waiting = 0;
    try {
      var month = monthOf(ctx), c = ctx.inq && ctx.inq.month === month && ctx.inq.list && Date.now() - ctx.inq.at < FRESH_MS ? ctx.inq : await refresh(ctx, month);
      waiting = mine(c, p).length;
    } catch (err) { return false; }
    if (!waiting) return false;
    box.checked = false;   // 묻는 동안은 되돌려 둔다 — 취소하면 그대로 남는다
    P.openDialog(ctx, {
      title: '답을 안 한 문의가 있습니다', sub: p.worker + ' 기사님', okText: '그래도 확인 끝',
      build: function (body) { body.appendChild(el('p', 's-ip-hint', '아직 답을 하지 않은 문의가 ' + waiting + '건 있습니다. 그래도 확인 끝으로 할까요?')); },
      onOk: function () { return proceed(); },
    });
    return true;
  };

  /* ═══════════════ 새 문의 따라가기 ═══════════════ */

  /** 표를 받을 때마다, 새 문의 알림이 올 때마다 부른다. 답을 적는 중이면 창은 그대로 두고 띠만 새로 그린다. */
  P.followInquiries = function (ctx) {
    return refresh(ctx, monthOf(ctx)).then(function () {
      if (!(ctx.els.panel.contains(document.activeElement) && document.activeElement.tagName === 'TEXTAREA')) redrawNow(ctx);
    }).catch(function () { /* 못 받으면 앞서 그린 띠를 그대로 둔다 */ });
  };

  function listen(tries) {
    if (window.__appSocket) {
      window.__appSocket.on('erp_notification', function (note) {
        if (!note || note.notification_type !== 'INSTALLER_PAY_INQUIRY') return;
        (P.mounts || []).forEach(function (ctx) { if (ctx.root.isConnected && ctx.state.loaded) P.followInquiries(ctx); });
      });
    } else if (tries < 20) window.setTimeout(function () { listen(tries + 1); }, 1500);   // 공용 머리의 소켓은 늦게 생긴다
  }
  if (!window.__FOMS_SETTLEMENT_INSTALLER_PAY_INQUIRY_BOUND) { window.__FOMS_SETTLEMENT_INSTALLER_PAY_INQUIRY_BOUND = true; listen(0); }

  P.inquiry = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
