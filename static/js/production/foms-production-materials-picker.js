/* 도면별 자재 입력 창 — "+ 자재 추가" 고르기 칸(설계서 docs/specs/2026-12-17-production-materials_SPEC.md §4 · 시안 탭 ① renderPicker · pkOk).
 * 본사 목록 가운데 켜져 있고 늘 보이지 않는 자재 중 이 장에 아직 안 넣은 것을 종류별로 보여 준다. 목록에 없으면 직접 적고 단위를 고른다.
 * "자재 목록에도 넣기"를 고르면 POST /api/production/materials 로 목록에 넣고, 받은 id 로 줄을 넣는다(실패하면 줄을 넣지 않고 서버 글).
 * 줄만 넣는다 — 저장은 창 아래 [저장](foms-production-materials.js). */
(function () {
  'use strict';

  var M = window.FomsMat = window.FomsMat || {};
  var UNITS = ['장', 'm', '개', '롤', '통'];
  var pk = { pid: null, unit: '장', busy: false, lost: '' };

  function R(ctx, sel) { return ctx.root.querySelector(sel); }

  function renderPicker(ctx) {
    var T = M.T, esc = M.esc, s = ctx.st[ctx.cur];
    var box = R(ctx, '[data-pk-names]');
    box.innerHTML = '';
    var avail = ctx.mats.filter(function (p) { return p.active && !p.pinned && s.added.indexOf(p.id) < 0; });
    M.CATS.forEach(function (c) {
      var list = avail.filter(function (p) { return (M.CATS.indexOf(p.category) < 0 ? 'ETC' : p.category) === c; });
      if (!list.length) { return; }
      var g = document.createElement('div');
      g.className = 'pkgrp';
      g.innerHTML = '<div class="pkcat"><span class="pill ' + M.catCls(c) + '">' + esc(M.catWord(c)) + '</span></div><div class="chips"></div>';
      list.forEach(function (p) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'chip' + (pk.pid === p.id ? ' on' : '');
        b.innerHTML = esc(p.name) + ' <span class="cu">' + esc(p.unit) + '</span>';
        b.addEventListener('click', function () { pk.pid = p.id; R(ctx, '[data-pk-free]').value = ''; renderPicker(ctx); });
        g.lastChild.appendChild(b);
      });
      box.appendChild(g);
    });
    if (!avail.length) { box.innerHTML = '<div class="lbl">' + esc(T('본사 목록의 자재를 이미 다 넣었어요')) + '</div>'; }
    var u = R(ctx, '[data-pk-units]');
    u.innerHTML = '';
    UNITS.forEach(function (x) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip' + (pk.unit === x ? ' on' : '');
      b.textContent = x;
      b.addEventListener('click', function () { pk.unit = x; renderPicker(ctx); });
      u.appendChild(b);
    });
    R(ctx, '[data-pk-unitrow]').hidden = !R(ctx, '[data-pk-free]').value.trim();
  }

  function close(ctx) { R(ctx, '[data-mat-picker]').classList.remove('on'); }

  /* 앞서 답을 못 받은 이름(pk.lost)이 "이미 있는 이름"(409)으로 막히면 그때 들어간 것이다 — 목록에서 찾아 쓴다 */
  async function addToList(name) {
    var got = await M.call('/api/production/materials', 'POST', { name: name, category: 'ETC', unit: pk.unit });
    if (got.ok && got.data.material) { return { material: got.data.material }; }
    if (got.status === 409 && pk.lost === name) {
      var all = await M.call('/api/production/materials');
      var mine = ((all.ok && all.data.materials) || []).filter(function (p) { return p.active && p.name === name; })[0];
      if (mine) { return { material: mine }; }
    }
    if (got.status === 0) { pk.lost = name; }
    return { error: got.error || M.T('저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.') };
  }

  async function ok(ctx) {
    if (pk.busy) { return; }
    var T = M.T, s = ctx.st[ctx.cur];
    var free = R(ctx, '[data-pk-free]').value.trim().slice(0, 40);
    if (free && R(ctx, '[data-pk-tolist]').checked) {
      pk.busy = true;
      var ident = ctx.sheets[ctx.cur].ident;
      var got = await addToList(free);
      pk.busy = false;
      if (got.error) { ctx.toast(got.error); return; }
      var np = got.material;
      var at = ctx.sheets.findIndex(function (sh) { return sh.ident === ident; }); // 기다리는 사이 저장이 끝나면 장 상태가 새것이다
      if (at < 0) { return; }
      s = ctx.st[at];
      if (!M.P(ctx, np.id)) { ctx.mats.push(np); }
      if (s.added.indexOf(np.id) < 0) { s.added.push(np.id); }
      M.val(ctx, at, np).n = 1;
      ctx.toast(T('{name} 를 자재 목록에도 넣었어요', { name: free }));
    } else if (free) {
      s.free.push({ name: free, unit: pk.unit, model: '', n: 1 });
      ctx.toast(T('{name} 줄을 넣었어요 · 본사에 "직접 적은 자재"로 알려져요', { name: free }));
    } else if (pk.pid) {
      var p = M.P(ctx, pk.pid);
      s.added.push(pk.pid);
      M.val(ctx, ctx.cur, p).n = 1;
      ctx.toast(T('{name} 줄을 넣었어요', { name: p.name }));
    } else {
      ctx.toast(T('자재를 고르거나 이름을 적어 주세요'));
      return;
    }
    s.none = false;
    close(ctx);
    M.render(ctx);
  }

  M.picker = {
    open: function (ctx) {
      pk.pid = null; pk.unit = '장';
      R(ctx, '[data-pk-free]').value = '';
      R(ctx, '[data-pk-tolist]').checked = false;
      renderPicker(ctx);
      R(ctx, '[data-mat-picker]').classList.add('on');
    },
    close: close,
    bind: function (root, get) {
      function on(sel, type, fn) { root.querySelector(sel).addEventListener(type, function () { var c = get(); if (c) { fn(c); } }); }
      on('[data-pk-cancel]', 'click', close);
      on('[data-pk-free]', 'input', function (c) { pk.pid = null; renderPicker(c); });
      on('[data-pk-ok]', 'click', ok);
    }
  };
}());
