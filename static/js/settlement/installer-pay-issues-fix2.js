/**
 * 정산 대시보드 · 탭 "설치 시공비" — 확인 필요 카드의 [시공자 정하기] · [분류 정하기](시안 1190 · 1192줄).
 *
 *   시공자 없음     설정의 기사님을 알약 체크로 한 줄에 놓고 → [시공자 정하기] → POST /entries WORKER
 *                   (여러 명이면 자수 · 시공비를 똑같이 나눈다 — 출고 탭 규칙, 셈은 서버)
 *   분류를 못 찾음  [분류 정하기] — "다음부터 자동 처리"가 켜져 있으면 PUT /settings 분류 규칙 끝에 한 줄 더하고,
 *                   꺼져 있으면 POST /entries CATEGORY 로 이 한 건만 정한다.
 * 카드에 entry_id(품목이 바뀌어 못 쓰게 된 옛 정하기)가 있으면 replaces 로 갈아 끼운다.
 * 공용 조각(단추 · 고르기 · 잠금 · 설정 읽기)은 installer-pay-issues-fix.js 의 P.ipFixKit, 그 파일의 FIX 가 여기를 부른다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var WORKERS_MAX = 6;   // 서버 entries.WORKERS_MAX 와 같다

  function kit() { return P.ipFixKit || {}; }
  function hasUnits(it) { return it.item_units != null && it.item_units !== ''; }

  /** WORKER · CATEGORY 공통 몸통 — 정할 때의 품목 이름 · 자수를 같이 보내야 뒤에 품목이 바뀐 것을 서버가 알아챈다. */
  function pickPayload(kindName, it, extra) {
    var p = Object.assign({ kind: kindName, work_date: it.day, order_id: it.order_id, item_ref: it.item_ref,
      snapshot: { item_name: it.item_name, item_units: it.item_units } }, extra);
    if (it.entry_id) p.replaces = it.entry_id;
    return p;
  }

  /** 고친 뒤: 토스트를 띄우고 카드를 초록으로 바꾼 다음 달 화면을 다시 읽는다. */
  function finish(ctx, msg, done) {
    if (typeof P.toast === 'function') P.toast(ctx, msg);
    if (typeof P.reload === 'function') { done(msg, false, true); P.reload(ctx); } else done(msg);
  }

  /* ── 시공자 없음 ── */
  P.ipPickWorker = function (ctx, kind, it, side, done) {
    var K = kit();
    if (!K.btn) return;
    var names = (K.settings(ctx).workers || []).map(function (w) { return w && w.name; }).filter(Boolean);
    /* 한 줄: 작은 알약 체크(기사님마다) + [시공자 정하기] — 시안 .fix 한 줄(select + 단추)과 같은 높이 */
    var group = el('div', 's-ipi-who');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', '시공자 고르기');
    group.title = '시공자 고르기 · 여러 명을 고르면 똑같이 나눕니다';
    var boxes = names.map(function (n) {
      var c = el('input', 's-ipi-who-box'); c.type = 'checkbox'; c.value = n;
      add(group, add(el('label', 's-ipi-who-name'), c, el('span', '', n)));
      return c;
    });
    if (!names.length) add(group, el('span', 's-ipi-who-none', '설정에 기사님이 없습니다. 설정에서 먼저 넣어 주세요.'));
    var split = el('p', 's-ipi-split');
    split.hidden = true;
    function chosen() { return boxes.filter(function (c) { return c.checked; }).map(function (c) { return c.value; }); }
    group.addEventListener('change', function () {
      var n = chosen().length;
      split.textContent = n > 1 ? '자수 · 시공비를 ' + n + '명이 똑같이 나눕니다' : '';
      split.hidden = n < 2;
    });
    var go = K.btn('시공자 정하기', true, function () {
      K.run(side, async function () {
        var who = chosen();
        if (!who.length) throw new Error('시공자를 한 명 이상 골라 주세요.');
        if (who.length > WORKERS_MAX) throw new Error('시공자는 ' + WORKERS_MAX + '명까지 고를 수 있습니다.');
        await P.request('POST', ctx.urls.entries, pickPayload('WORKER', it, { workers: who }));
        finish(ctx, who.join(' · ') + ' 님으로 정했습니다 · 합계에 들어갑니다', done);
      });
    });
    if (!hasUnits(it) || !names.length) {
      go.disabled = true;
      go.title = names.length ? '자수를 알 수 없어 지금은 정할 수 없습니다.' : '설정에 기사님이 없습니다.';
    }
    add(side, K.row(group, go), split);
  };

  /* ── 분류를 못 찾음 ── */
  P.ipPickCategory = function (ctx, kind, it, side, done) {
    var K = kit();
    if (!K.btn) return;
    var word = String(it.item_name || '').trim().split(/\s+/)[0] || '';
    var sel = K.pick('분류 고르기', '분류 고르기', K.categories(ctx, it.day).map(function (c) { return { value: c, text: c }; }));
    var rule = el('input'); rule.type = 'checkbox'; rule.checked = true;
    var go = K.btn('분류 정하기', true, function () {
      K.run(side, async function () {
        var cat = sel.value;
        if (!cat) throw new Error('분류를 골라 주세요.');
        if (rule.checked) {
          if (!word) throw new Error('품목 이름이 비어 규칙을 만들 수 없습니다. "다음부터 자동 처리"를 끄고 이 한 건만 정해 주세요.');
          await K.saveSettings(ctx, function (s) { (s.category_rules = s.category_rules || []).push({ contains: word, category: cat }); });
          finish(ctx, '"' + cat + '" 분류로 정했습니다 · 합계에 들어갑니다', done);
          return;
        }
        if (!hasUnits(it)) throw new Error('자수를 알 수 없어 이 한 건만 정할 수는 없습니다. "다음부터 자동 처리"를 켜 주세요.');
        await P.request('POST', ctx.urls.entries, pickPayload('CATEGORY', it, { category: cat }));
        finish(ctx, '이 한 건만 "' + cat + '" 분류로 정했습니다 · 합계에 들어갑니다', done);
      });
    });
    add(side, K.row(sel, go), add(el('label', 's-ipi-rule'), rule, '다음부터 "' + word + '"는 이 분류로 자동 처리'));
  };

  /* ── 유상 AS · 시공비 판단 필요(월급 AS 기사님) — 금액을 넣거나 0원으로 닫으면 AS 확정 행이 이긴다 ── */
  P.ipAsPayDecide = function (ctx, kind, it, side, done) {
    var K = kit();
    if (!K.btn) return;
    var found = K.findDay(ctx, it), line = null;
    ((found && found.day.as_lines) || []).forEach(function (a) { if (!line && a.order_id === it.order_id) line = a; });
    var amt = K.box('드릴 시공비', '드릴 시공비(원)', 'numeric');
    function send(amount, msg) {
      K.run(side, async function () {
        var p = { kind: 'AS_VISIT', work_date: it.day, order_id: it.order_id, worker_name: it.worker,
          slot_worker: (line && line.slot_worker) || it.worker || '', amount: amount };
        if (it.entry_id) p.replaces = it.entry_id;
        await P.request('POST', ctx.urls.entries, p);
        finish(ctx, msg, done);
      });
    }
    var give = K.btn('시공비 드림', true, function () {
      var a = P.parseWon(amt.value);
      if (a === null || Number.isNaN(a) || !(a > 0)) { if (P.toast) P.toast(ctx, '드릴 시공비를 0보다 큰 숫자로 적어 주세요.'); return; }
      send(a, '시공비 ' + P.won(a) + '원을 드리기로 했습니다 · 합계에 들어갑니다');
    });
    var close = K.btn('0원으로 닫기', false, function () { send(0, '시공비 없이 0원으로 닫았습니다'); });
    if (line && line.customer_amount) add(side, el('p', 's-ipi-how', '고객에게 받는 금액 ' + P.won(line.customer_amount) + '원'));
    add(side, K.row(amt, give, close));
  };

  P.issuesFix2 = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
