/**
 * 정산 대시보드 · 탭 "설치 시공비" — 기사님 세부 창 품목 줄마다 회계 체크(사장님 12-22 "각 건에 체크 표시를 만들고 체크를
 * 누르면 누가 체크했는지 알 수 있게 · 각 회계팀마다 다른 색 · 파스텔 예쁜색").
 *
 * - 표 맨 앞(날짜 앞)에 체크 칸을 하나 더 둔다. 품목 줄에만 체크 상자가 있고 AS · 가불 · 자수 못 읽은 줄 · 재시공 줄은 빈 칸이다.
 * - 체크한 줄은 누른 사람 색으로 옅게 물들고 같은 색 표 '이름 · 12/22 14:38' 이 뜬다(색 번호는 서버가 준다 — s-ipt-c0 ~ c8).
 * - 체크한 뒤 그 줄이 고쳐지면 서버가 체크를 풀어 보내고(tick_stale) 여기서 '체크 뒤 고침 · 고친 사람 · 12/22 14:40' 을 띄운다.
 *   다시 체크하면 앞 체크 번호를 replaces 로 보내 한 번에 바꾼다.
 * - 회계팀 누구나(관리자 포함) 풀 수 있다. 마감한 달은 보기만 한다. [확인 끝]과는 따로다 — 머리 줄에는 '체크 N/M줄'만.
 *
 * 쓰는 곳: installer-pay-detail.js 가 내역 창을 다 그린 뒤 P.tickPanel(ctx, p, panel), 머리 줄에 P.tickCount(p).
 * 품목 줄 표시는 installer-pay-detail-cells.js 가 tr.ipTick = { l: 줄, d: 날 } 로 달아 둔다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var COLORS = 9;   // 회계팀 8색 + 관리자 1색(foms/services/installer_pay/line_tick_view.py PALETTE_SIZE · ADMIN_COLOR)

  function url(ctx) {
    return (ctx.root && ctx.root.getAttribute('data-settlement-ip-ticks-api')) || '/api/installer-pay/ticks';
  }

  /** '2026-12-22 14:38' → '12/22 14:38'. 읽지 못하면 빈 글. */
  function when(at) {
    var m = /^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?/.exec(String(at || ''));
    return m ? P.shortDay(m[1]) + (m[2] ? ' ' + m[2] : '') : '';
  }

  function colorOf(tick) {
    var n = Number(tick && tick.color);
    return n >= 0 && n < COLORS ? Math.floor(n) : COLORS - 1;
  }

  function tell(ctx, text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }

  async function send(ctx, p, d, l, box) {
    var on = box.checked, stale = l.tick_stale;
    box.disabled = true;
    try {
      if (on) {
        await P.request('POST', url(ctx), {
          work_date: d.day, worker_name: p.worker, order_id: l.order_id, item_ref: l.item_ref,
          snapshot: { item_name: l.item_name, units: l.units, amount: l.amount }, replaces: stale ? stale.id : null,
        });
      } else {
        await P.request('POST', url(ctx) + '/' + encodeURIComponent(l.tick.id) + '/void', {});
      }
    } catch (err) {
      box.checked = !on;
      box.disabled = false;
      tell(ctx, err.message);
      if (err.status !== 409) return;   // 남이 먼저 눌렀거나 마감됐다 — 지금 상태를 다시 받아 보인다
    }
    try { await ctx.reload(); } catch (err2) { tell(ctx, err2.message); }
  }

  function staleNote(s) {
    var at = when(s.at), text = s.by || at ? ['체크 뒤 고침', s.by, at].filter(Boolean).join(' · ') : '체크 뒤 내용이 바뀌었습니다';
    var note = el('span', 's-ipt-stale', text);
    note.title = (s.what || '고침') + ' — 다시 확인하고 체크해 주세요.';
    return note;
  }

  function tickCell(ctx, p, d, l, tr) {
    var cell = el('td', 's-ipt-cell'), tick = l.tick, label = el('label', 's-ipt-lab'), box = el('input', 's-ipt-box');
    box.type = 'checkbox';
    box.checked = !!tick;
    box.disabled = !P.canWrite(ctx, d.day);
    box.setAttribute('aria-label', tick ? '체크 풀기' : '체크하기');
    box.addEventListener('change', function () { send(ctx, p, d, l, box); });
    add(cell, add(label, box));
    if (tick) {
      var c = colorOf(tick), badge = el('span', 's-ipt-badge s-ipt-b' + c, [tick.by, when(tick.at)].filter(Boolean).join(' · ') || '체크함');
      badge.title = (tick.by || '') + ' 님이 체크했습니다';
      tr.classList.add('s-ipt-row', 's-ipt-c' + c);
      cell.appendChild(badge);
    } else if (l.tick_stale) {
      cell.appendChild(staleNote(l.tick_stale));
    }
    return cell;
  }

  /** 머리 줄 '체크 N/M줄' — 품목 줄만 센다. 품목 줄이 없으면 null. */
  P.tickCount = function (p) {
    var all = 0, on = 0;
    (p.days || []).forEach(function (d) { (d.lines || []).forEach(function (l) { all += 1; if (l.tick) on += 1; }); });
    return all ? el('span', 's-ipp-meta s-ipt-count' + (on === all ? ' is-all' : ''), '체크 ' + on + '/' + all + '줄') : null;
  };

  /** 표의 이름 옆 알약 — 다 체크했으면 체크한 사람(그 사람 색), 아니면 '체크 2/3'. 품목 줄이 없으면 null. */
  P.tickBadge = function (p) {
    var all = 0, names = [], on = 0, last = null;
    (p.days || []).forEach(function (d) {
      (d.lines || []).forEach(function (l) {
        all += 1;
        if (!l.tick) return;
        on += 1; last = l.tick;
        if (l.tick.by && names.indexOf(l.tick.by) < 0) names.push(l.tick.by);
      });
    });
    if (!all) return null;
    if (on < all) return P.chip('체크 ' + on + '/' + all, 'warn', '품목 ' + all + '줄 가운데 ' + on + '줄을 체크했습니다.');
    var badge = el('span', 's-ipt-badge s-ip-tickall s-ipt-b' + colorOf(last), '✓ ' + (names.join(' · ') || '체크함'));
    badge.title = '품목 ' + all + '줄을 모두 체크했습니다.';
    return badge;
  };

  /** 내역 표 맨 앞에 체크 칸을 넣는다. 다른 파일이 끼운 줄(문의 · 가불 · 직접 넣은 줄 · 지운 품목)도 칸 수를 맞춘다. */
  P.tickPanel = function (ctx, p, panel) {
    var tbl = panel.querySelector('table.s-ipp-det:not(.s-ipa-tbl):not(.s-ipp-adjtbl)');
    if (!tbl || tbl.getAttribute('data-ipt') === '1') return;
    tbl.setAttribute('data-ipt', '1');
    var cg = tbl.querySelector('colgroup'), hr = tbl.querySelector('thead tr'), tbody = tbl.querySelector('tbody');
    if (cg) cg.insertBefore(el('col', 's-ipp-col0'), cg.firstChild);
    if (hr) hr.insertBefore(el('th', 's-ipt-th', '체크'), hr.firstChild);
    var ncol = hr ? hr.cells.length : 9;
    [].slice.call(tbody ? tbody.rows : []).forEach(function (tr) {
      var t = tr.ipTick;
      if (t) tr.insertBefore(tickCell(ctx, p, t.d, t.l, tr), tr.firstChild);
      else if (tr.cells.length === 1) tr.cells[0].colSpan = ncol;
      else if (tr.ipWide) tr.cells[0].colSpan = 2;   // 직접 넣는 입력 줄 — 날짜 칸이 체크 자리까지 쓴다
      else tr.insertBefore(el('td', 's-ipt-cell'), tr.firstChild);
    });
  };

  P.detailTick = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
