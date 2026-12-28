/**
 * 파일을 읽을 때 한 번만 도는 껍데기 함수를 찾는다. 겹겹이 감쌌으면 안쪽까지 찾는다.
 * 한 번만 도니 그 안의 변수는 문서에 하나뿐이고, 함수 밖의 변수로 옮겨도 뜻이 같다.
 */
import { readyFunction } from './ready.mjs';
import { isCovered } from './screen.mjs';
import { calledAtOnce, isFunction, walk } from './tree.mjs';

const WINDOW = new Set(['window', 'globalThis', 'self']);
const FIXED = new Set(['Literal', 'ArrayExpression', 'ObjectExpression', 'Property', 'Key', 'UnaryExpression', 'TemplateLiteral', 'TemplateElement']);

/** 제 몸 안에 그런 마디가 있는가. 안쪽 함수 속은 보지 않는다. */
function holds(fn, isIt) {
  let found = false;
  walk(fn.body, (node) => {
    if (isFunction(node)) return false;
    found ||= isIt(node);
    return !found;
  });
  return found;
}

/** 저를 다시 부를 수 있거나, 불러도 돌지 않는 함수인가. */
function mayRunAgain(fn) {
  let found = fn.generator;
  walk(fn.body, (node) => {
    found ||= (node.type === 'Identifier' && node.name === fn.id?.name) || (node.type === 'Key' && node.name === 'callee');
  });
  return found;
}

/** 가운데서 그만두는 첫 자리. 그 뒤에 선언한 변수는 값이 없는 채로 남을 수 있다. */
function firstReturn(fn) {
  let at = Infinity;
  holds(fn, (node) => {
    if (node.type === 'ReturnStatement') at = Math.min(at, node.start);
    return false;
  });
  return at;
}

/** `(function (ns) { … })(X)` 의 함수와 넘긴 값들. */
function calledHere(statement) {
  const fn = calledAtOnce(statement);
  if (!fn) return null;
  const { expression } = statement;
  const call = expression.type === 'UnaryExpression' ? expression.argument : expression;
  return { fn, given: call.callee === fn ? call.arguments : call.arguments.slice(1), isReady: false };
}

/**
 * 껍데기 함수 → { given: 넘긴 값들, isReady: 문서를 다 읽은 뒤에 도는가, stopsAt: 안쪽 껍데기가 그만둘 수 있는 첫 자리 }.
 * 가운데서 쉬는(async) 안쪽 함수는 벗기지 않는다. 쉬는 동안 다른 코드가 끼어들어 값이 언제 생기는지 알 수 없다.
 */
export function findWrappers(program) {
  const found = new Map();
  const look = (body, around, visible) => body.forEach((statement) => {
    const ready = readyFunction(program, statement, visible);
    const call = ready ? { fn: ready, given: [], isReady: true } : calledHere(statement);
    if (!call || mayRunAgain(call.fn) || ((around || ready) && call.fn.async)) return;
    const wrapper = {
      at: statement,
      given: call.given,
      isReady: call.isReady || Boolean(around?.isReady),
      stopsAt: around || ready ? firstReturn(call.fn) : Infinity,
    };
    found.set(call.fn, wrapper);
    look(call.fn.body.body, wrapper, [...call.fn.body.body, ...visible]);
  });
  look(program.body, null, program.body);
  return found;
}

/** 문장이 부르거나 넘기는 껍데기. 없으면 null. */
export function wrapperAt(statement, wrappers) {
  const started = statement.type === 'IfStatement' && [...wrappers].find(([, one]) => one.at === statement);
  if (started) return { fn: started[0], wrapper: started[1] };
  const call = statement.type === 'ExpressionStatement' && statement.expression.type === 'CallExpression' ? statement.expression : null;
  const fn = [calledAtOnce(statement), ...(call?.arguments ?? [])].find((one) => wrappers.has(one));
  return fn ? { fn, wrapper: wrappers.get(fn) } : null;
}

