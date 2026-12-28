/** 파일에서 짝지을 것을 모은다: 이름 붙은 함수, 그리고 함수 밖에 선언한 값과 클래스. */
import { chainOf, childrenOf, isFunction, lineAt, rootOf, walk } from './tree.mjs';
import { findWrappers, resolve } from './wrappers.mjs';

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

/** 이름 길의 맨 앞 이름이 적힌 마디. 객체의 항목처럼 변수로 시작하지 않으면 null. */
function headOf(owner) {
  if (owner.type === 'AssignmentExpression') return rootOf(owner.left);
  return owner.id ?? null;
}

/** 마디가 이름을 붙인 것. 이름은 바깥부터 이어 적는다. */
function nameIn(owner, { path, head, isOuter }) {
  const [names, given] = NAMED[owner.type]?.(owner) || [[], null];
  if (!names.length) return { here: path, from: head, node: null, kind: null };
  const node = untyped(given);
  return { here: [...path, ...names], from: path.length ? head : headOf(owner), node, kind: kindOf(owner, node, isOuter) };
}

/** 껍데기 함수 안의 선언은 함수 밖의 것으로 본다. 찾은 껍데기는 `file.wrappers` 에 남긴다. */
export function collectUnits(file) {
  const units = [];
  const known = new Set();
  file.wrappers = findWrappers(file.program);
  const visit = (owner, around) => {
    const { parent, isOuter } = around;
    const { here, from, node, kind } = nameIn(owner, around);
    const unit = kind && !known.has(node) ? { kind, path: here.join('.'), head: from, owner, node, parent, file } : null;
    if (unit) units.push(unit);
    if (unit && node) known.add(node);
    const stays = isOuter && (!isFunction(owner) || file.wrappers.has(owner));
    const isWrapper = file.wrappers.get(owner)?.at.type === 'IfStatement' && Boolean(owner.id); // 화면을 여는 함수의 이름은 이름 없는 껍데기처럼 안의 이름 앞에 붙이지 않는다.
    const under = isWrapper ? { path: around.path, head: around.head } : { path: here, head: from };
    childrenOf(owner).forEach((child) => visit(child, { ...under, parent: isWrapper ? parent : unit ?? parent, isOuter: stays }));
  };
  visit(file.program, { path: [], head: null, parent: null, isOuter: true });
  return units;
}

/** 이 변수를 선언한 함수나 값. 매개변수는 저만의 자리가 없어 null 이다. */
export function unitOf(file, binding) {
  if (!binding || binding.kinds.has('param')) return null;
  return file.units.find((one) => one.owner === binding.owner || one.node === binding.owner) ?? null;
}

/** `unit` 에 `rest` 를 이어 적은 이름이 가리키는 것. 여럿이면 어느 것인지 알 수 없어 null 이다. */
export function memberOf(unit, rest) {
  if (!rest.length) return unit;
  const { file } = unit;
  const tailOf = (one) => one.path.split('.').slice(1).join('.');
  const tail = [tailOf(unit), ...rest].filter(Boolean).join('.');
  const { binding } = unit.head ? resolve(file, unit.head) : {};
  const found = file.units.filter((one) => one.head && binding && tailOf(one) === tail && resolve(file, one.head).binding === binding);
  return found.length === 1 ? found[0] : null;
}

/** 함수나 값이 차지하는 줄. */
export function linesOf(unit) {
  const { text } = unit.file;
  const from = lineAt(text, unit.owner.start);
  return { from, count: lineAt(text, unit.owner.end) - from + 1 };
}

/** 타입을 지우기 전의 글에서 같은 것. 타입이 없는 파일이면 그대로다. */
export function writtenUnitOf(unit) {
  if (!unit.file.typed) return unit;
  const order = unit.file.units.filter((one) => one.path === unit.path).indexOf(unit);
  return unit.file.typed.units.filter((one) => one.path === unit.path)[order] ?? unit;
}

/** 원래 파일의 줄. 타입이 있는 파일이면 타입을 지운 글이 아니라 지우기 전의 글에서 찾는다. */
export const typedLinesOf = (unit) => linesOf(writtenUnitOf(unit));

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

/** 이름으로 찾는다. `open` 처럼 끝 이름만 적어도 하나로 정해지면 된다. 같은 이름이 여럿이면 `open@120` 처럼 줄을 붙인다. */
export function findUnits(file, name) {
  const [plain, line] = name.split('@');
  if (!plain) return startingAt(file, Number(line));
  const pick = (isNamed) => file.units.filter((unit) => isNamed(unit.path) && (!line || typedLinesOf(unit).from === Number(line)));
  const exact = pick((path) => path === plain || path === `window.${plain}`);
  return exact.length ? exact : pick((path) => path.endsWith(`.${plain}`));
}
