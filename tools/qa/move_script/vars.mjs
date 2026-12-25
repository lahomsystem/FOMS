/** `var` 를 `const` · `let` 으로 바꾼다. 맞춰 보는 도구가 뜻이 같다고 증명하는 것만 바꾸고, 나머지는 `var` 로 둔다. */

const within = (node, outer) => node.start >= outer.start && node.end <= outer.end;

/** 선언 하나가 만드는 변수들. */
function bindingsOf(scopes, { node }) {
  const found = new Set(scopes.bindings.values());
  return [...found].filter((one) => one?.ids.some((id) => node.declarations.some((declarator) => within(id, declarator.id))));
}

function bestWord({ node, isEach }, bindings) {
  const isFilled = isEach || node.declarations.every((one) => one.init);
  return isFilled && bindings.every((one) => !one.written && one.ids.length === 1) ? 'const' : 'let';
}

/** 옮길 것 안의 `var` 들을, 같은 변수를 나눠 쓰는 것끼리 묶는다. 한 묶음은 함께 바뀌어야 한다. */
export function groupVars(source, unit) {
  let groups = [];
  const { scopes } = unit.file;
  for (const one of source.declarations.filter(({ node }) => node.kind === 'var' && (within(node, unit.owner) || within(unit.owner, node)))) {
    if (source.holderOf(unit.owner) !== one.node && !within(one.node, unit.owner)) continue;
    const bindings = bindingsOf(scopes, one);
    const linked = groups.filter((group) => group.bindings.some((binding) => bindings.includes(binding)));
    const merged = { items: [{ one, word: bestWord(one, bindings) }], bindings };
    for (const group of linked) {
      merged.items.unshift(...group.items);
      merged.bindings = [...merged.bindings, ...group.bindings];
    }
    groups = [...groups.filter((group) => !linked.includes(group)), merged];
  }
  return groups;
}

const change = (group) => group.items.forEach((item) => { item.one.now = item.word; });
const restore = (group) => group.items.forEach((item) => { item.one.now = 'var'; });

/**
 * 묶음마다 바꿔 보고, 다른 곳이 늘면 되돌린다. `check` 는 지금 글을 견줘 { 옛 것 → 다른 까닭들 } 을 준다.
 * `var` 로 남긴 것을 { piece, group, reason } 로 준다.
 */
export async function settleVars(pieces, check) {
  pieces.flatMap((piece) => piece.groups).forEach(change);
  const first = await check();
  const failed = pieces.filter((piece) => piece.groups.length && first.get(piece.unit).length);
  failed.flatMap((piece) => piece.groups).forEach(restore);
  const plain = failed.length ? await check() : first;
  const doubtful = failed.filter(({ unit }) => first.get(unit).length > plain.get(unit).length);
  failed.filter((piece) => !doubtful.includes(piece)).flatMap((piece) => piece.groups).forEach(change);
  const kept = [];
  for (const piece of doubtful) {
    const before = plain.get(piece.unit);
    for (const group of piece.groups) {
      change(group);
      const reasons = (await check()).get(piece.unit);
      if (reasons.length <= before.length) continue;
      restore(group);
      kept.push({ piece, group, reason: reasons.find((reason) => !before.includes(reason)) ?? reasons[0] });
    }
  }
  return kept;
}
