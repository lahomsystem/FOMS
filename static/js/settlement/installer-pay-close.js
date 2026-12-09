/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 확인 끝 · 마감 · 마감 풀기 · 돈 드림 · 엑셀 · 지난달 조정(설계서 §5.4 · §5.6.3 3-C).
 *
 * - 표 맨 앞 칸: 열린 달은 사람마다 '확인 끝' 체크(지문과 함께 PUT /checks), 마감한 달은 [돈 드림] / 드린 날 · [되돌리기].
 * - 표 위 줄: "20명 중 n명 확인 끝" · [마감](막힌 까닭을 옆에 글로) · 마감한 달은 '마감됨' · [마감 풀기](관리자만).
 * - 알림(다른 달 차이)은 위 줄 밑 목록과 그 사람 줄에. 오른쪽 창의 상태 · 알림 · 지난달 조정은 installer-pay-adjust.js.
 * - 관리자 판단은 루트 `data-settlement-ip-admin`(템플릿이 current_user.role 로 넣음). 서버가 한 번 더 막는다.
 * 돈 셈은 하지 않는다 — 서버가 준 숫자 · 상태를 그대로 그린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var STALE_TEXT = '내용이 바뀌었습니다. 다시 보고 확인해 주세요.';

  function attr(ctx, name) { return ctx.root.getAttribute('data-settlement-ip-' + name) || ''; }
  P.isAdmin = function (ctx) { return attr(ctx, 'admin') === '1'; };
  function q(ctx, name) { return ctx.root.querySelector('[data-settlement-ip-' + name + ']'); }
  var monthLabel = P.monthLabel = function (m) { var x = /^\d{4}-(\d{2})/.exec(String(m || '')); return x ? parseInt(x[1], 10) + '월' : String(m || ''); };
  var signed = P.signed = function (v) { var n = Number(v) || 0; return (n > 0 ? '+' : n < 0 ? '−' : '') + won(Math.abs(n)); };

  /** 서버 시각(UTC, 시간대 표시 없음) → 한국 날짜 "12/05". */
  P.kstDay = function (iso) {
    if (!iso) return '';
    var s = String(iso), d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + 'Z');
    if (isNaN(d.getTime())) return '';
    var k = new Date(d.getTime() + 9 * 3600 * 1000);
    return String(k.getUTCMonth() + 1).padStart(2, '0') + '/' + String(k.getUTCDate()).padStart(2, '0');
  };

  function say(ctx, text, bad) {
    ctx.state.closeMsg = text ? { text: text, bad: !!bad } : null;
    var box = q(ctx, 'closemsg');
    if (!box) return;
    box.hidden = !text;
    box.textContent = text || '';
    box.classList.toggle('is-bad', !!bad);
  }

  function findPerson(ctx, key) {
    var list = (ctx.state.data && ctx.state.data.people) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].worker_key === key) return list[i];
    return null;
  }

  /* ═══════════════ 글(사장님 말투로 바꿔 보인다 — 모르는 코드는 서버 글 그대로) ═══════════════ */

  function blockText(b, data) {
    var c = data.closing || {}, s = data.summary || {};
    if (b.code === 'NOT_OVER') return '이 달이 다 지나야 마감할 수 있습니다.';
    if (b.code === 'NO_SETTINGS') return '시공비 설정을 먼저 저장해 주세요.';
    if (b.code === 'NO_PEOPLE') return '이 달에는 드릴 시공비가 없습니다.';
    if (b.code === 'CHECKS_LEFT' && s.checks) return '확인 필요가 ' + won(s.checks) + '건 남아 있습니다.';
    if (b.code === 'NOT_CHECKED' && c.people) return '확인 끝이 안 된 기사님이 ' + won(c.people - c.checked) + '명 있습니다.';
    return String(b.message || '');
  }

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

  /* ═══════════════ 서버 부르기 ═══════════════ */

  async function toggleCheck(ctx, key, on, box) {
    var p = findPerson(ctx, key);
    if (!p) return;
    box.disabled = true;
    try {
      await P.request('PUT', attr(ctx, 'checks-api'), { month: ctx.state.month, worker_key: key, checked: on, fingerprint: p.fingerprint || '' });
      say(ctx, '');
    } catch (err) {
      var fresh = err.status === 409 && err.body && err.body.data && err.body.data.fingerprint;
      say(ctx, fresh ? p.worker + ' 님 ' + STALE_TEXT : err.message, true);
    }
    await ctx.reload();
  }

  function openClose(ctx) {
    var data = ctx.state.data, s = data.summary || {};
    P.openDialog(ctx, {
      title: monthLabel(ctx.state.month) + ' 마감', okText: '마감하기',
      sub: s.people + '명 · 지급할 합계 ' + won(s.total) + '원 · 실지급액 ' + won(s.pay) + '원',
      build: function (body) {
        add(body, el('p', 's-ip-hint', '마감하면 지금 금액이 그대로 굳습니다. 마감한 뒤에는 시공비를 고치거나 추가 금액을 넣을 수 없고, 고칠 것이 생기면 관리자가 마감을 풀어야 합니다.'),
          el('p', 's-ip-hint', '마감한 다음에 기사님마다 돈을 드리고 [돈 드림]을 눌러 주세요.'));
      },
      onOk: async function () {
        try {
          await P.request('POST', attr(ctx, 'closings-api'), { month: ctx.state.month });
          say(ctx, monthLabel(ctx.state.month) + '을 마감했습니다.');
        } catch (err) {
          var c = err.body && err.body.data && err.body.data.closing;
          if (c && (c.blocked || []).length) throw new Error(c.blocked.map(function (b) { return blockText(b, { closing: c, summary: data.summary }); }).join(' '));
          throw err;
        }
      },
    });
  }

  function openReopen(ctx) {
    P.askReason(ctx, {
      title: monthLabel(ctx.state.month) + ' 마감 풀기', okText: '마감 풀기',
      line: '마감을 풀면 금액을 다시 고칠 수 있습니다. 고친 사람의 확인 끝은 다시 받아야 하고, 다 고친 뒤 다시 마감해 주세요.',
      run: async function (reason) {
        await P.request('POST', attr(ctx, 'closings-api') + '/' + encodeURIComponent(ctx.state.month) + '/reopen', { reason: reason });
        say(ctx, monthLabel(ctx.state.month) + ' 마감을 풀었습니다.');
      },
    });
  }

  function openPaid(ctx, p) {
    P.openDialog(ctx, {
      title: p.worker + ' 님 돈 드림', okText: '돈 드림으로 표시', sub: '실지급액 ' + won(p.pay) + '원',
      build: function (body) { add(body, el('p', 's-ip-hint', '돈을 보낸 뒤에 눌러 주세요. 잘못 누르면 관리자만 되돌릴 수 있습니다.')); },
      onOk: async function () {
        await P.request('POST', attr(ctx, 'statements-api') + '/' + p.statement_id + '/paid');
        say(ctx, p.worker + ' 님을 돈 드림으로 표시했습니다.');
      },
    });
  }

  function openUndoPaid(ctx, p) {
    P.askReason(ctx, {
      title: p.worker + ' 님 돈 드림 되돌리기', okText: '되돌리기',
      line: '돈 드림 표시를 지웁니다. 실제로 보낸 돈은 따로 확인해 주세요.',
      run: async function (reason) {
        await P.request('POST', attr(ctx, 'statements-api') + '/' + p.statement_id + '/paid/undo', { reason: reason });
        say(ctx, p.worker + ' 님 돈 드림 표시를 지웠습니다.');
      },
    });
  }

  function fileName(disposition) {
    var m = /filename\*=UTF-8''([^;]+)/i.exec(disposition || '');
    if (m) { try { return decodeURIComponent(m[1]); } catch (e) { return ''; } }
    m = /filename="([^"]+)"/i.exec(disposition || '');
    return m ? m[1] : '';
  }

  /** 엑셀 받기 — 실패면 JSON 글을 읽어 위 줄에 보인다(화면을 떠나지 않는다). */
  P.downloadExcel = async function (ctx, worker, btn) {
    var params = new URLSearchParams({ month: ctx.state.month });
    if (worker) params.set('worker', worker);
    if (btn) btn.disabled = true;
    say(ctx, '엑셀을 만드는 중입니다…');
    try {
      var res = await fetch(attr(ctx, 'export-api') + '?' + params.toString(), { credentials: 'same-origin' });
      if (!res.ok) {
        var body = null;
        try { body = await res.json(); } catch (e) { body = null; }
        throw new Error(body && body.success === false && body.error ? body.error : '엑셀을 만들지 못했습니다. 잠시 뒤 다시 해 주세요.');
      }
      var blob = await res.blob();
      var a = el('a');
      a.href = URL.createObjectURL(blob);
      a.download = fileName(res.headers.get('Content-Disposition')) || ('설치시공비_' + ctx.state.month + (worker ? '_' + worker : '') + '.xlsx');
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      say(ctx, '');
    } catch (err) {
      say(ctx, err.status === 0 || err instanceof TypeError ? P.NETWORK_MESSAGE : err.message, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  };

  /* ═══════════════ 표 줄(표가 줄마다 부른다) ═══════════════ */

  function checkCell(ctx, p) {
    var td = el('td', 's-ip-ckcell');
    var lab = el('label', 's-ip-ck');
    var box = el('input');
    box.type = 'checkbox';
    box.checked = !!p.checked;
    box.disabled = !p.checked && !p.can_check;
    box.setAttribute('data-settlement-ip-check', p.worker_key);
    box.setAttribute('aria-label', p.worker + ' 확인 끝');
    if (box.disabled) lab.title = '확인 필요를 먼저 처리해야 누를 수 있습니다.';
    add(lab, box, el('span', 's-ip-ck-t', p.checked ? '확인 끝' : '확인'));
    td.appendChild(lab);
    if (p.check_stale) td.appendChild(P.chip('확인 뒤 바뀜', 'bad', '확인 끝을 누른 뒤 줄 내용이 바뀌었습니다. 다시 보고 눌러 주세요.'));
    return td;
  }

  function paidCell(ctx, p) {
    var td = el('td', 's-ip-ckcell');
    if (p.paid || p.status === 'PAID') {
      td.appendChild(P.chip((P.kstDay(p.paid_at) || '') + ' 드림', 'ok'));
      if (P.isAdmin(ctx) && p.statement_id) td.appendChild(btn('되돌리기', 'paid-undo', p.worker_key, 's-ops-btn--xs'));
    } else if (p.statement_id) {
      td.appendChild(btn('돈 드림', 'paid', p.worker_key, 's-ops-btn--xs s-ip-paybtn'));
    }
    return td;
  }

  var btn = P.actButton = function (text, act, key, cls) {
    var b = el('button', 's-ops-btn ' + (cls || ''), text);
    b.type = 'button';
    b.setAttribute('data-settlement-ip-act', act);
    if (key) b.setAttribute('data-settlement-ip-key', key);
    return b;
  };

  P.decoratePerson = function (ctx, p, tr, nameTd) {
    var closed = !!ctx.state.data.closed;
    tr.insertBefore(closed ? paidCell(ctx, p) : checkCell(ctx, p), tr.firstChild);
    tr.classList.toggle('is-checked', !closed && !!p.checked);
    tr.classList.toggle('is-stale', !closed && !!p.check_stale);
    tr.classList.toggle('is-paid', !!(closed && (p.paid || p.status === 'PAID')));
    if ((p.adjustments || []).length) add(nameTd, ' ', P.chip('지난달 조정 ' + p.adjustments.length + '줄', 'vio', '오른쪽 창에서 줄마다 볼 수 있습니다.'));
    var ns = P.noticesOf(ctx, p);
    if (ns.length) add(nameTd, ' ', P.chip('알림 ' + ns.length + '건', 'org', ns.map(noticeText).join('\n')));
  };

  /* ═══════════════ 표 위 줄 ═══════════════ */

  P.renderClose = function (ctx) {
    var data = ctx.state.data, c = data.closing || {}, info = q(ctx, 'closeinfo');
    bindOnce(ctx);
    if (P.syncPanelTop) P.syncPanelTop(ctx);   // 붙는 표 머리 자리
    var head = q(ctx, 'ckhead');
    if (head) head.textContent = data.closed ? '돈 드림' : '확인 끝';
    P.hide(q(ctx, 'hint-open'), !!data.closed);
    P.hide(q(ctx, 'hint-closed'), !data.closed);
    if (info) {
      info.textContent = '';
      if (data.closed) {
        var anyone = (data.people || [])[0] || {};
        add(info, P.chip('마감됨', 'ok'), el('span', 's-ip-closecount', (anyone.closed_at ? P.kstDay(anyone.closed_at) + ' 마감 · ' : '')
          + won(c.people) + '명 중 ' + won(c.paid) + '명 돈 드림'));
        if (P.isAdmin(ctx)) {
          var rb = btn('마감 풀기', 'reopen');
          rb.disabled = !c.can_reopen;
          info.appendChild(rb);
          if (!c.can_reopen) info.appendChild(el('span', 's-ip-why', '돈을 드린 기사님이 있어 마감을 풀 수 없습니다.'));
        }
      } else {
        var bar = el('span', 's-ip-prog');
        bar.style.setProperty('--done', String(c.people ? Math.round(100 * c.checked / c.people) : 0) + '%');
        add(info, el('b', 's-ip-closecount', won(c.people) + '명 중 ' + won(c.checked) + '명 확인 끝'), bar);
        var cb = btn('마감', 'close', '', 's-ops-btn--primary');
        cb.disabled = !c.can_close;
        info.appendChild(cb);
        var why = (c.blocked || []).map(function (b) { return blockText(b, data); }).filter(Boolean);
        if (why.length) info.appendChild(el('span', 's-ip-why', why.join(' · ')));
      }
    }
    var nbox = q(ctx, 'notices'), notices = c.notices || [];
    if (nbox) {
      nbox.textContent = '';
      notices.forEach(function (n) { nbox.appendChild(el('li', '', noticeText(n))); });
      nbox.hidden = !notices.length;
    }
    var m = ctx.state.closeMsg;
    say(ctx, m ? m.text : '', m && m.bad);
    if (typeof P.renderCharts === 'function') P.renderCharts(ctx);
  };

  function bindOnce(ctx) {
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
      if (act === 'close') openClose(ctx);
      else if (act === 'reopen') openReopen(ctx);
      else if (act === 'excel') P.downloadExcel(ctx, b.getAttribute('data-settlement-ip-for') || '', b);
      else if (act === 'paid' && p) openPaid(ctx, p);
      else if (act === 'paid-undo' && p) openUndoPaid(ctx, p);
    });
  }

  P.close = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
