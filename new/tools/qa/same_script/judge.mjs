/** 짝지은 함수 하나에 판정을 내린다. 같다고 증명되지 않은 것은 모두 '다름'이다. */
import { compareUnits } from './compare.mjs';
import { checkDeclarations, isUsedEarly } from './declare.mjs';
import { checkNames } from './meaning.mjs';
import { isFunction, walk } from './tree.mjs';
import { isFixed, isMadeWhenReady, mayStayEmpty } from './wrappers.mjs';

export const SAME = '같음';
export const DECLARED = '선언만 다름';
export const FROM_SCREEN = '화면 값만 다름';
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

function verdictOf({ spots, pairs, values }, isRedeclared) {
  if (spots.length) return DIFFERENT;
  if (pairs.length) return RENAMED;
  if (values.length) return FROM_SCREEN;
  return isRedeclared ? DECLARED : SAME;
}

/** 함수를 적은 꼴(선언 · 식 · 화살표)이나 바깥 변수의 선언 낱말이 달라졌는가. */
function wrapperChanged(old, now) {
  if (old.kind === 'function') return old.node.type !== now.node.type;
  const kindOf = ({ file, owner }) => file.scopes.parents.get(owner)?.kind;
  return kindOf(old) !== kindOf(now);
}

/** 함수 밖의 변수에 값이 들어가는 때가 달라지는 자리. 선언한 줄보다 먼저 쓰이면 값이 없다. */
function earlySpots(old, now) {
  if (isUsedEarly(old)) return ['선언한 줄이 돌기 전에도 쓸 수 있던 변수다. 그때는 값이 없었는데 새 파일에서도 그런지 알 수 없다'];
  return isUsedEarly(now) ? ['새 파일에서는 선언한 줄이 돌기 전에 쓰일 수 있다. 그때는 값이 없거나 오류가 난다'] : [];
}

/** 함수 밖의 값을 셈하는 때가 달라지는 자리. 언제 셈해도 같은 값이면 없다. */
function timingSpots(old, now) {
  if (now.owner.type !== 'VariableDeclarator' || isFixed(old.node)) return [];
  const spots = [];
  if (isMadeWhenReady(old) && !isMadeWhenReady(now)) spots.push('문서를 다 읽은 뒤(DOMContentLoaded)에 셈하던 값을 파일을 읽자마자 셈한다');
  if (isMadeWhenReady(now) && !isMadeWhenReady(old)) spots.push('파일을 읽자마자 셈하던 값을 문서를 다 읽은 뒤(DOMContentLoaded)에 셈한다');
  if (mayStayEmpty(old) !== mayStayEmpty(now)) spots.push('감싼 함수가 앞에서 그만두면(return) 셈하지 않던 값이다. 새 파일도 그럴 때 셈하지 않는지 알 수 없다');
  return spots;
}

/** const 로 선언해 놓고 값을 다시 넣는가. */
function constSpots({ file: { scopes }, owner }) {
  const isBroken = owner.type === 'VariableDeclarator' && scopes.parents.get(owner).kind === 'const' && scopes.bindings.get(owner.id)?.written;
  return isBroken ? ['const 인데 값을 다시 넣는다'] : [];
}

const outerSpots = (old, now) => [...constSpots(now), ...timingSpots(old, now), ...earlySpots(old, now)].map((reason) => ({ reason, old: old.owner, now: now.owner }));

/** 다른 파일에서 가져온 이름에는 값을 넣을 수 없다. 모듈에서는 오류가 난다. */
function importSpots({ file, node: root }) {
  const isImport = (node) => file.scopes.bindings.get(node)?.kinds.has('import');
  const spots = [];
  walk(root, (node) => {
    const target = node.type === 'AssignmentExpression' ? node.left : node.type === 'UpdateExpression' && node.argument;
    if (target && isImport(target)) spots.push({ reason: `${target.name} 는 다른 파일에서 가져온 이름이라 값을 넣을 수 없다`, old: null, now: node });
  });
  return spots;
}

/** 템플릿이 넣거나 빼던 코드는 나무만 봐서는 같은지 알 수 없다. */
const blockSpots = ({ file, owner }) => (file.screen?.blocksAt(owner) ?? [])
  .map((one) => ({ reason: `Jinja ${one.all.replace(/\s+/g, ' ')} 가 걸린 코드라 같은지 알 수 없다`, old: owner, now: null }));

/** { verdict, spots, pairs, values } 를 준다. */
export function judge(meaning, old, now) {
  const compared = compareUnits(old, now);
  const named = checkNames(meaning, old, now, compared);
  const declared = checkDeclarations(now.file.scopes, compared.declarations, named.split);
  const spots = [...compared.spots, ...blockSpots(old), ...named.spots, ...declared.spots, ...outerSpots(old, now), ...(now.node ? importSpots(now) : [])];
  if (old.node) {
    spots.push(...[unreadable(old.node)].filter(Boolean));
    if (!old.file.strict) spots.push(...looseSpots(old));
  }
  const found = { spots, pairs: named.pairs, values: compared.values };
  return { verdict: verdictOf(found, declared.changed || wrapperChanged(old, now)), ...found };
}
