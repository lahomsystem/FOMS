/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 창의 품목 줄에 붙는 "시공자 정함" · "분류 정함" 표시와 [되돌리기].
 *
 * 확인 필요 카드에서 [시공자 정하기] · [분류 정하기]로 이 한 건만 정한 값은 서버 줄 데이터에
 * workers_picked · worker_pick_entry_id · category_picked · category_pick_entry_id 로 온다.
 * 표시는 installer-pay-detail-cells.js 의 품목 칸이 P.pickMarks 로 붙인다. [되돌리기]는 관리 권한 · 열린 달에만 보인다.
 * 누르면 까닭을 받고(P.askReason) POST /entries/{입력 번호}/void → 달 화면을 다시 읽는다.
 * 시공자를 여러 명 정했으면 입력 하나를 함께 쓰므로, 같은 입력 번호를 쓴 사람 이름을 모두 모아 보여 준다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var WHAT = {
    worker: { title: '정한 시공자 되돌리기', line: '이 품목에 정해 둔 시공자를 지웁니다. 시공자가 다시 비어 확인 필요로 돌아갑니다.' },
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

  function undoButton(ctx, p, day, entryId, kind) {
    var b = el('button', 's-ipp-addbtn s-ipp-undo', '되돌리기');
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
    row.appendChild(P.chip(text, 'edit', '확인 필요 카드에서 이 한 건만 정한 값입니다.'));
    if (P.canWrite(ctx) && entryId) row.appendChild(undoButton(ctx, p, day, entryId, kind));
    return row;
  }

  /** 품목 줄 l 의 표시 줄들(없으면 빈 목록). */
  P.pickMarks = function (ctx, p, day, l) {
    var out = [];
    if (l.workers_picked && l.worker_pick_entry_id) {
      out.push(markRow(ctx, p, day, '시공자 정함: ' + pickedNames(ctx, p, l.worker_pick_entry_id).join(' · '), l.worker_pick_entry_id, 'worker'));
    }
    if (l.category_picked && l.category_pick_entry_id) {
      out.push(markRow(ctx, p, day, '분류 정함: ' + (l.category || '—'), l.category_pick_entry_id, 'category'));
    }
    return out;
  };

  P.detailPicks = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
