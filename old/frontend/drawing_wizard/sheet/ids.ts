/** 시트 사이에 겹친 것의 id 를 가른다. 같은 id 가 두 곳에 있으면 한쪽을 지우거나 옮길 때 다른 쪽과 헷갈린다. */

interface WithObjects { objects?: ({ id?: string } | null)[] | null }

/** 앞에서부터 보며 이미 나온 id 를 다시 만나면 makeId() 로 바꾼다(sheets 를 고친다). 그림은 지우지 않는다. 바꾼 수를 돌려준다. */
export function splitDupIds(sheets: (WithObjects | null)[] | null | undefined, makeId: () => string): number {
  const seen: Record<string, boolean> = Object.create(null);
  let n = 0;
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
