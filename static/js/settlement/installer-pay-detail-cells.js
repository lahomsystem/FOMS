/**
 * 정산 대시보드 · 탭 "설치 시공비" — 오른쪽 내역 창의 내역 표(시안 .det · 8칸).
 *
 * 칸: 날짜 · 주문 · 고객 · 제품 · 자수 · 시공비 · 추가 · 운임 · 합계. 하루 묶음의 첫 줄에만 날짜 · 5자 채움 · 운임이 붙는다.
 * 누르면 열리는 것: 시공비 금액 → 품목 고치기 창, 운임 금액 → 운임 고치기 창, "5자까지 +n자" → 채움 고치기 창,
 * [자동으로 되돌리기] → 까닭을 묻고 고친 입력을 무효로, [+ 추가] → 그 줄의 주문 · 품목을 실은 추가 금액 창, AS 줄 금액 → AS 확인 창.
 * 정한 시공자 · 분류 표시는 installer-pay-detail-picks.js.
 * 고치기 · 추가 창은 installer-pay-override.js · extra.js · issues.js 의 열기 함수를 그대로 부른다.
 * 돈 셈은 하지 않는다 — 서버가 준 숫자를 그대로 그린다(자수 모자람 "+n자"만 보이는 글로 센다).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var COLS = [['날짜', 0], ['주문 · 고객', 0], ['제품', 0], ['자수', 1], ['시공비', 1], ['추가', 0], ['운임', 1], ['합계', 1]];
  var DAY_MIN_UNITS = 5;   // 서버가 그날 최소 자수(d.min_units)를 안 준 옛 자료에만 쓰는 대체값(서버 days.DEFAULT_MIN_DAY_UNITS)
  var SVG = 'http://www.w3.org/2000/svg';

  function td(cls) { return el('td', cls || ''); }
  function small(text) { return el('span', 's-ipp-small', text); }

  /** 기존 열기 단추(고치기 창 · 채움 · 운임)를 시안 모양(금액 밑줄 글 · 노란 알약)으로 바꿔 입힌다 — 누르면 여는 일은 그대로. */
  function redress(btn, cls, text, label) {
    btn.className = cls;
    btn.textContent = text;
    if (label) btn.setAttribute('aria-label', label);
    return btn;
  }

  /** 금액 칸 — 열린 달은 눌러서 고치는 밑줄 글, 마감한 달은 그냥 글. */
  function money(ctx, make, amount, label) {
    var text = won(amount);
    if (!P.canWrite(ctx)) return el('span', 's-ipp-amt', text);
    return redress(make(), 's-ipp-amtlink', text, label);
  }

  /** 노란 알약(5자 채움 · 보류) — 열린 달은 눌러서 고치기 창. */
  function chipButton(ctx, make, text, tip) {
    if (!P.canWrite(ctx)) return P.chip(text, 'warn', tip);
    var b = redress(make(), 's-ip-chip s-ip-chip--warn s-ipp-chipbtn', text, text + ' 고치기');
    b.title = tip;
    return b;
  }

  function undoButton(ctx, p, day, entryId, what) {
    var b = el('button', 's-ipp-addbtn s-ipp-undo', '자동으로 되돌리기');
    b.type = 'button';
    b.addEventListener('click', function () {
      P.askReason(ctx, {
        title: what + ' 자동으로 되돌리기', sub: p.worker + ' · ' + P.shortDay(day), okText: '되돌리기',
        line: '직접 고친 금액을 지우고 자동으로 셈한 금액으로 돌립니다.',
        run: function (reason) { return P.request('POST', ctx.urls.entries + '/' + entryId + '/void', { reason: reason }); },
      });
    });
    return b;
  }

  /** 직접 고친 금액 밑: 원래 금액(줄 그음) · '직접 고침' 알약 · [자동으로 되돌리기]. 시공비 · 운임 · 5자 채움이 같은 모양. */
  function overridden(ctx, p, day, auto, entryId, what, rec, verb) {
    var box = el('span', 's-ipp-ovr');
    var was = small('');
    add(was, el('s', '', won(auto)), ' 원래 금액');
    var tip = what + '을 직접 고쳤습니다. 자동으로 셈한 금액은 ' + (auto == null ? '없음' : won(auto) + '원') + '입니다.';
    add(box, was, add(el('span', 's-ipp-ovrrow'), P.chip('직접 고침', 'edit', tip)), P.editedNote && P.editedNote([{ rec: rec, what: verb }]));   // 고친 사람 · 시각(installer-pay-detail-edited.js)
    if (P.canWrite(ctx) && entryId) box.appendChild(undoButton(ctx, p, day, entryId, what));
    return box;
  }

  function doneIcon() {
    var s = el('span', 's-ipp-done');
    s.title = '기사님이 시공 끝을 눌렀습니다';
    var svg = document.createElementNS(SVG, 'svg'), path = document.createElementNS(SVG, 'path');
    svg.setAttribute('viewBox', '0 0 16 16'); svg.setAttribute('aria-hidden', 'true');
    path.setAttribute('d', 'M3 8.5 6.5 12 13 4.5');
    svg.appendChild(path);
    return add(s, svg, el('span', 's-ipp-sr', '시공 끝'));
  }

  /* ═══════════════ 칸 ═══════════════ */

  function dateCell(d, first) {
    var c = td('s-ipp-date');
    if (!first) return c;
    return add(c, el('b', '', P.shortDay(d.day)), small('(' + P.weekday(d.day) + ')'), small('그날 ' + P.units(d.units) + '자'));
  }

  function orderCell(l) {
    var c = td();
    if (!l.order_id) return add(c, el('span', 's-ipp-oid', '—'));
    var who = small(l.customer_name || '—');
    if (l.done) who.appendChild(doneIcon());
    return add(c, P.orderLink(l.order_id, 's-ipp-oid'), who, small(l.address || '—'));
  }

  function chipRow(list) {
    var row = el('div', 's-ipp-chiprow');
    list.forEach(function (c) { if (c) add(row, c, ' '); });
    return row;
  }

  function checkChips(l) { return (l.checks || []).map(function (r) { return P.chip(r, 'warn'); }); }

  function prodCell(ctx, p, d, l) {
    var c = td();
    add(c, el('div', '', l.item_name || '(이름 없음)'),
      chipRow([P.chip(l.category || '분류 없음', l.category ? 'info' : 'bad'), l.regional && P.chip('지방 상차', 'org', '지방 상차 주문도 시공비에 넣습니다.')]));
    var more = [l.with_outsource && P.chip('외주와 같이 한 품목', 'vio', '외주 기사님과 함께 한 품목입니다.'),
      l.name_split && P.chip('이름을 나눠 읽음', 'vio')].concat(checkChips(l));
    if (more.some(Boolean)) c.appendChild(chipRow(more));
    if (typeof P.pickMarks === 'function') P.pickMarks(ctx, p, d.day, l).forEach(function (m) { c.appendChild(m); });   // 정한 시공자 · 분류 + [되돌리기]
    return c;
  }

  function asProdCell(a) {
    var state = a.salaried ? P.chip('월급 기사님 · 0원', 'teal', 'AS 전담 기사님은 월급을 받아 AS 방문비를 0원으로 닫습니다. 운임에는 듭니다.')
      : a.absent ? P.chip('안 갔음 · 0원', 'org') : (a.confirmed ? P.chip('확인함', 'ok') : P.chip('기사님 확인 전', 'warn'));
    var c = td();
    add(c, chipRow([P.chip('AS 방문', 'asv'), state].concat(checkChips(a))));
    if (a.slot_worker) add(c, small('슬롯 담당 ' + a.slot_worker));
    return c;
  }

  function unitsCell(l) {
    var c = td('s-ipp-num');
    add(c, el('div', '', (P.unitsExact || P.units)(l.units) + '자'));   // 둘째 자리까지 — 곱이 맞게
    var n = Number(l.share) > 0 ? Math.round(Number(l.item_units) / Number(l.share)) : 1;   // share = 품목 자수 ÷ 함께한 사람 수
    if (n > 1) add(c, el('span', 's-ipp-small s-ipp-split', P.unitsExact(l.item_units) + '자를 ' + n + '명이 나눔'));   // 나누기 전 자수도 같이(12-15 사장님) · 혼자면 안 쓴다
    // 크기별 값(공틀도어 · 냉장고장 리폼 · 이전 시공 · 홈바장 5자 미만)은 1자 단가 대신 셈한 근거를 보인다
    add(c, small((l.price_label || (l.unit_price == null ? '1자 단가 없음' : '× ' + won(l.unit_price))) + (l.remake_half ? ' · 재시공이라 절반' : '')));
    return c;
  }

  /** 그날 하루 최소 자수(그날 단가표 판 값) — 숫자. 서버 값이 없으면 5. */
  function dayMin(d) { var n = Number(d && d.min_units); return n > 0 ? n : DAY_MIN_UNITS; }
  /** "5자" · "4.5자" — 채움 글에 쓴다(override.js 도 부른다). */
  P.dayMinText = function (d) { return String(Math.round(dayMin(d) * 10) / 10) + '자'; };

  function shortUnits(d) {
    var n = Math.round((dayMin(d) - Number(d.units || 0)) * 10) / 10;
    return n > 0 ? n.toFixed(1) : '0.0';
  }

  /** 첫 줄 시공비 칸 아래 최소 자수 채움(채울 날 · 보류 · 직접 고침일 때만). */
  function fillBox(ctx, p, d) {
    if (d.fill_auto == null && !d.fill_held && !d.fill_overridden) return null;
    var box = el('div', 's-ipp-fillbox'), min = P.dayMinText(d);
    var make = function () { return P.dayFixButton(ctx, p, d, 'FILL'); };
    if (d.fill_held) {
      box.appendChild(chipButton(ctx, make, min + ' 채움 보류', (typeof d.fill_held === 'string' ? d.fill_held + ' ' : '') + '금액을 모르는 줄이 있어 채움을 미뤘습니다.'));
      return box;
    }
    add(box, chipButton(ctx, make, min + '까지 +' + shortUnits(d) + '자', '눌러서 ' + min + ' 채움 금액을 고칩니다'),
      small('+ ' + won(d.fill) + '원' + (d.fill_overridden ? '' : ' · 그날 평균 단가')));
    if (d.fill_overridden) box.appendChild(overridden(ctx, p, d.day, d.fill_auto, d.fill_entry_id, min + ' 채움', d.fill_override_record, min + ' 채움 고침'));
    return box;
  }

  function workCell(ctx, p, d, r, first) {
    var c = td('s-ipp-num'), l = r.l;
    if (r.kind === 'line') {
      c.appendChild(money(ctx, function () { return P.lineFixButton(ctx, p, d.day, l); }, l.amount, '시공비 직접 고치기'));
      if (l.overridden) c.appendChild(overridden(ctx, p, d.day, l.auto_amount, l.override_entry_id, '이 줄 시공비', l.override_record, P.lineEditVerb && P.lineEditVerb(l))); if (P.remakeKeep) P.remakeKeep(c, p, d.day, l);
    } else if (r.kind === 'as' || r.kind === 'remake') {   // 재시공 줄은 금액 칸 + [정하기](installer-pay-detail-remake.js)
      c.appendChild(r.kind === 'remake' ? P.remakeMoney(ctx, p, d, l) : asMoney(ctx, d, l));
    }
    if (first) add(c, fillBox(ctx, p, d));
    return c;
  }

  /** AS 줄 금액 — 열린 달은 눌러서 AS 확인 창. */
  function asMoney(ctx, d, a) {
    if (!P.canWrite(ctx)) return el('span', 's-ipp-amt', won(a.amount));
    var b = el('button', 's-ipp-amtlink', won(a.amount));
    b.type = 'button';
    b.setAttribute('aria-label', 'AS 줄 확인');
    b.addEventListener('click', function () {
      P.openAsConfirm(ctx, { day: d.day, order_id: a.order_id, slot: a.slot_worker || '', who: a.worker, entryId: a.entry_id });
    });
    return b;
  }

  function removeButton(ctx, p, d, x) {
    var b = el('button', 's-ipp-addbtn s-ipp-undo', '빼기');
    b.type = 'button';
    b.addEventListener('click', function () {
      P.askReason(ctx, {
        title: '추가 금액 빼기', sub: p.worker + ' · ' + P.shortDay(d.day) + ' · ' + won(x.amount) + '원', okText: '빼기',
        run: function (reason) { return P.request('POST', ctx.urls.entries + '/' + x.entry_id + '/void', { reason: reason }); },
      });
    });
    return b;
  }

  function extraCell(ctx, p, d, list, target) {
    var c = td();
    list.forEach(function (x) {
      var line = el('span', 's-ipp-xline', (x.label || '추가 금액') + (x.qty != null && x.qty !== '' ? ' ×' + Number(x.qty) : '') + (x.order_id && target && x.order_id !== target.order_id ? ' · 주문 #' + x.order_id : '') + ' · ' + won(x.amount));   // 다른 주문이면 번호
      if (x.reason) add(line, ' ', small(x.reason)); if (P.canWrite(ctx) && x.entry_id) add(line, ' ', removeButton(ctx, p, d, x));   // 메모 · 빼기
      c.appendChild(line);
    });
    if (!P.canWrite(ctx)) return c;
    var b = el('button', 's-ipp-addbtn', '+ 추가');
    b.type = 'button';
    b.addEventListener('click', function () { P.openExtra(ctx, p, d.day, target); });
    return add(c, b);
  }

  /** 운임 칸 아래 글 — 거리 · 장소(그날 현장이 한 곳일 때) · 운임이 없으면 "80km 미만". 서버에 장소 칸이 없어 줄 주소에서 뽑는다. */
  function freightNote(ctx, d) {
    var rows = (d.lines || []).concat(d.as_lines || [], d.remake_lines || []), ids = (d.sites || []).map(function (x) { return x && typeof x === 'object' ? x.order_id : x; });
    var places = {}, known = true;
    ids.forEach(function (id) {
      var r = rows.filter(function (x) { return x.order_id === id && x.address; })[0], t = r ? String(r.address).trim().split(/\s+/) : [];
      if (t.length) places[t.length > 1 ? t[1] : t[0]] = 1; else known = false;
    });
    var place = Object.keys(places), txt = d.freight_region ? '지역표 · ' + d.freight_region : d.far_km + 'km';   // 지역 운임표로 센 날은 km 대신 지역
    if (!d.freight_region && known && place.length === 1) txt += ' · ' + place[0];
    var set = ctx.state.ipSet, vs = set && set.settings && set.settings.price_versions || [], best = vs[0];
    vs.forEach(function (v) { var e = String(v.effective_date || '').slice(0, 10); if (e && e <= String(d.day) && (!best || e >= String(best.effective_date))) best = v; });
    var rule = best && best.freight, free = !set ? 0 : (rule && rule.free_km != null ? rule.free_km : 80);   // 80 = 서버 운임 규칙 처음 값
    if (!set && !ctx.state.ipAsked && P.ipSettings) {   // 단가 설정은 처음 한 번만 읽어 와 다시 그린다
      ctx.state.ipAsked = true;
      P.ipSettings(ctx).then(function () { if (ctx.state.panelKey) P.renderPanel(ctx); }, function () {});
    }
    if (!d.freight_region && free && Number(d.freight) === 0 && !d.freight_overridden && !d.freight_held) txt += ' · ' + free + 'km 미만';
    return small(txt);
  }

  function freightCell(ctx, p, d) {
    var c = td('s-ipp-num');
    var make = function () { return P.dayFixButton(ctx, p, d, 'FREIGHT'); };
    if (d.freight_held) {
      c.appendChild(chipButton(ctx, make, '운임 보류', (typeof d.freight_held === 'string' ? d.freight_held + ' ' : '') + '눌러서 운임을 직접 넣습니다.'));
    } else {
      c.appendChild(money(ctx, make, d.freight, '운임 직접 고치기'));
    }
    if (d.far_km != null || d.freight_region) add(c, freightNote(ctx, d));
    if (d.freight_overridden) c.appendChild(overridden(ctx, p, d.day, d.freight_auto, d.freight_entry_id, '하루 운임', d.freight_override_record, '운임 고침'));
    return c;
  }

  /** 합계 — 서버가 준 줄 합계(없으면 첫 줄에 하루 합계). 화면에서 더하지 않는다. */
  function totalCell(l, d, first) {
    var v = l.total != null ? l.total : (first && d.total != null ? d.total : null);
    return el('td', 's-ipp-num s-ipp-tot', v == null ? '' : won(v));
  }

  /* ═══════════════ 줄 ═══════════════ */

  /** 추가 금액을 줄에 나눠 붙인다 — 같은 품목 → 같은 주문 → 그날 첫 줄. */
  function extrasByRow(d, rows) {
    var out = rows.map(function () { return []; });
    function find(test) { for (var i = 0; i < rows.length; i += 1) if (test(rows[i])) return i; return -1; }
    (d.extras || []).forEach(function (x) {
      var i = x.item_ref ? find(function (r) { return r.order_id === x.order_id && r.item_ref === x.item_ref; }) : -1;
      if (i < 0 && x.order_id) i = find(function (r) { return r.order_id === x.order_id; });
      out[i < 0 ? 0 : i].push(x);
    });
    return out;
  }

  function dayRows(ctx, p, d) {
    var rows = (d.lines || []).map(function (l) { return { kind: 'line', l: l }; })
      .concat((d.as_lines || []).map(function (a) { return { kind: 'as', l: a }; }));
    if (P.withPending) rows = P.withPending(d, rows); if (P.withRemake) rows = P.withRemake(d, rows);   // 자수를 못 읽은 품목 줄(-pending.js) · 재시공 줄(-remake.js)
    if (!rows.length && !((d.manuals || []).length && !(d.extras || []).length)) rows.push({ kind: 'day', l: {} });   // 직접 넣은 줄만 있는 날은 -manual.js 가 그린다
    rows.forEach(function (r) { r.order_id = r.l.order_id || null; r.item_ref = r.kind === 'line' ? r.l.item_ref : null; });
    var xs = extrasByRow(d, rows);
    return rows.map(function (r, i) {
      var first = i === 0, l = r.l;
      var tr = el('tr', 's-ipp-row' + (first ? ' is-dstart' : '') + ((l.checks || []).length ? ' is-warn' : '') + (r.kind === 'pending' ? ' is-pending' : '') + (r.kind === 'remake' ? ' is-remake' : ''));
      var target = { order_id: r.order_id, item_ref: r.item_ref, item_name: l.item_name || null, customer_name: l.customer_name || '' }; tr.ipTick = r.kind === 'line' ? { l: l, d: d } : null;   // 회계 체크 칸(-check.js)
      var prod = r.kind === 'line' ? prodCell(ctx, p, d, l) : r.kind === 'as' ? (P.asProdCell ? P.asProdCell(ctx, l) : asProdCell(l)) : r.kind === 'pending' ? P.pendingProd(l) : r.kind === 'remake' ? P.remakeProd(ctx, l) : add(td(), small('품목 줄 없음'));
      add(tr, dateCell(d, first), orderCell(l), prod, r.kind === 'line' ? unitsCell(l) : r.kind === 'pending' ? P.pendingUnits(ctx, p, d, l) : add(td('s-ipp-num'), '—'),
        workCell(ctx, p, d, r, first), r.kind === 'pending' && !first && !xs[i].length ? td() : extraCell(ctx, p, d, xs[i], target), first ? freightCell(ctx, p, d) : td('s-ipp-num'),
        totalCell(l, d, first));
      return tr;
    });
  }

  /** 한 사람의 내역 표. 날이 없으면 null. */
  P.detailTable = function (ctx, p) {
    var days = p.days || [], gone = P.clearedRows ? P.clearedRows(ctx, p, COLS.length) : { size: 0, around: function (d, r) { return r || []; } };
    if (!days.length && !gone.size) return null;   // 시공자를 지운 품목만 있는 날도 보인다(installer-pay-detail-picks.js)
    var tbl = el('table', 's-ipp-det'), cg = el('colgroup'), head = el('tr'), body = el('tbody');
    COLS.forEach(function (c, i) {
      cg.appendChild(el('col', 's-ipp-col' + (i + 1)));
      head.appendChild(el('th', c[1] ? 's-ipp-num' : '', c[0]));
    });
    add(tbl, cg, add(el('thead'), head));
    days.concat([{ day: null }]).forEach(function (d) { gone.around(d.day, d.day ? dayRows(ctx, p, d) : []).forEach(function (tr) { body.appendChild(tr); }); });
    return add(tbl, body);
  };

  P.detailCells = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
