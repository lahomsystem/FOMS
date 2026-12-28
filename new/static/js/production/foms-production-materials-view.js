/* 도면별 자재 입력 창 — 그리기(설계서 docs/specs/2026-12-17-production-materials_SPEC.md §4 · 시안 탭 ① script :386~ render · stepOf).
 * 상태 ctx(foms-production-materials.js 가 만든다): mats(본사 목록) · sheets(서버 장) · st(장마다 {v, added, free, dup, none}) · cur · write.
 * 줄 꼴: 늘 보이는 자재(pinned · active) + 이 장에 추가한 자재 · 같은 자재 다른 번호(dup) · 직접 적은 줄(free).
 * 보기 전용(write=false)이면 ± · 빼기 · 다른 번호 단추를 그리지 않는다. 사람이 적은 글은 esc 로만 넣는다. */
(function () {
  'use strict';

  var M = window.FomsMat = window.FomsMat || {};
  var CATS = ['BOARD', 'EDGE', 'GLASS', 'HARDWARE', 'ETC'];
  var CAT_WORD = { BOARD: '판재', EDGE: '엣지', GLASS: '유리·거울', HARDWARE: '철물', ETC: '기타' };
  var CAT_CLS = { BOARD: 'k-mdf18', EDGE: 'k-add', GLASS: 'k-pb15', HARDWARE: 'k-mdf27', ETC: 'k-etc' };

  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); }
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); }
  function catWord(c) { return T(CAT_WORD[c] || CAT_WORD.ETC); }
  function catCls(c) { return CAT_CLS[c] || CAT_CLS.ETC; }
  /* 장 · m 는 0.5 씩, 개 · 롤 · 통은 1 씩(사장님 답: 판재도 0.5장 단위) */
  function stepOf(u) { return (u === '장' || u === 'm') ? 0.5 : 1; }
  function round1(n) { return Math.round(n * 10) / 10; }
  function isEtc(p) { return p.name === '기타'; }

  function P(ctx, id) { for (var i = 0; i < ctx.mats.length; i++) { if (ctx.mats[i].id === id) { return ctx.mats[i]; } } return null; }
  function val(ctx, d, p) {
    var s = ctx.st[d];
    if (!s.v[p.id]) { s.v[p.id] = { model: isEtc(p) ? null : ((p.models || [])[0] || ''), n: 0 }; }
    return s.v[p.id];
  }
  function shown(ctx, d) {
    var s = ctx.st[d];
    var list = ctx.mats.filter(function (p) { return p.active && p.pinned; });
    s.added.forEach(function (id) { var p = P(ctx, id); if (p && list.indexOf(p) < 0) { list.push(p); } });
    return list;
  }
  function pinnedNow(p) { return p.pinned && p.active; }

  function stepper(ctx, n, u) {
    var mid = '<div class="n">' + esc(n) + '</div>';
    if (!ctx.write) { return '<div class="step">' + mid + '<span class="u">' + esc(u) + '</span></div>'; }
    return '<div class="step"><button type="button" data-s="-1" aria-label="' + esc(T('빼기')) + '">−</button>' + mid +
      '<button type="button" data-s="1" aria-label="' + esc(T('더하기')) + '">+</button><span class="u">' + esc(u) + '</span></div>';
  }
  function bindStep(ctx, row, o, u) {
    row.querySelectorAll('[data-s]').forEach(function (b) {
      b.addEventListener('click', function () {
        o.n = Math.max(0, round1(o.n + Number(b.getAttribute('data-s')) * stepOf(u)));
        ctx.st[ctx.cur].none = false;
        M.render(ctx);
      });
    });
  }
  function chips(ctx, models, on) {
    return models.map(function (x, i) {
      return '<button type="button" class="chip' + (on === x ? ' on' : '') + '" data-i="' + i + '"' + (ctx.write ? '' : ' disabled') + '>' + esc(x) + '</button>';
    }).join('');
  }
  function bindChips(ctx, row, models, o) {
    if (!ctx.write) { return; }
    row.querySelectorAll('.chip[data-i]').forEach(function (b) {
      b.addEventListener('click', function () { o.model = models[Number(b.getAttribute('data-i'))]; M.render(ctx); });
    });
  }

  function presetRow(ctx, box, p) {
    var s = ctx.st[ctx.cur], v = val(ctx, ctx.cur, p), added = !pinnedNow(p), w = ctx.write;
    var models = (p.models || []).slice();
    if (v.model && models.indexOf(v.model) < 0) { models.push(v.model); }
    var row = document.createElement('div');
    row.className = 'mrow' + (v.n > 0 ? ' has' : '');
    row.innerHTML = '<div class="mname"><span class="nm">' + esc(p.name) + '</span><small class="' + catCls(p.category) + '">' +
      esc(added ? T('추가한 자재') : catWord(p.category)) + '</small>' +
      (added && w ? '<button type="button" class="del">' + esc(T('빼기')) + '</button>' : '') +
      (isEtc(p) || !w ? '' : '<button type="button" class="dupadd">' + esc(T('+ 같은 자재 다른 번호')) + '</button>') + '</div>' +
      '<div class="model"><div class="lbl">' + esc((p.models || []).length ? T('모델 번호') : T('모델 번호 — 본사 목록에 없음')) + '</div><div class="chips">' +
      chips(ctx, models, v.model) + (w ? '<button type="button" class="chip add">' + esc(T('+ 다른 번호')) + '</button>' : '') + '</div></div>' +
      stepper(ctx, v.n, p.unit);
    bindChips(ctx, row, models, v);
    if (w) {
      row.querySelector('.chip.add').addEventListener('click', function () {
        var x = window.prompt(T('모델 번호를 적어 주세요 (이번 도면에만 쓰여요)'));
        if (x && x.trim()) { v.model = x.trim().slice(0, 40); M.render(ctx); }
      });
      if (added) {
        row.querySelector('.del').addEventListener('click', function () {
          s.added = s.added.filter(function (i) { return i !== p.id; });
          s.dup = s.dup.filter(function (x) { return x.pid !== p.id; });
          delete s.v[p.id]; M.render(ctx);
        });
      }
      var da = row.querySelector('.dupadd');
      if (da) {
        da.addEventListener('click', function () {
          var used = [v.model].concat(s.dup.filter(function (x) { return x.pid === p.id; }).map(function (x) { return x.model; }));
          s.dup.push({ pid: p.id, model: (p.models || []).filter(function (m) { return used.indexOf(m) < 0; })[0] || '', n: 0 });
          M.render(ctx);
        });
      }
    }
    bindStep(ctx, row, v, p.unit);
    box.appendChild(row);
    s.dup.forEach(function (x, di) {
      if (x.pid !== p.id) { return; }
      var dm = (p.models || []).slice();
      if (x.model && dm.indexOf(x.model) < 0) { dm.push(x.model); }
      var dr = document.createElement('div');
      dr.className = 'mrow dup' + (x.n > 0 ? ' has' : '');
      dr.innerHTML = '<div class="mname"><span class="nm">' + esc(p.name) + '</span><small class="' + catCls(p.category) + '">' + esc(T('같은 자재 · 다른 번호')) + '</small>' +
        (w ? '<button type="button" class="del">' + esc(T('빼기')) + '</button>' : '') + '</div>' +
        '<div class="model"><div class="lbl">' + esc(T('모델 번호')) + '</div><div class="chips">' + chips(ctx, dm, x.model) + '</div></div>' + stepper(ctx, x.n, p.unit);
      bindChips(ctx, dr, dm, x);
      if (w) { dr.querySelector('.del').addEventListener('click', function () { s.dup.splice(di, 1); M.render(ctx); }); }
      bindStep(ctx, dr, x, p.unit);
      box.appendChild(dr);
    });
  }

  function freeRow(ctx, box, e, i) {
    var s = ctx.st[ctx.cur], w = ctx.write;
    var row = document.createElement('div');
    row.className = 'mrow' + (e.n > 0 ? ' has' : '');
    row.innerHTML = '<div class="mname"><span class="nm">' + esc(e.name) + '</span><small class="k-etc">' + esc(T('직접 적음')) + '</small>' +
      (w ? '<button type="button" class="del">' + esc(T('빼기')) + '</button>' : '') + '</div>' +
      '<div class="model"><div class="lbl">' + esc(T('모델 번호 (없으면 비워 두세요)')) + '</div><input class="etcname" type="text" maxlength="40" placeholder="' +
      esc(T('예: LX 오크 OK-09')) + '"' + (w ? '' : ' disabled') + '></div>' + stepper(ctx, e.n, e.unit);
    var inp = row.querySelector('input');
    inp.value = e.model || '';
    inp.addEventListener('input', function () { e.model = inp.value; });
    if (w) { row.querySelector('.del').addEventListener('click', function () { s.free.splice(i, 1); M.render(ctx); }); }
    bindStep(ctx, row, e, e.unit);
    box.appendChild(row);
  }

  /* 장 하나의 배지 글 · 합계 — 판재(늘 보이는 판재 합) pc 장 + 그 밖 줄 수 ec 종 */
  function tally(ctx, i, tot) {
    var s = ctx.st[i], pc = 0, ec = 0;
    function add(p, n, name, unit) {
      if (!n) { return; }
      if (p && pinnedNow(p) && p.category === 'BOARD') { pc += n; } else { ec += 1; }
      var k = name + '|' + unit; tot[k] = (tot[k] || 0) + n;
    }
    if (!s.none) {
      shown(ctx, i).forEach(function (p) { var v = s.v[p.id]; if (v) { add(p, v.n, p.name, p.unit); } });
      s.dup.forEach(function (x) { var p = P(ctx, x.pid); if (p) { add(p, x.n, p.name, p.unit); } });
      s.free.forEach(function (e) { add(null, e.n, e.name, e.unit); });
    }
    return { pc: round1(pc), ec: ec };
  }

  function drawList(ctx) {
    var list = ctx.root.querySelector('[data-mat-list]');
    list.innerHTML = '';
    ctx.sheets.forEach(function (sh, i) {
      var el = document.createElement('div');
      el.className = 'dwg' + (i === ctx.cur ? ' on' : '');
      el.setAttribute('role', 'button');
      el.setAttribute('tabindex', '0');
      el.setAttribute('data-d', String(i));
      el.innerHTML = '<div class="thumb">' + esc(T('도면 {no}', { no: sh.no })) + '</div><div><div class="dn">' + esc(T('도면 {no}', { no: sh.no })) +
        '</div><div class="ds">' + esc(sh.label || sh.filename || '') + '</div><span class="badge" data-bd></span>' +
        (sh.changed ? ' <span class="badge b-todo">' + esc(T('도면 바뀜 — 다시 확인')) + '</span>' : '') + '</div>';
      if (sh.thumb) {
        var img = new Image();
        img.alt = '';
        img.addEventListener('load', function () { var t = el.querySelector('.thumb'); t.textContent = ''; t.appendChild(img); });
        img.src = sh.thumb;
      }
      list.appendChild(el);
    });
  }

  /* 휴대폰은 도면 목록이 가로 줄이다 — 고른 도면이 줄 밖에 있으면 보이는 자리로 옮긴다(PC · 태블릿은 가로로 넘치지 않아 그대로) */
  function showCur(ctx) {
    var list = ctx.root.querySelector('[data-mat-list]'), el = list.children[ctx.cur];
    if (!el || list.scrollWidth <= list.clientWidth) { return; }
    list.scrollLeft += el.getBoundingClientRect().left - list.getBoundingClientRect().left;
  }

  M.render = function (ctx) {
    var R = function (sel) { return ctx.root.querySelector(sel); };
    var s = ctx.st[ctx.cur], sh = ctx.sheets[ctx.cur];
    var moved = ctx.seen !== ctx.cur || !R('[data-mat-list] .dwg');
    if (!R('[data-mat-list] .dwg')) { drawList(ctx); }
    ctx.root.querySelectorAll('[data-mat-list] .dwg').forEach(function (el, i) { el.classList.toggle('on', i === ctx.cur); });
    if (moved) { showCur(ctx); ctx.seen = ctx.cur; }
    R('[data-mat-cur]').textContent = T('도면 {no}', { no: sh.no });
    R('[data-mat-none]').hidden = s.none || !ctx.write;
    R('[data-mat-add]').hidden = s.none || !ctx.write;
    var rows = R('[data-mat-rows]'), ex = R('[data-mat-extras]');
    rows.innerHTML = ''; ex.innerHTML = '';
    if (s.none) {
      rows.innerHTML = '<div class="nonebox">' + esc(T('이 도면은 자재 없음으로 표시했어요')) +
        (ctx.write ? '<br><button type="button" data-mat-undo>' + esc(T('자재 다시 넣기')) + '</button>' : '') + '</div>';
      var undo = rows.querySelector('[data-mat-undo]');
      if (undo) { undo.addEventListener('click', function () { s.none = false; M.render(ctx); }); }
    } else {
      shown(ctx, ctx.cur).forEach(function (p) { presetRow(ctx, rows, p); });
      s.free.forEach(function (e, i) { freeRow(ctx, ex, e, i); });
    }
    var tot = {};
    ctx.root.querySelectorAll('[data-mat-list] [data-bd]').forEach(function (b, i) {
      var r = tally(ctx, i, tot);
      if (ctx.st[i].none) { b.className = 'badge b-none'; b.textContent = T('자재 없음'); return; }
      b.className = 'badge ' + (r.pc || r.ec ? 'b-ok' : 'b-todo');
      b.textContent = r.pc || r.ec ? (r.ec ? T('넣음 · 판재 {pc}장 + {ec}종', { pc: r.pc, ec: r.ec }) : T('넣음 · 판재 {pc}장', { pc: r.pc })) : T('아직 안 넣음');
    });
    var keys = Object.keys(tot);
    R('[data-mat-sum]').innerHTML = keys.length ? esc(T('이 주문 합계')) + ' — ' + keys.map(function (k) {
      var nu = k.split('|');
      return esc(nu[0]) + ' <b>' + esc(round1(tot[k])) + '</b>' + esc(nu[1]);
    }).join(' · ') : esc(T('이 주문 합계 — 아직 없음'));
  };

  M.T = T; M.esc = esc; M.P = P; M.val = val; M.shown = shown; M.isEtc = isEtc; M.pinnedNow = pinnedNow;
  M.CATS = CATS; M.catWord = catWord; M.catCls = catCls; M.round1 = round1; M.drawList = drawList;
}());
