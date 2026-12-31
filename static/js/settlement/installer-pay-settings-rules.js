/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면의 ① 단가표 · ② 추가 항목표 · ④ 분류 규칙(시안 1201~1240) · 모으기.
 *
 * 설정 한 벌(`price_versions` · `category_rules` · `workers` · `origin`)을 칸으로 그리고(build), 칸에서 다시 설정 모양으로
 * 모은다(collect). 칸의 값은 DOM 이 들고 있다(data-ip-* 훅) — 따로 상태 복사본을 두지 않는다.
 * ③ 운임 · ⑤ AS · 기사님 · 지난 버전은 installer-pay-settings-extra.js, 화면 열기 · 저장은 installer-pay-settings.js.
 * 틀린 칸이 있으면 collect 가 한글 안내를 단 Error 를 던진다.
 * 칸을 바꾸는 단추에는 data-ip-edit 를 단다 — 설정 화면이 "저장하지 않은 내용" 표시를 켠다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var NOT_PAY = '시공비 아님';
  // 하루 최소 자수 · 추가 항목 단위를 비워 두면 서버가 넣는 값(settings.py — days.DEFAULT_MIN_DAY_UNITS · DEFAULT_EXTRA_UNIT).
  var MIN_DAY_UNITS = 5, EXTRA_UNIT = '건';

  /* ═══════════════ 설정 화면 공용 조각(extra 파일도 쓴다) ═══════════════ */

  var S = P.ipSet = P.ipSet || {};
  S.newKey = function () { return 'k' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36); };
  S.inp = function (type, value, attr, label, ph) {
    var i = P.input(type, value, ph);
    i.classList.add('s-ip-set-in');
    if (attr) i.setAttribute(attr, '1');
    if (label) i.setAttribute('aria-label', label);
    return i;
  };
  S.btn = function (text, attr, tone, edit) {
    var b = el('button', 's-ip-btn' + (tone ? ' s-ip-btn--' + tone.split(' ').join(' s-ip-btn--') : ''), text);
    b.type = 'button';
    if (attr) b.setAttribute(attr, '1');
    if (edit) b.setAttribute('data-ip-edit', '1');
    return b;
  };
  S.box = function (title, lead, cls) {
    var box = el('section', 's-ip-set-box' + (cls ? ' ' + cls : ''));
    add(box, el('h3', '', title));
    if (lead) add(box, el('p', 's-ip-set-lead', lead));
    return box;
  };
  /** 표 하나. heads 앞에 '#' 이 붙으면 숫자 칸(오른쪽 맞춤). */
  S.table = function (heads, bodyAttr) {
    var t = el('table', 's-ip-set-tbl'), hr = el('tr'), tb = el('tbody');
    heads.forEach(function (h) { hr.appendChild(el('th', h.charAt(0) === '#' ? 'num' : '', h.replace(/^#/, ''))); });
    if (bodyAttr) tb.setAttribute(bodyAttr, '1');
    add(t, add(el('thead'), hr), tb);
    return { table: t, body: tb };
  };
  S.td = function (cls) {
    var c = el('td', cls || '');
    for (var i = 1; i < arguments.length; i += 1) add(c, arguments[i]);
    return c;
  };
  S.acts = function () {
    var d = el('div', 's-ip-set-acts');
    for (var i = 0; i < arguments.length; i += 1) add(d, arguments[i]);
    return d;
  };
  S.val = function (scope, attr) { var n = scope.querySelector('[' + attr + ']'); return n ? n.value.trim() : ''; };
  S.money = function (text, label) {
    var n = P.parseWon(text);
    if (Number.isNaN(n)) throw new Error(label + '을 숫자로 적어 주세요.');
    return n;
  };
  var td = S.td;

  /* ═══════════════ ① 단가표 ═══════════════ */

  // 높이 조건 칸(읽기만) — 설정의 height_rules 로 글을 만든다. 아일랜드는 시안 글 그대로.
  function heightText(name) {
    var out = [];
    ((S.settings && S.settings.height_rules) || []).forEach(function (r) {
      if (r.from === name) out.push('높이 ' + r.max_height + ' 초과 또는 높이 조건 없음');
      else if (r.to === name) out.push(r.from + ' 중 높이 ' + r.max_height + ' 이하');
    });
    if (!out.length && name === '아일랜드') out.push('부엌가구 중 아일랜드');
    return out.join(' · ') || '없음';
  }

  function rateRow(name, price, isNew) {
    var tr = el('tr'); tr.setAttribute('data-ip-rate-row', '1');
    if (!isNew) tr.setAttribute('data-ip-cat-name', name);
    var nameCell = isNew ? S.inp('text', name, 'data-ip-cat', '새 분류 이름', '분류 이름') : el('b', '', name);
    var priceIn = S.inp('num', price, 'data-ip-rate', (name || '새 분류') + ' 1자 단가', '원');
    return add(tr, td('', nameCell), td('num', priceIn),
      td('s-ip-set-height', isNew ? S.btn('지우기', 'data-ip-del', 'sm', true) : heightText(name)));
  }

  function rateBox(versions, v, cats) {
    var box = S.box('① 단가표', '1자(30cm) 단가입니다. 부가세 별도.');
    var meta = el('div', 's-ip-set-meta');
    var date = S.inp('date', v.effective_date, 'data-ip-date', '적용 시작일');
    date.setAttribute('data-ip-original', v.effective_date || '');
    var ver = el('span', 's-ip-set-ver', '표 버전 ');
    add(ver, versions.length ? P.chip('제' + v.effective_date + '판', 'ok') : P.chip('아직 없음', 'warn'));
    var minIn = S.inp('num', v.min_day_units == null ? MIN_DAY_UNITS : v.min_day_units, 'data-ip-min', '하루 최소 자수');
    minIn.type = 'number'; minIn.step = '0.5'; minIn.min = '0.5'; minIn.max = '20'; minIn.inputMode = 'decimal';
    minIn.classList.add('s-ip-set-in--min');
    add(meta, add(el('label', ''), el('b', '', '적용 시작일 '), date), ver, add(el('label', ''), el('b', '', '하루 최소 자수 '), minIn, '자'));
    var t = S.table(['분류', '#1자 단가(원)', '높이 조건'], 'data-ip-rates');
    Object.keys(cats).forEach(function (c) { t.body.appendChild(rateRow(c, (v.rates || {})[c], false)); });
    var hist = el('div', 's-ip-set-hist'); hist.setAttribute('data-ip-history-box', '1'); hist.hidden = true;
    return add(box, meta, t.table,
      el('p', 's-ip-set-help', '날짜를 그대로 두면 지금 단가표를 고치고, 새 날짜로 바꾸면 새 단가표가 따로 생깁니다.'),
      S.acts(S.btn('새 버전으로 저장', 'data-ip-save', 'pri'), S.btn('지난 버전 보기', 'data-ip-history'), S.btn('+ 분류 추가', 'data-ip-add-rate', '', true)),
      hist);
  }

  /* ═══════════════ ② 추가 항목표 ═══════════════ */

  function extraRow(x, isNew) {
    var tr = el('tr'); tr.setAttribute('data-ip-extra-row', '1'); tr.setAttribute('data-ip-key', x.key || S.newKey());
    if (!isNew) tr.setAttribute('data-ip-label-name', x.label || '');
    var nameCell = isNew ? S.inp('text', '', 'data-ip-label', '새 항목 이름', '항목 이름') : el('b', '', x.label);
    var from = el('span', 's-ip-set-from', ' 부터'); from.hidden = !x.free_amount; from.setAttribute('data-ip-from', '1');
    var chk = el('label', 's-ip-set-chk'), cb = el('input');
    cb.type = 'checkbox'; cb.checked = !!x.free_amount; cb.setAttribute('data-ip-free', '1');
    add(chk, cb, '금액은 그때 적음');
    var unit = S.inp('text', x.unit || (isNew ? '' : EXTRA_UNIT), 'data-ip-unit', (x.label || '새 항목') + ' 단위', EXTRA_UNIT);
    unit.maxLength = 10; unit.classList.add('s-ip-set-in--unit');
    return add(tr, td('', nameCell), td('num', S.inp('num', x.unit_price, 'data-ip-price', (x.label || '새 항목') + ' 단가', '원'), from),
      td('s-ip-set-unit', unit, '당'), td('s-ip-set-tools', chk, S.btn('지우기', 'data-ip-del', 'sm', true)));
  }

  function extraBox(v) {
    var box = S.box('② 추가 항목표', '정산 담당자가 줄마다 넣을 수 있는 항목입니다.');
    var t = S.table(['항목', '#단가(원)', '단위', ''], 'data-ip-extras');
    (v.extras || []).forEach(function (x) { t.body.appendChild(extraRow(x, false)); });
    return add(box, t.table, S.acts(S.btn('+ 항목 추가', 'data-ip-add-extra', '', true)));
  }

  /* ═══════════════ ④ 분류 규칙 ═══════════════ */

  /** ① 에 있는 분류 이름(새로 넣은 칸까지) + '시공비 아님'. */
  function catNames(body) {
    var out = [];
    body.querySelectorAll('[data-ip-rate-row]').forEach(function (r) {
      var n = r.getAttribute('data-ip-cat-name') || S.val(r, 'data-ip-cat');
      if (n && out.indexOf(n) < 0) out.push(n);
    });
    return out.concat([NOT_PAY]);
  }
  function fillCats(sel, names, value) {
    var list = names.slice();
    if (value && list.indexOf(value) < 0) list.push(value);
    sel.textContent = '';
    if (!value) sel.appendChild(el('option', '', '분류를 고르세요')).value = '';
    list.forEach(function (n) { var o = el('option', '', n); o.value = n; sel.appendChild(o); });
    sel.value = value || '';
  }
  function ruleRow(x, names) {
    var tr = el('tr'); tr.setAttribute('data-ip-rule-row', '1');
    var sel = el('select', 's-ip-in s-ip-set-in s-ip-set-sel'); sel.setAttribute('data-ip-rcat', '1'); sel.setAttribute('aria-label', '분류');
    fillCats(sel, names, x.category || '');
    return add(tr, td('', S.inp('text', x.contains, 'data-ip-contains', '들어 있는 글자', '글자')), td('', sel),
      td('s-ip-set-tools', S.btn('↑', 'data-ip-up', 'sm', true), S.btn('↓', 'data-ip-down', 'sm', true), S.btn('지우기', 'data-ip-del', 'sm', true)));
  }

  function ruleBox(rules, names) {
    var box = S.box('④ 제품 이름 → 분류 규칙', '제품 이름에 이 글자가 들어 있으면 그 분류로 셉니다. 위에서부터 먼저 맞는 규칙을 씁니다.');
    var t = S.table(['들어 있는 글자', '분류', ''], 'data-ip-rules');
    rules.forEach(function (r) { t.body.appendChild(ruleRow(r, names)); });
    return add(box, t.table, S.acts(S.btn('+ 규칙 추가', 'data-ip-add-rule', '', true)));
  }

  /* ═══════════════ 그리기 ═══════════════ */

  var MAIN_CATS = ['붙박이장', '하프장', '상부장', '주문가구', '냉장고장', '부엌가구', '아일랜드'];

  P.buildSettingsForm = function (ctx, body, settings, names) {
    var versions = settings.price_versions || [];
    var v = versions.length ? versions[versions.length - 1] : { effective_date: '', rates: {}, extras: [], as_items: [], freight: {} };
    var rules = settings.category_rules || [];
    var cats = {};
    MAIN_CATS.forEach(function (k) { cats[k] = 1; });   // 시안 1203 — 큰 분류를 이 차례로 먼저
    Object.keys(v.rates || {}).forEach(function (k) { cats[k] = 1; });
    rules.forEach(function (r) { if (r.category) cats[r.category] = 1; });
    delete cats[NOT_PAY];
    S.settings = settings;
    body.textContent = '';
    add(body, rateBox(versions, v, cats), extraBox(v), P.buildFreightBox(ctx, body, settings, v),
      ruleBox(rules, Object.keys(cats).concat([NOT_PAY])), P.buildAsBox(v), P.buildWorkersBox(settings, names || []),
      typeof P.buildBranchBox === 'function' ? P.buildBranchBox(ctx, settings, names || []) : null,   // 지사 실측비 · 운영비용
      typeof P.buildPhoneBox === 'function' ? P.buildPhoneBox(settings) : null);   // ⑥ 기사님 폰에 보일 범위
    if (body.dataset.ipBound !== '1') {   // 화면을 다시 열어도 리스너는 한 번만
      body.dataset.ipBound = '1';
      body.addEventListener('click', function (e) { onBodyClick(e, body); });
      body.addEventListener('focusin', function (e) {   // ① 에 새로 넣은 분류도 고를 수 있게 그때그때 채운다
        var sel = e.target.closest('[data-ip-rcat]');
        if (sel) fillCats(sel, catNames(body), sel.value);
      });
      body.addEventListener('change', function (e) {
        var cb = e.target.closest('[data-ip-free]');
        if (cb) cb.closest('tr').querySelector('[data-ip-from]').hidden = !cb.checked;
      });
    }
    P.bindSettingsExtra(body);
    P.runFreightPreview(ctx, body);
  };

  function onBodyClick(e, body) {
    var t = e.target;
    var append = function (attr, row) {
      body.querySelector('[' + attr + ']').appendChild(row);
      var first = row.querySelector('input[type=text], input:not([type])');
      if (first) first.focus();
    };
    if (t.closest('[data-ip-del]')) { t.closest('tr').remove(); return; }
    if (t.closest('[data-ip-add-rate]')) append('data-ip-rates', rateRow('', '', true));
    else if (t.closest('[data-ip-add-extra]')) append('data-ip-extras', extraRow({}, true));
    else if (t.closest('[data-ip-add-rule]')) append('data-ip-rules', ruleRow({}, catNames(body)));
    var mv = t.closest('[data-ip-up], [data-ip-down]');
    if (mv) {
      var r = mv.closest('tr');
      if (mv.hasAttribute('data-ip-up') && r.previousElementSibling) r.parentNode.insertBefore(r, r.previousElementSibling);
      else if (mv.hasAttribute('data-ip-down') && r.nextElementSibling) r.parentNode.insertBefore(r.nextElementSibling, r);
      mv.focus();
    }
  }

  /* ═══════════════ 모으기 ═══════════════ */

  P.collectSettingsForm = function (body, settings) {
    var q = function (sel) { return Array.prototype.slice.call(body.querySelectorAll(sel)); };
    var val = S.val, money = S.money;
    var rates = {};
    q('[data-ip-rate-row]').forEach(function (r) {
      var name = r.getAttribute('data-ip-cat-name') || val(r, 'data-ip-cat'); if (!name) return;
      if (name in rates) throw new Error("단가표에 '" + name + "' 분류가 두 번 있습니다.");
      var n = money(val(r, 'data-ip-rate'), "'" + name + "' 단가");
      if (n === null) return;   // 단가를 비워 둔 분류는 단가표에 넣지 않는다(그 분류 줄은 '단가 없음'으로 확인 필요에 뜬다)
      rates[name] = n;
    });
    var extras = q('[data-ip-extra-row]').map(function (r) {
      var label = r.getAttribute('data-ip-label-name') || val(r, 'data-ip-label');
      if (!label) throw new Error('추가 항목 이름을 적어 주세요.');
      var free = r.querySelector('[data-ip-free]').checked, price = money(val(r, 'data-ip-price'), "'" + label + "' 단가");
      return { key: r.getAttribute('data-ip-key'), label: label, unit_price: free ? (price || 0) : price === null ? NaN : price,
        unit: val(r, 'data-ip-unit') || EXTRA_UNIT, free_amount: free };
    });
    var x = P.collectSettingsExtra(body, settings);
    [extras, x.as_items].forEach(function (l) { l.forEach(function (it) { if (Number.isNaN(it.unit_price) || Number.isNaN(it.amount)) throw new Error("'" + it.label + "' 금액을 적어 주세요."); }); });
    var date = val(body, 'data-ip-date'), minText = val(body, 'data-ip-min'), minDay = minText === '' ? MIN_DAY_UNITS : Number(minText);
    if (!(minDay > 0 && minDay <= 20 && minDay * 2 === Math.round(minDay * 2))) throw new Error('하루 최소 자수는 0.5자부터 20자까지, 0.5자 단위로 적어 주세요.');
    var versions = (settings.price_versions || []).filter(function (v) { return v.effective_date !== date; });
    var hadVersion = (settings.price_versions || []).length > 0;
    if (hadVersion || Object.keys(rates).length || extras.length || x.as_items.length) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('① 단가표의 적용 시작일을 골라 주세요.');
      var ver = { effective_date: date, min_day_units: minDay, rates: rates, extras: extras, as_items: x.as_items };
      if (Object.keys(x.freight).length) ver.freight = x.freight;
      versions.push(ver);
    }
    var rules = q('[data-ip-rule-row]').map(function (r) {
      var c = val(r, 'data-ip-contains'), cat = val(r, 'data-ip-rcat');
      if (!c || !cat) throw new Error('분류 규칙의 글자와 분류를 모두 넣어 주세요.');
      return { contains: c, category: cat };
    });
    // 높이 조건은 화면에서 고치지 않는다 — 읽은 값을 그대로 돌려보낸다(없으면 JSON 에서 빠져 서버 처음 값).
    var out = { price_versions: versions, category_rules: rules, height_rules: settings.height_rules, workers: x.workers, origin: x.origin };
    // ⑥ 기사님 폰에 보일 범위(phone_level · office_phone · pay_day) — installer-pay-settings-phone.js
    return typeof P.collectPhone === 'function' ? Object.assign(out, P.collectPhone(body)) : out;
  };

  P.rules = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
