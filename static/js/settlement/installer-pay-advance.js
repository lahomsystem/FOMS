/**
 * 정산 대시보드 · 탭 "설치 시공비" — 기사님 상세 창의 가불 적기(시안 pc9 · installer-pay-dashboard.html 502~517줄).
 *
 * 내역 창이 그려진 뒤 installer-pay-detail.js 가 P.advancePanel 을 부른다(창은 매번 통째로 다시 그려지므로 멱등).
 *   - 위 단추 줄에 [가불 적기] · 누르면 창 몸통 맨 위에 노란 상자(드린 날 · 금액 · 메모 · [가불 저장] [닫기])
 *   - 금액 줄(합계 · 세금 · 실지급액)에 "가불 − 금액" · "남은 실지급액" (넘어온 가불이 있으면 "지난달 가불 − 금액"도)
 *   - 날짜 표에 가불 줄(날짜 · 주문 — · [가불] 알약 + 메모 · − 금액 · [지우기]). 날짜 차례에 맞춰 끼운다.
 * 저장은 POST /api/installer-pay/entries { kind: 'ADVANCE', work_date, worker_name, amount, reason(메모) }, 지우기는
 * POST /api/installer-pay/entries/<id>/void. 둘 다 끝나면 달 자료를 다시 읽는다. 마감한 달은 단추를 막는다.
 * 돈 셈은 하지 않는다 — 서버가 준 advances · advance_total · advance_carry_in · pay_after_advance 를 그대로 그린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var HINT = '이 날이 든 달의 시공비에서 뺍니다.';
  var CLOSED = '마감한 달에는 가불을 적을 수 없습니다.';
  var COLS = ['날짜', '주문 · 고객', '제품', '자수', '시공비', '추가', '운임', '합계'];
  var VOID_REASON = '가불을 지움';
  var DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

  function icon(cls) { var i = el('i', cls); i.setAttribute('aria-hidden', 'true'); return i; }
  function todayKst() { return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10); }
  /** 열려 있는 달 'YYYY-MM' → 날짜 칸 범위. 처음 값은 이번 달이면 오늘, 지난 달이면 그 달 마지막 날. 못 읽으면 null. */
  function dayRange(month) {
    var m = /^(\d{4})-(\d{2})$/.exec(String(month || ''));
    if (!m) return null;
    var first = m[1] + '-' + m[2] + '-01', today = todayKst();
    var lastDay = new Date(Date.UTC(Number(m[1]), Number(m[2]), 0)).getUTCDate();
    var last = m[1] + '-' + m[2] + '-' + (lastDay < 10 ? '0' : '') + lastDay;
    var max = last < today ? last : today;
    if (max < first) max = first;
    return { min: first, max: max, start: max };
  }
  function say(box, text, bad) { box.textContent = text || ''; box.hidden = !text; box.classList.toggle('is-bad', !!bad); }
  function tell(ctx, text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }

  /** 이 기사님의 입력 상태(열림 · 쓰던 글). 다른 기사님으로 넘어가면 새로 시작한다. */
  function stateOf(ctx, p) {
    var s = ctx.adv;
    if (!s || s.key !== p.worker_key) s = ctx.adv = { key: p.worker_key, open: false, date: '', amount: '', memo: '' };
    return s;
  }

  /* ═══════════════ 금액 줄 ═══════════════ */

  function figure(label, text, strong) {
    var s = el('span', 's-ipp-fig s-ipa-fig');
    add(s, el('span', 's-ipp-k', label));
    s.appendChild(el('b', strong ? 's-ipp-big' : '', text));
    return s;
  }

  function moneyLine(p, line) {
    var total = Number(p.advance_total || 0), came = Number(p.advance_carry_in || 0);
    if (!(total > 0 || came > 0)) return;
    if (came > 0) line.appendChild(figure('지난달 가불', '− ' + won(came)));
    if (total > 0) line.appendChild(figure('가불', '− ' + won(total)));
    line.appendChild(figure('남은 실지급액', p.pay_after_advance == null ? '—' : won(p.pay_after_advance) + '원', true));
  }

  /* ═══════════════ 상자 ═══════════════ */

  function field(label, node, tail) {
    var row = el('div', 's-ipa-frow');
    add(row, el('label', 's-ipa-fl', label), node);
    if (tail) row.appendChild(typeof tail === 'string' ? el('span', 's-ipa-hint', tail) : tail);
    return row;
  }

  function textInput(cls, value, label) {
    var i = el('input', 's-ipa-in ' + cls);
    i.value = value;
    i.setAttribute('aria-label', label);
    return i;
  }

  async function save(ctx, p, s, f, btns, msg) {
    var day = f.date.value.trim(), amount = P.parseWon(f.amount.value), memo = f.memo.value.trim();
    if (!DAY_RE.test(day)) { say(msg, '드린 날을 2026-12-08 처럼 연-월-일로 적어 주세요.', true); f.date.focus(); return; }
    if (!amount || Number.isNaN(amount)) { say(msg, '금액을 0원보다 크게, 숫자로 적어 주세요.', true); f.amount.focus(); return; }
    btns.forEach(function (b) { b.disabled = true; });
    say(msg, '저장하는 중입니다…');
    try {
      await P.request('POST', ctx.urls.entries, { kind: 'ADVANCE', work_date: day, worker_name: p.worker, amount: amount, reason: memo });
    } catch (err) {
      say(msg, err.message, true);   // 마감한 달이면 서버 거절 글이 그대로 보인다
      btns.forEach(function (b) { b.disabled = false; });
      return;
    }
    s.open = false; s.date = s.amount = s.memo = '';
    try { await ctx.reload(); } catch (err) { tell(ctx, err.message); }
    tell(ctx, '가불을 적었습니다.');
  }

  function buildBox(ctx, p, s) {
    var box = el('div', 's-ipa-box'), msg = el('div', 's-ipa-say');
    msg.hidden = true;
    var f = { date: el('input', 's-ipa-in s-ipa-in--date'), amount: textInput('s-ipa-in--amt', s.amount, '금액'),
      memo: textInput('s-ipa-in--memo', s.memo, '메모') };
    f.date.type = 'date';
    var span = dayRange(typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month);
    if (span) { f.date.min = span.min; f.date.max = span.max; }
    f.date.value = s.date || (span ? span.start : todayKst());
    f.date.setAttribute('aria-label', '드린 날');
    f.amount.inputMode = 'numeric';
    if (P.numBind) P.numBind(f.amount);
    f.memo.maxLength = 200;
    ['date', 'amount', 'memo'].forEach(function (k) { f[k].addEventListener('input', function () { s[k] = f[k].value; }); });
    var h = add(el('h4', 's-ipa-h'), icon('fas fa-hand-holding-dollar'), ' 가불 적기 · ' + p.worker + ' 기사님');
    var go = el('button', 's-ipa-btn s-ipa-btn--p', '가불 저장'), no = el('button', 's-ipa-btn', '닫기');
    go.type = no.type = 'button';
    var btns = [go, no];
    go.addEventListener('click', function () { save(ctx, p, s, f, btns, msg); });
    no.addEventListener('click', function () { s.open = false; paint(ctx, p); });
    add(box, h, field('드린 날', f.date, HINT), field('금액', f.amount, ' 원'), field('메모(사무실만 봄)', f.memo),
      add(el('div', 's-ipa-btns'), go, no), msg);
    box.setAttribute('data-advance-box', '1');
    return box;
  }

  /* ═══════════════ 표 줄 ═══════════════ */

  async function drop(ctx, a, btn) {
    btn.disabled = true;
    try {
      await P.request('POST', ctx.urls.entries + '/' + encodeURIComponent(a.id) + '/void', { reason: VOID_REASON });
    } catch (err) {
      btn.disabled = false;
      tell(ctx, err.message);
      return;
    }
    try { await ctx.reload(); } catch (err) { tell(ctx, err.message); }
    tell(ctx, '가불을 지웠습니다.');
  }

  function advanceRow(ctx, a) {
    var tr = el('tr', 's-ipa-row'), date = el('td', 's-ipp-date'), what = el('td', 's-ipa-what'), end = el('td', 's-ipa-end');
    what.colSpan = 4;
    add(date, el('b', '', P.shortDay(a.date)), el('span', 's-ipp-small', '(' + P.weekday(a.date) + ')'));
    add(what, P.chip('가불', 'warn'), a.memo ? ' ' + a.memo : '');
    if (P.canWrite(ctx, null)) {
      var b = el('button', 's-ipa-btn s-ipa-btn--sm', '지우기');
      b.type = 'button';
      b.addEventListener('click', function () { drop(ctx, a, b); });
      end.appendChild(b);
    }
    return add(tr, date, add(el('td'), el('span', 's-ipp-oid', '—')), what, el('td', 's-ipp-num', '− ' + won(a.amount)), end);
  }

  /** 가불 줄 · 직접 넣은 줄을 날짜 차례에 맞는 자리에 끼운다 — 그 날보다 늦은 첫 줄 바로 앞(없으면 맨 끝). */
  function place(tbody, tr, day) {
    var short = P.shortDay(day), at = null;
    [].slice.call(tbody.querySelectorAll('tr.is-dstart, tr.s-ipa-row, tr.s-ipm-row')).some(function (row) {
      var b = row.querySelector('td.s-ipp-date b');
      if (b && b.textContent > short) { at = row; return true; }
      return false;
    });
    tbody.insertBefore(tr, at);
  }

  /** 그려진 내역 표(지난달 조정 표는 아니다). 없으면 null. */
  function detTable(body) { return body.querySelector('table.s-ipp-det:not(.s-ipp-adjtbl)'); }

  /** 내역이 하나도 없는 달에 쓰는 빈 표. */
  function ownTable(body) {
    var tbl = el('table', 's-ipp-det s-ipa-tbl'), cg = el('colgroup'), head = el('tr');
    COLS.forEach(function (c, i) {
      cg.appendChild(el('col', 's-ipp-col' + (i + 1)));
      head.appendChild(el('th', /^(자수|시공비|운임|합계)$/.test(c) ? 's-ipp-num' : '', c));
    });
    add(tbl, cg, add(el('thead'), head), el('tbody'));
    body.insertBefore(tbl, body.querySelector('.s-ipp-adj'));   // 지난달 조정 상자가 있으면 그 앞에
    return tbl;
  }

  function rows(ctx, p, body) {
    var list = p.advances || [];
    if (!list.length) return;
    var tbl = detTable(body) || ownTable(body), tbody = tbl.querySelector('tbody');
    list.forEach(function (a) { place(tbody, advanceRow(ctx, a), a.date); });
  }

  /* ═══════════════ 창에 붙이기 ═══════════════ */

  function paint(ctx, p) {
    var panel = ctx.els.panel, body = panel && panel.querySelector('.s-ipp-panelbody'), s = stateOf(ctx, p);
    if (!body) return;
    [].slice.call(panel.querySelectorAll('.s-ipa-box, .s-ipa-open')).forEach(function (n) { n.remove(); });
    var push = panel.querySelector('.s-ipp-ph3 .s-ipp-push');
    if (push) {
      var open = el('button', 's-ipp-btn s-ipa-open');
      open.type = 'button';
      add(open, icon('fas fa-hand-holding-dollar'), ' 가불 적기');
      if (P.canWrite(ctx, null)) {   // 가불은 일 마감과 상관없다
        open.addEventListener('click', function () { s.open = true; paint(ctx, p); });
      } else {
        open.disabled = true;
        open.title = CLOSED;
      }
      push.insertBefore(open, push.firstChild);
    }
    if (s.open && P.canWrite(ctx, null)) {
      var box = buildBox(ctx, p, s);
      body.insertBefore(box, body.firstChild);
      var first = box.querySelector('.s-ipa-in--amt');
      if (first) first.focus();
    }
  }

  /** installer-pay-detail.js 가 내역 창을 그린 직후 부른다. */
  P.advancePanel = function (ctx, p, panel, body) {
    var line = panel.querySelector('.s-ipp-ph2');
    if (line) moneyLine(p, line);
    rows(ctx, p, body);
    paint(ctx, p);
  };

  P.dayRange = dayRange;   // 직접 넣는 줄(installer-pay-detail-manual.js)의 날짜 칸도 같은 범위 · 같은 자리 규칙을 쓴다
  P.placeRow = place;
  P.detTable = detTable;
  P.ownDetTable = ownTable;
  P.advance = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
