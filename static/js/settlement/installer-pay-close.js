/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 확인 끝 · 마감 · 마감 풀기 · 돈 드림(설계서 §5.4 · §5.6.3 3-C, 시안 1056~1068).
 *
 * - 표 맨 앞 칸(64px): 열린 달은 사람마다 확인 상자 하나(지문과 함께 PUT /checks, 409 면 '내용이 바뀜' 안내),
 *   '확인 뒤 바뀜'은 상자 아래 둘째 줄 노란 알약. 마감한 달은 [돈 드림] / 드린 날 · [되돌리기](관리자).
 * - [마감]은 확인 창 없이 바로 POST /closings(시안 1056). 창 넷: 마감 풀기(까닭) · 한 사람 돈 드림 · 남은 기사님 모두 돈 드림 · 돈 드림 되돌리기(까닭).
 * - 마감 띠 · 진행 막대 · 알림 목록 · 엑셀 · 명세서 그림 단추는 installer-pay-footbar.js 가 그린다(P.renderClose).
 * - 관리자 판단은 루트 `data-settlement-ip-admin`(서버가 한 번 더 막는다). 연 보기에서는 확인 끝 칸을 넣지 않는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var STALE_TEXT = '내용이 바뀌었습니다. 다시 보고 확인해 주세요.';

  var attr = P.closeAttr = function (ctx, name) { return ctx.root.getAttribute('data-settlement-ip-' + name) || ''; };
  P.isAdmin = function (ctx) { return attr(ctx, 'admin') === '1'; };
  var q = P.closeQ = function (ctx, name) { return ctx.root.querySelector('[data-settlement-ip-' + name + ']'); };
  var monthLabel = P.monthLabel = function (m) { var x = /^\d{4}-(\d{2})/.exec(String(m || '')); return x ? parseInt(x[1], 10) + '월' : String(m || ''); };
  var signed = P.signed = function (v) { var n = Number(v) || 0; return (n > 0 ? '+' : n < 0 ? '−' : '') + won(Math.abs(n)); };

  /** 연 보기면 확인 끝 · 마감 · 돈 드림을 숨긴다(사장님 답 1). */
  var isYear = P.isYearView = function (ctx) {
    var fs = typeof P.filterState === 'function' ? P.filterState(ctx) : null;
    return !!(fs && fs.mode === 'year');
  };
  /** 지금 보는 달 — 거르기 줄이 달을 주면 그 달, 아니면 화면 상태의 달. */
  var curMonth = P.closeMonth = function (ctx) {
    var fs = typeof P.filterState === 'function' ? P.filterState(ctx) : null;
    return fs && P.monthOk(fs.month) ? fs.month : ctx.state.month;
  };

  /** 서버 시각(UTC, 시간대 표시 없음) → 한국 날짜 "12/05". */
  P.kstDay = function (iso) {
    if (!iso) return '';
    var s = String(iso), d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + 'Z');
    if (isNaN(d.getTime())) return '';
    var k = new Date(d.getTime() + 9 * 3600 * 1000);
    return String(k.getUTCMonth() + 1).padStart(2, '0') + '/' + String(k.getUTCDate()).padStart(2, '0');
  };

  /** 마감 띠 아래 한 줄 안내(잘못이면 빨갛게). 내역 창도 ctx.state.closeMsg 를 읽는다. */
  var say = P.closeSay = function (ctx, text, bad) {
    ctx.state.closeMsg = text ? { text: text, bad: !!bad } : null;
    var box = q(ctx, 'closemsg');
    if (!box) return;
    box.hidden = !text;
    box.textContent = text || '';
    box.classList.toggle('is-bad', !!bad);
  };
  /** 짧은 알림(토스트). 다른 조각이 먼저 만들었으면 그것을 쓴다. */
  function toast(ctx, text) { if (typeof P.toast === 'function') P.toast(ctx, text); else say(ctx, text); }

  var findPerson = P.findPerson = function (ctx, key) {
    var list = (ctx.state.data && ctx.state.data.people) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].worker_key === key) return list[i];
    return null;
  };

  /* ═══════════════ 글(사장님 말투로 바꿔 보인다 — 모르는 코드는 서버 글 그대로) ═══════════════ */

  var blockText = P.blockText = function (b, data) {
    var c = data.closing || {}, s = data.summary || {};
    if (b.code === 'NOT_OVER') return '이 달이 다 지나야 마감할 수 있습니다.';
    if (b.code === 'NO_SETTINGS') return '시공비 설정을 먼저 저장해 주세요.';
    if (b.code === 'NO_PEOPLE') return '이 달에는 드릴 시공비가 없습니다.';
    if (b.code === 'CHECKS_LEFT' && s.checks) return '확인 필요가 ' + won(s.checks) + '건 남아 있습니다.';
    if (b.code === 'NOT_CHECKED' && c.people) return '확인 끝이 안 된 기사님이 ' + won(c.people - c.checked) + '명 있습니다.';
    return String(b.message || '');
  };

  var noticeText = P.noticeText = function (n) {
    var who = n.worker ? n.worker + ' 님' : '기사님';
    if (n.code === 'UNPAID_DIFF' && n.reopenable === false) {
      return monthLabel(n.month) + ' ' + who + '은 아직 돈을 드리지 않았습니다. 돈을 드린 것으로 표시하면 차액 ' + signed(n.amount) + '원이 다음 달 조정으로 들어갑니다.';
    }
    if (n.code === 'UNPAID_DIFF') {
      return monthLabel(n.month) + ' ' + who + ' 금액이 ' + signed(n.amount) + '원 달라졌습니다. 그 달은 아직 돈을 드리지 않았으니 마감을 풀고 고쳐 주세요.';
    }
    if (n.code === 'UNSURE_DIFF') {
      return monthLabel(n.month) + ' ' + who + ' 줄 가운데 확인 필요에 걸린 것이 있어 지난달 조정에 넣지 못했습니다. 차이가 있으면 추가 금액으로 넣어 주세요.';
    }
    if (n.code === 'NEGATIVE_TOTAL') {
      return who + '은 지난달 조정을 넣으니 합계가 ' + won(n.amount) + '원으로 0원보다 적습니다. 이번 달은 0원을 드리고, 모자란 ' + won(-n.amount) + "원은 다음 달 시공비에서 '지난달 남은 금액'으로 뺍니다.";
    }
    return String(n.message || '');
  };

  P.noticesOf = function (ctx, p) {
    var list = ((ctx.state.data && ctx.state.data.closing) || {}).notices || [];
    return list.filter(function (n) { return n.worker && n.worker === p.worker; });
  };

  function isPaid(p) { return !!(p.paid || p.status === 'PAID'); }
  /** 마감한 달에서 아직 돈을 드리지 않은 기사님(명세가 있는 사람만). */
  var unpaidPeople = P.unpaidPeople = function (ctx) {
    return ((ctx.state.data && ctx.state.data.people) || []).filter(function (p) { return p.statement_id && !isPaid(p); });
  };

  /* ═══════════════ 서버 부르기 ═══════════════ */

  /** 표 칸과 내역 창 머리의 [확인 끝]이 함께 쓴다(같은 data-settlement-ip-check). */
  async function toggleCheck(ctx, key, on, box, asked) {
    var p = findPerson(ctx, key);
    if (!p) return;
    // 답을 안 한 기사님 문의가 있으면 한 번 더 묻는다(installer-pay-inquiry.js)
    if (on && !asked && P.inquiryGuard && await P.inquiryGuard(ctx, p, function () { return toggleCheck(ctx, key, on, box, true); }, box)) return;
    box.disabled = true;
    try {
      await P.request('PUT', attr(ctx, 'checks-api'), { month: curMonth(ctx), worker_key: key, checked: on, fingerprint: p.fingerprint || '' });
      say(ctx, '');
    } catch (err) {
      var fresh = err.status === 409 && err.body && err.body.data && err.body.data.fingerprint;
      say(ctx, fresh ? p.worker + ' 님 ' + STALE_TEXT : err.message, true);
      if (fresh) toast(ctx, p.worker + ' 님 ' + STALE_TEXT);
    }
    await ctx.reload();
  }

  /** [마감] — 시안 1056 처럼 확인 창 없이 바로 마감한다. 막히면 까닭을 띠 아래에 빨갛게 보인다. */
  async function runClose(ctx, b) {
    var data = ctx.state.data, month = curMonth(ctx);
    b.disabled = true;
    try {
      await P.request('POST', attr(ctx, 'closings-api'), { month: month });
      say(ctx, '');
      toast(ctx, monthLabel(month) + '을 마감했습니다. 이 달 숫자가 굳고, 기사님 폰에도 \'마감\'으로 보입니다.');
    } catch (err) {
      var c = err.body && err.body.data && err.body.data.closing;
      var blocked = c && (c.blocked || []).length ? c.blocked.map(function (x) { return blockText(x, { closing: c, summary: data.summary }); }).join(' ') : '';
      say(ctx, blocked || err.message, true);
    }
    await ctx.reload();
  }

  function openReopen(ctx) {
    var month = curMonth(ctx);
    P.askReason(ctx, {
      title: monthLabel(month) + ' 마감 풀기', okText: '마감 풀기',
      line: '마감을 풀면 금액을 다시 고칠 수 있습니다. 고친 사람의 확인 끝은 다시 받아야 하고, 다 고친 뒤 다시 마감해 주세요.',
      run: async function (reason) {
        await P.request('POST', attr(ctx, 'closings-api') + '/' + encodeURIComponent(month) + '/reopen', { reason: reason });
        say(ctx, '');
        toast(ctx, '마감을 풀었습니다. 고친 뒤 다시 마감해 주세요.');
      },
    });
  }

  function openPaid(ctx, p) {
    P.openDialog(ctx, {
      title: p.worker + ' 님 돈 드림', okText: '돈 드림으로 표시', sub: '실지급액 ' + won(P.netPay(p)) + '원',
      build: function (body) { add(body, el('p', 's-ip-hint', '돈을 보낸 뒤에 눌러 주세요. 잘못 누르면 관리자만 되돌릴 수 있습니다.')); },
      onOk: async function () {
        await P.request('POST', attr(ctx, 'statements-api') + '/' + p.statement_id + '/paid');
        say(ctx, '');
        toast(ctx, p.worker + ' 님을 돈 드림으로 표시했습니다.');
      },
    });
  }

  /** 표 위 [돈 드림 표시] — 아직 안 드린 기사님 모두를 한 사람씩 보낸다. 일부만 되면 안 된 사람을 알린다. */
  function openPaidAll(ctx) {
    var list = unpaidPeople(ctx), month = curMonth(ctx);
    if (!list.length) { toast(ctx, '돈을 드리지 않은 기사님이 없습니다.'); return; }
    var sum = list.reduce(function (t, p) { return t + (Number(P.netPay(p)) || 0); }, 0);
    P.openDialog(ctx, {
      title: monthLabel(month) + ' 돈 드림 표시', okText: list.length + '명 모두 돈 드림으로 표시',
      sub: list.length + '명 · 실지급액 합계 ' + won(sum) + '원',
      build: function (body) {
        add(body, el('p', 's-ip-hint', '아직 돈 드림 표시를 하지 않은 기사님 모두를 돈 드림으로 표시합니다. 돈을 다 보낸 뒤에 눌러 주세요.'),
          el('p', 's-ip-hint', list.map(function (p) { return p.worker + ' ' + won(P.netPay(p)) + '원'; }).join(' · ')),
          el('p', 's-ip-hint', '돈을 드린 기사님이 한 명이라도 있으면 마감을 풀 수 없습니다. 잘못 누르면 관리자만 되돌릴 수 있습니다.'));
      },
      onOk: async function () {
        var failed = [], lastErr = null;
        for (var i = 0; i < list.length; i += 1) {
          try {
            await P.request('POST', attr(ctx, 'statements-api') + '/' + list[i].statement_id + '/paid');
          } catch (err) { failed.push(list[i].worker); lastErr = err; }
        }
        if (failed.length === list.length) throw lastErr;
        if (failed.length) { say(ctx, failed.join(' · ') + ' 님은 표시하지 못했습니다. ' + lastErr.message, true); return; }
        say(ctx, '');
        toast(ctx, '돈 드림으로 표시했습니다. 이제 마감을 풀 수 없습니다.');
      },
    });
  }

  function openUndoPaid(ctx, p) {
    P.askReason(ctx, {
      title: p.worker + ' 님 돈 드림 되돌리기', okText: '되돌리기',
      line: '돈 드림 표시를 지웁니다. 실제로 보낸 돈은 따로 확인해 주세요.',
      run: async function (reason) {
        await P.request('POST', attr(ctx, 'statements-api') + '/' + p.statement_id + '/paid/undo', { reason: reason });
        say(ctx, '');
        toast(ctx, p.worker + ' 님 돈 드림 표시를 지웠습니다.');
      },
    });
  }

  /* ═══════════════ 표 줄(표가 줄마다 부른다) ═══════════════ */

  var btn = P.actButton = function (text, act, key, cls) {
    var b = el('button', 's-ops-btn ' + (cls || ''), text);
    b.type = 'button';
    b.setAttribute('data-settlement-ip-act', act);
    if (key) b.setAttribute('data-settlement-ip-key', key);
    return b;
  };

  /** 확인 끝 칸 — 상자 하나(글자 없음, 뜻은 aria-label), 바뀌었으면 둘째 줄에 노란 알약. */
  function checkCell(ctx, p) {
    var td = el('td', 's-ip-ckcell');
    var lab = el('label', 's-ip-ck');
    var box = el('input');
    var why = '확인 필요를 먼저 처리해야 누를 수 있습니다.';
    box.type = 'checkbox';
    box.checked = !!p.checked;
    box.disabled = !p.checked && !p.can_check;
    box.setAttribute('data-settlement-ip-check', p.worker_key);
    box.setAttribute('aria-label', p.worker + ' 확인 끝' + (p.check_stale ? ', 확인 뒤 바뀜' : '') + (box.disabled ? ', ' + why : ''));
    lab.title = box.disabled ? why : p.checked ? '확인 끝 — 누르면 풉니다' : '눌러서 확인 끝';
    td.appendChild(add(lab, box));
    if (p.check_stale) td.appendChild(add(el('div', 's-ip-ckstale'), P.chip('확인 뒤 바뀜', 'warn', '확인 끝을 누른 뒤 줄 내용이 바뀌었습니다. 다시 보고 눌러 주세요.')));
    return td;
  }

  /** 마감한 달 맨 앞 칸 — 드린 날 · [되돌리기](관리자) 또는 [돈 드림]. */
  function paidCell(ctx, p) {
    var td = el('td', 's-ip-ckcell s-ip-paycell');
    if (isPaid(p)) {
      td.appendChild(P.chip((P.kstDay(p.paid_at) || '') + ' 드림', 'ok'));
      if (P.isAdmin(ctx) && p.statement_id) td.appendChild(btn('되돌리기', 'paid-undo', p.worker_key, 's-ops-btn--xs'));
    } else if (p.statement_id) {
      td.appendChild(btn('돈 드림', 'paid', p.worker_key, 's-ops-btn--xs s-ip-paybtn'));
    }
    return td;
  }

  P.decoratePerson = function (ctx, p, tr, nameTd) {
    if (isYear(ctx)) return;
    var closed = !!ctx.state.data.closed;
    tr.insertBefore(closed ? paidCell(ctx, p) : checkCell(ctx, p), tr.firstChild);
    tr.classList.toggle('is-checked', !closed && !!p.checked);
    tr.classList.toggle('is-stale', !closed && !!p.check_stale);
    tr.classList.toggle('is-paid', closed && isPaid(p));
    var ticks = P.tickBadge && P.tickBadge(p);   // 품목 줄 체크(installer-pay-detail-check.js)
    if (ticks) add(nameTd, ' ', ticks);
    if ((p.adjustments || []).length) add(nameTd, ' ', P.chip('지난달 조정 ' + p.adjustments.length + '줄', 'vio', '오른쪽 창에서 줄마다 볼 수 있습니다.'));
    var ns = P.noticesOf(ctx, p);
    if (ns.length) add(nameTd, ' ', P.chip('알림 ' + ns.length + '건', 'org', ns.map(noticeText).join('\n')));
  };

  /* ═══════════════ 이벤트(루트 위임, 한 번만) ═══════════════ */

  P.bindClose = function (ctx) {
    if (ctx.closeBound) return;
    ctx.closeBound = true;
    ctx.root.addEventListener('change', function (e) {
      var box = e.target.closest('[data-settlement-ip-check]');
      if (box) toggleCheck(ctx, box.getAttribute('data-settlement-ip-check'), box.checked, box);
    });
    ctx.root.addEventListener('click', function (e) {
      var b = e.target.closest('[data-settlement-ip-act]');
      if (!b || b.disabled) return;
      var act = b.getAttribute('data-settlement-ip-act'), p = findPerson(ctx, b.getAttribute('data-settlement-ip-key'));
      if (act === 'close') runClose(ctx, b);
      else if (act === 'reopen') openReopen(ctx);
      else if (act === 'paid-all') openPaidAll(ctx);
      else if (act === 'statements') P.runStatementImages(ctx, b);
      else if (act === 'excel') P.downloadExcel(ctx, b.getAttribute('data-settlement-ip-for') || '', b);
      else if (act === 'paid' && p) openPaid(ctx, p);
      else if (act === 'paid-undo' && p) openUndoPaid(ctx, p);
      else if (P.dayCloseAct) P.dayCloseAct(ctx, act, b);   // 일 마감(installer-pay-day-close.js)
    });
  };

  P.close = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
