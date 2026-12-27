// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 시트 — sheet-ids. */

/** 시트들의 객체 id 를 앞에서부터 보며 겹친 것을 makeId() 로 바꾼다(sheets 를 고친다). 바꾼 수를 돌려준다. */
function splitDupIds(sheets, makeId) {
  let seen = Object.create(null), n = 0;
  (sheets || []).forEach(function (s) {
    ((s && s.objects) || []).forEach(function (o) {
      if (!o || !o.id) { return; }
      if (seen[o.id]) {
        let id;
        do { id = makeId(); } while (seen[id]);
        o.id = id;
        n += 1;
      }
      seen[o.id] = true;
    });
  });
  return n;
}

export {};
