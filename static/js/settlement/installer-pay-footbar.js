/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 진행 막대 · 마감 알약 · 표 아래 마감 띠 · 알림 목록 · 엑셀 · 토스트(시안 866~883, 993).
 *
 * - 표 머리: "20명 중 n명 확인 끝" + 진행 막대(`--done`), 오른쪽 알약(마감 전 / 마감함 · 돈 드림)과
 *   [마감 풀기](관리자만, 돈을 드린 사람이 있으면 못 누름) · [돈 드림 표시](남은 기사님 모두, 정산 보는 사람 모두).
 * - 표 아래 띠: 남은 사람 안내(막힌 까닭은 지금 문구 그대로) · [마감](44px) · [기사별 명세서 내려받기], 그 아래 알림 목록.
 * - 연 보기에서는 이 모두를 숨긴다(사장님 답 1). 단추가 하는 일은 installer-pay-close.js 가 받는다(data-settlement-ip-act).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  function q(ctx, name) { return P.closeQ(ctx, name); }
  function button(text, act, cls) {
    var b = el('button', 's-ip-btn s-ip-btn--sm' + (cls ? ' ' + cls : ''), text);
    b.type = 'button';
    b.setAttribute('data-settlement-ip-act', act);
    return b;
  }

  /* ═══════════════ 토스트(시안 .toast — 4.2초 뒤 사라짐) ═══════════════ */

  if (typeof P.toast !== 'function') {
    P.toast = function (ctx, text) {
      var t = ctx.root.querySelector('[data-settlement-ip-toast]');
      if (!t) { P.closeSay(ctx, text); return; }
      t.textContent = text || '';
      t.hidden = !text;
      clearTimeout(ctx.toastTimer);
      ctx.toastTimer = setTimeout(function () { t.hidden = true; }, 4200);
    };
  }

  /* ═══════════════ 엑셀 받기 ═══════════════ */

  function fileName(disposition) {
    var m = /filename\*=UTF-8''([^;]+)/i.exec(disposition || '');
    if (m) { try { return decodeURIComponent(m[1]); } catch (e) { return ''; } }
    m = /filename="([^"]+)"/i.exec(disposition || '');
    return m ? m[1] : '';
  }

  /** 엑셀 받기(GET /export) — 실패면 JSON 글을 읽어 띠 아래에 보인다(화면을 떠나지 않는다). */
  P.downloadExcel = async function (ctx, worker, btn) {
    var month = P.closeMonth(ctx);
    var params = new URLSearchParams({ month: month });
    if (worker) params.set('worker', worker);
    if (btn) btn.disabled = true;
    P.closeSay(ctx, '엑셀을 만드는 중입니다…');
    try {
      var res = await fetch(P.closeAttr(ctx, 'export-api') + '?' + params.toString(), { credentials: 'same-origin' });
      if (!res.ok) {
        var body = null;
        try { body = await res.json(); } catch (e) { body = null; }
        throw new Error(body && body.success === false && body.error ? body.error : '엑셀을 만들지 못했습니다. 잠시 뒤 다시 해 주세요.');
      }
      var blob = await res.blob();
      var a = el('a');
      a.href = URL.createObjectURL(blob);
      a.download = fileName(res.headers.get('Content-Disposition')) || ('설치시공비_' + month + (worker ? '_' + worker : '') + '.xlsx');
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
      P.closeSay(ctx, '');
      P.toast(ctx, worker ? worker + ' 님 엑셀을 내려받았습니다.' : '엑셀을 내려받았습니다. 맨 앞 장은 모아 보기, 그 뒤로 사람마다 한 장씩입니다.');
    } catch (err) {
      P.closeSay(ctx, err.status === 0 || err instanceof TypeError ? P.NETWORK_MESSAGE : err.message, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  };

  /** [기사별 명세서 내려받기] — 그림(PNG, 사장님 답 3)은 P.statementImages 가 만든다. 아직 없으면 '준비 중'만 알린다. */
  P.runStatementImages = async function (ctx, b) {
    if (typeof P.statementImages !== 'function') { P.toast(ctx, '기사별 명세서 내려받기는 아직 준비 중입니다.'); return; }
    if (b) b.disabled = true;
    try {
      await P.statementImages(ctx);
    } catch (err) {
      P.closeSay(ctx, err.message || '명세서를 만들지 못했습니다. 잠시 뒤 다시 해 주세요.', true);
    } finally {
      if (b) b.disabled = false;
    }
  };

  /* ═══════════════ 표 머리 — 진행 · 마감 알약 ═══════════════ */

  function renderProgress(ctx, c) {
    var n = Number(c.people) || 0, done = Number(c.checked) || 0;
    var txt = q(ctx, 'progtxt'), bar = q(ctx, 'progbar');
    if (txt) txt.textContent = won(n) + '명 중 ' + won(done) + '명 확인 끝';
    if (bar) {
      bar.style.setProperty('--done', String(n ? Math.round(100 * done / n) : 0) + '%');
      bar.setAttribute('role', 'progressbar');
      bar.setAttribute('aria-label', '확인 끝 진행');
      bar.setAttribute('aria-valuemin', '0');
      bar.setAttribute('aria-valuemax', String(n));
      bar.setAttribute('aria-valuenow', String(done));
    }
  }

  function lastPaidDay(ctx) {
    var last = '';
    ((ctx.state.data && ctx.state.data.people) || []).forEach(function (p) { if (p.paid_at && String(p.paid_at) > last) last = String(p.paid_at); });
    return P.kstDay(last);
  }

  function renderBadge(ctx, data, c) {
    var box = q(ctx, 'closebadge'), label = P.monthLabel(P.closeMonth(ctx));
    if (!box) return;
    box.textContent = '';
    if (!data.closed) { box.appendChild(P.chip(label + ' 마감 전', 'warn')); return; }
    var bar = el('span', 's-ip-closebar');
    var anyone = (data.people || [])[0] || {}, day = anyone.closed_at ? P.kstDay(anyone.closed_at) : '';
    var people = Number(c.people) || 0, paid = Number(c.paid) || 0, allPaid = people > 0 && paid >= people;
    add(bar, P.chip(label + ' 마감함 · 기사님 폰에서 볼 수 있습니다', 'ok'));   // 시안 873 — 마감한 날짜는 붙이지 않는다
    if (paid) bar.appendChild(P.chip(allPaid ? '돈 드림 · ' + lastPaidDay(ctx) : won(people) + '명 중 ' + won(paid) + '명 돈 드림', 'info'));
    var pb = button(allPaid ? '돈 드림 표시함' : '돈 드림 표시', 'paid-all');   // 사장님 답(12-10) — 정산 보는 사람 모두
    pb.disabled = allPaid || !P.unpaidPeople(ctx).length;
    if (P.isAdmin(ctx)) {   // 시안 875 — 마감 풀기는 관리자에게만
      var rb = button('마감 풀기', 'reopen');
      rb.disabled = !c.can_reopen;
      if (!c.can_reopen) rb.title = '돈을 드린 기사님이 있어 마감을 풀 수 없습니다.';
      add(bar, rb, pb, el('span', 's-ip-who2', '마감 풀기는 관리자에게만 보입니다'));
    } else {
      add(bar, pb, el('span', 's-ip-who2', '마감 풀기는 관리자만 할 수 있습니다'));
    }
    if (paid) bar.appendChild(el('span', 's-ip-paidnote', '고칠 것은 다음 달 조정 줄로 들어갑니다'));
    box.appendChild(bar);
  }

  /* ═══════════════ 표 아래 마감 띠 ═══════════════ */

  function renderFoot(ctx, data, c) {
    var msg = q(ctx, 'footmsg'), cb = q(ctx, 'closebtn');
    var people = Number(c.people) || 0, left = Math.max(0, people - (Number(c.checked) || 0)), paid = Number(c.paid) || 0;
    if (cb) { cb.hidden = !!data.closed; cb.disabled = !!data.closed || !c.can_close; }
    if (!msg) return;
    msg.textContent = '';
    if (data.closed) {
      if (people && paid >= people) msg.textContent = '돈을 드린 달입니다. 고칠 것은 다음 달 조정 줄로 들어갑니다.';
      else if (paid) msg.textContent = '마감했습니다. ' + won(people) + '명 중 ' + won(paid) + '명에게 돈을 드렸습니다. 고칠 것은 다음 달 조정 줄로 들어갑니다.';
      else msg.textContent = '마감했습니다. 돈을 드리기 전이면 관리자가 마감을 풀고 고친 뒤 다시 마감할 수 있습니다.';
      return;
    }
    if (left) add(msg, el('b', '', '아직 ' + won(left) + '명 남았습니다'), ' 모두 확인해야 마감할 수 있습니다.');
    else msg.textContent = '모두 확인했습니다. 마감하면 금액을 더 고칠 수 없고, 기사님 폰에 명세서가 열립니다.';
    var why = (c.blocked || []).filter(function (b) { return !(left && b.code === 'NOT_CHECKED'); })
      .map(function (b) { return P.blockText(b, data); }).filter(Boolean);
    if (why.length) add(msg, ' ', el('span', 's-ip-why', why.join(' · ')));
  }

  function renderNotices(ctx, c, hidden) {
    var nbox = q(ctx, 'notices'), notices = c.notices || [];
    if (!nbox) return;
    nbox.textContent = '';
    notices.forEach(function (n) { nbox.appendChild(el('li', '', P.noticeText(n))); });
    nbox.hidden = hidden || !notices.length;
  }

  /* ═══════════════ 한꺼번에(표가 다 그린 뒤 부른다) ═══════════════ */

  P.renderClose = function (ctx) {
    P.bindClose(ctx);
    var data = ctx.state.data || {}, c = data.closing || {}, year = P.isYearView(ctx);
    if (P.syncPanelTop) P.syncPanelTop(ctx);   // 붙는 표 머리 자리
    ['progtxt', 'progbar', 'closebadge', 'footbar'].forEach(function (k) { P.hide(q(ctx, k), year); });
    var head = q(ctx, 'ckhead'), grid = q(ctx, 'grid');
    if (head) { head.hidden = year; head.textContent = data.closed ? '돈 드림' : '확인 끝'; }
    if (grid) grid.classList.toggle('is-closed', !year && !!data.closed);
    P.hide(q(ctx, 'hint-open'), !!data.closed);
    P.hide(q(ctx, 'hint-closed'), !data.closed);
    renderNotices(ctx, c, year);
    if (!year) {
      renderProgress(ctx, c);
      renderBadge(ctx, data, c);
      renderFoot(ctx, data, c);
    }
    var m = ctx.state.closeMsg;
    P.closeSay(ctx, m ? m.text : '', m && m.bad);
    if (typeof P.renderCharts === 'function') P.renderCharts(ctx);
  };

  P.footbar = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
