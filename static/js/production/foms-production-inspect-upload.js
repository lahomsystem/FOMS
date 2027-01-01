/* 최종 검수 사진 — 서버 주고받기와 사진 칸 그리기(설계서 2026-12-23 검수 사진). 창 · 카드 줄은 foms-production-inspect-photos.js.
 * 올리기는 한 장씩. 모두 올라간 뒤에 뺀 사진을 지운다(중간에 끊겨도 있던 사진이 먼저 없어지지 않게). */
(function () {
  'use strict';
  if (window.FomsInspectUpload) { return; }
  var API = '/api/production/inspect-photos';
  var OFFLINE = '연결이 끊겨 저장하지 못했어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
  var CAM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.6"/></svg>';
  var PIC = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="m4 17 5-4 3 2.4 4-4.4 4.500 5"/></svg>';

  function attr(n, k) { return (n && n.getAttribute(k)) || ''; }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) { n.className = cls; } if (text) { n.textContent = text; } return n; }
  function btn(cls, label, text) { var b = el('button', cls, text); b.type = 'button'; if (label) { b.setAttribute('aria-label', label); } return b; }

  // ── 서버 ──
  function call(url, opts, ms) { // 본문까지 ms(보통 20초) 안에 오지 않으면 끊고 알린다. 그 뒤에 온 답은 버린다
    var stop = new AbortController(), clock;
    var late = new Promise(function (_, no) { clock = window.setTimeout(function () { no(new Error(SLOW)); stop.abort(); }, ms || 20000); });
    var answer = fetch(url, Object.assign({ credentials: 'same-origin', signal: stop.signal }, opts)).then(function (res) {
      if (res.status === 413) { throw new Error('사진이 너무 커요. 크기를 줄여 올려 주세요.'); }
      return res.json().catch(function () { return null; }).then(function (body) {
        if (res.ok && body && body.success === true) { return body.data || {}; }
        var err = new Error((body && body.error) || '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.');
        err.code = body && body.data && body.data.code;
        throw err;
      });
    }, function () { throw new Error(OFFLINE); });
    return Promise.race([answer, late]).then(function (data) { window.clearTimeout(clock); return data; }, function (e) { window.clearTimeout(clock); throw e; });
  }
  function newKey() { var c = window.crypto; return c && typeof c.randomUUID === 'function' ? c.randomUUID() : 'insp-' + Date.now() + '-' + Math.random().toString(16).slice(2); }
  function shrink(file) { // 다른 사진과 같은 규칙으로 줄여 올린다(긴 변 1920px, 큰 PNG 는 JPG). 줄이지 못하면 원본
    return typeof window.compressImageFile !== 'function' ? Promise.resolve(file) : window.compressImageFile(file, { quality: 0.8, pngToJpeg: true }).catch(function () { return file; });
  }
  function upload(card, item) { // 다시 눌러도 같은 번호라 두 장이 되지 않는다
    item.key = item.key || newKey();
    return shrink(item.file).then(function (file) {
      var form = new FormData();
      form.append('order_id', attr(card, 'data-order-id'));
      form.append('drawing_key', attr(card, 'data-key'));
      form.append('file', file, file.name);
      return call(API, { method: 'POST', body: form, headers: { 'Idempotency-Key': item.key } }, 60000);
    }).then(function (data) { return data.photo; });
  }
  function erase(id) { // 그사이 누가 먼저 지웠으면 지운 것과 같다
    return call(API + '/' + encodeURIComponent(id), { method: 'DELETE' }).catch(function (e) { if (e.code !== 'NOT_FOUND') { throw e; } });
  }
  function saved(items) { return items.filter(function (p) { return !p.fresh; }); }
  function flush(d, store) { // 새 사진을 차례로 올리고 → 뺀 사진을 지운다. 한 걸음마다 카드에 적어 둔다
    d.sent = true;
    var fresh = d.items.filter(function (p) { return p.fresh; })[0];
    if (fresh) {
      return upload(d.card, fresh).then(function (photo) {
        d.items[d.items.indexOf(fresh)] = photo;
        URL.revokeObjectURL(fresh.url);
        store(d.card, saved(d.items).concat(d.removed));
        return flush(d, store);
      });
    }
    if (d.removed.length) {
      return erase(d.removed[0].id).then(function () { d.removed.shift(); store(d.card, saved(d.items).concat(d.removed)); return flush(d, store); });
    }
    return Promise.resolve();
  }
  function dirty(d) { return d.removed.length > 0 || d.items.some(function (p) { return p.fresh; }); }

  // ── 사진 칸(시안 636~639줄) — 올리기 창과 [검수 완료] 창이 같이 쓴다 ──
  function picker(cls, icon, text, camera) {
    var label = el('label'), input = el('input');
    label.innerHTML = icon;
    label.appendChild(el('span', '', text));
    input.type = 'file';
    input.accept = !camera && /Android/i.test(navigator.userAgent) ? 'image/*,application/x-foms-gallery' : 'image/*'; // 삼성 갤러리 앨범까지 고르게(2026-11-05)
    input.setAttribute('data-foms-no-capture', '');
    input.setAttribute('data-pp-insp-file', cls);
    if (camera) { input.setAttribute('capture', 'environment'); } else { input.multiple = true; }
    label.appendChild(input);
    return label;
  }
  function draw(d, save) { // save = 올리기 창의 저장 단추([검수 완료] 창은 확인 창 단추를 쓰므로 없음)
    var n = d.items.length, box = d.box, head = el('p', 'pp-insw__h'), pick = box.querySelector('.pp-insw__pick');
    var fresh = d.items.filter(function (p) { return p.fresh; }).length;
    if (pick) { // 카메라가 열려 있는 동안 이 칸을 새로 만들면 찍은 사진이 들어오지 않는다 — 그대로 둔다
      [].slice.call(box.children).forEach(function (n) { if (n !== pick) { box.removeChild(n); } });
    } else {
      box.textContent = '';
      pick = el('div', 'pp-insw__pick');
      pick.append(picker('cam', CAM, '카메라로 찍기', true), picker('gal', PIC, '갤러리에서 고르기', false));
      box.appendChild(pick);
    }
    head.appendChild(el('span', '', (d.fin ? '최종 검수 사진 ' : '올릴 사진 ') + n + '장'));
    head.appendChild(el('small', '', '시공기사의 출고 · 시공 탭에 보입니다'));
    box.insertBefore(head, pick);
    if (n) {
      var grid = el('div', 'pp-insw__grid');
      d.items.forEach(function (p, i) {
        var cell = el('div', 'pp-insw__ph'), see = btn('', '사진 ' + (i + 1) + ' 크게 보기'), img = el('img'), x = btn('pp-insw__x', '사진 ' + (i + 1) + ' 빼기');
        img.src = p.fresh ? p.url : p.thumb || p.url;
        img.alt = '';
        see.setAttribute('data-pp-insp-dsee', i);
        see.appendChild(img);
        x.setAttribute('data-pp-insp-rm', i);
        x.appendChild(el('span', '', '×'));
        cell.append(see, x);
        if (p.fresh) { cell.appendChild(el('span', 'pp-insw__new', '새 사진')); }
        grid.appendChild(cell);
      });
      box.appendChild(grid);
    } else { box.appendChild(el('p', 'pp-insw__none', '아직 올린 사진이 없습니다.')); }
    box.hidden = false;
    if (save) {
      save.textContent = fresh ? '사진 ' + fresh + '장 저장' : '저장';
      save.setAttribute('aria-disabled', String(!dirty(d)));
    }
  }
  function list(card) { return call(API + '?order_id=' + encodeURIComponent(attr(card, 'data-order-id')) + '&drawing_key=' + encodeURIComponent(attr(card, 'data-key'))); }

  window.FomsInspectUpload = { CAM: CAM, attr: attr, el: el, btn: btn, list: list, erase: erase, flush: flush, dirty: dirty, draw: draw };
})();
