/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면의 '지사 실측비 · 운영비용' 상자(수당-002).
 *
 * 지사마다 카드 하나: 거점 주소 · 실측비 요금(네 칸) · 월 운영비용(언제부터 얼마) · 바로 계산해 보기. [저장]을 눌러야 저장된다.
 * 요금과 거점은 '적용 시작 달'을 그대로 두면 지금 기준을 고치고, 다른 달로 바꾸면 그 달부터 쓰는 기준이 따로 생긴다(단가표와 같은 방식).
 * 칸에는 보고 있는 달에 쓰는 기준을 채운다. 새로 정할 때의 시작 달은 이번 달이다.
 * 주소를 고치면 좌표를 비워 보낸다. 서버가 저장할 때 새 주소의 위치를 찾는다.
 * 금액 계산은 서버가 한다(GET /branch/fee-preview). 이 파일은 상자를 만들고(P.buildBranchBox) 값을 모으기만 한다(P.collectBranches).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;
  var S = function () { return P.ipSet; };

  var RULE = [['free_km', '이 거리 미만은 기본 금액만', 'km'], ['base', '기본 금액', '원'], ['step_km', '그다음 몇 km마다 더할지', 'km'],
    ['step_pay', '한 번에 더하는 금액', '원']];
  var WAIT_MS = 300;

  function copy(value) { return JSON.parse(JSON.stringify(value || [])); }
  function byFrom(a, b) { return a.from < b.from ? 1 : a.from > b.from ? -1 : 0; }
  function monthText(m) { return m.slice(0, 4) + '년 ' + Number(m.slice(5, 7)) + '월'; }
  function thisMonth() { var d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); }
  /** 칸이 아닌 곳을 바꿨을 때도 '저장하지 않은 내용' 표시가 켜지게 한다. */
  function touched(node) { node.dispatchEvent(new Event('change', { bubbles: true })); }

  function monthInput(value, label) {
    var i = P.input('month', value);
    i.classList.add('s-ip-set-in', 's-ipb-month');
    i.setAttribute('aria-label', label);
    return i;
  }

  /* ═══════════════ 실측비 요금 ═══════════════ */

  /** 칸 네 개 → { free_km, base, step_km, step_pay }. 빈칸은 null, 숫자가 아니면 NaN. */
  function readRule(card) {
    var out = {};
    RULE.forEach(function (r) { out[r[0]] = P.parseWon(card.querySelector('[data-ipb-rule="' + r[0] + '"]').value); });
    return out;
  }
  function isFull(rule) {
    return RULE.every(function (r) { return rule[r[0]] !== null && !Number.isNaN(rule[r[0]]); }) && rule.step_km >= 1;
  }

  function ruleHelp(rule) {
    if (!isFull(rule)) return '네 칸을 모두 채우면 셈하는 방법과 예가 나옵니다.';
    return rule.step_km + 'km를 다 채워야 한 번 더합니다. ' + (rule.free_km + rule.step_km - 1) + 'km까지는 기본 금액이고, ' + (rule.free_km + rule.step_km)
      + 'km부터 ' + won(rule.step_pay) + '원이 더해집니다. 1km가 안 되는 거리는 버립니다.';
  }
  /** 예로 보일 거리 — 금액이 바뀌는 자리의 앞뒤. */
  function samples(rule) {
    var a = rule.free_km, s = rule.step_km;
    return [a - 1, a, a + s - 1, a + s, a + 2 * s - 1, a + 2 * s].filter(function (km, i, all) { return km >= 0 && km <= 2000 && all.indexOf(km) === i; });
  }

  async function preview(ctx, card) {
    var rule = readRule(card), out = card.querySelector('[data-ipb-out]'), grid = card.querySelector('[data-ipb-samples]');
    var raw = P.parseNum(card.querySelector('[data-ipb-km]').value), mine = card.ipbSeq = (card.ipbSeq || 0) + 1;
    card.querySelector('[data-ipb-help]').textContent = ruleHelp(rule);
    out.textContent = '';
    if (!isFull(rule)) { grid.textContent = ''; return; }
    var own = raw !== null && !Number.isNaN(raw), kms = (own ? [raw] : []).concat(samples(rule));
    try {
      var rows = await P.branchFees(ctx, rule, kms);
      if (mine !== card.ipbSeq) return;   // 그사이 다시 물었다. 늦게 온 답은 버린다
      if (own) add(out, Math.floor(Number(raw)) + 'km로 보고 ', el('b', 's-ip-set-big', won(rows[0].amount) + '원'));
      grid.textContent = '';
      rows.slice(own ? 1 : 0).forEach(function (r) { grid.appendChild(add(el('div', 's-ipb-sample'), el('span', '', r.km + 'km'), el('b', '', won(r.amount)))); });
    } catch (err) {
      if (mine === card.ipbSeq) { out.textContent = err.message; grid.textContent = ''; }
    }
  }

  function ruleTable(rule) {
    var s = S(), t = el('table', 's-ip-set-tbl'), tb = el('tbody');
    RULE.forEach(function (r) {
      var i = s.inp('num', rule[r[0]], null, r[1]);
      i.setAttribute('data-ipb-rule', r[0]);
      tb.appendChild(add(el('tr'), s.td('', r[1]), s.td('num', i, ' ' + r[2])));
    });
    return add(t, tb);
  }

  /** 보고 있는 달에 쓰는 기준. 그 달에 쓰는 것이 없으면 가장 먼저 시작하는 것. */
  function ruleOf(rows, month) { return rows.filter(function (r) { return r.from <= month; })[0] || rows[rows.length - 1] || null; }

  /** 다른 달 기준 — 지금 고치는 것 말고 다른 달부터 쓰는 기준이 있을 때만. 잘못 넣은 달은 지운다. */
  function otherRules(card) {
    var rest = card.ipbRules.filter(function (r) { return r !== card.ipbLatest; });
    if (!rest.length) return null;
    var list = el('ul', 's-ip-set-notes'), box = el('details', 's-ip-region');
    rest.forEach(function (r) {
      var li = el('li'), del = S().btn('지우기', null, 'sm', true);
      del.setAttribute('aria-label', monthText(r.from) + '부터 쓰는 기준 지우기');
      del.addEventListener('click', function () {
        card.ipbRules = card.ipbRules.filter(function (x) { return x !== r; });
        li.remove();
        if (!list.children.length) box.remove();
      });
      list.appendChild(add(li, monthText(r.from) + '부터: ' + ((r.origin || {}).address || '거점 주소 없음') + ' · ' + r.free_km + 'km 미만 ' + won(r.base) + '원 · '
        + r.step_km + 'km마다 ' + won(r.step_pay) + '원 ', del));
    });
    return add(box, el('summary', '', '다른 달 기준'), list);
  }

  function measurePart(card, latest, month) {
    var s = S(), rule = latest || {}, origin = rule.origin || {}, part = el('div', 's-ipb-col');
    var from = monthInput(rule.from || month, '요금 적용 시작 달'), addr = s.inp('text', origin.address, 'data-ipb-addr', '거점 주소', '예) ○○시 ○○로 12');
    from.setAttribute('data-ipb-from', '1');
    addr.id = 'foms-settle-ipb-addr-' + (card.ipbNo = P.ipbNo = (P.ipbNo || 0) + 1);
    var lab = el('label', '', '거점 주소'), empty = el('p', 's-ipp-notice s-ipb-need', '거점 주소가 비어 있습니다. 주소를 넣고 저장하면 그때부터 실측비가 자동으로 계산됩니다.');
    lab.htmlFor = addr.id;
    empty.hidden = !!origin.address;
    addr.addEventListener('input', function () { empty.hidden = !!addr.value.trim(); });
    var help = el('p', 's-ip-set-help');
    help.setAttribute('data-ipb-help', '1');
    return add(part, el('h4', '', '거점과 실측비 요금'), add(el('div', 's-ip-set-field'), lab, addr), empty,
      el('p', 's-ip-set-help', '거점에서 손님 집까지 자동차로 가는 거리(편도)를 셉니다. 실측한 날마다 집 한 곳에 한 번씩 드리고, 하루에 여러 집을 가도 집마다 드립니다.'),
      ruleTable(rule), help, add(el('label', 's-ipb-from'), el('b', '', '적용 시작 달 '), from),
      el('p', 's-ip-set-help', '달을 그대로 두면 지금 기준을 고치고, 다른 달로 바꾸면 그 달부터 쓰는 기준이 따로 생깁니다. 마감한 달은 바뀌지 않습니다.'),
      otherRules(card));
  }

  function calcPart() {
    var box = el('div', 's-ip-set-calc'), km = P.input('text', '', '예) 96.3'), out = el('span', 's-ipb-out'), grid = el('div', 's-ipb-samples');
    box.setAttribute('data-ip-calc', '1');
    km.classList.add('s-ip-set-in', 's-ip-set-km');
    km.inputMode = 'decimal';
    km.setAttribute('data-ipb-km', '1');
    km.setAttribute('aria-label', '계산해 볼 거리');
    out.setAttribute('data-ipb-out', '1');
    out.setAttribute('aria-live', 'polite');
    grid.setAttribute('data-ipb-samples', '1');
    return add(box, el('h4', '', '바로 계산해 보기'), add(el('div', 's-ip-set-cr'), km, ' km', out), grid);
  }

  /* ═══════════════ 월 운영비용 ═══════════════ */

  function paintFees(card) {
    var s = S(), body = card.querySelector('[data-ipb-fees]'), now = thisMonth(), marked = false;
    body.textContent = '';
    card.ipbFees.sort(byFrom).forEach(function (f) {
      var live = !marked && f.from <= now, del = s.btn('지우기', null, 'sm', true);
      if (live) marked = true;
      del.setAttribute('aria-label', monthText(f.from) + '부터 쓰는 운영비용 지우기');
      del.addEventListener('click', function () { card.ipbFees = card.ipbFees.filter(function (x) { return x !== f; }); paintFees(card); });
      body.appendChild(add(el('tr'), s.td('', monthText(f.from) + '부터 ', live ? P.chip('지금 금액', 'ok') : null, f.reason ? el('span', 's-ipb-why', f.reason) : null),
        s.td('num', el('b', '', won(f.amount) + '원')), s.td('num', del)));
    });
    if (!card.ipbFees.length) {
      var none = el('td', 's-ip-set-muted', '아직 정하지 않았습니다.');
      none.colSpan = 3;
      body.appendChild(add(el('tr'), none));
    }
  }

  function openFee(ctx, card, name, month) {
    var from, amt, why, latest = card.ipbFees.slice().sort(byFrom)[0];
    P.openDialog(ctx, {
      title: '운영비용 바꾸기', sub: [{ b: name, t: latest ? ' · 지금 정한 금액 ' + won(latest.amount) + '원' : '' }], okText: '넣기',
      check: function () { return why && !why.value.trim() ? '까닭을 적어 주세요.' : ''; },
      build: function (body) {
        from = monthInput(month, '언제부터');
        amt = P.input('num', latest ? latest.amount : '', '원');
        why = P.textarea('', '예) 새해부터 운영비용을 올리기로 함');
        add(body, P.field('언제부터', from), P.field('한 달 금액', amt, '원'), P.field('바꾼 까닭 (꼭 적어 주세요)', why),
          P.fieldHelp('설정을 저장해야 바뀝니다. 한 달만 다르게 드리려면 정산서의 운영비용 금액을 눌러 주세요.'));
      },
      onOk: async function () {
        var amount = P.parseWon(amt.value);
        if (!P.monthOk(from.value)) throw new Error('언제부터 쓸지 달을 골라 주세요.');
        if (amount === null || Number.isNaN(amount)) throw new Error('한 달 금액을 0 이상의 숫자로 적어 주세요.');
        card.ipbFees = card.ipbFees.filter(function (f) { return f.from !== from.value; }).concat([{ from: from.value, amount: amount, reason: why.value.trim() }]);
        paintFees(card);
        touched(card);
      },
    });
  }

  function feePart(ctx, card, name, month) {
    var s = S(), t = s.table(['언제부터', '#한 달 금액', ''], 'data-ipb-fees'), go = s.btn('운영비용 바꾸기', 'data-ipb-fee-open');
    go.addEventListener('click', function () { openFee(ctx, card, name, month); });
    return add(el('div', 's-ipb-col'), el('h4', '', '월 운영비용'), el('p', 's-ip-set-help', '달마다 한 번 정산서에 들어갑니다. 부가세 별도입니다.'), t.table, s.acts(go), calcPart());
  }

  /* ═══════════════ 카드 · 상자 ═══════════════ */

  function buildCard(ctx, name, branch, box) {
    var s = S(), card = el('section', 's-ipb-card'), month = thisMonth(), timer = 0;
    card.setAttribute('data-ip-branch', name);
    card.ipbRules = copy(branch.measure).sort(byFrom);
    card.ipbFees = copy(branch.monthly_fee);
    card.ipbLatest = ruleOf(card.ipbRules, ctx.state.month || month);
    var drop = s.btn('지사에서 빼기', null, 'sm', true);
    drop.addEventListener('click', function () { card.remove(); fillPick(box); });
    add(card, add(el('div', 's-ipb-cardhead'), el('h4', '', name), drop),
      add(el('div', 's-ipb-cols'), measurePart(card, card.ipbLatest, month), feePart(ctx, card, name, month)));
    paintFees(card);
    card.addEventListener('input', function (e) {
      if (!e.target.closest('[data-ipb-rule], [data-ipb-km]')) return;
      clearTimeout(timer);
      timer = setTimeout(function () { preview(ctx, card); }, WAIT_MS);
    });
    preview(ctx, card);
    return card;
  }

  /** 지사로 더할 수 있는 이름만 고르는 칸에 남긴다. */
  function fillPick(box) {
    var pick = box.querySelector('[data-ipb-pick]'), used = {};
    box.querySelectorAll('[data-ip-branch]').forEach(function (c) { used[c.getAttribute('data-ip-branch')] = 1; });
    pick.textContent = '';
    [''].concat(box.ipbNames.filter(function (n) { return !used[n]; })).forEach(function (n) {
      var o = el('option', '', n || '지사로 더할 이름 고르기');
      o.value = n;
      pick.appendChild(o);
    });
  }

  P.buildBranchBox = function (ctx, settings, names) {
    var s = S(), box = s.box('지사 실측비 · 운영비용', '여기에 더한 지사만 실측비와 운영비용을 계산합니다. 다른 기사님 시공비는 그대로입니다. 실측비는 주문의 담당자가 이 지사인 집에 붙습니다.', 's-ip-set-box--wide');
    var workers = settings.workers || [], list = el('div', 's-ipb-cards'), pick = el('select', 's-ip-set-acct'), more = s.btn('+ 지사 더하기', 'data-ipb-add', '', true);
    box.setAttribute('data-ipb-box', '1');
    box.ipbNames = workers.map(function (w) { return w.name; }).concat((names || []).filter(function (n) { return !workers.some(function (w) { return w.name === n; }); }));
    pick.setAttribute('data-ipb-pick', '1');
    pick.setAttribute('aria-label', '지사로 더할 이름');
    workers.forEach(function (w) { if (w.branch) list.appendChild(buildCard(ctx, w.name, w.branch, box)); });
    more.addEventListener('click', function () {
      if (!pick.value) { pick.focus(); return; }
      var card = buildCard(ctx, pick.value, {}, box);
      list.appendChild(card);
      fillPick(box);
      card.querySelector('[data-ipb-addr]').focus();
    });
    add(box, list, add(el('div', 's-ip-set-acts'), pick, more, s.btn('저장', 'data-ip-save', 'pri')));
    fillPick(box);
    var who = ctx.state.branchFocus;
    ctx.state.branchFocus = null;
    if (who) setTimeout(function () { focusCard(box, who); }, 0);   // 상자가 화면에 붙은 다음에
    return box;
  };

  function focusCard(box, who) {
    var card = [].slice.call(box.querySelectorAll('[data-ip-branch]')).filter(function (c) { return c.getAttribute('data-ip-branch') === who; })[0];
    if (!card) return;
    card.scrollIntoView({ block: 'start' });
    card.querySelector('[data-ipb-addr]').focus({ preventScroll: true });
  }
  /** 설정 화면을 열고 그 지사 카드의 거점 주소 칸으로 데려간다(정산서의 [거점 주소 넣기] · 확인 필요 카드). */
  P.openBranchSettings = function (ctx, worker) { ctx.state.branchFocus = worker; P.openSettings(ctx); };

  /* ═══════════════ 모으기 ═══════════════ */

  function collectMeasure(card, name) {
    var rule = readRule(card), latest = card.ipbLatest, address = card.querySelector('[data-ipb-addr]').value.trim();
    var from = card.querySelector('[data-ipb-from]').value, blank = RULE.every(function (r) { return rule[r[0]] === null; });
    if (blank && !address && !latest) return card.ipbRules;   // 운영비용만 쓰는 지사
    RULE.forEach(function (r) {
      if (rule[r[0]] === null || Number.isNaN(rule[r[0]])) throw new Error("'" + name + "' 실측비 요금의 '" + r[1] + "' 칸에 숫자를 적어 주세요.");
    });
    if (!P.monthOk(from)) throw new Error("'" + name + "' 실측비 요금의 적용 시작 달을 골라 주세요.");
    var old = (latest && latest.origin) || {}, same = address === String(old.address || '');
    var row = Object.assign({ from: from, origin: { address: address, lat: same && old.lat != null ? old.lat : null, lng: same && old.lng != null ? old.lng : null } }, rule);
    return card.ipbRules.filter(function (r) { return r.from !== from; }).concat([row]);
  }

  /** 상자의 카드들 → { 이름: branch }. 상자가 없으면 null(부르는 쪽이 저장된 값을 그대로 다시 보낸다). */
  P.collectBranches = function (body) {
    var box = body.querySelector('[data-ipb-box]'), out = {};
    if (!box) return null;
    box.querySelectorAll('[data-ip-branch]').forEach(function (card) {
      var name = card.getAttribute('data-ip-branch'), measure = collectMeasure(card, name);
      if (!measure.length && !card.ipbFees.length) throw new Error("'" + name + "' 지사의 실측비 요금이나 운영비용을 넣어 주세요. 쓰지 않으려면 [지사에서 빼기]를 눌러 주세요.");
      out[name] = { measure: measure, monthly_fee: card.ipbFees };
    });
    return out;
  };

  P.settingsBranch = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
