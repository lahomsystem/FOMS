/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면의 ③ 운임표 · ⑤ AS 항목 · 기사님별 지급 방식 · 지난 버전 보기(시안 1220~1283).
 *
 * 공용 조각(P.ipSet)은 installer-pay-settings-rules.js 가 만든다. 여기 함수는 그 파일의 P.buildSettingsForm 이 부른다.
 * **운임 금액은 서버가 셈한다** — [바로 계산해 보기]는 POST /settings/freight-preview 를 부르고, 화면은 그 금액만 쓴다.
 * 풀이 글(기본 + 몇 번 × 얼마)은 칸에 적힌 값으로 보여 주기만 한다. 칸을 고칠 때마다 0.3초 기다렸다 한 번 묻고,
 * 늦게 온 앞 답은 순번으로 버린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var PREVIEW_KM = ['79.4', '85.6', '95', '96', '200'];
  var FREIGHT_FIELDS = [
    ['free_km', '이 거리 미만은 운임 없음', 'km'], ['base', '그 거리부터 기본 운임', '원'], ['step_km', '넘은 거리 몇 km마다 더할지', 'km'],
    ['step_pay', '한 번에 더하는 금액', '원'], ['round_up_km', '남은 거리가 이만큼 이상이면 한 번 더', 'km'],
  ];
  var PAY_CHOICES = ['WITHHOLD_3_3', 'VAT_10', 'NONE', ''];
  var AS_NOTES = [
    'AS 방문 줄은 자수가 아니라 이 금액이 그 줄의 시공비가 됩니다.',
    'AS 줄은 5자까지 채우는 자수에 넣지 않습니다.',
    '이 방문 장소도 그날 가장 먼 곳 운임 계산에 들어갑니다. 운임은 하루에 한 번만 붙습니다.',
    '목록에 없는 금액은 확인 필요의 AS 줄에서 직접 넣을 수 있습니다.',
  ];
  var S = function () { return P.ipSet; };
  var seq = 0, timer = null, radioSeq = 0;

  /* ═══════════════ ③ 운임표 ═══════════════ */

  P.buildFreightBox = function (ctx, body, settings, v) {
    var s = S(), f = v.freight || {}, origin = settings.origin || {};
    var box = s.box('③ 운임표', '기준 주소에서 현장까지 자동차 길 거리(편도)로 셉니다. 하루에 한 번, 그날 가장 먼 현장 기준입니다.');
    var addr = s.inp('text', origin.address, 'data-ip-origin', '기준 주소', '기준 주소');
    addr.id = 'foms-settle-ip-origin';
    addr.setAttribute('data-ip-origin-prev', origin.address || '');
    var lab = el('label', '', '기준 주소'); lab.htmlFor = addr.id;
    add(box, add(el('div', 's-ip-set-field'), lab, addr), el('p', 's-ip-set-help', '주소를 바꾸면 거리는 밤에 한 번 다시 잽니다.'));
    var t = el('table', 's-ip-set-tbl s-ip-set-tbl--fr'), tb = el('tbody');
    FREIGHT_FIELDS.forEach(function (d) {
      var tr = el('tr'); tr.setAttribute('data-ip-fr', d[0]);
      var i = s.inp('num', f[d[0]], 'data-ip-frin', d[1], '처음 값');
      if (d[2] === 'km') i.classList.add('s-ip-set-in--km');
      tb.appendChild(add(tr, s.td('', d[1]), s.td('num', i, ' ' + d[2])));
    });
    tb.appendChild(add(el('tr'), s.td('', '거리 소수점'), s.td('num', P.chip('반올림해서 km로 셉니다', 'info'))));
    add(box, add(t, tb), el('p', 's-ip-set-help', '비워 둔 칸은 처음 값으로 셉니다.'));

    var calc = el('div', 's-ip-set-calc'); calc.setAttribute('data-ip-calc', '1');
    var km = el('input', 's-ip-in s-ip-set-in s-ip-set-km');
    km.type = 'number'; km.step = '0.1'; km.min = '0'; km.value = PREVIEW_KM[1]; km.id = 'foms-settle-ip-ckm'; km.setAttribute('data-ip-km', '1');
    var kl = el('label', '', '거리'); kl.htmlFor = km.id;
    var cr = add(el('div', 's-ip-set-cr'), kl, km, ' km');
    PREVIEW_KM.forEach(function (n) { var b = s.btn(n, null, 'sm'); b.setAttribute('data-ip-km-pick', n); cr.appendChild(b); });
    var out = el('div', 's-ip-set-out'); out.setAttribute('data-ip-calc-out', '1'); out.setAttribute('aria-live', 'polite');
    add(box, add(calc, el('h4', '', '바로 계산해 보기'), cr, out));

    if (body.dataset.ipFrBound !== '1') {
      body.dataset.ipFrBound = '1';
      body.addEventListener('input', function (e) {
        if (e.target.closest('[data-ip-calc]') || e.target.closest('[data-ip-frin]')) schedule(ctx, body);
      });
      body.addEventListener('click', function (e) {
        var pick = e.target.closest('[data-ip-km-pick]');
        if (!pick) return;
        body.querySelector('[data-ip-km]').value = pick.getAttribute('data-ip-km-pick');
        P.runFreightPreview(ctx, body);
      });
    }
    return box;
  };

  function collectFreight(scope) {
    var out = {};
    scope.querySelectorAll('[data-ip-fr]').forEach(function (r) {
      var n = P.parseWon(S().val(r, 'data-ip-frin'));
      if (n !== null && !Number.isNaN(n)) out[r.getAttribute('data-ip-fr')] = n;
    });
    return out;
  }
  function schedule(ctx, body) {
    clearTimeout(timer);
    timer = setTimeout(function () { P.runFreightPreview(ctx, body); }, 300);
  }

  /** 풀이 글 — 다섯 칸이 다 차 있을 때만 셈 과정을 펼친다. 금액은 늘 서버 값. */
  function explain(out, raw, km, fee, r) {
    var won = P.won, br = function () { return el('br'); };
    out.textContent = '';
    var full = ['free_km', 'base', 'step_km', 'step_pay', 'round_up_km'].every(function (k) { return k in r; }) && r.step_km >= 1;
    if (full && km < r.free_km) {
      add(out, raw + 'km는 반올림해 ', el('b', '', km + 'km'), '이고, ' + r.free_km + 'km보다 가까워서 운임이 없습니다.', br());
    } else {
      add(out, raw + 'km → 반올림 ', el('b', '', km + 'km'), br());
      if (full) {
        var over = km - r.free_km, q = Math.floor(over / r.step_km), rem = over % r.step_km;
        add(out, '기본 ' + won(r.base) + '원 + (' + r.free_km + 'km를 넘은 ' + over + 'km를 ' + r.step_km + 'km씩 끊어 ' + q + '번 × ' + won(r.step_pay) + '원) + (남은 ' + rem + 'km는 ' + r.round_up_km + 'km ' +
          (rem >= r.round_up_km ? '이상이라 1번 더 ' + won(r.step_pay) + '원' : '미만이라 더하지 않음') + ')', br());
      } else {
        add(out, '비워 둔 칸은 처음 값으로 셉니다.', br());
      }
    }
    add(out, '운임 ', el('b', 's-ip-set-big', won(fee) + '원'));
  }

  P.runFreightPreview = async function (ctx, body) {
    clearTimeout(timer);
    var out = body.querySelector('[data-ip-calc-out]'), kmIn = body.querySelector('[data-ip-km]');
    if (!out || !kmIn) return;
    var raw = kmIn.value.trim(), n = Number(raw), my = (seq += 1);
    if (!raw || !isFinite(n) || n < 0) { out.textContent = '거리를 숫자로 적어 주세요.'; return; }
    var rule = collectFreight(body);
    try {
      var res = await P.request('POST', ctx.urls.freight, { km: n, rule: rule });
      if (my !== seq) return;   // 그사이 다시 물었다 — 늦게 온 답은 버린다
      explain(out, raw, res.data.km, res.data.freight, rule);
    } catch (err) {
      if (my === seq) out.textContent = err.message;
    }
  };

  /* ═══════════════ ⑤ AS 항목 ═══════════════ */

  function asRow(x) {
    var s = S(), tr = el('tr'); tr.setAttribute('data-ip-as-row', '1'); tr.setAttribute('data-ip-key', x.key || s.newKey());
    return add(tr, s.td('', s.inp('text', x.label, 'data-ip-label', 'AS 항목 이름', '항목 이름')),
      s.td('num', s.inp('num', x.amount, 'data-ip-price', (x.label || '새 항목') + ' 금액', '원')),
      s.td('', s.btn('지우기', 'data-ip-as-del', 'sm', true)));
  }
  function asEmpty(tb) {
    var empty = tb.querySelector('[data-ip-as-empty]'), has = !!tb.querySelector('[data-ip-as-row]');
    if (has && empty) empty.remove();
    if (!has && !empty) {
      var tr = el('tr'); tr.setAttribute('data-ip-as-empty', '1');
      var c = el('td', 's-ip-set-muted', '항목이 없습니다. [+ 항목 추가]를 눌러 주세요.'); c.colSpan = 3;
      tb.appendChild(add(tr, c));
    }
  }

  P.buildAsBox = function (v) {
    var s = S(), box = s.box('⑤ AS 항목', 'AS 방문 줄에서 고를 수 있는 항목과 금액입니다. 부가세 별도.', 's-ip-set-box--wide');
    var t = s.table(['항목 이름', '#금액(원)', ''], 'data-ip-as');
    (v.as_items || []).forEach(function (x) { t.body.appendChild(asRow(x)); });
    asEmpty(t.body);
    var notes = el('ul', 's-ip-set-notes');
    var min = v.min_day_units || 5;   // 그 판의 하루 최소 자수(시안 글은 5자)
    AS_NOTES.forEach(function (n) { notes.appendChild(el('li', '', n.replace('5자', min + '자'))); });
    var left = add(el('div', ''), t.table, s.acts(s.btn('+ 항목 추가', 'data-ip-add-as', '', true), s.btn('저장', 'data-ip-save', 'pri')));
    return add(box, add(el('div', 's-ip-set-aswrap'), left, notes));
  };

  /* ═══════════════ 기사님별 지급 방식 ═══════════════ */

  function payNote(t) {
    if (P.TAX_NOTES[t]) return P.TAX_NOTES[t];
    return t === 'NONE' ? '세금을 떼지도 더하지도 않고 합계를 그대로 지급합니다.' : '지급 방식을 고르면 계산 방법이 여기 나옵니다.';
  }
  // 로그인 계정 칸 — 시공팀 계정만. 안 이은 줄은 이름이 똑같은 계정이 하나뿐이면 골라 두고, 저장해야 이어진다.
  function accountPick(w, used) {
    var accts = P.ipAccounts || [], sel = el('select', 's-ip-set-acct'), uid = w.user_id, auto = false;
    sel.setAttribute('data-ip-uid-pick', '1'); sel.setAttribute('aria-label', w.name + ' 기사님 로그인 계정');
    if (uid == null) {
      var same = accts.filter(function (a) { return a.name === w.name && !used[a.id]; });
      if (same.length === 1) { uid = same[0].id; auto = true; used[uid] = 1; }
    }
    var opt = function (v, t) { var o = el('option', '', t); o.value = v; o.selected = String(uid) === v; sel.appendChild(o); };
    opt('null', '계정 잇지 않음');
    accts.forEach(function (a) { opt(String(a.id), a.name + ' (' + a.username + ')'); });
    if (uid != null && !accts.some(function (a) { return a.id === uid; })) opt(String(uid), '지금 시공팀이 아닌 계정');
    return add(el('div', 's-ip-set-acctwrap'), sel, auto ? el('span', 's-ip-set-acct-hint', '이름이 같아 골라 두었습니다. 저장해야 이어집니다.') : null);
  }
  function workerRow(w, used) {
    var s = S(), tr = el('tr'); tr.setAttribute('data-ip-worker', w.name);
    if (w.known) tr.setAttribute('data-ip-known', '1');
    var name = add(el('td', 'nm'), el('b', '', w.name), w.user_id != null ? P.chip('계정 연결됨', 'ok') : null, accountPick(w, used));
    var radios = el('span', 's-ip-set-radios'), group = 'foms-settle-ip-pay-' + (radioSeq += 1);
    PAY_CHOICES.forEach(function (c) {
      var l = el('label', ''), rd = el('input');
      rd.type = 'radio'; rd.value = c; rd.name = group; rd.checked = (w.tax_type || '') === c;
      radios.appendChild(add(l, rd, c ? P.TAX_LABELS[c] : '정하지 않음'));
    });
    var note = el('td', 's-ip-set-note', payNote(w.tax_type || '')); note.setAttribute('data-ip-pay-note', '1');
    return add(tr, name, s.td('', radios), note);
  }

  P.buildWorkersBox = function (settings, names) {
    var s = S(), box = s.box('기사님별 지급 방식', '기사님 이름은 출고 설정에서 가져옵니다. 여기서는 로그인 계정, 지급 방식, 지역 운임표를 정합니다. 계정을 이은 기사님만 폰에서 내 시공비를 볼 수 있습니다. 출고 설정에 없는 이름은 확인 필요로 나옵니다.', 's-ip-set-box--wide');
    var t = s.table(['기사님 · 로그인 계정', '지급 방식', '계산'], 'data-ip-workers'), known = {}, used = {};
    (settings.workers || []).forEach(function (w) { if (w.user_id != null) used[w.user_id] = 1; });
    var put = function (w) { t.body.appendChild(workerRow(w, used)); if (P.regionRow) t.body.appendChild(P.regionRow(w)); };   // 지역 운임표 줄은 기사님 줄 바로 아래
    (settings.workers || []).forEach(function (w) { known[w.name] = 1; put(Object.assign({ known: true }, w)); });
    names.forEach(function (n) { if (!known[n]) put({ name: n, aliases: [], tax_type: null, user_id: null }); });
    if (!t.body.children.length) {
      var c = el('td', 's-ip-set-muted', '기사님 이름이 아직 없습니다. 출고 설정에서 기사님을 넣어 주세요.'); c.colSpan = 3;
      t.body.appendChild(add(el('tr'), c));
    }
    return add(box, t.table);
  };

  /* ═══════════════ 지난 버전 보기 ═══════════════ */

  function historyList(box) {
    var vs = ((S().settings || {}).price_versions || []).slice().reverse();
    box.textContent = '';
    if (!vs.length) { box.appendChild(el('p', 's-ip-set-muted', '아직 저장한 버전이 없습니다.')); return; }
    var t = S().table(['적용 시작일', '1자 단가', '추가 · AS'], null);
    vs.forEach(function (v, i) {
      var rates = Object.keys(v.rates || {}).map(function (k) { return k + ' ' + P.won(v.rates[k]) + '원'; }).join(' · ') || '없음';
      var day = add(el('td', ''), el('b', '', v.effective_date), i === 0 ? P.chip('가장 새 표', 'ok') : null);
      t.body.appendChild(add(el('tr'), day, el('td', '', rates), el('td', '', '추가 항목 ' + (v.extras || []).length + '개 · AS 항목 ' + (v.as_items || []).length + '개')));
    });
    box.appendChild(t.table);
  }

  /* ═══════════════ 클릭 · 모으기 ═══════════════ */

  function onClick(e) {
    var body = e.currentTarget, t = e.target;
    if (t.closest('[data-ip-add-as]')) {
      var tb = body.querySelector('[data-ip-as]'), row = asRow({});
      tb.appendChild(row); asEmpty(tb); row.querySelector('[data-ip-label]').focus();
    } else if (t.closest('[data-ip-as-del]')) {
      var tb2 = t.closest('tbody'); t.closest('tr').remove(); asEmpty(tb2);
    } else if (t.closest('[data-ip-history]')) {
      var b = t.closest('[data-ip-history]'), box = body.querySelector('[data-ip-history-box]');
      box.hidden = !box.hidden;
      if (!box.hidden) historyList(box);
      b.textContent = box.hidden ? '지난 버전 보기' : '지난 버전 닫기';
    }
  }
  function onChange(e) {
    var rd = e.target.closest('[data-ip-workers] input[type=radio]');
    if (rd) rd.closest('tr').querySelector('[data-ip-pay-note]').textContent = payNote(rd.value);
  }
  P.bindSettingsExtra = function (body) {
    if (body.dataset.ipExBound === '1') return;
    body.dataset.ipExBound = '1';
    body.addEventListener('click', onClick);
    body.addEventListener('change', onChange);
  };

  P.collectSettingsExtra = function (body, settings) {
    var s = S(), q = function (sel) { return Array.prototype.slice.call(body.querySelectorAll(sel)); };
    var asItems = q('[data-ip-as-row]').map(function (r) {
      var label = s.val(r, 'data-ip-label'); if (!label) throw new Error('⑤ AS 항목 이름을 적어 주세요.');
      var amount = s.money(s.val(r, 'data-ip-price'), "'" + label + "' 금액");
      return { key: r.getAttribute('data-ip-key'), label: label, amount: amount === null ? NaN : amount };
    });
    // 옛 이름 칸은 화면에서 뺐다(시안) — 저장된 옛 이름은 그대로 다시 보내 잃지 않는다.
    var workers = [], saved = {}, branches = P.collectBranches ? P.collectBranches(body) : null;
    (settings.workers || []).forEach(function (w) { if (w && w.name) saved[w.name] = w.aliases || []; });
    if (!branches) {   // 지사 상자가 없으면 저장된 지사 설정을 그대로 다시 보내 잃지 않는다
      branches = {};
      (settings.workers || []).forEach(function (w) { if (w && w.branch) branches[w.name] = w.branch; });
    }
    q('[data-ip-worker]').forEach(function (r) {
      var name = r.getAttribute('data-ip-worker'), pick = r.querySelector('input[type=radio]:checked');
      var aliases = (saved[name] || []).slice();
      var pickU = r.querySelector('[data-ip-uid-pick]'), uid = pickU && pickU.value !== 'null' ? pickU.value : '';
      var regions = P.collectRegions ? P.collectRegions(r) : [];   // 지역 운임표(없으면 빈 목록 = 거리 운임)
      if (!r.hasAttribute('data-ip-known') && !(pick && pick.value) && !uid && !aliases.length && !regions.length && !branches[name]) return;   // 건드리지 않은 새 이름은 저장하지 않는다
      var row = { name: name, aliases: aliases, tax_type: pick && pick.value ? pick.value : null, user_id: uid ? parseInt(uid, 10) : null,
        freight_regions: regions };
      if (branches[name]) row.branch = branches[name];
      workers.push(row);
    });
    var addr = s.val(body, 'data-ip-origin'), old = settings.origin || {};
    var origin = addr === (old.address || '')
      ? { address: addr, lat: old.lat == null ? null : old.lat, lng: old.lng == null ? null : old.lng }
      : { address: addr, lat: null, lng: null };
    return { as_items: asItems, freight: collectFreight(body), workers: workers, origin: origin };
  };

  P.settingsExtra = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
