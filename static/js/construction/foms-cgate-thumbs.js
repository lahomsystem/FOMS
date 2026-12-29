/**
 * 시공 완료 준비 창 — 사진 썸네일 칸(사장님 2026-12-12 핫픽스).
 * - 썸네일을 누르면 FOMS 공통 확대 창(GlobalImageViewer)으로 크게 본다. 같은 칸 사진끼리 넘겨 본다. 동영상은 재생.
 * - 썸네일 오른쪽 위 작은 x 뱃지 → 증빙에서 빼고(DELETE construction/evidence) 첨부도 지운다(기존 첨부 삭제 API).
 * - 창을 다시 열면 이미 올린 사진도 썸네일로 다시 그린다(장수만 보이고 지울 수 없던 문제).
 * foms-complete-gate.js 가 init(applyEvidence)로 붙이고 add · seed 를 부른다.
 */
(function () {
  'use strict';

  if (window.FomsCgateThumbs) {
    return;
  }

  var applyEvidence = null;
  var VIDEO_RE = /\.(mp4|mov|avi|mkv|webm|m4v|3gp)$/i;

  function kindLabel(kind) {
    return kind === 'after' ? '시공 후' : '시공 전';
  }

  // tile = <span .foms-cgate-tile [data-att-id]> <img|video .foms-cgate-thumb> <button x> </span>
  function add(thumbs, kind, opts) {
    var tile = document.createElement('span');
    tile.className = 'foms-cgate-tile';
    var media = document.createElement(opts.video ? 'video' : 'img');
    media.className = 'foms-cgate-thumb';
    if (opts.video) {
      media.muted = true;
      media.setAttribute('playsinline', '');
      media.preload = 'metadata';
      media.setAttribute('aria-label', kindLabel(kind) + ' 동영상');
    } else {
      media.alt = kindLabel(kind) + ' 사진';
    }
    if (opts.src) {
      media.src = opts.src;
    }
    tile.setAttribute('data-foms-cgate-full', opts.full || opts.src || '');
    tile.setAttribute('data-foms-cgate-name', opts.name || (opts.video ? 'video.mp4' : '사진'));
    if (opts.video) {
      tile.setAttribute('data-foms-cgate-video', '1');
    }
    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'foms-cgate-tile__x';
    x.setAttribute('data-foms-cgate-remove', '');
    x.setAttribute('aria-label', kindLabel(kind) + ' 사진 지우기');
    x.textContent = '×';
    tile.appendChild(media);
    tile.appendChild(x);
    if (opts.attId) {
      tile.setAttribute('data-att-id', String(opts.attId));
    } else {
      tile.classList.add('is-uploading');  // 다 올라가기 전에는 x 를 숨긴다(지울 첨부 id 가 아직 없다)
    }
    thumbs.appendChild(tile);
    return tile;
  }

  function done(tile, attId) {
    tile.setAttribute('data-att-id', String(attId));
    tile.classList.remove('is-uploading');
  }

  // 창을 열 때: 증빙 id 중 아직 썸네일이 없는 것만 첨부 목록에서 찾아 그린다.
  function seed(sheet, orderId, ev) {
    var want = { before: (ev && ev.before) || [], after: (ev && ev.after) || [] };
    if (!want.before.length && !want.after.length) {
      return;
    }
    fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments?category=construction', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.success || sheet.getAttribute('data-order-id') !== String(orderId)) {
          return;  // 그사이 다른 주문 창으로 바뀌었으면 그리지 않는다
        }
        var byId = {};
        (d.attachments || []).forEach(function (a) { byId[a.id] = a; });
        ['after', 'before'].forEach(function (kind) {
          var products = window.FomsCgateProducts;
          want[kind].forEach(function (id) {
            var a = byId[id];
            var thumbs = products ? products.boxOf(sheet, kind, id) : sheet.querySelector('[data-foms-cgate-thumbs="' + kind + '"]');
            if (!a || !thumbs || thumbs.querySelector('[data-att-id="' + id + '"]')) {
              return;
            }
            var video = a.file_type === 'video' || VIDEO_RE.test(a.filename || '');
            add(thumbs, kind, {
              video: video,
              src: video ? a.view_url : (a.small_url || a.thumbnail_view_url || a.view_url),
              full: a.view_url,
              name: a.filename,
              attId: id
            });
          });
        });
      })
      .catch(function () { /* 다시 그리기 실패는 장수만 남긴다 */ });
  }

  function preview(tile) {
    var thumbs = tile.parentNode;
    var tiles = Array.prototype.slice.call(thumbs.querySelectorAll('.foms-cgate-tile'));
    var files = tiles.map(function (t) {
      var name = t.getAttribute('data-foms-cgate-name') || '사진';
      if (t.hasAttribute('data-foms-cgate-video') && !VIDEO_RE.test(name)) {
        name += '.mp4';  // 공통 창은 이름 끝으로 동영상을 가린다
      }
      return { view_url: t.getAttribute('data-foms-cgate-full'), filename: name };
    });
    if (window.GlobalImageViewer && window.GlobalImageViewer.open) {
      window.GlobalImageViewer.open(files, tiles.indexOf(tile));
    }
  }

  function remove(sheet, tile) {
    var orderId = sheet.getAttribute('data-order-id');
    var attId = tile.getAttribute('data-att-id');
    var thumbs = tile.parentNode;
    var kind = thumbs ? thumbs.getAttribute('data-foms-cgate-thumbs') : '';
    if (!orderId || !attId || !kind || tile.classList.contains('is-removing')) {
      return;
    }
    tile.classList.add('is-removing');
    var send = window.fomsMutationFetch || function (url, opts) {
      return fetch(url, opts).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (data) {
          return { ok: r.ok && data.success !== false, data: data, message: data.error || data.message };
        });
      }).catch(function () { return { ok: false, data: {}, message: '네트워크 오류가 발생했습니다.' }; });
    };
    var base = '/api/orders/' + encodeURIComponent(orderId);
    send(base + '/construction/evidence', {
      method: 'DELETE',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: kind, attachment_id: Number(attId) })
    }).then(function (res) {
      if (!res.ok) {
        tile.classList.remove('is-removing');
        window.alert(res.message || '사진을 지우지 못했습니다. 다시 눌러 주세요.');
        return;
      }
      if (tile.parentNode) {
        tile.parentNode.removeChild(tile);
      }
      if (applyEvidence) {
        applyEvidence(sheet, (res.data && res.data.data) || {});
      }
      // 첨부 파일도 휴지통으로 — 권한이 없으면(남이 올린 사진) 증빙에서만 빠진다.
      send(base + '/attachments/' + encodeURIComponent(attId), { method: 'DELETE', credentials: 'same-origin' });
    });
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target;
    var tile = t && t.closest ? t.closest('.foms-cgate-tile') : null;
    var sheet = tile ? tile.closest('[data-foms-cgate-sheet]') : null;
    if (!sheet) {
      return;
    }
    ev.preventDefault();
    if (t.closest('[data-foms-cgate-remove]')) {
      remove(sheet, tile);
    } else {
      preview(tile);
    }
  });

  window.FomsCgateThumbs = {
    init: function (fn) { applyEvidence = fn; },
    add: add,
    done: done,
    seed: seed
  };
})();
