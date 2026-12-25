/** 도면 작업판 상세의 카드 — foms-drawing-final-pen-note. */

function get(orderId, sheet) { // 표시 없는 장 = 얹을 기록 없음(합친 그림 또는 처음 그림이 바탕)
  if (!sheet || !sheet.pen) { return Promise.resolve({ objects: [] }); }
  if (sheet.note) { return Promise.resolve(sheet.note); }
  try {
    const url = '/api/orders/' + encodeURIComponent(orderId) + '/final-pen?key=' + encodeURIComponent(sheet.key);
    return fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
      .then(function (res) { return res.json().catch(function () { return null; }); })
      .then(function (body) {
        const note = body && body.success === true && body.data ? body.data.note : null;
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
  const base = ink.base();
  return { key: sheet.key, seen_key: seen, objects: ink.objects(), base_w: base.w, base_h: base.h };
}

function saved(sheet, sent, currentKey) { // 저장됨 — 바탕은 처음 원본 그대로, 기록은 방금 보낸 것
  sheet.base_url = sheet.base_url || sheet.url;
  sheet.pen = true;
  sheet.note = { objects: sent.objects, base_w: sent.base_w, base_h: sent.base_h };
  if (currentKey) { sheet.key = currentKey; sheet.url = '/api/files/view/' + currentKey; }
}
