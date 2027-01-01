/**
 * 정산 대시보드 · 탭 "설치 시공비" — 지사 실측비 고치기 · 실측 더하기 · 운영비용 바꾸기 창(수당-002).
 *
 * P.openMeasure(ctx, 사람, 실측 줄) · P.openMeasureAdd(ctx, 사람) · P.openMonthly(ctx, 사람) — installer-pay-branch.js 가 부른다.
 * 모두 까닭을 꼭 적어야 저장된다. 고치는 창을 연 사이 다른 분이 고쳤으면 서버가 409 로 막고, 화면을 다시 읽는다.
 * 거리를 고칠 때의 금액 미리 보기도 서버에 물어본다(GET /branch/fee-preview). 화면에서는 돈을 셈하지 않는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var MODES = [['km', '거리 고치기'], ['amt', '금액 직접 넣기'], ['off', '이 집은 주지 않기 (0원)']];
  var WAIT_MS = 300;
  var groupSeq = 0;

  function tell(ctx, text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }
  function monthOf(ctx) { return typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month; }

  /** 저장 한 번. 그사이 바뀐 것(409)이면 화면도 다시 읽어 지금 상태를 보인다. */
  async function send(ctx, path, body, done) {
    try {
      await P.request('POST', P.branchUrl(ctx, path), body);
    } catch (err) {
      if (err.status === 409) { try { await ctx.reload(); } catch (again) { tell(ctx, again.message); } }
      throw err;
    }
    tell(ctx, done);
  }

  /** 고르는 단추 묶음 → { node, value(), on(값이 바뀔 때) }. */
  function choices(list, value) {
    var box = el('div', 's-ip-modes'), name = 'foms-settle-ipb-' + (groupSeq += 1);
    box.setAttribute('role', 'radiogroup');
    list.forEach(function (x) {
      var i = el('input');
      i.type = 'radio'; i.name = name; i.value = x[0]; i.checked = x[0] === value;
      box.appendChild(add(el('label', 's-ip-mode'), i, x[1]));
    });
    return { node: box, value: function () { return box.querySelector('input:checked').value; } };
  }

  function reasonField(ph, value) {
    var box = P.textarea(value || '', ph);
    return { box: box, node: P.field('고친 까닭 (꼭 적어 주세요)', box) };
  }
  function needReason(box) { return box && !box.value.trim() ? '까닭을 적어 주세요.' : ''; }

  function readMoney(box, what) {
    var n = P.parseWon(box.value);
    if (n === null || Number.isNaN(n)) throw new Error(what + ' 금액을 0 이상의 숫자로 적어 주세요.');
    return n;
  }
  function readKm(box) {
    var n = P.parseNum(box.value);
    if (n === null || Number.isNaN(n)) throw new Error('거리를 23.4처럼 숫자로 적어 주세요.');
    return n;
  }

  /** 거리 · 금액 · 주지 않기 칸 한 벌. 거리를 적으면 0.3초 뒤에 금액을 물어 보인다. */
  function valueFields(ctx, p, m) {
    var rule = p.branch.rule, timer = 0, seq = 0, out = el('p', 's-ip-hint');
    var pick = choices(rule ? MODES : MODES.slice(1), m.mode || (rule ? 'km' : 'amt'));
    var km = P.input('text', m.km == null ? '' : m.km, '예) 23.4'), amt = P.input('num', m.amount == null ? '' : m.amount, '원');
    km.inputMode = 'decimal';
    out.setAttribute('aria-live', 'polite');
    var kmBox = add(el('div'), P.field('거리 (km)', km), out), amtBox = P.field('금액', amt, '원');
    async function preview() {
      var n = P.parseNum(km.value), mine = (seq += 1);
      if (n === null || Number.isNaN(n)) { out.textContent = ''; return; }
      try {
        var rows = await P.branchFees(ctx, rule, [n]);
        if (mine === seq) out.textContent = '이 거리면 실측비는 ' + won(rows[0].amount) + '원입니다.';
      } catch (err) {
        if (mine === seq) out.textContent = err.message;
      }
    }
    function sync() {
      var mode = pick.value();
      kmBox.hidden = mode !== 'km';
      amtBox.hidden = mode !== 'amt';
    }
    pick.node.addEventListener('change', sync);
    km.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(preview, WAIT_MS); });
    sync();
    if (rule && km.value) preview();
    return {
      nodes: [pick.node, kmBox, amtBox],
      read: function () {
        var mode = pick.value();
        return mode === 'km' ? { mode: mode, km: readKm(km) } : mode === 'amt' ? { mode: mode, amount: readMoney(amt, '실측비') } : { mode: mode };
      },
    };
  }

  function autoText(p, m) {
    if (m.auto_amount != null) return Number(m.auto_km).toFixed(1) + 'km, ' + won(m.auto_amount) + '원';
    if (m.added) return '실측 목록에 없어 직접 더한 집입니다';
    return p.branch.origin_state === 'ok' ? '거리를 재지 못해 비어 있습니다' : '거점 주소가 없어 비어 있습니다';
  }

  /** 실측비 고치기. 고친 줄이면 [자동으로 되돌리기](더한 줄은 [이 줄 지우기])도 둔다. */
  P.openMeasure = function (ctx, p, m) {
    var f, why;
    P.openDialog(ctx, {
      title: '실측비 고치기',
      sub: [{ b: '#' + m.order_id + ' ' + (m.customer_name || ''), t: ' · ' + P.shortDay(m.day) + ' 실측' }, m.address || ''],
      okText: '저장', altText: m.entry_id ? (m.added || m.status === 'moved' ? '이 줄 지우기' : '자동으로 되돌리기') : '',
      check: function () { return needReason(why && why.box); },
      build: function (body) {
        f = valueFields(ctx, p, m);
        why = reasonField('예) 지사와 통화해 확인함', (m.record || {}).reason);
        add(body, add(el('p', 's-ip-hint'), '자동 계산: ', el('b', '', autoText(p, m))),
          m.status === 'moved' ? el('p', 's-ip-hint', '실측일이 바뀐 집은 새 실측일 줄에서 따로 셉니다. 여기서 저장하면 이 날짜로도 드리니, 한 번만 다녀왔으면 [이 줄 지우기]를 눌러 주세요.') : null);
        f.nodes.forEach(function (n) { body.appendChild(n); });
        body.appendChild(why.node);
      },
      onOk: function () {
        return send(ctx, '/measures', Object.assign({ work_date: m.day, order_id: m.order_id, worker_name: p.worker, reason: why.box.value.trim(),
          added: !!m.added || m.status === 'moved', replaces: m.entry_id || null }, f.read()), '실측비를 고쳤습니다.');
      },
      onAlt: function () {
        return send(ctx, '/entries/' + encodeURIComponent(m.entry_id) + '/void', {}, m.added || m.status === 'moved' ? '줄을 지웠습니다.' : '자동으로 계산한 금액으로 되돌렸습니다.');
      },
    });
  };

  /** 실측 더하기 — 담당자 칸이 다르게 적힌 집처럼 목록에 저절로 나오지 않은 집. */
  P.openMeasureAdd = function (ctx, p) {
    var f, why, day, order;
    P.openDialog(ctx, {
      title: '실측 더하기', sub: [{ b: p.worker, t: ' · 목록에 없는 실측을 넣습니다' }], okText: '더하기',
      check: function () { return needReason(why && why.box); },
      build: function (body) {
        var span = P.dayRange ? P.dayRange(monthOf(ctx)) : null;
        day = P.input('date', '');
        if (span) { day.min = span.min; day.max = span.max; }
        order = P.input('num', '', '주문 번호', true);
        order.maxLength = 10;
        f = valueFields(ctx, p, {});
        why = reasonField('예) 주문 담당자가 본사로 되어 있음');
        add(body, P.field('실측한 날', day), P.field('주문 번호', order));
        f.nodes.forEach(function (n) { body.appendChild(n); });
        body.appendChild(why.node);
      },
      onOk: function () {
        var no = order.value.replace(/[\s#]/g, '');
        if (!day.value) throw new Error('실측한 날을 골라 주세요.');
        if (!/^\d+$/.test(no)) throw new Error('주문 번호를 숫자로 적어 주세요.');
        var same = (p.branch.measures || []).some(function (m) { return String(m.order_id) === String(Number(no)) && m.day === day.value; });
        if (same) throw new Error('이미 실측 목록에 있는 집입니다. 그 줄의 금액을 눌러 고쳐 주세요.');
        return send(ctx, '/measures', Object.assign({ work_date: day.value, order_id: Number(no), worker_name: p.worker,
          reason: why.box.value.trim(), added: true }, f.read()), '실측을 더했습니다.');
      },
    });
  };

  function nextMonth(month) {
    var y = Number(month.slice(0, 4)), m = Number(month.slice(5, 7)) + 1;
    return m > 12 ? (y + 1) + '-01' : y + '-' + String(m).padStart(2, '0');
  }
  P.branchMonthText = function (month) { return String(month).slice(0, 4) + '년 ' + Number(String(month).slice(5, 7)) + '월'; };

  /** 운영비용 바꾸기 — 이 달만 · 이 달부터 계속 · 다음 달부터 계속. */
  P.openMonthly = function (ctx, p) {
    var month = monthOf(ctx), fee = p.branch.monthly || {}, next = nextMonth(month), label = P.monthLabel(month), amt, when, why;
    P.openDialog(ctx, {
      title: '운영비용 바꾸기', sub: [{ b: p.worker, t: ' · 지금 ' + label + ' 금액 ' + (fee.amount == null ? '없음' : won(fee.amount) + '원') }],
      okText: '저장', altText: fee.entry_id ? '정한 금액으로 되돌리기' : '',
      check: function () { return needReason(why && why.box); },
      build: function (body) {
        amt = P.input('num', fee.amount == null ? '' : fee.amount, '원');
        when = choices([['this', label + ' 한 달만'], ['from_this', label + '부터 계속'], ['from_next', '다음 달(' + P.branchMonthText(next) + ')부터 계속']], 'this');
        why = reasonField('예) 새해부터 운영비용을 올리기로 함');
        add(body, P.field('새 금액', amt, '원'), P.field('언제 바꿀까요?', when.node), why.node);
      },
      onOk: function () {
        var scope = when.value();
        return send(ctx, '/monthly', { month: month, worker_name: p.worker, amount: readMoney(amt, '운영비용'), scope: scope,
          reason: why.box.value.trim(), replaces: fee.entry_id || null },
        scope === 'from_next' ? P.branchMonthText(next) + '부터 새 금액을 씁니다. ' + label + '은 그대로입니다.' : '운영비용을 바꿨습니다. 마감한 달은 그대로입니다.');
      },
      onAlt: function () { return send(ctx, '/entries/' + encodeURIComponent(fee.entry_id) + '/void', {}, '정한 금액으로 되돌렸습니다.'); },
    });
  };

  /** 확인 필요 카드에서 그 지사의 내역 창으로 간다. */
  P.openBranchPerson = function (ctx, worker) {
    var hit = ((ctx.state.data || {}).people || []).filter(function (p) { return p.worker === worker; })[0];
    if (!hit) return;
    P.hideIssues(ctx);
    P.openPanel(ctx, hit.worker_key);
  };

  P.branchEdit = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
