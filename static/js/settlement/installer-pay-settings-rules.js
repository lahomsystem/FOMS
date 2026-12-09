/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 창의 칸(설계서 §5.2.2 · 시안 설정 화면).
 *
 * 설정 한 벌(`price_versions` · `category_rules` · `workers` · `origin`)을 칸으로 그리고(build), 칸에서 다시 설정 모양으로
 * 모은다(collect). 칸의 값은 DOM 이 들고 있다(data-ip-* 훅) — 따로 상태 복사본을 두지 않는다.
 * 틀린 칸이 있으면 collect 가 한글 안내를 단 Error 를 던지고, 저장은 설정 창(installer-pay-settings.js)이 맡는다.
 * 운임은 서버가 셈한다 — [바로 계산해 보기]는 서버 미리보기를 부른다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var FREIGHT_FIELDS = [
    ['free_km', '이 거리보다 가까우면 운임 없음', 'km'], ['base', '기본 운임', '원'], ['step_km', '넘은 거리를 끊는 단위', 'km'],
    ['step_pay', '한 단위마다 더하는 돈', '원'], ['round_up_km', '남은 거리가 이 이상이면 한 단위 더', 'km'],
  ];
  var PREVIEW_KM = [79.4, 85.6, 95, 96, 200];
  var PAY_CHOICES = [['WITHHOLD_3_3', '3.3% 떼고 지급'], ['VAT_10', '세금계산서'], ['', '정하지 않음']];

  function newKey() { return 'k' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36); }

  function input(type, value, attr, ph) {
    var i = el('input', 's-ip-in s-ip-in--' + type);
    i.type = type === 'num' ? 'text' : type;
    if (type === 'num') i.inputMode = 'numeric';
    i.value = value == null ? '' : String(value);
    if (attr) i.setAttribute(attr, '1');
    if (ph) i.placeholder = ph;
    return i;
  }
  function button(text, attr, cls) {
    var b = el('button', 's-ops-btn s-ops-btn--xs ' + (cls || ''), text);
    b.type = 'button'; if (attr) b.setAttribute(attr, '1');
    return b;
  }
  function section(title, hint, extra) {
    var box = el('section', 's-ip-sec' + (extra ? ' ' + extra : ''));
    add(box, el('h4', '', title));
    if (hint) add(box, el('p', 's-ip-hint', hint));
    return box;
  }
  function list(attr) { var l = el('div', 's-ip-slist'); l.setAttribute(attr, '1'); return l; }
  function row() { return el('div', 's-ip-srow'); }
  function delBtn() { return button('지우기', 'data-ip-del'); }

  /* ═══════════════ 줄 만들기 ═══════════════ */

  function rateRow(name, price) { return add(row(), input('text', name, 'data-ip-cat', '분류 이름'), input('num', price, 'data-ip-rate', '원'), delBtn()); }
  function extraRow(x) {
    var r = row(); r.setAttribute('data-ip-key', x.key || newKey());
    var free = el('label', 's-ip-chk'); var cb = el('input'); cb.type = 'checkbox'; cb.checked = !!x.free_amount; cb.setAttribute('data-ip-free', '1');
    add(free, cb, ' 금액을 그때그때 적음');
    return add(r, input('text', x.label, 'data-ip-label', '이름'), input('num', x.unit_price, 'data-ip-price', '원'), free, delBtn());
  }
  function asRow(x) {
    var r = row(); r.setAttribute('data-ip-key', x.key || newKey());
    return add(r, input('text', x.label, 'data-ip-label', '항목 이름'), input('num', x.amount, 'data-ip-price', '원'), delBtn());
  }
  function ruleRow(x, cats) {
    var c = input('text', x.category, 'data-ip-rcat', '분류'); c.setAttribute('list', 'foms-settle-ip-cats');
    var mv = el('span', 's-ip-mv'); add(mv, button('↑', 'data-ip-up'), button('↓', 'data-ip-down'));
    return add(row(), el('span', 's-ip-lbl', '이름에 이 글자가 있으면'), input('text', x.contains, 'data-ip-contains', '글자'), el('span', 's-ip-lbl', '→'), c, mv, delBtn());
  }
  function workerRow(w) {
    var r = row(); r.className += ' s-ip-wrow'; r.setAttribute('data-ip-worker', w.name);
    if (w.user_id != null) r.setAttribute('data-ip-uid', String(w.user_id));
    if (w.known) r.setAttribute('data-ip-known', '1');
    var radios = el('span', 's-ip-radios');
    PAY_CHOICES.forEach(function (c) {
      var l = el('label', 's-ip-chk'); var rd = el('input'); rd.type = 'radio'; rd.value = c[0]; rd.name = 'ip-pay-' + w.name;
      rd.checked = (w.tax_type || '') === c[0]; add(l, rd, ' ' + c[1]); radios.appendChild(l);
    });
    return add(r, el('b', 's-ip-wname', w.name), radios, input('text', (w.aliases || []).join(', '), 'data-ip-alias', '옛 이름(쉼표로 나눔)'));
  }

  /* ═══════════════ 그리기 ═══════════════ */

  /** 운임 칸 + 바로 계산해 보기. */
  function freightSection(ctx, v) {
    var sec = section('③ 운임표', '비워 두면 처음 값을 씁니다. 거리는 km 로 반올림해서 셉니다.');
    var f = v.freight || {};
    FREIGHT_FIELDS.forEach(function (d) {
      var r = row(); r.setAttribute('data-ip-fr', d[0]);
      add(r, el('span', 's-ip-lbl s-ip-lbl--wide', d[1]), input('num', f[d[0]], 'data-ip-frin'), el('span', 's-ip-unit', d[2]));
      sec.appendChild(r);
    });
    var calc = el('div', 's-ip-calc'); var out = el('span', 's-ip-calc-out', '거리를 고르면 운임이 나옵니다.');
    var km = input('num', '', 'data-ip-km', 'km');
    var go = function (n) {
      var kmNum = Number(String(n).replace(/[\s,]/g, ''));
      if (!isFinite(kmNum) || String(n).trim() === '') { out.textContent = '거리를 숫자로 적어 주세요.'; return; }
      P.request('POST', ctx.urls.freight, { km: kmNum, rule: collectFreight(sec) }).then(function (b) {
        out.textContent = b.data.km + 'km → 운임 ' + P.won(b.data.freight) + '원';
      }).catch(function (e) { out.textContent = e.message; });
    };
    add(calc, el('b', '', '바로 계산해 보기 '), km);
    var run = button('계산', null); run.addEventListener('click', function () { go(km.value); });
    calc.appendChild(run);
    PREVIEW_KM.forEach(function (n) { var b = button(n + 'km', null); b.addEventListener('click', function () { km.value = n; go(n); }); calc.appendChild(b); });
    add(calc, out);
    sec.appendChild(calc);
    return sec;
  }

  P.buildSettingsForm = function (ctx, body, settings, names) {
    var versions = settings.price_versions || [];
    var v = versions.length ? versions[versions.length - 1] : { effective_date: '', rates: {}, extras: [], as_items: [], freight: {} };
    var rules = settings.category_rules || [];
    var cats = {}; rules.forEach(function (r) { if (r.category) cats[r.category] = 1; });
    Object.keys(v.rates || {}).forEach(function (k) { cats[k] = 1; });
    delete cats['시공비 아님'];
    body.textContent = '';

    var s1 = section('① 단가표', '1자(30cm) 단가입니다. 부가세 별도.');
    var d = row(); d.setAttribute('data-ip-original', v.effective_date || '');
    add(d, el('span', 's-ip-lbl s-ip-lbl--wide', '적용 시작일'), input('date', v.effective_date, 'data-ip-date'));
    s1.appendChild(d);
    add(s1, el('p', 's-ip-hint', '날짜를 그대로 두면 지금 단가표를 고치고, 새 날짜로 바꾸면 새 단가표가 따로 생깁니다.'));
    var rl = list('data-ip-rates');
    Object.keys(cats).forEach(function (c) { rl.appendChild(rateRow(c, (v.rates || {})[c])); });
    add(s1, rl, button('+ 분류 추가', 'data-ip-add-rate'));

    var s2 = section('② 추가 항목표', '이름 · 단가를 정해 두면 날마다 골라 넣을 수 있습니다.(넣는 화면은 다음 단계)');
    var xl = list('data-ip-extras'); (v.extras || []).forEach(function (x) { xl.appendChild(extraRow(x)); });
    add(s2, xl, button('+ 추가 항목', 'data-ip-add-extra'));

    var s3 = freightSection(ctx, v);

    var s4 = section('④ 제품 이름 → 분류 규칙', '위에서부터 먼저 맞는 규칙이 이깁니다. 같은 글자를 두 번 쓸 수 없습니다.');
    var dl = el('datalist'); dl.id = 'foms-settle-ip-cats'; Object.keys(cats).concat(['시공비 아님']).forEach(function (c) { var o = el('option'); o.value = c; dl.appendChild(o); });
    var cl = list('data-ip-rules'); rules.forEach(function (r) { cl.appendChild(ruleRow(r)); });
    add(s4, dl, cl, button('+ 규칙 추가', 'data-ip-add-rule'));

    var s5 = section('⑤ AS 항목', 'AS 방문 한 건에 드리는 금액입니다.');
    var al = list('data-ip-as'); (v.as_items || []).forEach(function (x) { al.appendChild(asRow(x)); });
    add(s5, al, button('+ AS 항목', 'data-ip-add-as'));

    var s6 = section('기사님별 지급 방식', '기사님 이름은 출고 설정에서 가져옵니다.', 's-ip-sec--wide');
    var known = {}; (settings.workers || []).forEach(function (w) { known[w.name] = w; });
    var wl = list('data-ip-workers');
    (settings.workers || []).forEach(function (w) { wl.appendChild(workerRow(Object.assign({ known: true }, w))); });
    (names || []).forEach(function (n) { if (!known[n]) wl.appendChild(workerRow({ name: n, aliases: [], tax_type: null, user_id: null })); });
    add(s6, wl);
    Object.keys(P.TAX_NOTES).forEach(function (k) { s6.appendChild(el('p', 's-ip-hint', P.TAX_LABELS[k] + ' — ' + P.TAX_NOTES[k])); });
    var s7 = section('출발지', '거리는 이 주소에서 현장까지 잽니다. 거리 재기는 밤에 한 번 돌아갑니다.');
    var og = row(); add(og, input('text', (settings.origin || {}).address, 'data-ip-origin', '출발지 주소'));
    og.setAttribute('data-ip-origin-prev', (settings.origin || {}).address || ''); s7.appendChild(og);

    add(body, s1, s2, s3, s4, s5, s6, s7);
    if (body.dataset.ipBound !== '1') {   // 창을 다시 열어도 리스너는 한 번만
      body.dataset.ipBound = '1';
      body.addEventListener('click', function (e) { onBodyClick(e, body); });
    }
  };

  function onBodyClick(e, body) {
    var t = e.target;
    var addTo = function (attr, make) { body.querySelector('[' + attr + ']').appendChild(make()); };
    if (t.closest('[data-ip-del]')) { t.closest('.s-ip-srow').remove(); return; }
    if (t.closest('[data-ip-add-rate]')) addTo('data-ip-rates', function () { return rateRow('', ''); });
    else if (t.closest('[data-ip-add-extra]')) addTo('data-ip-extras', function () { return extraRow({}); });
    else if (t.closest('[data-ip-add-as]')) addTo('data-ip-as', function () { return asRow({}); });
    else if (t.closest('[data-ip-add-rule]')) addTo('data-ip-rules', function () { return ruleRow({}); });
    var mv = t.closest('[data-ip-up], [data-ip-down]');
    if (mv) {
      var r = mv.closest('.s-ip-srow');
      if (mv.hasAttribute('data-ip-up') && r.previousElementSibling) r.parentNode.insertBefore(r, r.previousElementSibling);
      else if (mv.hasAttribute('data-ip-down') && r.nextElementSibling) r.parentNode.insertBefore(r.nextElementSibling, r);
    }
  }

  /* ═══════════════ 모으기 ═══════════════ */

  function val(row, attr) { var n = row.querySelector('[' + attr + ']'); return n ? n.value.trim() : ''; }
  function money(text, label) {
    var n = P.parseWon(text);
    if (Number.isNaN(n)) throw new Error(label + '을 숫자로 적어 주세요.');
    return n;
  }
  function collectFreight(scope) {
    var out = {};
    scope.querySelectorAll('[data-ip-fr]').forEach(function (r) {
      var n = P.parseWon(val(r, 'data-ip-frin'));
      if (n !== null && !Number.isNaN(n)) out[r.getAttribute('data-ip-fr')] = n;
    });
    return out;
  }

  P.collectSettingsForm = function (body, settings) {
    var q = function (sel) { return Array.prototype.slice.call(body.querySelectorAll(sel)); };
    var rates = {};
    q('[data-ip-rates] .s-ip-srow').forEach(function (r) {
      var name = val(r, 'data-ip-cat'); if (!name) return;
      if (name in rates) throw new Error("단가표에 '" + name + "' 분류가 두 번 있습니다.");
      var n = money(val(r, 'data-ip-rate'), "'" + name + "' 단가");
      if (n === null) return;   // 단가를 비워 둔 분류는 단가표에 넣지 않는다(그 분류 줄은 '단가 없음'으로 확인 필요에 뜬다)
      rates[name] = n;
    });
    var extras = q('[data-ip-extras] .s-ip-srow').map(function (r) {
      var label = val(r, 'data-ip-label'); if (!label) throw new Error('추가 항목 이름을 적어 주세요.');
      var free = r.querySelector('[data-ip-free]').checked, price = money(val(r, 'data-ip-price'), "'" + label + "' 단가");
      return { key: r.getAttribute('data-ip-key'), label: label, unit_price: free ? (price || 0) : price === null ? NaN : price, free_amount: free };
    });
    var asItems = q('[data-ip-as] .s-ip-srow').map(function (r) {
      var label = val(r, 'data-ip-label'); if (!label) throw new Error('AS 항목 이름을 적어 주세요.');
      var amount = money(val(r, 'data-ip-price'), "'" + label + "' 금액");
      return { key: r.getAttribute('data-ip-key'), label: label, amount: amount === null ? NaN : amount };
    });
    [extras, asItems].forEach(function (l) { l.forEach(function (x) { if (Number.isNaN(x.unit_price) || Number.isNaN(x.amount)) throw new Error("'" + x.label + "' 금액을 적어 주세요."); }); });
    var date = val(body, 'data-ip-date');
    var versions = (settings.price_versions || []).filter(function (v) { return v.effective_date !== date; });
    var hadVersion = (settings.price_versions || []).length > 0;
    if (hadVersion || Object.keys(rates).length || extras.length || asItems.length) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('적용 시작일을 골라 주세요.');
      var ver = { effective_date: date, rates: rates, extras: extras, as_items: asItems };
      var fr = collectFreight(body);
      if (Object.keys(fr).length) ver.freight = fr;
      versions.push(ver);
    }
    var rules = q('[data-ip-rules] .s-ip-srow').map(function (r) {
      var c = val(r, 'data-ip-contains'), cat = val(r, 'data-ip-rcat');
      if (!c || !cat) throw new Error('분류 규칙의 글자와 분류를 모두 적어 주세요.');
      return { contains: c, category: cat };
    });
    var prev = {}; (settings.workers || []).forEach(function (w) { prev[w.name] = w; });
    var workers = [];
    q('[data-ip-workers] .s-ip-srow').forEach(function (r) {
      var name = r.getAttribute('data-ip-worker'), pick = r.querySelector('input[type=radio]:checked');
      var aliases = val(r, 'data-ip-alias').split(',').map(function (s) { return s.trim(); }).filter(Boolean);
      var uid = r.getAttribute('data-ip-uid');
      if (!r.hasAttribute('data-ip-known') && !(pick && pick.value) && !aliases.length) return;   // 건드리지 않은 새 이름은 저장하지 않는다
      workers.push({ name: name, aliases: aliases, tax_type: pick && pick.value ? pick.value : null, user_id: uid ? parseInt(uid, 10) : null });
    });
    var addr = val(body, 'data-ip-origin'), old = settings.origin || {};
    var origin = addr === (old.address || '') ? { address: addr, lat: old.lat == null ? null : old.lat, lng: old.lng == null ? null : old.lng } : { address: addr, lat: null, lng: null };
    return { price_versions: versions, category_rules: rules, workers: workers, origin: origin };
  };

  P.rules = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
