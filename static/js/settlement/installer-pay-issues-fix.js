/**
 * 정산 대시보드 · 탭 "설치 시공비" — 확인 필요 카드의 오른쪽 칸(그 자리에서 고치기, 시안 1188~1195줄).
 *
 *   분류를 못 찾음      [분류 정하기] — 규칙(PUT /settings) 또는 이 한 건만(POST /entries CATEGORY) · issues-fix2.js
 *   시공자 없음         [시공자 정하기] → POST /entries WORKER · issues-fix2.js
 *   거리를 못 잼        [다시 재기] → POST /distances/refresh(그 자리에서 바로 잼 · 못 재면 밤에) · [km 직접 넣기] → POST /distances/manual
 *   설정에 없는 이름    [이름 바꾸기] → PUT /settings 고른 기사님의 옛 이름 칸에 더함
 *   AS 금액 · 기사님    [금액 정하기] · [안 갔음] → POST /entries AS_VISIT
 *   자수 0              [자수 넣기] → POST /entries OVERRIDE(단가 · 자수)
 *   시공자 없음 · 자수 0 둘째 단추 [시공비 없음 확정] → POST /entries DISMISS
 * 돈 셈은 서버가 한다. 고치면 done(글, 남김, 창이_다시_읽음) 을 부른다 — 카드가 초록으로 바뀌고 달 화면을 다시 읽는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  function btn(text, primary, handler) {
    var b = el('button', 's-ops-btn s-ipi-btn' + (primary === 'sm' ? ' s-ipi-btn--sm' : primary ? ' s-ipi-btn--pri' : ''), text);
    b.type = 'button';
    b.addEventListener('click', handler);
    return b;
  }
  function pick(label, first, options) {
    var s = el('select', 's-ipi-in');
    s.setAttribute('aria-label', label);
    [{ value: '', text: first }].concat(options).forEach(function (x) { var o = el('option', '', x.text); o.value = x.value; s.appendChild(o); });
    return s;
  }
  function box(label, ph, mode) {
    var i = el('input', 's-ipi-in');
    i.type = 'text'; i.inputMode = mode || 'text'; i.placeholder = ph;
    i.setAttribute('aria-label', label);
    if (mode === 'numeric' && P.numBind) P.numBind(i);   // 금액 칸 — 치는 동안 1000 단위 쉼표
    return i;
  }
  function row() { var r = el('div', 's-ipi-fix'); for (var i = 0; i < arguments.length; i += 1) if (arguments[i]) r.appendChild(arguments[i]); return r; }
  function say(side, text) {
    var m = side.querySelector('.s-ipi-msg');
    if (!m) { m = el('p', 's-ipi-msg'); m.setAttribute('role', 'alert'); side.appendChild(m); }
    m.textContent = text || ''; m.hidden = !text;
  }
  /** 칸 안 단추를 잠그고 fn 을 한 번 돌린다. 틀리면 한글 안내를 카드 안에 보인다. */
  async function run(side, fn) {
    if (side.dataset.busy) return;
    var bs = side.querySelectorAll('button');
    side.dataset.busy = '1'; bs.forEach(function (b) { b.disabled = true; });
    say(side, '');
    try { await fn(); } catch (err) { say(side, err.message); } finally {
      delete side.dataset.busy; bs.forEach(function (b) { b.disabled = false; });
    }
  }

  /* ── 설정(분류 · 단가 · AS 항목 · 기사님 이름) ── */
  P.ipSettings = async function (ctx, fresh) {
    if (!fresh && ctx.state.ipSet) return ctx.state.ipSet;
    var res = await P.request('GET', ctx.urls.settings), d = res.data || {};
    ctx.state.ipSet = { version: d.version, settings: d.settings || {} };
    return ctx.state.ipSet;
  };
  /** 늘 새로 읽은 설정에 change 를 덮어 저장한다(낡은 화면으로 남의 저장을 덮지 않게 — 그사이 저장이 있으면 서버가 409). */
  async function saveSettings(ctx, change) {
    var cur = await P.ipSettings(ctx, true), next = JSON.parse(JSON.stringify(cur.settings));
    change(next);
    var res = await P.request('PUT', ctx.urls.settings, { base_version: cur.version, settings: next });
    ctx.state.ipSet = { version: res.data.version, settings: res.data.settings || next };
  }
  function settings(ctx) { return (ctx.state.ipSet || {}).settings || {}; }
  /** 그날 쓰는 단가 묶음(서버 price_version 과 같은 고름 · 없으면 첫 묶음). */
  function priceFor(ctx, day) {
    var vs = settings(ctx).price_versions || [], best = null;
    vs.forEach(function (v) { var s = String(v.effective_date || '').slice(0, 10); if (s && s <= String(day) && (!best || s >= String(best.effective_date))) best = v; });
    return best || vs[0] || {};
  }
  function categories(ctx, day) {
    var out = Object.keys(priceFor(ctx, day).rates || {});
    (settings(ctx).category_rules || []).forEach(function (r) { if (r.category && out.indexOf(r.category) < 0) out.push(r.category); });
    return out;
  }

  /* ── 달 화면 자료에서 찾기 ── */
  function people(ctx) { return (ctx.state.data || {}).people || []; }
  function siteId(s) { return s && typeof s === 'object' ? s.order_id : s; }
  function eachDay(ctx, fn) { people(ctx).forEach(function (p) { (p.days || []).forEach(function (d) { fn(p, d); }); }); }
  /** 그 품목 줄 { person, day, line } — 고객 · 주소 · [고치기] 에 쓴다. 거르기로 안 보이는 사람이면 null. */
  P.ipFindLine = function (ctx, it) {
    var hit = null;
    eachDay(ctx, function (p, d) {
      if (hit || d.day !== it.day || (it.worker && p.worker !== it.worker)) return;
      (d.lines || []).forEach(function (l) { if (!hit && l.order_id === it.order_id && (!it.item_ref || l.item_ref === it.item_ref)) hit = { person: p, day: d, line: l }; });
    });
    return hit;
  };
  function findDay(ctx, it) { var hit = null; eachDay(ctx, function (p, d) { if (!hit && p.worker === it.worker && d.day === it.day) hit = { person: p, day: d }; }); return hit; }
  function workersAt(ctx, day, oid) {
    var out = [];
    eachDay(ctx, function (p, d) { if (d.day === day && (d.sites || []).some(function (s) { return String(siteId(s)) === String(oid); }) && out.indexOf(p.worker) < 0) out.push(p.worker); });
    return out;
  }
  function siteAddress(ctx, ids) {
    var out = '';
    eachDay(ctx, function (p, d) { (d.sites || []).forEach(function (s) { if (!out && s && typeof s === 'object' && ids.indexOf(s.order_id) >= 0) out = s.address || ''; }); });
    return out;
  }
  /** 거리 못 잰 하루의 현장 번호들. 이슈에 주문 번호가 없으면 달 화면의 그날 현장에서 찾는다. */
  function orderIdsFor(ctx, it) {
    var ids = [], dist = (ctx.state.data || {}).distances || {};
    if (it.order_id) ids.push(it.order_id);
    eachDay(ctx, function (p, d) {
      if (d.day !== it.day || (it.worker && p.worker !== it.worker)) return;
      (d.sites || []).forEach(function (s) { var id = siteId(s); if (id != null && ids.indexOf(id) < 0) ids.push(id); });
    });
    var open = ids.filter(function (id) { var r = dist[id]; return !r || r.km == null; });
    return open.length ? open : ids;
  }

  /* ── 창을 여는 고치기 ── */
  function dismissButton(ctx, kind, it, done) {
    var units = it.item_units != null && it.item_units !== '' ? it.item_units : null;
    var b = btn('시공비 없음 확정', 'sm', function () {
      P.askReason(ctx, {
        title: '시공비 없음으로 확정', sub: P.shortDay(it.day) + ' · ' + (it.item_name || '품목') + ' (주문 #' + it.order_id + ')', okText: '확정',
        line: '이 품목은 시공비를 드리지 않는 것으로 확정합니다. 품목 이름이나 자수가 바뀌면 다시 확인 필요로 올라옵니다.',
        run: async function (reason) {
          var payload = { kind: 'DISMISS', work_date: it.day, issue_kind: kind.code, order_id: it.order_id, item_ref: it.item_ref,
            snapshot: { item_name: it.item_name, item_units: units }, reason: reason };
          if (it.worker) payload.worker_name = it.worker;
          await P.request('POST', ctx.urls.entries, payload);
          if (typeof P.toast === 'function') P.toast(ctx, '시공비 없음으로 확정했습니다');
          done('시공비 없음으로 확정했습니다', false, true);
        },
      });
    });
    if (units == null) { b.disabled = true; b.title = '자수를 알 수 없어 지금은 확정할 수 없습니다.'; }
    return b;
  }

  function openDistance(ctx, it, ids, done) {
    var f = { km: {} };
    P.openDialog(ctx, {
      title: 'km 직접 넣기', sub: P.shortDay(it.day) + (it.worker ? ' · ' + it.worker : ''), okText: '넣기',
      build: function (body) {
        if (!ids.length) add(body, el('p', 's-ip-hint', '이 날의 현장 번호를 찾지 못했습니다. 위의 날짜 · 시공자 거르기를 풀고 다시 열어 주세요.'));
        ids.forEach(function (id) { f.km[id] = P.input('num', '', ''); add(body, P.field('주문 #' + id, f.km[id], 'km')); });
        f.reason = P.input('text', '', '까닭(꼭 적어 주세요)'); f.reason.classList.add('s-ip-in--wide');
        add(body, P.field('까닭', f.reason), el('p', 's-ip-hint', '비워 둔 현장은 건너뜁니다.'));
      },
      onOk: async function () {
        var reason = f.reason.value.trim(), sent = 0;
        if (!reason) throw new Error('km 를 직접 넣는 까닭을 적어 주세요.');
        for (var i = 0; i < ids.length; i += 1) {
          var v = P.parseNum(f.km[ids[i]].value);
          if (v === null) continue;
          if (Number.isNaN(v)) throw new Error('주문 #' + ids[i] + ' 의 km 를 숫자로 적어 주세요.');
          await P.request('POST', ctx.urls.distances + '/manual', { order_id: ids[i], km: v, reason: reason });
          sent += 1;
        }
        if (!sent) throw new Error('넣을 km 를 한 곳 이상 적어 주세요.');
        done('거리를 넣었습니다 · 운임이 계산에 들어갑니다', false, true);
      },
    });
  }

  /* ── 종류마다 오른쪽 칸 ── */
  var FIX = {};
  /** 분류 정하기 · 시공자 정하기는 installer-pay-issues-fix2.js(P.ipPickCategory · P.ipPickWorker). */
  FIX.NO_CATEGORY = function (ctx, kind, it, side, done) {
    if (P.ipPickCategory) P.ipPickCategory(ctx, kind, it, side, done);
  };
  FIX.NO_DISTANCE = function (ctx, kind, it, side, done) {
    var ids = orderIdsFor(ctx, it);
    var where = el('span', 's-ipi-addr', siteAddress(ctx, ids) || (ids.length ? '주문 #' + ids.join(' · #') : '현장을 찾지 못했습니다'));
    add(side, row(where, btn('다시 재기', true, function () {
      run(side, async function () {
        if (!ids.length) throw new Error('이 날의 현장 번호를 찾지 못했습니다. 위의 거르기를 풀고 다시 열어 주세요.');
        var body = await P.request('POST', ctx.urls.distances + '/refresh', { order_ids: ids });
        var m = (body && body.data && body.data.measured) || {}, ok = (m.ok || []).length;
        if ((m.route_fail || []).length) done('카카오가 길을 찾지 못했습니다 · [km 직접 넣기]로 넣어 주세요', true);
        else if ((m.later || []).length) done((ok ? '일부만 바로 쟀습니다' : '지금은 잴 수 없습니다') + ' · 남은 곳은 오늘 밤에 다시 잽니다', true);
        else done('거리를 바로 쟀습니다 · 시공비에 넣었습니다');
      });
    }), btn('km 직접 넣기', false, function () { openDistance(ctx, it, ids, done); })));
  };
  FIX.NO_WORKER = function (ctx, kind, it, side, done) {
    if (P.ipPickWorker) P.ipPickWorker(ctx, kind, it, side, done);
    add(side, row(dismissButton(ctx, kind, it, done)));
  };
  /* 사장님 답(12-10): AS 접수가 시공자 칸을 비운 품목(시공자 바뀜 · 이름 없음)도 고른 사람 몫으로 — 서버는 칸이 빌 때만 정해 둔 시공자를 쓴다 */
  FIX.WORKERS_CHANGED = function (ctx, kind, it, side, done) {
    if (!it.worker && P.ipPickWorker) P.ipPickWorker(ctx, kind, it, side, done);
  };
  /* 월급 AS 기사님이 다녀온 유상 AS — [시공비 드림] · [0원으로 닫기](installer-pay-issues-fix2.js) */
  FIX.AS_PAY_DECIDE = function (ctx, kind, it, side, done) { if (P.ipAsPayDecide) P.ipAsPayDecide(ctx, kind, it, side, done); };
  FIX.UNKNOWN_NAME = function (ctx, kind, it, side, done) {
    var sel = pick('설정에 있는 이름 고르기', '누구로 바꿀까요', (settings(ctx).workers || []).map(function (w) { return { value: w.name, text: w.name }; }));
    add(side, row(sel, btn('이름 바꾸기', true, function () {
      run(side, async function () {
        if (!sel.value) throw new Error('누구로 바꿀지 골라 주세요.');
        await saveSettings(ctx, function (s) {
          var w = (s.workers || []).filter(function (x) { return x.name === sel.value; })[0];
          if (!w) throw new Error('설정에서 그 기사님을 찾지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.');
          w.aliases = w.aliases || [];
          if (w.aliases.indexOf(it.worker) < 0) w.aliases.push(it.worker);
        });
        done(sel.value + ' 님 이름으로 바꿨습니다 · 합계에 들어갑니다');
      });
    })));
  };
  FIX.AS_CHECK = function (ctx, kind, it, side, done) {
    var items = priceFor(ctx, it.day).as_items || [], found = findDay(ctx, it), slot = '';
    ((found && found.day.as_lines) || []).forEach(function (a) { if (a.order_id === it.order_id) slot = a.slot_worker || ''; });
    var sel = pick('AS 항목 고르기', 'AS 항목 고르기', items.map(function (x, i) { return { value: String(i), text: x.label + ' · ' + P.won(x.amount) + '원' }; }));
    var amt = box('AS 금액 직접 넣기', '또는 금액(원)', 'numeric'), who = box('실제로 간 기사님', '실제로 간 기사님');
    who.value = it.worker || slot;
    sel.addEventListener('change', function () { var x = items[Number(sel.value)]; P.numSet(amt, sel.value && x ? String(x.amount) : ''); });
    function send(extra, msg) {
      return run(side, async function () {
        var name = who.value.trim();
        if (!name) throw new Error('실제로 간 기사님 이름을 적어 주세요.');
        var p = Object.assign({ kind: 'AS_VISIT', work_date: it.day, order_id: it.order_id, worker_name: name, slot_worker: slot || it.worker || '' }, extra());
        if (it.entry_id) p.replaces = it.entry_id;
        await P.request('POST', ctx.urls.entries, p);
        done(msg(p));
      });
    }
    var x = function () { return sel.value ? items[Number(sel.value)] : null; };
    add(side, row(sel), row(who, btn('안 갔음', false, function () {
      send(function () { return { absent: true, amount: 0 }; }, function () { return '안 갔음으로 정했습니다 · 0원이고 운임도 붙지 않습니다'; });
    })), row(amt, btn('금액 정하기', true, function () {
      send(function () {
        var it2 = x(), a = P.parseWon(amt.value);
        if (it2 && a === Number(it2.amount)) return { as_item_key: it2.key };
        if (a === null) throw new Error('AS 항목을 고르거나 금액을 넣어 주세요.');
        if (Number.isNaN(a)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
        return { amount: a };
      }, function (p) { return '고쳤습니다 · 금액 ' + P.won(p.as_item_key ? x().amount : p.amount) + '원이 시공비에 들어갑니다'; });
    })));
  };
  FIX.ZERO_UNITS = function (ctx, kind, it, side, done) {
    var rates = priceFor(ctx, it.day).rates || {}, who = it.worker ? [it.worker] : workersAt(ctx, it.day, it.order_id);
    var rate = pick('1자 단가 고르기', '1자 단가 고르기', Object.keys(rates).map(function (c) { return { value: String(rates[c]), text: c + ' · ' + P.won(rates[c]) + '원' }; }));
    var units = box('자수 넣기', who.length > 1 ? '한 분 자수 (예: 2.4)' : '자수 (예: 2.4)', 'decimal');
    add(side, row(rate), row(units, btn('자수 넣기', true, function () {
      run(side, async function () {
        var u = P.parseNum(units.value);
        if (u === null || Number.isNaN(u) || !(Number(u) > 0)) throw new Error('자수를 0보다 큰 숫자로 적어 주세요.');
        if (!rate.value) throw new Error('1자 단가를 골라 주세요.');
        if (!who.length) throw new Error('누가 시공했는지 찾지 못했습니다. 위의 거르기를 풀고 다시 열어 주세요.');
        for (var i = 0; i < who.length; i += 1) {
          await P.request('POST', ctx.urls.entries, { kind: 'OVERRIDE', work_date: it.day, worker_name: who[i], override_target: 'ITEM',
            override_mode: 'RATE_UNITS', order_id: it.order_id, item_ref: it.item_ref, override_units: u, override_rate: Number(rate.value),
            snapshot: { item_name: it.item_name, item_units: it.item_units }, reason: '확인 필요 화면에서 자수 0을 ' + u + '자로 넣음' });
        }
        done('자수 ' + u + '자를 넣었습니다 · 합계에 들어갑니다');
      });
    })), row(dismissButton(ctx, kind, it, done)));
  };
  FIX.ORPHAN_OVERRIDE = function (ctx, kind, it, side, done) {
    if (!it.entry_id) return;
    add(side, row(btn('고친 것 지우기', false, function () {
      P.askReason(ctx, { title: '짝 잃은 고침 지우기', sub: P.shortDay(it.day) + ' · ' + (it.item_name || ''), okText: '지우기',
        line: '품목이 바뀌어 맞지 않는 고침입니다. 지워도 기록은 남습니다.',
        run: async function (r) { await P.request('POST', ctx.urls.entries + '/' + it.entry_id + '/void', { reason: r }); done('고친 것을 지웠습니다', false, true); } });
    })));
  };
  FIX.NO_TAX_TYPE = function (ctx, kind, it, side) {
    var open = ctx.root.querySelector('[data-settlement-ip-settings-open]');
    if (open) add(side, row(btn('지급 방식 정하기', false, function () { P.hideIssues(ctx); open.click(); })));
  };
  /** 줄 하나를 직접 고치는 종류 — 고치기 창(installer-pay-override.js)을 그대로 연다. */
  FIX.NO_RATE = FIX.NOT_INSTALL = function (ctx, kind, it, side) {
    var f = P.ipFindLine(ctx, it);
    if (f && P.lineFixButton) add(side, row(P.lineFixButton(ctx, f.person, f.day.day, f.line)));
  };
  FIX.NO_BRANCH_ORIGIN = function (ctx, kind, it, side) { add(side, row(btn('거점 주소 넣기', true, function () { P.hideIssues(ctx); P.openBranchSettings(ctx, it.worker); }))); };
  FIX.NO_BRANCH_DISTANCE = FIX.BRANCH_MOVED = function (ctx, kind, it, side) { add(side, row(btn('내역에서 고치기', true, function () { P.openBranchPerson(ctx, it.worker); }))); };
  FIX.FILL_HELD = FIX.FREIGHT_HELD = function (ctx, kind, it, side) {
    var f = findDay(ctx, it);
    if (f && P.dayFixButton) add(side, row(P.dayFixButton(ctx, f.person, f.day, kind.code === 'FILL_HELD' ? 'FILL' : 'FREIGHT')));
  };

  /** 카드 오른쪽 칸을 채운다. 그 자리에서 못 고치는 종류는 어떻게 푸는지(서버 글)를 적는다. */
  P.ipFixCell = function (ctx, kind, it, side, done) {
    if (FIX[kind.code]) FIX[kind.code](ctx, kind, it, side, done);
    if (!side.querySelector('button') && kind.how && kind.how !== (P.ipWhy ? P.ipWhy(kind, it) : '')) side.appendChild(el('p', 's-ipi-how', kind.how));
  };

  /** issues-fix2.js 가 같이 쓰는 조각. */
  P.ipFixKit = { btn: btn, pick: pick, row: row, run: run, settings: settings, categories: categories, saveSettings: saveSettings,
    box: box, findDay: findDay };

  P.issuesFix = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
