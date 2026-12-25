/** 짝지은 함수 하나에 판정을 내린다. 같다고 증명되지 않은 것은 모두 '다름'이다. */
import { compareUnits } from './compare.mjs';
import { checkDeclarations } from './declare.mjs';
import { checkNames } from './meaning.mjs';
import { isFunction, walk } from './tree.mjs';

export const SAME = '같음';
export const DECLARED = '선언만 다름';
export const RENAMED = '부르는 이름만 다름';
export const DIFFERENT = '다름';

/** 이름만 보고는 뜻을 알 수 없게 하는 것. 있으면 증명할 수 없다. */
function unreadable(node) {
  let found = null;
  walk(node, (one) => {
    if (one.type === 'WithStatement' || (one.type === 'CallExpression' && one.callee.name === 'eval')) found ??= one;
  });
  return found && { reason: 'eval 이나 with 가 있어 이름이 가리키는 것을 알 수 없다', old: found, now: null };
}

/** 모듈은 언제나 엄격 모드다. 엄격하지 않던 옛 코드가 엄격 모드에서 다르게 도는 자리를 찾는다. */
function looseSpots({ file, node: root }) {
  const spots = [];
  const spot = (reason, node) => spots.push({ reason, old: node, now: null });
  const nested = new Set();
  const isGlobal = (node) => node?.type === 'Identifier' && !file.scopes.bindings.get(node);
  walk(root, (node) => {
    if (node.type === 'AssignmentExpression' && isGlobal(node.left)) spot('선언하지 않은 이름에 값을 넣는다. 모듈에서는 오류가 난다', node);
    if (node.type === 'FunctionDeclaration' && !isFunction(file.scopes.parents.get(file.scopes.parents.get(node))) && node !== root) nested.add(node.id.name);
  });
  walk(root, (node) => {
    if (isGlobal(node) && nested.has(node.name)) spot('블록 안에서 선언한 함수를 블록 밖에서 쓴다. 모듈에서는 보이지 않는다', node);
  });
  return spots;
}

function verdictOf(spots, pairs, isRedeclared) {
  if (spots.length) return DIFFERENT;
  if (pairs.length) return RENAMED;
  return isRedeclared ? DECLARED : SAME;
}

/** 함수를 적은 꼴(선언 · 식 · 화살표)이나 바깥 변수의 선언 낱말이 달라졌는가. */
function wrapperChanged(old, now) {
  if (old.kind === 'function') return old.node.type !== now.node.type;
  const kindOf = ({ file, owner }) => file.scopes.parents.get(owner)?.kind;
  return kindOf(old) !== kindOf(now);
}

function outerSpots(old, now) {
  const { file, owner } = now;
  const isConst = now.kind === 'value' && file.scopes.parents.get(owner)?.kind === 'const';
  return isConst && file.scopes.bindings.get(owner.id)?.written ? [{ reason: 'const 인데 값을 다시 넣는다', old: old.owner, now: owner }] : [];
}

/** { verdict, spots, pairs } 를 준다. */
export function judge(meaning, old, now) {
  const compared = compareUnits(old, now);
  const named = checkNames(meaning, old, now, compared);
  const declared = checkDeclarations(now.file.scopes, compared.declarations, named.split);
  const spots = [...compared.spots, ...named.spots, ...declared.spots, ...outerSpots(old, now)];
  if (old.node) {
    spots.push(...[unreadable(old.node)].filter(Boolean));
    if (!old.file.strict) spots.push(...looseSpots(old));
  }
  return { verdict: verdictOf(spots, named.pairs, declared.changed || wrapperChanged(old, now)), spots, pairs: named.pairs };
}
