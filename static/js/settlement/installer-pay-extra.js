/**
 * 정산 대시보드 · 탭 "설치 시공비" — ② 추가 금액 창(설계서 §5.1.5 · §5.6.2 2-C · 시안 396~426줄 · 1073~1095줄).
 *
 * 하루 · 한 사람에게 더 드릴 돈을 넣는다. 설정의 '추가 항목'을 고르면 개수 × 단가를 서버가 셈하고,
 * '금액을 그때그때 적음' 항목이나 '직접 적기'면 금액을 적는다. 넣은 줄은 [빼기]로 무효로 돌린다(까닭 필수).
 * 같이 시공한 품목 줄에서 열면 사람 수대로 나눠 넣는 것이 처음 값이고, 넣은 뒤 [고치기]로 한 사람씩 고친다(12-27).
 * 돈 셈은 서버가 한다 — 금액 상자는 보여 주기만 하는 미리 보기고, 여기서는 칸을 모아 보낼 뿐이다.
 * 두 번 눌러도 한 번만 들어간다: 저장하는 동안 단추를 막고(openDialog), 서버가 같은 값이라며 409 를 주면 화면만 새로 읽는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  /** 그날에 맞는 단가 묶음의 추가 항목 · AS 항목. 설정 창과 같은 GET /settings 를 읽는다(창을 열 때마다 새로). */
  P.loadCatalog = async function (ctx, day) {
    var res = await P.request('GET', ctx.urls.settings);
    var versions = ((res.data || {}).settings || {}).price_versions || [];
    var pick = null;
    versions.forEach(function (v) { if (String(v.effective_date) <= String(day) && (!pick || v.effective_date >= pick.effective_date)) pick = v; });
    if (!pick && versions.length) pick = versions[0];
    return { extras: (pick && pick.extras) || [], as_items: (pick && pick.as_items) || [] };
  };

  /** 그 사람 그날 이미 넣은 추가 금액(달 화면에서 찾는다). */
  function dayExtras(person, day) {
    var d = (person.days || []).filter(function (x) { return x.day === day; })[0];
    return (d && d.extras) || [];
  }

  /** 줄에서 열었으면 그 줄(주문 · 품목이 맞는 것)에 붙은 추가만, 아니면 그날 것 전부. */
  function lineExtras(list, at) {
    if (!at.order_id) return list;
    return list.filter(function (x) { return x.order_id === at.order_id && (!at.item_ref || !x.item_ref || x.item_ref === at.item_ref); });
  }

  /** 시안 로그 한 줄 — "고급 하드웨어 1건 · 50,000원 — 정산 담당자가 11/27 넣음". */
  function logText(x, cat) {
    var m = (cat.extras || []).filter(function (e) { return e.label === x.label; })[0];
    var md = String(x.created_at || '').slice(5, 10).replace('-', '/');
    return (x.label ? x.label + (x.qty != null ? ' ' + x.qty + ((m && m.unit) || '건') : '') + ' · ' : '') + won(x.amount) + '원'
      + (md ? ' — ' + (x.created_by ? x.created_by + ' ' : '') + md + ' 넣음' : '');
  }

  function optionText(x) {
    if (x.free_amount) return x.label + ' — 금액을 그때 적음';
    return x.label + ' — ' + won(x.unit_price) + '원 / ' + (x.unit || '건') + '당';
  }

  /** [−] 개수 [+] (시안 .stepper). 1 아래로는 내려가지 않는다. 바꾸면 input 이벤트를 내 창 미리 보기가 따라온다. */
  function stepper(input) {
    function step(n) {
      var v = Math.max(1, (P.numValue(input) || 1) + n);
      P.numSet(input, v);
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    var minus = el('button', 's-ip-step-btn', '−'), plus = el('button', 's-ip-step-btn', '+');
    minus.type = 'button'; plus.type = 'button';
    minus.setAttribute('aria-label', '하나 줄이기'); plus.setAttribute('aria-label', '하나 늘리기');
    minus.addEventListener('click', function () { step(-1); });
    plus.addEventListener('click', function () { step(1); });
    input.classList.add('s-ip-step-in');
    input.setAttribute('aria-label', '개수');
    return add(el('span', 's-ip-stepper'), minus, input, plus);
  }

  /* ═══════════════ 같이 시공한 분과 나누기(2026-12-27) — 사람은 서버가 다시 찾고 몫도 서버가 센다 ═══════════════ */

  var SPLIT = 'SPLIT', ONE = 'ONE';

  /** 그 줄의 품목을 같이 시공한 다른 분들 이름. 품목 줄이 아니면 빈 목록. */
  function mates(at) { return at.item_ref && Array.isArray(at.co_workers) ? at.co_workers.map(function (c) { return c.worker; }) : []; }

  function choice(name, value, text, checked) {
    var l = el('label', 's-ip-mode'), r = el('input');
    r.type = 'radio'; r.name = name; r.value = value; r.checked = !!checked;
    return add(l, r, el('span', '', text));
  }

  function chosen(box) { var r = box && box.querySelector('input:checked'); return r ? r.value : ''; }

  function shareOf(total, people) { return Math.round(total / people); }

  function isMoney(v) { return v !== null && !Number.isNaN(v); }

  /** 나누기 고르기 칸. picked 가 비면 아무것도 안 골라 둔다(고칠 때는 꼭 고르게 한다). */
  function splitField(names, picked) {
    var box = add(el('div', 's-ip-modes'), choice('ip-ex-together', SPLIT, (names.length + 1) + '명이 똑같이 나누기', picked === SPLIT),
      choice('ip-ex-together', ONE, '이 사람만', picked === ONE));
    return { box: box, row: P.field('같이 시공한 ' + names.join(', ') + ' 님과', box) };
  }

  /** 고르는 대로 바뀌는 안내 한 줄. */
  function splitNote(mode, amount, people, worker) {
    if (!isMoney(amount) || !mode) return '';
    return mode === SPLIT ? '한 사람에 ' + won(shareOf(amount, people)) + '원씩 들어갑니다. 넣은 뒤에 한 사람씩 고칠 수 있습니다.'
      : worker + ' 님에게만 ' + won(amount) + '원이 들어갑니다.';
  }

  function headLines(person, day, at) {
    return [{ b: P.shortDay(day) + '(' + P.weekday(day) + ')', t: at.order_id ? [' #' + at.order_id, at.customer_name, at.item_name].filter(Boolean).join(' · ').replace(/^ #/, ' · #') : '' }, '시공자 ' + person.worker];
  }

  /**
   * target(선택) = {order_id, item_ref, item_name, co_workers} — 내역 표의 줄에서 열면 그 주문 · 품목을 싣는다.
   */
  P.openExtra = async function (ctx, person, day, target) {
    var at = target || {}, cat;
    try {
      cat = await P.loadCatalog(ctx, day);
    } catch (err) {
      cat = { extras: [], as_items: [] };   // 설정을 못 읽어도 '직접 적기'는 된다
    }
    var f = {}, done = lineExtras(dayExtras(person, day), at), names = mates(at);
    function picked() { return f.item.value === 'own' ? null : cat.extras[Number(f.item.value)]; }
    function sync() {
      var x = picked(), fixed = !!x && !x.free_amount, q, ok, a;
      f.rows.qty.hidden = !fixed;
      f.rows.amount.hidden = fixed;
      f.unit.textContent = fixed ? (x.unit || '건') : '';
      if (fixed) {
        q = P.parseNum(f.qty.value); ok = q !== null && !Number.isNaN(q);
        f.calc.textContent = won(x.unit_price) + '원 × ' + (ok ? q : '—') + (x.unit || '건');
        f.total.textContent = ok ? won(Math.round(Number(x.unit_price || 0) * Number(q))) + '원' : '—';
      } else {
        a = P.parseWon(f.amount.value);
        f.calc.textContent = '직접 넣은 금액';
        f.total.textContent = a === null || Number.isNaN(a) ? '0원' : won(a) + '원';
      }
      if (f.split) f.note.textContent = splitNote(chosen(f.split.box), fixed ? (ok ? Math.round(Number(x.unit_price || 0) * Number(q)) : NaN) : a, names.length + 1, person.worker);
    }
    P.openDialog(ctx, {
      title: '추가 금액 넣기',
      sub: headLines(person, day, at),
      okText: '추가 금액 넣기',
      build: function (body) {
        f.item = el('select', 's-ip-in s-ip-in--text');
        cat.extras.forEach(function (x, i) { var o = el('option', '', optionText(x)); o.value = String(i); f.item.appendChild(o); });
        var own = el('option', '', '직접 적기 — 금액을 적음'); own.value = 'own'; f.item.appendChild(own);
        f.item.value = cat.extras.length ? '0' : 'own';
        f.qty = P.input('num', '1', ''); f.amount = P.input('num', '', ''); f.order = P.input('num', at.order_id ? String(at.order_id) : '', '주문 번호', true);   // 주문 번호는 쉼표 없이
        f.memo = P.textarea('', '예) 현장에서 콘센트 2개 더 달았음');
        f.unit = el('span', 's-ip-unit');
        f.rows = {
          qty: add(el('div', 's-ip-fld'), el('div', 's-ip-fld-lb', '개수'), add(el('div', 's-ip-fld-row'), stepper(f.qty), f.unit)),
          amount: add(P.field('금액 직접 넣기', f.amount, '원'), P.fieldHelp('제품에 따라 금액이 달라 직접 넣습니다. 빼는 금액은 넣을 수 없습니다.')),
        };
        if (names.length) { f.split = splitField(names, SPLIT); f.note = P.fieldHelp(''); }   // 처음 값은 나누기(사장님 12-27)
        f.calc = el('span', 's-ip-amtbox-sub'); f.total = el('span', 's-ip-amtbox-a', '0원');
        var log = add(el('ul', 's-ip-logbox'), el('li', 's-ip-logbox-h', at.order_id ? '이 줄에 이미 넣은 것' : '이 날 이미 넣은 것'));
        if (!done.length) log.appendChild(el('li', '', '아직 없습니다.'));
        done.forEach(function (x) { log.appendChild(el('li', '', logText(x, cat))); });
        log.appendChild(el('li', 's-ip-logbox-gap', '새로 넣으면 넣은 사람과 시각이 함께 남습니다.'));
        f.orderRow = P.field('주문 번호 (선택)', f.order);
        f.orderRow.hidden = !!at.order_id;   // 줄에서 열면 주문이 이미 정해져 있다
        add(body, P.field('항목', f.item), f.rows.qty,
          add(el('div', 's-ip-amtbox'), el('span', 's-ip-amtbox-l', '금액'), f.calc, f.total),
          f.rows.amount, f.orderRow, f.split && f.split.row, f.note, P.field('메모', f.memo), log);
      },
      onInput: sync,
      onOk: async function () {
        var x = picked();
        var payload = { kind: 'EXTRA', work_date: day, worker_name: person.worker, reason: f.memo.value.trim() || null };
        var oid = P.parseWon(f.order.value);
        if (Number.isNaN(oid)) throw new Error('주문 번호는 숫자로 적어 주세요.');
        if (oid !== null) payload.order_id = oid;
        if (at.item_ref && oid !== null && oid === Number(at.order_id)) payload.item_ref = at.item_ref;   // 주문을 바꾸면 품목은 싣지 않는다
        if (x && !x.free_amount) {
          var qty = P.parseNum(f.qty.value);
          if (qty === null || Number.isNaN(qty)) throw new Error('개수를 숫자로 적어 주세요.');
          Object.assign(payload, { extra_key: x.key, qty: qty, unit_price: x.unit_price });
        } else {
          var amount = P.parseWon(f.amount.value);
          if (amount === null || Number.isNaN(amount)) throw new Error('금액을 0 이상의 숫자로 적어 주세요.');
          payload.amount = amount;
          if (x) payload.extra_key = x.key;
        }
        if (f.split) payload.together = chosen(f.split.box);
        try {
          await P.request('POST', ctx.urls.entries, payload);
        } catch (err) {
          if (err.status !== 409) throw err;
          await ctx.reload();   // 같은 값이 막 들어간 것 — 화면을 새로 읽고 알린다
          throw new Error('이미 넣었습니다. 화면을 새로 읽었습니다.');
        }
      },
    });
  };

  /** 이미 넣은 추가 금액 고치기. 같이 시공한 품목이면 모두 다시 나눌지, 이 사람만 고칠지 꼭 고른다. */
  P.openExtraFix = function (ctx, person, day, x, target) {
    var at = target || {}, names = x.item_ref && x.item_ref === at.item_ref ? mates(at) : [], f = {};
    var whole = x.split && x.split.total != null ? x.split.total : x.amount;
    function mode() { return names.length ? chosen(f.split.box) : ONE; }
    function amount() { return P.parseWon((mode() === SPLIT ? f.whole : f.own).value); }
    function refresh() {
      var m = mode(), a = amount();
      f.wholeRow.hidden = m !== SPLIT; f.ownRow.hidden = m === SPLIT;
      if (names.length) f.note.textContent = splitNote(m, a, names.length + 1, person.worker);
      f.need.textContent = !m ? '모두 똑같이 다시 나눌지, 이 사람만 고칠지 먼저 골라 주세요.' : isMoney(a) ? '' : '금액을 0 이상의 숫자로 적어 주세요.';
      return f.need.textContent;
    }
    P.openDialog(ctx, {
      title: '추가 금액 고치기', okText: '저장',
      sub: headLines(person, day, at).concat([(x.label || '추가 금액') + (x.qty != null && x.qty !== '' ? ' ×' + Number(x.qty) : '') + ' · 지금 ' + won(x.amount) + '원']),
      build: function (body) {
        f.whole = P.input('num', whole, ''); f.own = P.input('num', x.amount, '');
        f.wholeRow = P.field('나누기 전 금액 (원)', f.whole); f.ownRow = P.field('이 사람 금액 (원)', f.own);
        f.note = P.fieldHelp(''); f.need = P.fieldHelp('', true); f.memo = P.textarea(x.reason || '', '');
        if (names.length) { f.split = splitField(names, ''); body.appendChild(f.split.row); }
        add(body, f.wholeRow, f.ownRow, f.note, f.need, P.field('메모', f.memo));
      },
      onInput: refresh,
      check: refresh,
      onOk: function () {
        var payload = { kind: 'EXTRA', work_date: day, worker_name: person.worker, reason: f.memo.value.trim() || null, amount: amount(), replaces: x.entry_id };
        ['order_id', 'item_ref', 'extra_key', 'qty'].forEach(function (k) { if (x[k] != null && x[k] !== '') payload[k] = x[k]; });
        if (names.length || x.split) payload.together = mode();
        return P.request('POST', ctx.urls.entries, payload);
      },
    });
  };

  /** 추가 금액 빼기. 나눠 넣은 것이면 모두 뺄지, 이 사람 것만 뺄지 고른다. */
  P.openExtraRemove = function (ctx, person, day, x) {
    var f = {}, url = ctx.urls.entries + '/' + x.entry_id + '/void', sub = person.worker + ' · ' + P.shortDay(day) + ' · ' + won(x.amount) + '원';
    if (!x.split) {
      P.askReason(ctx, { title: '추가 금액 빼기', sub: sub, okText: '빼기', run: function (reason) { return P.request('POST', url, { reason: reason }); } });
      return;
    }
    P.openDialog(ctx, {
      title: '추가 금액 빼기', sub: sub, okText: '빼기',
      build: function (body) {
        f.who = add(el('div', 's-ip-modes'), choice('ip-ex-remove', SPLIT, '같이 나눈 분 것도 모두 빼기', false), choice('ip-ex-remove', ONE, '이 사람 것만 빼기', false));
        f.reason = P.textarea('', '까닭');
        add(body, P.field('누구 것을 뺄까요?', f.who), P.field('까닭 (꼭 적어 주세요)', f.reason));
      },
      check: function () { return chosen(f.who) && f.reason.value.trim() ? '' : '누구 것을 뺄지 고르고 까닭을 적어 주세요.'; },
      onOk: function () { return P.request('POST', url, { reason: f.reason.value.trim(), together: chosen(f.who) === SPLIT }); },
    });
  };

  function smallButton(cls, text, run) {
    var b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', run);
    return b;
  }

  /** 내역 표 '추가' 칸의 한 줄 — 항목 · 금액(누르면 고치기) · [빼기] · 나눈 근거 · 메모. */
  P.extraLine = function (ctx, p, day, x, target) {
    var name = x.label || '추가 금액', write = P.canWrite(ctx, day) && x.entry_id;
    var line = el('span', 's-ipp-xline', name + (x.qty != null && x.qty !== '' ? ' ×' + Number(x.qty) : '') + (x.order_id && target && x.order_id !== target.order_id ? ' · 주문 #' + x.order_id : '') + ' · ');   // 다른 주문이면 번호
    var amount = write ? smallButton('s-ipp-amtlink', won(x.amount), function () { P.openExtraFix(ctx, p, day, x, target); }) : el('span', '', won(x.amount));
    if (write) amount.setAttribute('aria-label', name + ' ' + won(x.amount) + '원 고치기');
    line.appendChild(amount);
    if (write) {
      var out = smallButton('s-ipp-addbtn s-ipp-xdel', '빼기', function () { P.openExtraRemove(ctx, p, day, x); });
      out.setAttribute('aria-label', name + ' ' + won(x.amount) + '원 빼기');
      add(line, ' ', out);
    }
    if (x.split && x.split.people > 1) add(line, ' ', el('span', 's-ipp-small s-ipp-split', won(x.split.total) + '원을 ' + x.split.people + '명이 나눔'));
    if (x.reason) add(line, ' ', el('span', 's-ipp-small', x.reason));
    return line;
  };

  P.extra = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
