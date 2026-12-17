/* 생산 자재 목록 관리 화면 — 그리기(시안 탭 ④ renderAdmin 의 마크업 부분). 서버 부르기는 -admin.js, 여기는 DOM 만 만든다.
 * 사람이 적은 글(이름 · 모델 번호)은 textContent 로만 넣는다. ctx = { items, free, cat, canEdit, cats, units, on: { patch, move, promote, pick } }.
 * window.FomsMatAdminView 를 한 번만 만든다. */
(function () {
  'use strict';
  if (window.FomsMatAdminView) { return; }
  var A = window.FomsMatAdminApi;
  if (!A) { return; }
  var el = A.el;

  function optionList(values, current, labelOf) {
    var list = values.indexOf(current) < 0 ? values.concat([current]) : values;  // 옛 값이 목록 밖이어도 그대로 보인다
    return list.map(function (v) {
      var o = el('option', '', labelOf ? labelOf(v) : v);
      o.value = v;
      if (v === current) { o.selected = true; }
      return o;
    });
  }

  function field(cls, tag, field) {
    var node = el(tag, 'fpm-cell' + (cls ? ' ' + cls : ''));
    node.setAttribute('data-f', field);
    return node;
  }

  function switchBox(checked, key, label, ctx, item) {
    var box = el('label', 'fpm-sw');
    var input = el('input');
    input.type = 'checkbox';
    input.checked = !!checked;
    input.setAttribute('aria-label', label);
    input.addEventListener('change', function () {
      var patch = {};
      patch[key] = input.checked;
      ctx.on.patch(item, patch);
    });
    box.appendChild(input);
    box.appendChild(el('span'));
    return box;
  }

  function chipsCell(item, ctx) {
    var box = el('div', 'fpm-chips');
    item.models.forEach(function (m, i) {
      var chip = el('span', 'fpm-mchip', m);
      if (ctx.canEdit) {
        var x = el('button', '', '×');
        x.type = 'button';
        x.setAttribute('aria-label', m + ' 빼기');
        x.addEventListener('click', function () {
          ctx.on.patch(item, { models: item.models.filter(function (_, j) { return j !== i; }) });
        });
        chip.appendChild(x);
      }
      box.appendChild(chip);
    });
    if (ctx.canEdit) {
      var add = el('input', 'fpm-cell fpm-addm');
      add.placeholder = '+ 번호 넣고 Enter';
      add.maxLength = 40;
      add.addEventListener('keydown', function (e) {
        var v = add.value.trim();
        if (e.key === 'Enter' && !e.isComposing && v) { e.preventDefault(); ctx.on.patch(item, { models: item.models.concat([v]) }); }
      });
      box.appendChild(add);
    }
    return box;
  }

  function byText(item) {
    var day = A.mdText(item.updated_at);
    return (day ? day + ' ' : '') + (item.updated_by_name || '');
  }

  function cell(cls, child) {
    var td = el('td', cls || '');
    if (child) { td.appendChild(typeof child === 'string' ? document.createTextNode(child) : child); }
    return td;
  }

  function stateText(on) { return el('span', on ? 'fpm-pill g' : 'fpm-pill', on ? '켜짐' : '꺼짐'); }

  function row(item, idx, ctx) {
    var tr = el('tr', item.active ? '' : 'off');
    tr.setAttribute('data-material-id', String(item.id));
    if (ctx.canEdit) {
      var mv = cell('l');
      [['▲', -1, '위로'], ['▼', 1, '아래로']].forEach(function (d) {
        var b = el('button', 'fpm-mini', d[0]);
        b.type = 'button';
        b.setAttribute('aria-label', item.name + ' ' + d[2]);
        b.addEventListener('click', function () { ctx.on.move(idx, d[1]); });
        mv.appendChild(b);
      });
      tr.appendChild(mv);
      var name = field('', 'input', 'name');
      name.value = item.name;
      name.maxLength = 40;
      var cat = field('', 'select', 'category');
      optionList(ctx.cats, item.category, A.label).forEach(function (o) { cat.appendChild(o); });
      var unit = field('sm', 'select', 'unit');
      optionList(ctx.units, item.unit).forEach(function (o) { unit.appendChild(o); });
      [name, cat, unit].forEach(function (node) {
        node.addEventListener('change', function () {
          var key = node.getAttribute('data-f');
          var v = node.value.trim();
          if (!v || v === item[key]) { node.value = item[key]; return; }  // 빈 이름 · 그대로면 원래 값(시안 `trim()||원래값`)
          var patch = {};
          patch[key] = v;
          ctx.on.patch(item, patch);
        });
      });
      tr.appendChild(cell('l', name));
      tr.appendChild(cell('l', cat));
      tr.appendChild(cell('l', unit));
    } else {
      tr.appendChild(cell('l', String(idx + 1)));
      tr.appendChild(cell('l', el('b', '', item.name)));
      tr.appendChild(cell('l', el('span', 'fpm-pill ' + A.color(item.category), A.label(item.category))));
      tr.appendChild(cell('l', item.unit));
    }
    tr.appendChild(cell('l', chipsCell(item, ctx)));
    tr.appendChild(cell('', ctx.canEdit ? switchBox(item.pinned, 'pinned', item.name + ' 태블릿에 늘 보이기', ctx, item) : stateText(item.pinned)));
    tr.appendChild(cell('', ctx.canEdit ? switchBox(item.active, 'active', item.name + ' 쓰기', ctx, item) : stateText(item.active)));
    tr.appendChild(cell('l fpm-by', byText(item)));
    return tr;
  }

  function filterBar(box, ctx) {
    box.textContent = '';
    ['ALL'].concat(ctx.cats).forEach(function (c) {
      var count = ctx.items.filter(function (p) { return p.category === c; }).length;
      var b = el('button', 'fpm-sel' + (ctx.cat === c ? ' on' : ''), c === 'ALL' ? '전체' : A.label(c) + ' ' + count);
      b.type = 'button';
      b.addEventListener('click', function () { ctx.on.pick(c); });
      box.appendChild(b);
    });
  }

  function countText(ctx) {
    var on = ctx.items.filter(function (p) { return p.active; });
    return on.length + '개 쓰는 중 · 태블릿에 늘 보이는 것 ' + on.filter(function (p) { return p.pinned; }).length + '개';
  }

  function table(body, ctx) {
    body.textContent = '';
    ctx.items.forEach(function (item, idx) {
      if (ctx.cat === 'ALL' || item.category === ctx.cat) { body.appendChild(row(item, idx, ctx)); }  // 순서는 거르기와 상관없이 전체 차례(idx)
    });
  }

  function freeTable(body, ctx) {
    body.textContent = '';
    ctx.free.forEach(function (x) {
      var tr = el('tr');
      tr.appendChild(cell('l', el('b', '', x.name)));
      tr.appendChild(cell('l', x.unit));
      tr.appendChild(cell('', x.count + '번'));
      tr.appendChild(cell('l', (A.mdText(x.last_at) + ' ' + (x.last_by_name || '')).trim()));
      var last = cell('');
      if (ctx.canEdit) {
        var b = el('button', 'fpm-sel on', '목록에 넣기');
        b.type = 'button';
        b.setAttribute('aria-label', x.name + ' 목록에 넣기');
        b.addEventListener('click', function () { ctx.on.promote(x); });
        last.appendChild(b);
      }
      tr.appendChild(last);
      body.appendChild(tr);
    });
    if (!ctx.free.length) {
      var tr = el('tr');
      var td = cell('l', '없어요');
      td.colSpan = 5;
      tr.appendChild(td);
      body.appendChild(tr);
    }
  }

  window.FomsMatAdminView = { filterBar: filterBar, countText: countText, table: table, freeTable: freeTable, optionList: optionList };
})();
