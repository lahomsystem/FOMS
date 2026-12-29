/**
 * 시공 완료 준비 창 — 공동 시공이면 시공 후 사진 칸을 제품마다 하나씩 둔다(사장님 2026-12-29 '가. 제품마다 사진 칸').
 * 제품 칸에서 올린 사진은 그 제품 사진으로 남아, 완료 탭이 그 제품을 맡은 기사에게 묶는다.
 * 원래 있던 칸은 맨 아래 '여러 제품이 함께 나온 사진' 칸이 된다. 혼자 시공하는 주문은 창이 지금과 같다.
 * foms-cgate-thumbs.js · foms-complete-gate.js 가 box() 로 사진이 들어갈 칸을 찾는다.
 */
(function () {
  'use strict';

  if (window.FomsCgateProducts) {
    return;
  }

  var SHARED = 'shared';

  function parts(sheet) {
    return {
      list: sheet.querySelector('[data-foms-cgate-products]'),
      shared: sheet.querySelector('[data-foms-cgate-shared]')
    };
  }

  function mounted(sheet) {
    var list = parts(sheet).list;
    return !!list && !list.hidden;
  }

  function reset(sheet) {
    var p = parts(sheet);
    sheet.__cgatePhotoRefs = {};
    if (p.list) {
      p.list.textContent = '';
      p.list.hidden = true;
    }
    if (p.shared) {
      p.shared.hidden = true;
    }
  }

  /** 사진이 들어갈 칸. ref 가 없거나 모르는 제품이면 원래 칸이다. */
  function box(sheet, kind, ref) {
    var all = Array.prototype.slice.call(sheet.querySelectorAll('[data-foms-cgate-thumbs="' + kind + '"]'));
    var own = ref ? all.filter(function (el) { return el.getAttribute('data-foms-cgate-product') === ref; })[0] : null;
    return own || all.filter(function (el) { return !el.hasAttribute('data-foms-cgate-product'); })[0] || null;
  }

  /** 이미 올린 사진이 들어갈 칸. */
  function boxOf(sheet, kind, attId) {
    return box(sheet, kind, (sheet.__cgatePhotoRefs || {})[String(attId)]);
  }

  /** 누른 카메라 단추의 제품. 제품 칸이 없는 창이면 빈 글이다. */
  function refOf(sheet, input) {
    if (!mounted(sheet) || input.getAttribute('data-foms-cgate-input') !== 'after') {
      return '';
    }
    return input.getAttribute('data-foms-cgate-product') || SHARED;
  }

  function span(cls, text) {
    var el = document.createElement('span');
    el.className = cls;
    el.textContent = text;
    return el;
  }

  /** 제품 한 칸 — 원래 사진 칸을 본떠 만들어 단추 모양과 고르는 창이 똑같다. */
  function row(product, shots) {
    var item = document.createElement('div');
    item.className = 'foms-cgate-product';
    var head = document.createElement('div');
    head.className = 'foms-cgate-product__head';
    head.appendChild(span('foms-cgate-product__name', product.name));
    head.appendChild(product.mine ? span('foms-cgate-product__who is-mine', '내 제품')
      : span('foms-cgate-product__who', (product.workers || []).join(' · ') || '시공자 미정'));
    var copy = shots.cloneNode(true);
    var thumbs = copy.querySelector('[data-foms-cgate-thumbs]');
    thumbs.textContent = '';
    [thumbs, copy.querySelector('[data-foms-cgate-input]')].forEach(function (el) {
      el.setAttribute('data-foms-cgate-product', product.ref);
    });
    copy.querySelector('[role="button"]').setAttribute('aria-label', product.name + ' 사진 올리기');
    item.appendChild(head);
    item.appendChild(copy);
    return item;
  }

  function render(sheet, products) {
    var p = parts(sheet);
    var home = box(sheet, 'after', '');
    var shots = home ? home.closest('.foms-cgate-shots') : null;
    if (!p.list || !shots || !products || products.length < 2) {
      return;
    }
    reset(sheet);
    products.forEach(function (product) {
      (product.photo_ids || []).forEach(function (id) { sheet.__cgatePhotoRefs[String(id)] = product.ref; });
      p.list.appendChild(row(product, shots));
    });
    p.list.hidden = false;
    if (p.shared) {
      p.shared.hidden = false;
    }
    // 이 답보다 먼저 그려진 사진을 제 제품 칸으로 옮긴다.
    Array.prototype.slice.call(home.querySelectorAll('[data-att-id]')).forEach(function (tile) {
      var to = boxOf(sheet, 'after', tile.getAttribute('data-att-id'));
      if (to !== home) {
        to.appendChild(tile);
      }
    });
  }

  /** 창을 열 때 부른다. 제품을 못 읽으면 원래 칸 하나로 둔다 — 사진 올리기를 막지 않는다. */
  async function mount(sheet, orderId) {
    reset(sheet);
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/construction/visit-items', { credentials: 'same-origin' });
      var body = await res.json();
      if (body && body.success && body.data && sheet.getAttribute('data-order-id') === String(orderId)) {
        render(sheet, body.data.photo_products);
      }
    } catch (_) { /* 원래 칸 하나로 올린다 */ }
  }

  window.FomsCgateProducts = { mount: mount, reset: reset, render: render, box: box, boxOf: boxOf, refOf: refOf };
})();
