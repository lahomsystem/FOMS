/**
 * 정산 대시보드 · 탭 "설치 시공비" — 재시공 재방문 줄(설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §정산,
 * 시안 remake-mock/project/InstallerPay.dc.html [바뀐 뒤] 178-221줄).
 *
 * 재방문은 '확인 필요'로 빼지 않고 기사님 내역 목록에 날짜 순서대로 '재시공' 줄로 들어간다.
 * 서버가 days[].remake_lines[](order_id · cycle_id · amount · decided · items · refs · reason · first_day · first_workers
 * · payer · 고객 칸)를 준다. 시공자가 여럿이면 금액은 payer(첫 시공자) 줄에서만 정하고, 나머지 줄은 안내 글만 보인다. 정하기 전 줄은 합계에 들지 않고(서버 셈), 금액 칸 + [정하기]로 그 자리에서 금액을 정한다.
 * 처음 시공 줄은 금액 · 시공자를 그대로 두고 "MM/DD 재시공 · …" 칩과 "처음 시공비 그대로" 작은 글만 단다.
 *
 * 그리는 자리(줄 수 래칫 때문에 다른 파일은 갈고리 한 줄씩만 둔다):
 *  - installer-pay-detail-cells.js dayRows → P.withRemake · P.remakeProd · workCell → P.remakeMoney · P.remakeKeep
 *  - P.pickMarks · P.panelState · P.decoratePerson 를 감싼다(그래서 이 파일은 rows.js 다음, table.js 앞에 싣는다).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var URL_SET = '/api/installer-pay/remake-line';

  function small(text) { return el('span', 's-ipp-small', text); }

  function remakeLines(p) {
    var out = [];
    (p.days || []).forEach(function (d) { (d.remake_lines || []).forEach(function (r) { out.push(r); }); });
    return out;
  }

  /** 남의 함수를 감싼다 — 조각을 다시 실행해도(화면 바꿈) 두 겹으로 감싸지 않게 원래 함수를 기억해 둔다. */
  function wrap(name, make) {
    var cur = P[name], base = cur && cur._rmkBase ? cur._rmkBase : cur;
    var fn = make(typeof base === 'function' ? base : null);
    fn._rmkBase = base;
    P[name] = fn;
  }

  /** 시안의 노란 테 칩(.chg) — 지금 화면과 달라진 곳 표시. */
  function chg(text) {
    var c = P.chip(text, 'remake');
    c.classList.add('s-ipp-chg');
    return c;
  }

  function itemsText(r) { return (r.items || []).filter(Boolean).join(', '); }

  /** 시공자가 여럿인 건에서 금액이 다른 사람(첫 시공자) 줄에 실리는 줄인가 — 이 줄엔 금액 칸 · [정하기]가 없다. */
  function paidElsewhere(r) { return !!(r.payer && r.payer !== r.worker); }

  /** 그날 줄 목록 끝에 재시공 줄을 붙인다(완료 표시는 달지 않는다 — 시안 215줄). */
  P.withRemake = function (d, rows) {
    return rows.concat((d.remake_lines || []).map(function (x) {
      var total = x.decided && !paidElsewhere(x) ? x.amount : null;
      return { kind: 'remake', l: Object.assign({}, x, { done: false, total: total }) };
    }));
  };

  /** 제품 칸 — [재시공] [금액 정하기 전 / 금액 정함] · 고친 장 · 처음 시공 · 까닭. */
  P.remakeProd = function (ctx, l) {
    var c = el('td');
    var row = el('div', 's-ipp-chiprow');
    add(row, P.chip('재시공', 'remake'));
    if (!paidElsewhere(l)) add(row, ' ', l.decided ? P.chip('금액 정함', 'ok') : P.chip('금액 정하기 전', 'warn'));
    add(c, row);
    if (!l.decided && !paidElsewhere(l)) c.setAttribute('data-remake-open', '1');
    var what = itemsText(l);
    add(c, el('div', 's-ipp-rmk-what', (what ? what + ' 장만' : '장') + ' 다시 만듦'));
    var first = [l.first_day ? '처음 시공 ' + P.shortDay(l.first_day) : '', (l.first_workers || []).join(', ')].filter(Boolean);
    if (first.length) add(c, small(first.join(' · ')));
    if (l.reason) add(c, el('span', 's-ipp-small s-ipp-rmk-why', '까닭 ' + l.reason));
    return c;
  };

  async function decide(ctx, l, input, btn) {
    var amount = P.numValue(input);   // 쉼표를 뺀 정수
    if (amount === null) { input.focus(); P.toast(ctx, '금액을 넣어 주세요'); return; }
    btn.disabled = true;
    try {
      await P.request('POST', URL_SET, { order_id: l.order_id, cycle_id: l.cycle_id, amount: amount });
      P.toast(ctx, '재시공 금액을 정했습니다');
      if (typeof ctx.reload === 'function') await ctx.reload();
    } catch (e) {
      P.toast(ctx, (e && e.message) || '금액을 정하지 못했습니다');
      btn.disabled = false;
    }
  }

  /** 시공비 칸 — 금액 칸 + [정하기]. 마감한 달 · 쓰기 권한 없음이면 글만. */
  P.remakeMoney = function (ctx, p, d, l) {
    var box = el('div', 's-ipp-rmk');
    if (paidElsewhere(l)) return add(box, small('금액은 ' + l.payer + ' 님 줄에서 정합니다'));
    if (!P.canWrite(ctx, d.day)) {
      add(box, el('b', '', l.decided ? P.won(l.amount) : '—'));
      return box;
    }
    var line = el('div', 's-ipp-rmk-in'), input = el('input');
    input.type = 'text';
    input.inputMode = 'numeric';
    input.placeholder = '금액';
    input.setAttribute('aria-label', '재시공 방문 시공비');
    if (l.decided) input.value = String(l.amount || 0);
    P.numBind(input);   // 금액 칸 — 치는 동안 1000 단위 쉼표
    add(line, input, el('span', '', '원'));
    var btn = el('button', 's-ipp-rmk-btn', '정하기');
    btn.type = 'button';
    btn.addEventListener('click', function () { decide(ctx, l, input, btn); });
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') decide(ctx, l, input, btn); });
    add(box, line, add(el('div', 's-ipp-rmk-act'), btn),
      small(l.decided ? '정한 금액을 합계에 넣었습니다' : '정하기 전에는 합계에 넣지 않습니다'));
    return box;
  };

  /** 이 사람 재시공 줄 가운데 이 처음 시공 줄(같은 주문 · 고친 장)에 닿는 것. */
  function hitsFor(p, day, l) {
    return remakeLines(p).filter(function (r) {
      if (r.order_id !== l.order_id || String(r.day) <= String(day)) return false;
      var refs = r.refs || [];
      return !refs.length || refs.indexOf(l.item_ref) >= 0;
    });
  }

  /** 재방문 날이 아직 없는 접수 건 가운데 이 처음 시공 줄(같은 주문 · 고친 장)에 닿는 것(서버가 줄마다 ``remake_open`` 을 실어 준다). */
  function openFor(l) {
    return (l.remake_open || []).filter(function (r) {
      var refs = r.refs || [];
      return !refs.length || refs.indexOf(l.item_ref) >= 0;
    });
  }

  function partName(r, l) {
    var names = (r.items || []).map(function (n) {
      var s = String(n || '');
      var rest = l.item_name && s.indexOf(l.item_name) === 0 ? s.slice(l.item_name.length).trim() : s;
      return rest || s;
    }).filter(Boolean);
    return names.length ? names.join(', ') + ' 장만' : '이 장만';
  }

  wrap('pickMarks', function (base) {
    return function (ctx, p, day, l) {
      var marks = base ? base(ctx, p, day, l) : [];
      var hits = hitsFor(p, day, l), opens = openFor(l);
      if (!hits.length && !opens.length) return marks;
      var row = el('div', 's-ipp-chiprow');
      hits.forEach(function (r) { add(row, chg(P.shortDay(r.day) + ' 재시공 · ' + partName(r, l)), ' '); });
      opens.forEach(function (r) { add(row, chg('재시공 접수 · ' + partName(r, l)), ' '); });
      return [row].concat(marks);
    };
  });

  /** 처음 시공 줄 시공비 밑 "처음 시공비 그대로". */
  P.remakeKeep = function (cell, p, day, l) {
    if (hitsFor(p, day, l).length || openFor(l).length) add(cell, small('처음 시공비 그대로'));
  };

  /** 첫 "금액 정하기 전" 재시공 줄로 스크롤. */
  function scrollToOpen(ctx) {
    var cell = ctx.els.panel.querySelector('[data-remake-open]');
    var row = cell && cell.closest('tr');
    if (row) row.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }

  wrap('panelState', function (base) {
    return function (ctx, p) {
      var out = base ? base(ctx, p) : [];
      var open = remakeLines(p).filter(function (r) { return !r.decided && !paidElsewhere(r); }).length;
      if (!open) return out;
      var jump = chg('재시공 금액 정하기 ' + open + '건');
      jump.setAttribute('role', 'button');
      jump.tabIndex = 0;
      jump.addEventListener('click', function () { scrollToOpen(ctx); });
      jump.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); scrollToOpen(ctx); } });
      return out.concat([jump]);
    };
  });

  wrap('decoratePerson', function (base) {
    return function (ctx, p, tr, nameTd) {
      if (base) base(ctx, p, tr, nameTd);
      var n = remakeLines(p).length;
      if (n) add(nameTd, ' ', chg('재시공 ' + n + '건'));
    };
  });

  P.detailRemake = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
