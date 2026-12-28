/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 표 AS 줄의 제품 칸(시안 settlement-installer-pay.html :942-946 'AS 방문' 칩 + 작은 글).
 *
 * 칩: AS 방문 · 줄 상태(월급 기사님 0원 · 시공자 직접 처리 0원 · 안 갔음 · 확인함 · 확인 전) · 무상/유상/미정 · 고객 금액.
 * 작은 글: AS 내용 앞부분 · 슬롯 담당. [시공자 직접 처리] 단추는 그 AS 건 표시를 켜고 끈 뒤 화면을 다시 읽는다
 * (POST /api/orders/<id>/as/fault — 표시한 건에 본 시공자가 나갔으면 서버가 그 줄을 0원으로 닫는다).
 * 돈 셈은 하지 않는다 — 서버가 준 값을 그대로 그린다. installer-pay-detail-cells.js 가 이 함수를 부른다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var BILLING = {
    free: ['무상 AS', 'ok', '고객에게 돈을 받지 않는 AS 입니다.'],
    paid: ['유상 AS', 'org', '고객에게 돈을 받는 AS 입니다.'],
    undecided: ['무상/유상 미정', 'warn', 'AS 탭에서 아직 무상인지 유상인지 정하지 않았습니다.'],
  };

  function small(text) { return el('span', 's-ipp-small', text); }

  function chipRow(list) {
    var row = el('div', 's-ipp-chiprow');
    list.forEach(function (c) { if (c) add(row, c, ' '); });
    return row;
  }

  function stateChip(a) {
    if (a.fault_own) return P.chip('시공자 직접 처리 · 0원', 'bad', '시공한 기사님 잘못이라 직접 다시 간 AS 는 시공비 없이 닫습니다. 운임에는 듭니다.');
    if (a.absent) return P.chip('안 갔음 · 0원', 'org');
    if (a.salaried && a.confirmed) return P.chip('월급 기사님 · 0원', 'teal', 'AS 전담 기사님은 월급을 받아 AS 방문비를 0원으로 닫습니다. 운임에는 듭니다.');
    return a.confirmed ? P.chip('확인함', 'ok') : P.chip('기사님 확인 전', 'warn');
  }

  function billingChips(a) {
    var b = BILLING[a.billing];
    if (!b) return [];
    var money = a.billing === 'paid' && a.customer_amount ? P.chip('고객 금액 ' + P.won(a.customer_amount) + '원', 'info') : null;
    return [P.chip(b[0], b[1], b[2]), money];
  }

  function checkChips(a) {
    return (a.checks || []).map(function (r) { return P.chip(r, a.salaried ? 'vio' : 'warn'); });
  }

  function faultButton(ctx, a) {
    var on = !!a.installer_fault;
    var b = el('button', 's-ipp-addbtn s-ipp-undo', on ? '시공자 직접 처리 풀기' : '시공자 직접 처리');
    b.type = 'button';
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.title = on ? '시공자 직접 처리 표시를 풉니다.' : '시공한 기사님 잘못으로 생긴 AS 라고 표시합니다. 시공한 기사님이 직접 다시 갔으면 0원으로 닫힙니다.';
    b.addEventListener('click', async function () {
      b.disabled = true;
      try {
        var res = await P.request('POST', '/api/orders/' + encodeURIComponent(a.order_id) + '/as/fault', { cycle_id: a.cycle_id, value: !on });
        if (!res || !res.success) throw new Error((res && res.error) || '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.');
        await ctx.reload();
      } catch (err) {
        b.disabled = false;
        if (P.toast) P.toast(ctx, err.message);
      }
    });
    return b;
  }

  /** AS 줄 제품 칸 하나(td). */
  P.asProdCell = function (ctx, a, day) {
    var c = el('td', '');
    add(c, chipRow([P.chip('AS 방문', 'asv'), stateChip(a)].concat(billingChips(a))));
    var checks = checkChips(a);
    if (checks.length) c.appendChild(chipRow(checks));
    if (a.as_content) add(c, el('div', 's-ipp-small s-ipp-ascontent', 'AS 내용 ' + a.as_content));
    if (a.slot_worker) add(c, small('슬롯 담당 ' + a.slot_worker));
    if (P.editedNote) add(c, P.editedNote([{ rec: a.record, what: a.absent ? '안 갔음 확정' : 'AS 확정' }]));   // 확정한 사람 · 시각
    var row = el('div', 's-ipp-pickrow');
    if (a.installer_fault && !a.fault_own) row.appendChild(P.chip('시공자 직접 처리 건', 'bad', '시공한 기사님 잘못으로 생겨 직접 처리하기로 한 AS 건입니다. 다른 기사님이 대신 갔으면 시공비를 드립니다.'));
    if (a.cycle_id && P.canWrite(ctx, day)) row.appendChild(faultButton(ctx, a));
    if (row.childNodes.length) c.appendChild(row);
    return c;
  };
})();
