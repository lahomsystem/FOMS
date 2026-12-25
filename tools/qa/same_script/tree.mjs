/**
 * 소스를 문법 나무로 읽고, 뜻이 같은 두 꼴을 한 꼴로 맞춘다.
 * 타입은 화면을 빌드할 때와 같은 변환(vite 의 transformWithOxc)으로 지운다. 그래서 여기서 본 나무가 브라우저에서 도는 코드의 나무다.
 */
import { parseSync, transformWithOxc } from 'vite';

const FUNCTIONS = new Set(['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression']);
const LOOPS = new Set(['ForStatement', 'ForInStatement', 'ForOfStatement', 'WhileStatement', 'DoWhileStatement']);
const HAS_KEY = new Set(['Property', 'MethodDefinition', 'PropertyDefinition']);

/** 소스가 틀려 나무를 만들지 못했다. */
export class BrokenSource extends Error {}

export const isFunction = (node) => FUNCTIONS.has(node?.type);
export const isLoop = (node) => LOOPS.has(node?.type);
const isNode = (value) => typeof value?.type === 'string';

/** 바로 아래 마디들. 소스에 적힌 차례대로다. */
export function childrenOf(node) {
  return Object.values(node).flatMap((value) => (Array.isArray(value) ? value : [value])).filter(isNode);
}

/** 마디와 그 아래를 모두 돈다. `visit` 이 false 를 돌려주면 그 아래로는 내려가지 않는다. */
export function walk(node, visit) {
  if (visit(node) === false) return;
  childrenOf(node).forEach((child) => walk(child, visit));
}

/** `a.b.c` 처럼 이름과 점으로만 된 부름이면 이름들을, 아니면 null 을 준다. `?.` 는 없을 때 멈추는 뜻이 있어 넣지 않는다. */
export function chainOf(node) {
  if (node?.type === 'Identifier') return [node.name];
  if (node?.type === 'ThisExpression') return ['this'];
  if (node?.type !== 'MemberExpression' || node.optional || node.computed) return null;
  const front = chainOf(node.object);
  return front && [...front, node.property.name];
}

/** `a.b.c` 의 맨 앞 마디 `a`. */
export const rootOf = (node) => (node.type === 'MemberExpression' ? rootOf(node.object) : node);

/** `(function () { … })()` 꼴이면 안쪽 함수를 준다. */
export function calledAtOnce(statement) {
  let node = statement?.type === 'ExpressionStatement' ? statement.expression : null;
  if (node?.type === 'UnaryExpression') node = node.argument;
  if (node?.type !== 'CallExpression') return null;
  const called = node.callee.type === 'MemberExpression' && node.callee.property.name === 'call' ? node.callee.object : node.callee;
  return isFunction(called) && called.body.type === 'BlockStatement' ? called : null;
}

function plainKey(node, slot) {
  const key = node[slot];
  if (node.type === 'MemberExpression' && node.computed && typeof key.value === 'string') node.computed = false;
  if (node.computed || key.type === 'PrivateIdentifier') return;
  node[slot] = { type: 'Key', name: String(key.name ?? key.value), start: key.start, end: key.end };
}

const inBlock = (node) => (!node || node.type === 'BlockStatement' ? node : { type: 'BlockStatement', body: [node], start: node.start, end: node.end });

/** `let a = 1, b = 2;` 는 두 줄로 나누고, 빈 문장과 'use strict' 는 뺀다. */
function plainStatements(list) {
  return list.flatMap((node) => {
    if (node.type === 'EmptyStatement' || node.directive === 'use strict') return [];
    if (node.type !== 'VariableDeclaration') return [node];
    return node.declarations.map((one) => ({ ...node, declarations: [one], start: one.start, end: one.end }));
  });
}

function plainArrow(node) {
  if (node.type !== 'ArrowFunctionExpression' || node.body.type === 'BlockStatement') return;
  const { start, end } = node.body;
  node.body = inBlock({ type: 'ReturnStatement', argument: node.body, start, end });
  node.expression = false;
}

