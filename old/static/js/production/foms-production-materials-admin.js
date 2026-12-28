/* 생산 자재 목록 관리 화면(/erp/production/materials) — 몸통: 불러오기 · 고치기 · 순서 · 새 자재 · 직접 적은 자재 올리기.
 * 설계서 docs/specs/2026-12-17-production-materials_SPEC.md §6 · §11 D, 시안 탭 ④ 의 changed · nfAdd 와 같은 동작.
 * 고칠 때마다 서버에 바로 저장하고(PATCH 는 보던 때 updated_at 을 같이 보낸다), 맞지 않으면(409) 새로 불러온다.
 * 그리기는 -admin-view.js, 서버 부르기 · 토스트는 -admin-api.js. 리스너는 화면 한 번만(data-fpm-bound). */
(function () {
  'use strict';
  var A = window.FomsMatAdminApi;
  var V = window.FomsMatAdminView;
  var root = document.querySelector('[data-fpm-admin]');
  if (!A || !V || !root || root.getAttribute('data-fpm-bound') === '1') { return; }
  root.setAttribute('data-fpm-bound', '1');

  var SAVED = '저장했어요 · 공장 태블릿에 바로 반영돼요';
  var BASE = root.getAttribute('data-fpm-api') || '/api/production/materials';
  var ctx = {
    items: [], free: [], cat: 'ALL', canEdit: root.getAttribute('data-can-edit') === 'true',
    cats: A.safeJsonParse(root.getAttribute('data-fpm-cats'), []) || [],
    units: A.safeJsonParse(root.getAttribute('data-fpm-units'), []) || [],
    on: {}
  };
  var busy = false;
  var $ = function (id) { return document.getElementById(id); };

  function draw() {
    $('fpmAdmCount').textContent = V.countText(ctx);
    V.filterBar($('fpmCatFilter'), ctx);
    V.table($('fpmAdmBody'), ctx);
    V.freeTable($('fpmFreeBody'), ctx);
  }

  function message(body, text) {
    var tr = document.createElement('tr');
    var td = document.createElement('td');
    td.className = 'l';
    td.colSpan = 8;
    td.textContent = text;
    tr.appendChild(td);
    body.textContent = '';
    body.appendChild(tr);
  }

  // 목록 · 직접 적은 자재 둘 다 새로 읽는다. 처음과 "다른 사람이 먼저 고쳤어요" 뒤에 쓴다.
  function load(first) {
    if (first) { message($('fpmAdmBody'), '불러오는 중이에요'); }
    return Promise.all([A.call('GET', BASE), A.call('GET', BASE + '/free-names')]).then(function (rs) {
      if (!rs[0].ok) {
        if (first) { message($('fpmAdmBody'), '불러오지 못했어요. 화면을 새로 열어 주세요.'); }
        A.toast(rs[0].message);
        return false;
      }
      ctx.items = rs[0].data.materials || [];
      ctx.free = rs[1].ok ? (rs[1].data.names || []) : ctx.free;
      draw();
      return true;
    });
  }

  // 서버 거절 뒤 — 겹침 · 먼저 고침이면 새로 불러오고, 아니면 입력 칸만 원래대로 돌린다
  function failed(res) {
    if (res.code === 'MATERIAL_CHANGED') {
      A.toast('다른 사람이 먼저 고쳤어요. 새로 불러올게요');
      return load(false);
    }
    A.toast(res.code === 'NAME_DUPLICATE' ? '같은 이름이 이미 있어요' : res.message);
    draw();
    return Promise.resolve();
  }

  // 서버 차례와 같게 — 켜진 것이 앞(순서대로), 끈 것은 맨 아래(순서대로)
  function tidy(items) {
    return items.slice().sort(function (a, b) {
      return (b.active ? 1 : 0) - (a.active ? 1 : 0) || a.sort_order - b.sort_order || a.id - b.id;
    });
  }

  function run(job) {
    if (busy) { draw(); return Promise.resolve(); }
    busy = true;
    return job().then(function () { busy = false; }, function () { busy = false; draw(); });
  }

  ctx.on.patch = function (item, fields) {
    return run(function () {
      var body = { updated_at: item.updated_at };
      Object.keys(fields).forEach(function (k) { body[k] = fields[k]; });
      return A.call('PATCH', BASE + '/' + item.id, body).then(function (res) {
        if (!res.ok) { return failed(res); }
        ctx.items = tidy(ctx.items.map(function (p) { return p.id === item.id ? res.data.material : p; }));
        draw();
        A.toast(SAVED);
      });
    });
  };

  ctx.on.move = function (idx, dir) {
    // 종류로 거른 상태에서는 보이는 이웃과만 자리를 바꾼다(숨은 줄과 바꾸면 눌러도 아무것도 안 움직여 보인다). 켜진 것끼리 · 꺼진 것끼리만(꺼진 것은 맨 아래)
    var j = idx + dir;
    while (j >= 0 && j < ctx.items.length && ctx.cat !== 'ALL' && ctx.items[j].category !== ctx.cat && ctx.items[j].active === ctx.items[idx].active) { j += dir; }
    if (j < 0 || j >= ctx.items.length || ctx.items[j].active !== ctx.items[idx].active) { return; }
    return run(function () {
      var ids = ctx.items.map(function (p) { return p.id; });
      var hold = ids[idx];
      ids[idx] = ids[j];
      ids[j] = hold;
      return A.call('POST', BASE + '/reorder', { ids: ids }).then(function (res) {
        if (!res.ok) { return failed(res); }
        ctx.items = res.data.materials || ctx.items;
        draw();
        A.toast(SAVED);
      });
    });
  };

  ctx.on.pick = function (cat) { ctx.cat = cat; draw(); };

  ctx.on.promote = function (entry) {
    return run(function () {
      return A.call('POST', BASE + '/promote', { name: entry.name, unit: entry.unit, category: 'ETC', pinned: false }).then(function (res) {
        if (!res.ok) { return failed(res); }
        return load(false).then(function () { A.toast(SAVED); });
      });
    });
  };

  function bindNewForm() {
    var add = $('fpmNfAdd');
    if (!add) { return; }  // 보기만 하는 사람 — 새 자재 폼이 없다
    V.optionList(ctx.cats, ctx.cats[0], A.label).forEach(function (o) { $('fpmNfCat').appendChild(o); });
    V.optionList(ctx.units, ctx.units[0]).forEach(function (o) { $('fpmNfUnit').appendChild(o); });
    add.addEventListener('click', function () {
      var name = $('fpmNfName').value.trim();
      if (!name) { A.toast('자재 이름을 적어 주세요'); return; }
      if (ctx.items.some(function (p) { return p.name === name; })) { A.toast('같은 이름이 이미 있어요'); return; }
      var models = $('fpmNfModels').value.split(',').map(function (s) { return s.trim(); }).filter(Boolean);
      run(function () {
        var body = { name: name, category: $('fpmNfCat').value, unit: $('fpmNfUnit').value, models: models, pinned: $('fpmNfPin').checked };
        return A.call('POST', BASE, body).then(function (res) {
          if (!res.ok) { return failed(res); }
          ctx.items = tidy(ctx.items.concat([res.data.material]));
          $('fpmNfName').value = '';
          $('fpmNfModels').value = '';
          $('fpmNfPin').checked = false;
          draw();
          A.toast(SAVED);
        });
      });
    });
  }

  bindNewForm();
  load(true);
})();
