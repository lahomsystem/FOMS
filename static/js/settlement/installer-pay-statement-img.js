/**
 * 정산 대시보드 · 탭 "설치 시공비" — [기사별 명세서 내려받기] 고화질 그림(PNG) (2026-12-09 사장님 답 3).
 *
 * 기사님 폰 명세서 시안(⑤) 모양을 Canvas 2D 로 직접 그린다(새 패키지 없음). 기준 폭 390px 을 3배(1170px)로 그리고,
 * 줄이 많으면 세로로 늘린다. 사무실이 기사님께 보내는 그림이라 고객 이름 · 주소는 넣지 않는다.
 * 돈은 셈하지 않는다 — 서버가 준 사람 합계 · 세금 · 받을 돈을 그대로 쓰고, 날짜 줄 금액만 폰 명세서
 * (foms/web/installer_pay.py `_day_view`)처럼 그날 줄 금액을 더해 보인다.
 *
 *   P.statementImages(ctx, names?)  names 가 없으면 지금 화면에 보이는 기사님 모두(P.filterState 의 workers 거르기)
 *   P.statementImage(ctx, name)     한 명
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};

  var W = 390, SCALE = 3, MAX_PX = 32000;   // 캔버스 한 변 한도(브라우저마다 약 32767px) 안으로
  var C = { brand: '#3a4490', bg: '#f3f5f9', card: '#ffffff', line: '#dde1e6', line2: '#c1c7d0', row: '#e8ebf0',
    text: '#14171c', text2: '#4b525d', okBg: '#d9f2e3', okFg: '#14532d', okLine: '#8fd1a9',
    warnBg: '#ffe9c2', warnFg: '#7a4100', warnLine: '#f0b865' };
  var TAX_HEAD = { WITHHOLD_3_3: '3.3% 지급', VAT_10: '세금계산서', NONE: '세금 없음' };
  var GAP_MS = 400;   // 여러 장을 연달아 받을 때 사이 간격

  /* ═══════════════ 글 만들기(보일 칸만 고른다) ═══════════════ */

  function n(v) { var x = Number(v); return isFinite(x) ? Math.round(x) : 0; }
  function wonText(v) { return P.won(v) + '원'; }
  function unitsText(v) {
    var x = Number(v);
    return isFinite(x) && x > 0 ? x.toFixed(2).replace(/\.?0+$/, '') + '자' : '';
  }
  function orderNo(id) { return id === null || id === undefined || id === '' ? '' : '주문 ' + id; }
  function counted(l) { return l && l.amount !== null && l.amount !== undefined && !(l.checks || []).length; }
  function joinParts(list) { return list.filter(Boolean).join(' · '); }

  function productRow(l) {
    var units = unitsText(l.units), edited = l.overridden || l.units_overridden;
    var meta = units && l.unit_price !== null && l.unit_price !== undefined && !edited ? units + ' × ' + wonText(l.unit_price) : units;
    return { name: l.item_name || '시공', meta: joinParts([orderNo(l.order_id), meta]), won: l.amount };
  }

  /** 하루 묶음 — 폰 명세서와 같은 줄 · 같은 순서(제품 · AS 방문 → 5자 채움 · 운임 · 추가). */
  function dayModel(d) {
    var rows = [];
    (d.lines || []).forEach(function (l) { if (counted(l)) rows.push(productRow(l)); });
    (d.as_lines || []).forEach(function (a) {
      if (counted(a) && !a.absent && a.worker) rows.push({ name: 'AS 방문', meta: orderNo(a.order_id), won: a.amount });
    });
    var jobs = rows.length + (d.manuals || []).length;
    (d.manuals || []).forEach(function (m) {   // 회계팀이 직접 넣은 줄 — 운임은 폰 명세서처럼 바로 밑에 따로 한 줄
      rows.push({ name: m.item_name || '시공', meta: joinParts([orderNo(m.order_id), n(m.units) ? unitsText(m.units) : '']), won: m.work });
      if (n(m.freight)) rows.push({ name: '운임', meta: orderNo(m.order_id), won: m.freight });
    });
    var min = P.dayMinText ? P.dayMinText(d) : '5자';   // 그날 하루 최소 자수(서버 min_units, 없으면 5자)
    if (n(d.fill)) rows.push({ name: min + '까지 채움', meta: min + '에 모자란 만큼', won: d.fill });
    if (n(d.freight)) rows.push({ name: '운임', meta: d.far_km ? '가장 먼 곳 ' + d.far_km + 'km' : '', won: d.freight });
    (d.extras || []).forEach(function (x) { if (n(x.amount)) rows.push({ name: '추가', meta: orderNo(x.order_id), won: x.amount }); });
    if (!rows.length) return null;
    var sum = rows.reduce(function (s, r) { return s + n(r.won); }, 0);
    var units = unitsText(d.units_filled !== undefined ? d.units_filled : d.units);
    return { label: P.shortDay(d.day) + '(' + P.weekday(d.day) + ')', meta: joinParts([jobs ? jobs + '건' : '', units]), won: sum, rows: rows };
  }

  function sheetModel(ctx, p) {
    var data = ctx.state.data || {}, month = String(data.month || ctx.state.month || '');
    var tax = p.tax || {}, type = p.tax_type, gross = n(p.total);
    var b = p.branch, work = b ? [['시공비', b.install_total], ['실측비', b.measure_total], ['운영비용', b.monthly_total]] : [['시공비', p.construction]];
    var sums = work.concat([['운임', p.freight], ['추가', p.extras]]).map(function (r) { return { name: r[0], won: wonText(r[1]) }; });
    if (n(p.adjustment)) sums.push({ name: '지난달 조정', won: (n(p.adjustment) > 0 ? '+ ' : '− ') + wonText(Math.abs(n(p.adjustment))) });
    var taxes = [];
    if (gross > 0 && type === 'WITHHOLD_3_3') taxes = [{ name: '소득세 3%', won: '− ' + wonText(tax.tax_income) }, { name: '지방소득세 0.3%', won: '− ' + wonText(tax.tax_local) }];
    if (gross > 0 && type === 'VAT_10') taxes = [{ name: '부가세 10%', won: '+ ' + wonText(tax.vat) }];
    var net = P.netPay(p), cut = n(p.pay) - n(net);   // 가불로 덜어낸 돈 = 세후 금액 − 가불 뺀 금액(서버 값 둘의 차)
    if (p.pay_after_advance != null && p.pay != null && cut > 0) taxes.push({ name: '가불', won: '− ' + wonText(cut) });
    var days = (p.days || []).map(dayModel).filter(Boolean), workDays = days.length;
    if (b) days = days.concat(P.branchSheet ? P.branchSheet(b) : null).filter(Boolean);
    var chips = [];
    if (data.closed || p.closed_at) chips.push({ text: (p.closed_at && P.kstDay ? P.kstDay(p.closed_at) + ' ' : '') + '마감함', ok: true });
    if (p.paid) chips.push({ text: (p.paid_at && P.kstDay ? P.kstDay(p.paid_at) + ' ' : '') + '돈 드림', ok: true });
    return {
      month: month, worker: String(p.worker || ''), open: !data.closed,
      head: p.worker + ' 기사님 · ' + (TAX_HEAD[type] || '지급 방식 정하지 않음'),
      title: month.slice(0, 4) + '년 ' + parseInt(month.slice(5, 7), 10) + '월 설치 시공비 명세서',
      chips: chips, sums: sums, total: wonText(p.total), taxes: taxes,
      netLabel: type === 'VAT_10' ? '세금계산서 금액' : '받을 금액',
      net: net === null || net === undefined ? '—' : wonText(net),
      note: !TAX_HEAD[type] ? '지급 방식을 아직 정하지 않아 받을 금액을 셈하지 못했습니다.'
        : (gross < 0 ? '이번 달은 받을 금액이 없습니다. 모자란 ' + P.won(Math.abs(gross)) + '원은 다음 달 시공비에서 뺍니다.' : ''),
      dayMeta: joinParts([workDays + '일', unitsText(p.units_filled) || '0자']),
      days: days,
    };
  }

  /* ═══════════════ 그리기 ═══════════════ */

  function painter(g, family) {
    var api = {};
    api.font = function (size, weight) { g.font = (weight || 400) + ' ' + size + 'px ' + family; };
    api.text = function (s, x, y, size, weight, color, align) {
      api.font(size, weight); g.fillStyle = color; g.textAlign = align || 'left'; g.textBaseline = 'middle';
      g.fillText(s, x, y);
      return g.measureText(s).width;
    };
    api.width = function (s, size, weight) { api.font(size, weight); return g.measureText(s).width; };
    /** 너비를 넘으면 글자 단위로 줄을 나눈다(띄어쓰기에서 먼저 끊는다). */
    api.wrap = function (s, maxW, size, weight) {
      api.font(size, weight);
      var out = [], cur = '';
      String(s).split('').forEach(function (ch) {
        if (cur && g.measureText(cur + ch).width > maxW) {
          var cut = cur.lastIndexOf(' ');
          if (cut > 0) { out.push(cur.slice(0, cut)); cur = cur.slice(cut + 1); } else { out.push(cur); cur = ''; }
        }
        cur += ch;
      });
      if (cur || !out.length) out.push(cur);
      return out;
    };
    api.box = function (x, y, w, h, r, fill, stroke, lw) {
      g.beginPath();
      g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r);
      g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath();
      if (fill) { g.fillStyle = fill; g.fill(); }
      if (stroke) { g.strokeStyle = stroke; g.lineWidth = lw || 1; g.stroke(); }
    };
    api.hline = function (x1, x2, y, color, lw) { g.fillStyle = color; g.fillRect(x1, y, x2 - x1, lw || 1); };
    api.chip = function (s, x, y, ok, align) {   // y = 가운데, 높이 24
      var w = api.width(s, 14, 700) + 16, left = align === 'right' ? x - w : x;
      api.box(left + 0.5, y - 11.5, w - 1, 23, 6, ok ? C.okBg : C.warnBg, ok ? C.okLine : C.warnLine, 1);
      api.text(s, left + 8, y + 0.5, 14, 700, ok ? C.okFg : C.warnFg);
      return w;
    };
    return api;
  }

  /** 한 장을 그리고 높이(CSS px)를 돌려준다. 높이를 재려고 작은 캔버스에 한 번, 진짜 캔버스에 한 번 부른다. */
  function paint(g, m, family) {
    var d = painter(g, family), y, L = 14, R = W - 14, IL = L + 16, IR = R - 16;
    g.fillStyle = C.bg; g.fillRect(0, 0, W, 100000);
    // 머리 띠
    g.fillStyle = C.brand; g.fillRect(0, 0, W, 78);
    g.globalAlpha = 0.9; d.text(m.head, 18, 25, 14, 400, '#ffffff'); g.globalAlpha = 1;
    if (m.open) d.chip('마감 전', W - 18, 25, false, 'right');
    d.text(m.title, 18, 52, 20, 800, '#ffffff');
    y = 78 + 14;
    // 합계 카드 — 높이를 먼저 센다
    var noteLines = m.note ? d.wrap(m.note, IR - IL, 14, 400) : [];
    var cardH = 14 + (m.chips.length ? 32 : 0) + m.sums.length * 32 + 9 + 32 + m.taxes.length * 30
      + 8 + 46 + (noteLines.length ? 6 + noteLines.length * 20 : 0) + 12;
    d.box(L + 0.5, y + 0.5, R - L - 1, cardH - 1, 14, C.card, C.line, 1);
    var cy = y + 14;
    if (m.chips.length) {
      var cx = IL;
      m.chips.forEach(function (c) { cx += d.chip(c.text, cx, cy + 12, c.ok) + 6; });
      cy += 32;
    }
    m.sums.forEach(function (r) {
      d.text(r.name, IL, cy + 16, 16, 400, C.text); d.text(r.won, IR, cy + 16, 16, 700, C.text, 'right'); cy += 32;
    });
    d.hline(IL, IR, cy + 4, C.line); cy += 9;
    d.text('합계', IL, cy + 16, 16, 800, C.text); d.text(m.total, IR, cy + 16, 16, 700, C.text, 'right'); cy += 32;
    m.taxes.forEach(function (r) {
      d.text(r.name, IL, cy + 15, 15, 400, C.text2); d.text(r.won, IR, cy + 15, 15, 700, C.text2, 'right'); cy += 30;
    });
    d.hline(IL, IR, cy + 6, C.line2, 2); cy += 8;
    d.text(m.netLabel, IL, cy + 25, 17, 800, C.text); d.text(m.net, IR, cy + 23, 26, 800, C.brand, 'right'); cy += 46;
    if (noteLines.length) {
      cy += 6;
      noteLines.forEach(function (t) { d.text(t, IL, cy + 10, 14, 400, C.warnFg); cy += 20; });
    }
    y += cardH + 12;
    // 날짜별 내역
    var tw = d.text('날짜별 내역', L + 4, y + 12, 16, 800, C.text);
    d.text(' · ' + m.dayMeta, L + 4 + tw, y + 13, 14, 400, C.text2);
    y += 32;
    if (!m.days.length) { d.text('이 달에는 내역이 없습니다.', L + 4, y + 12, 15, 400, C.text2); y += 32; }
    m.days.forEach(function (day) {
      var items = day.rows.map(function (r) {
        var ww = d.width(wonText(r.won), 15, 700);
        return { r: r, name: d.wrap(r.name, IR - 2 - IL - ww - 12, 15, 700), meta: r.meta ? d.wrap(r.meta, IR - 2 - IL, 14, 400) : [] };
      });
      var bodyH = 4 + items.reduce(function (s, it) { return s + 16 + it.name.length * 21 + it.meta.length * 19; }, 0) + 12;
      var h = 60 + 1 + bodyH;
      d.box(L + 0.5, y + 0.5, R - L - 1, h - 1, 12, C.card, C.line, 1);
      d.text('▾', L + 14, y + 30, 12, 400, C.text2);
      d.text(day.label, L + 34, y + 20, 16, 800, C.text);
      if (day.meta) d.text(day.meta, L + 34, y + 42, 14, 400, C.text2);
      d.text(wonText(day.won), R - 16, y + 30, 16, 800, C.text, 'right');
      d.hline(L + 1, R - 1, y + 60, C.row);
      var iy = y + 61 + 4;
      items.forEach(function (it, i) {
        if (i) d.hline(L + 14, R - 14, iy, C.row);
        var ty = iy + 8;
        d.text(wonText(it.r.won), R - 16, ty + 10, 15, 700, C.text, 'right');
        it.name.forEach(function (t) { d.text(t, L + 14, ty + 10, 15, 700, C.text); ty += 21; });
        it.meta.forEach(function (t) { d.text(t, L + 14, ty + 11, 14, 400, C.text2); ty += 19; });
        iy = ty + 8;
      });
      y += h + 8;
    });
    return Math.ceil(y + 20);
  }

  function fontFamily(ctx) {
    var f = window.getComputedStyle((ctx && ctx.root) || document.body).fontFamily;
    return f || 'Pretendard, "Malgun Gothic", sans-serif';
  }

  async function fontsReady(family) {
    if (!document.fonts) return;
    try {
      await Promise.all([400, 700, 800].map(function (w) { return document.fonts.load(w + ' 16px ' + family, '가나다 0'); }));
      await document.fonts.ready;
    } catch (e) { /* 글꼴을 못 읽어도 기본 글꼴로 그린다 */ }
  }

  /** 기사님 한 명 → 캔버스(3배). */
  P.statementCanvas = function (ctx, p, family) {
    var m = sheetModel(ctx, p);
    var probe = document.createElement('canvas');
    probe.width = 1; probe.height = 1;
    var h = paint(probe.getContext('2d'), m, family);
    var scale = Math.min(SCALE, MAX_PX / h);
    var canvas = document.createElement('canvas');
    canvas.width = Math.round(W * scale); canvas.height = Math.round(h * scale);
    var g = canvas.getContext('2d');
    g.scale(scale, scale);
    paint(g, m, family);
    return { canvas: canvas, model: m };
  };

  function fileName(m) { return '시공비명세서_' + m.worker.replace(/[\\/:*?"<>|\s]+/g, '_') + '_' + m.month + '.png'; }

  function save(canvas, name) {
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (!blob) { reject(new Error('그림을 만들지 못했습니다.')); return; }
        var url = URL.createObjectURL(blob), a = document.createElement('a');
        a.href = url; a.download = name; a.hidden = true;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
        resolve();
      }, 'image/png');
    });
  }

  function toast(text) {
    if (typeof window.fomsShowToast === 'function') { window.fomsShowToast(text); return; }
    var box = document.getElementById('foms-kv-copy-toast');
    if (!box) { box = P.el('div', 'foms-inline-toast'); box.id = 'foms-kv-copy-toast'; document.body.appendChild(box); }
    box.textContent = text; box.classList.add('is-visible');
    setTimeout(function () { box.classList.remove('is-visible'); }, 2400);
  }

  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  /** 받을 사람 — names 를 주면 그 이름만, 없으면 화면 거르기(시공자 고르기)를 따른다. */
  function pickPeople(ctx, names) {
    var list = (ctx.state.data && ctx.state.data.people) || [];
    var want = names && names.length ? names : null;
    if (!want && typeof P.filterState === 'function') {
      var fs = P.filterState(ctx) || {};
      if (fs.workers && fs.workers.length) want = fs.workers;
    }
    return want ? list.filter(function (p) { return want.indexOf(p.worker) >= 0 || want.indexOf(p.worker_key) >= 0; }) : list.slice();
  }

  /** 여러 명을 한 장씩 차례로 내려받는다. 내려받은 장 수를 돌려준다. */
  P.statementImages = async function (ctx, names) {
    if (ctx.state.imgBusy) return 0;
    var people = pickPeople(ctx, names);
    if (!people.length) { toast('내려받을 기사님 명세서가 없습니다.'); return 0; }
    ctx.state.imgBusy = true;
    var done = 0;
    try {
      toast(people.length + '장을 내려받습니다.');
      var family = fontFamily(ctx);
      await fontsReady(family);
      for (var i = 0; i < people.length; i += 1) {
        if (i) await wait(GAP_MS);
        var out = P.statementCanvas(ctx, people[i], family);
        await save(out.canvas, fileName(out.model));
        done += 1;
      }
    } catch (err) {
      toast((err && err.message) || '명세서 그림을 만들지 못했습니다.');
    } finally {
      ctx.state.imgBusy = false;
    }
    return done;
  };

  /** 한 명(내역 창 [이 기사님 엑셀] 옆에 둘 수 있게). */
  P.statementImage = function (ctx, name) { return P.statementImages(ctx, [name]); };

  P.statementImg = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
