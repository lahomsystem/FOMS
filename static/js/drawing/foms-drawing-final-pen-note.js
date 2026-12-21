/* 도면팀 펜 — 저장한 장을 다시 열어 고치기(사장님 12-21 "다시 열어 고칠 수 있게").
 * 펜으로 저장한 장(sheet.pen)은 처음 원본 그림(sheet.base_url)을 바탕에 깔고, 전에 쓴 기록을
 * GET /api/orders/<id>/final-pen?key=<장 key> 로 그 장을 열 때 한 번 받아 다시 얹는다(받은 기록은 sheet.note 에 들고 있는다).
 * 못 받으면 null — 그 장은 쓰지 못하게 둔다(빈 기록으로 저장하면 전에 쓴 것이 사라진다).
 * 저장할 때는 기록 원본(objects · base_w · base_h)을 같이 보내고, 저장되면 보낸 기록을 그 장의 sheet.note 로 바꿔 둔다.
 * foms-drawing-final-pen.js 가 펜 엔진과 같이 받는다(data-js-note). */
(function () {
  'use strict';
  if (window.FomsFinalPenNote) { return; }

  function get(orderId, sheet) { // 표시 없는 장 = 얹을 기록 없음(합친 그림 또는 처음 그림이 바탕)
    if (!sheet || !sheet.pen) { return Promise.resolve({ objects: [] }); }
    if (sheet.note) { return Promise.resolve(sheet.note); }
    try {
      var url = '/api/orders/' + encodeURIComponent(orderId) + '/final-pen?key=' + encodeURIComponent(sheet.key);
      return fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
        .then(function (res) { return res.json().catch(function () { return null; }); })
        .then(function (body) {
          var note = body && body.success === true && body.data ? body.data.note : null;
          if (!note || !Array.isArray(note.objects)) { return null; }
          sheet.note = note;
          return note;
        })
        .catch(function () { return null; });
    } catch (e) {
      return Promise.resolve(null);
    }
  }
  function body(sheet, seen, ink) { // PUT payload — 장 key · 연 순간 key · 기록 원본 · 좌표 기준 크기
    var base = ink.base();
    return { key: sheet.key, seen_key: seen, objects: ink.objects(), base_w: base.w, base_h: base.h };
  }
  function saved(sheet, sent, currentKey) { // 저장됨 — 바탕은 처음 원본 그대로, 기록은 방금 보낸 것
    sheet.base_url = sheet.base_url || sheet.url;
    sheet.pen = true;
    sheet.note = { objects: sent.objects, base_w: sent.base_w, base_h: sent.base_h };
    if (currentKey) { sheet.key = currentKey; sheet.url = '/api/files/view/' + currentKey; }
  }

  window.FomsFinalPenNote = { get: get, body: body, saved: saved };
})();
