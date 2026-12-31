/**
 * 정산 대시보드 · 탭 "설치 시공비" — 위 숫자 칸 넷(시안 959~967줄).
 *
 * 지급할 합계 · 시공비 · 운임비 · 확인 필요. 숫자는 서버 값만 쓴다.
 * - 모두 보일 때는 서버 `summary` 를 그대로, 시공자를 고르거나 시공 끝으로 사람이 줄면 그 사람들의 서버 값을 더하기만 한다.
 * - 연 보기는 확인 필요가 없다(사장님 답 1) — 칸은 남기되 '—' 로 두고 누를 수 없게 한다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  function num(v) { var n = Number(v); return isFinite(n) ? n : 0; }

  function kpi(label, value, unit, sub, cls, tag) {
    var k = el(tag || 'div', 's-ip-kpi' + (cls ? ' ' + cls : ''));
    if (tag === 'button') k.type = 'button';
    var v = el('div', 's-ip-kpi-v', value);
    if (unit) add(v, el('small', '', unit));
    add(k, el('div', 's-ip-kpi-k', label), v, el('div', 's-ip-kpi-s', sub));
    return k;
  }

  function sumPeople(list, keys) {
    var s = { people: list.length, checks: 0 };
    keys.forEach(function (k) { s[k] = 0; });
    list.forEach(function (p) {
      keys.forEach(function (k) { s[k] += num(p[k]); });
      s.checks += (p.checks || []).length;
    });
    return s;
  }

  /** 시안 963 그대로 — 지급할 합계 아래는 설명 한 줄뿐이다(실지급액 합계 · 시공자 수 줄은 두지 않는다). */
  function mainKpi(s, scope) {
    return kpi('지급할 합계', won(s.total), '원', '부가세 별도 · 시공비 + 운임 + 추가' + scope, 's-ip-kpi--main');
  }

  function issuesKpi(count, off) {
    var sub = off ? '연 보기에서는 확인하지 않습니다'
      : (count ? '고치기 전에는 합계에 넣지 않습니다 · 눌러서 보기' : '모두 고쳤습니다');
    var b = kpi('확인 필요', off ? '—' : won(count), off ? '' : '건', sub, 's-ip-kpi--alert', 'button');
    b.setAttribute('data-settlement-ip-checks', '1');
    b.disabled = !!off;
    return b;
  }

  function monthSummary(ctx) {
    var st = ctx.state, data = st.data || {};
    if (!st.picked && !P.ipPartial(ctx) && data.summary) return data.summary;
    var keys = ['total', 'pay', 'construction', 'freight', 'extras', 'adjustment'];
    var s = sumPeople(P.pickedPeople(ctx, data.people).map(function (p) {   // 일 · 시공 끝이면 보이는 날 금액만
      return Object.assign({ checks: p.checks }, P.ipMoney(ctx, p));
    }), keys);
    if (P.ipPartial(ctx)) s.pay = null;
    if (!st.picked && data.summary) s.checks = num(data.summary.checks);   // 사람을 고르지 않았으면 달 전체 건수
    return s;
  }

  function yearSummary(ctx) {
    var yd = (ctx.year && ctx.year.data) || {};
    if (!ctx.state.picked && yd.summary) {
      var s = Object.assign({}, yd.summary);
      s.people = (yd.people || []).length;
      return s;
    }
    var list = P.pickedPeople(ctx, (yd.people || []).map(function (p) { return Object.assign({ worker: p.name }, p); }));
    return sumPeople(list, ['total', 'net', 'construction', 'freight', 'extras', 'adjustment']);
  }

  P.renderKpis = function (ctx) {
    var box = ctx.els.kpis, year = ctx.state.mode === 'year';
    if (!box) return;
    var s = year ? yearSummary(ctx) : monthSummary(ctx);
    var scope = ctx.state.picked ? ' · 고른 시공자' : '';
    box.textContent = '';
    var extras = num(s.extras), branch = !year && !P.ipPartial(ctx) && P.branchKpiText ? P.branchKpiText(P.pickedPeople(ctx, (ctx.state.data || {}).people)) : '';
    add(box, mainKpi(s, scope),
      kpi('시공비', won(s.construction), '원', (branch ? branch + ' · ' : '') + '추가 ' + won(extras) + '원은 따로 셉니다'),
      kpi('운임비', won(s.freight), '원', '기사님 하루 한 번'),
      issuesKpi(num(s.checks), year));
  };

  P.kpis = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