function plainBranches(node) {
  if (node.type === 'IfStatement') {
    node.consequent = inBlock(node.consequent);
    node.alternate = inBlock(node.alternate);
  } else if (isLoop(node)) node.body = inBlock(node.body);
}

/** `a || (b || c)` 와 `a || b || c` 는 뜻이 같다. 앞에서부터 묶은 꼴로 맞춘다. */
function plainLogic(node) {
  while (node.type === 'LogicalExpression' && node.right.type === 'LogicalExpression' && node.right.operator === node.operator) {
    const { left, right } = node;
    node.left = { ...right, left, right: right.left, start: left.start, end: right.left.end };
    node.right = right.right;
  }
}

/** 뜻은 같고 적는 법만 다른 것을 한 꼴로 맞춘다: 따옴표 · 줄임 표기 · 중괄호 · 화살표의 return · 묶은 차례. */
function normalize(node) {
  if (HAS_KEY.has(node.type)) plainKey(node, 'key');
  if (node.type === 'MemberExpression') plainKey(node, 'property');
  if (node.type === 'TemplateElement') node.value = { raw: node.value.raw.replaceAll('\r\n', '\n') };
  delete node.shorthand;
  delete node.raw;
  plainArrow(node);
  plainBranches(node);
  plainLogic(node);
  for (const slot of ['body', 'consequent']) {
    if (Array.isArray(node[slot]) && node.type !== 'ClassBody') node[slot] = plainStatements(node[slot]);
  }
  childrenOf(node).forEach(normalize);
}

function parse(path, text, options) {
  const { program, errors } = parseSync(path, text, { preserveParens: false, showSemanticErrors: true, ...options });
  if (errors.length) throw new BrokenSource(`${path} 를 읽지 못했다: ${errors[0].message}`);
  const strict = program.sourceType === 'module' || startsStrict(program.body);
  normalize(program);
  return { path, text, program, strict };
}

/** 파일이나, 파일을 통째로 감싼 함수가 'use strict' 로 시작하는가. */
function startsStrict(body) {
  if (body[0]?.directive) return body.some((node) => node.directive === 'use strict');
  return body.length > 0 && body.every((node) => startsStrict(calledAtOnce(node)?.body.body ?? []));
}

/** 옛 스크립트. 보통 스크립트로 읽히지 않으면 모듈로 읽는다. `isModule` 이면 처음부터 모듈로 읽는다. */
export function parseOld(path, text, isModule = false) {
  if (isModule) return parse(path, text, { lang: 'js', sourceType: 'module' });
  try {
    return parse(path, text, { lang: 'js', sourceType: 'script' });
  } catch (error) {
    if (!(error instanceof BrokenSource) || !/^\s*(?:import|export)\b/m.test(text)) throw error;
    return parse(path, text, { lang: 'js', sourceType: 'module' });
  }
}

/** 타입을 지운 새 스크립트. `typed` 는 줄 번호를 찾을 때만 쓰는, 타입이 남은 나무다. */
export async function parseNew(path, text) {
  const typed = parse(path, text, { lang: 'ts', sourceType: 'module' });
  const { code } = await transformWithOxc(text, path, { target: 'esnext', tsconfig: false, sourcemap: false });
  return { ...parse(path, code, { lang: 'js', sourceType: 'module' }), typed };
}

const lineStarts = new Map();

function startsOf(text) {
  if (!lineStarts.has(text)) lineStarts.set(text, [0, ...[...text.matchAll(/\n/g)].map((found) => found.index + 1)]);
  return lineStarts.get(text);
}

/** 그 자리의 줄 번호. */
export function lineAt(text, offset) {
  const starts = startsOf(text);
  let [low, high] = [0, starts.length];
  while (low < high) {
    const middle = (low + high) >> 1;
    if (starts[middle] <= offset) low = middle + 1;
    else high = middle;
  }
  return low;
}

/** 보고에 한 줄로 보일 토막. */
export function snippet(text, node) {
  const line = text.slice(node.start, node.end).replace(/\s+/g, ' ');
  return line.length > 90 ? `${line.slice(0, 87)}...` : line;
}
