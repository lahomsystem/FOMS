/** 파일에서 짝지을 것을 모은다: 이름 붙은 함수, 그리고 함수 밖에 선언한 값과 클래스. */
import { calledAtOnce, chainOf, childrenOf, isFunction, lineAt, walk } from './tree.mjs';

const NAMED = {
  FunctionDeclaration: (node) => [[node.id?.name ?? 'default'], node],
  FunctionExpression: (node) => node.id && [[node.id.name], node],
  ClassDeclaration: (node) => [[node.id?.name ?? 'default'], node],
  VariableDeclarator: (node) => node.id.type === 'Identifier' && [[node.id.name], node.init],
  AssignmentExpression: (node) => node.operator === '=' && chainOf(node.left) && [chainOf(node.left), node.right],
  Property: (node) => node.key.type === 'Key' && [[named(node)], node.value],
  MethodDefinition: (node) => node.key.type === 'Key' && [[named(node)], node.value],
  PropertyDefinition: (node) => node.key.type === 'Key' && [[node.key.name], node.value],
};

/** 읽거나 쓸 때 저절로 불리는 함수는 이름 앞에 get · set 을 붙여 보통 함수와 짝짓지 못하게 한다. */
const named = (node) => (node.kind === 'get' || node.kind === 'set' ? `${node.kind} ${node.key.name}` : node.key.name);

/** 타입만 덧댄 `x as Y` 는 안쪽 식으로 본다. */
function untyped(node) {
  let inner = node;
  while (inner?.type.startsWith('TS') && inner.expression) inner = inner.expression;
  return inner;
}

function kindOf(owner, node, isOuter) {
  if (isFunction(node)) return 'function';
  return isOuter && (owner.type === 'VariableDeclarator' || owner.type === 'ClassDeclaration') ? 'value' : null;
}

/** 파일을 통째로 감싸 바로 부르는 함수들. 그 안의 선언은 함수 밖의 것으로 본다. */
const wrappersOf = (body) => body.map(calledAtOnce).filter(Boolean);

export function collectUnits(file) {
  const units = [];
  const known = new Set();
  const wrappers = new Set(wrappersOf(file.program.body));
  const visit = (owner, path, parent, isOuter) => {
    const [names, given] = NAMED[owner.type]?.(owner) || [[], null];
    const node = untyped(given);
    const here = [...path, ...names];
    const kind = names.length ? kindOf(owner, node, isOuter) : null;
    const unit = kind && !known.has(node) ? { kind, path: here.join('.'), owner, node, parent, file } : null;
    if (unit) units.push(unit);
    if (unit && node) known.add(node);
    const stays = isOuter && (!isFunction(owner) || wrappers.has(owner));
    childrenOf(owner).forEach((child) => visit(child, here, unit ?? parent, stays));
  };
  visit(file.program, [], null, true);
  return units;
}

/** 함수나 값이 차지하는 줄. */
export function linesOf(unit) {
  const { text } = unit.file;
  const from = lineAt(text, unit.owner.start);
  return { from, count: lineAt(text, unit.owner.end) - from + 1 };
}

/** 새 파일의 줄. 타입을 지운 글이 아니라 원래 파일에서 찾는다. */
export function typedLinesOf(unit) {
  const order = unit.file.units.filter((one) => one.path === unit.path).indexOf(unit);
  const typed = unit.file.typed.units.filter((one) => one.path === unit.path)[order];
  return typed ? linesOf(typed) : linesOf(unit);
}

const nameless = new WeakMap();

/** 이름 없는 함수의 짝지을 것. 같은 함수를 두 번 찾아도 같은 것을 준다. */
function namelessUnit(file, node, line) {
  if (!nameless.has(node)) nameless.set(node, { kind: 'function', path: `@${line}`, owner: node, node, parent: null, file });
  return nameless.get(node);
}

/** `파일:@120` 은 120번째 줄에서 시작하는 함수다. 이름 없이 바로 넘긴 함수를 옮길 때 쓴다. */
function startingAt(file, line) {
  const found = [];
  walk(file.program, (node) => { if (isFunction(node) && lineAt(file.text, node.start) === line) found.push(node); });
  return found.map((node) => file.units.find((unit) => unit.node === node) ?? namelessUnit(file, node, line));
}

/** 이름으로 찾는다. `open` 처럼 끝 이름만 적어도 하나로 정해지면 된다. */
export function findUnits(file, name) {
  if (/^@\d+$/.test(name)) return startingAt(file, Number(name.slice(1)));
  const exact = file.units.filter((unit) => unit.path === name || unit.path === `window.${name}`);
  return exact.length ? exact : file.units.filter((unit) => unit.path.endsWith(`.${name}`));
}