/** `typeof window !== 'undefined'` 처럼 그 이름이 있는지 묻는 식인가. */
const asksFor = (name, { left, operator, right }) =>
  ['!==', '!='].includes(operator) && left.operator === 'typeof' && left.argument.name === name && right.value === 'undefined';

/** `window` 나, `typeof window !== 'undefined' ? window : …` 이면 그 이름 마디를 준다. 화면에서는 늘 window 다. */
function windowIn(file, node) {
  const isWindow = (one) => one.type === 'Identifier' && WINDOW.has(one.name) && !file.scopes.bindings.get(one);
  if (node.type === 'ConditionalExpression') return isWindow(node.consequent) && asksFor(node.consequent.name, node.test) ? node.consequent : null;
  const isDocument = node.type === 'Identifier' && node.name === 'document' && !file.scopes.bindings.get(node);
  return isWindow(node) || isDocument ? node : null;
}

/** 한 번 정해진 뒤로 바뀌지 않는 이름인가. */
export const isSteady = (binding) => !binding.written && binding.ids.length === 1 && binding.kinds.size === 1;

/** 껍데기를 부르기 전에 이미 값이 정해졌고, 그 뒤로도 바뀌지 않는 이름인가. */
function isSettled(file, binding, node) {
  if (!isSteady(binding)) return false;
  if (binding.kinds.has('param')) return file.wrappers.has(binding.owner);
  const { parents } = file.scopes;
  const statement = binding.owner.type === 'VariableDeclarator' ? parents.get(binding.owner) : binding.owner;
  const home = parents.get(statement) ?? file.program;
  const isOuter = home === file.program || file.wrappers.has(parents.get(home));
  return isOuter && (binding.kinds.has('function') || binding.owner.end <= node.start);
}

/** 껍데기가 받은 인자면, 넘긴 이름 마디를 준다. 둘이 언제나 같은 것이라고 볼 수 없으면 null. */
function passedTo(file, binding) {
  const wrapper = binding?.kinds.has('param') && isSteady(binding) ? file.wrappers.get(binding.owner) : null;
  if (!wrapper || holds(binding.owner, (node) => node.type === 'Identifier' && node.name === 'arguments')) return null;
  const order = binding.owner.params.indexOf(binding.ids[0]);
  const given = wrapper.given[order];
  if (!given || wrapper.given.slice(0, order).some((node) => node.type === 'SpreadElement')) return null;
  const target = file.scopes.bindings.get(given);
  if (!target) return windowIn(file, given);
  return isSettled(file, target, given) ? given : null;
}

/** 이름이 정말 가리키는 변수. `(function (ns) { … })(X)` 안의 `ns` 는 X 다. 선언이 없는 전역이면 binding 이 null 이다. */
export function resolve(file, node) {
  let at = node;
  for (let next = at; next; next = passedTo(file, file.scopes.bindings.get(at))) at = next;
  return { name: at.name, binding: file.scopes.bindings.get(at) };
}

/** 언제 셈해도 같은 값인가: 글자 · 숫자 · 빈 목록처럼 바깥 것을 읽지 않는 값. */
export function isFixed(node) {
  let isIt = true;
  walk(node ?? { type: 'Literal' }, (one) => {
    if (isFunction(one)) return false;
    isIt &&= FIXED.has(one.type) || isCovered(one.name);
    return isIt;
  });
  return isIt;
}

/** 변수를 감싼 껍데기들. 껍데기가 아닌 함수를 만나면 멈춘다. */
function wrappersAround({ file, owner }) {
  const found = [];
  for (const outer of file.scopes.above(owner)) {
    if (isFunction(outer) && !file.wrappers.has(outer)) break;
    if (isFunction(outer)) found.push(file.wrappers.get(outer));
  }
  return found;
}

/** 문서를 다 읽은 뒤에 도는 껍데기 안의 변수인가. */
export const isMadeWhenReady = (unit) => wrappersAround(unit).some((one) => one.isReady);

/** 껍데기가 앞에서 그만두면 값을 얻지 못하는 변수인가. */
export const mayStayEmpty = (unit) => wrappersAround(unit).some((one) => one.stopsAt < unit.owner.start);
