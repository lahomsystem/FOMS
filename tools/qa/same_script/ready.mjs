/** 문서를 다 읽은 뒤에 한 번만 도는 함수를 찾는다. 이 일(DOMContentLoaded)은 문서마다 한 번만 일어난다. */
import { chainOf, isFunction, walk } from './tree.mjs';

const EQUAL = new Set(['===', '==']);
const NOT_EQUAL = new Set(['!==', '!=']);

const callIn = (statement) => (statement?.type === 'ExpressionStatement' && statement.expression.type === 'CallExpression' ? statement.expression : null);

/** 블록에 부름 하나만 있으면 그 부름을 준다. */
const onlyCall = (block) => (block?.body?.length === 1 ? callIn(block.body[0]) : null);

/** `document.addEventListener('DOMContentLoaded', x)` 의 x. */
function heardWhenReady(call) {
  if (!call || chainOf(call.callee)?.join('.') !== 'document.addEventListener') return null;
  return call.arguments[0]?.value === 'DOMContentLoaded' ? call.arguments[1] ?? null : null;
}

/** `document.readyState === 'loading'` 이면 [아직 읽는 중일 때, 다 읽었을 때] 의 블록을 준다. */
function branchesOf({ test, consequent, alternate }) {
  if (test.type !== 'BinaryExpression' || chainOf(test.left)?.join('.') !== 'document.readyState' || test.right.value !== 'loading') return [];
  if (EQUAL.has(test.operator)) return [consequent, alternate];
  return NOT_EQUAL.has(test.operator) ? [alternate, consequent] : [];
}

/** 받은 함수를, 문서를 읽는 중이면 다 읽은 뒤에, 아니면 그 자리에서 꼭 한 번 부르기만 하는 함수인가. */
function isReadyHelper(fn) {
  const [statement, ...others] = fn.body.body;
  const [param] = fn.params;
  if (others.length || statement?.type !== 'IfStatement' || param?.type !== 'Identifier' || fn.async || fn.generator) return false;
  const [loading, loaded] = branchesOf(statement);
  const call = onlyCall(loaded);
  const isParam = (node) => node?.type === 'Identifier' && node.name === param.name;
  return isParam(heardWhenReady(onlyCall(loading))) && isParam(call?.callee) && call.arguments.length === 0;
}

/** 파일을 통틀어 이 이름이 이 함수 하나뿐이고, 부르는 데에만 쓰였는가. */
function isOnlyCalled(program, fn) {
  let others = 0;
  walk(program, (node) => {
    if (node.type === 'Identifier' && node.name === fn.id.name) others += 1;
    if (node.type === 'CallExpression' && node.callee.name === fn.id.name) others -= 1;
  });
  return others === 1;
}

/** `document.readyState` 를 'complete' 와 견주어도 [기다려야 할 때, 다 읽었을 때] 로 나눈다. */
function startBranches({ test, consequent, alternate }) {
  if (test.right?.value !== 'complete') return branchesOf({ test, consequent, alternate });
  const [loaded, loading] = branchesOf({ test: { ...test, right: { value: 'loading' } }, consequent, alternate });
  return [loading, loaded];
}

/** 이름 붙은 시작 함수를 문서를 읽는 중이면 다 읽은 뒤에, 아니면 그 자리에서 꼭 한 번 부르는 문장이면 그 함수를 준다. */
function namedStart(program, statement, visible) {
  if (statement?.type !== 'IfStatement') return null;
  const [loading, loaded] = startBranches(statement);
  const call = onlyCall(loaded);
  const heard = heardWhenReady(onlyCall(loading));
  if (call?.callee.type !== 'Identifier' || call.arguments.length || heard?.type !== 'Identifier' || heard.name !== call.callee.name) return null;
  const fn = visible.find((node) => node.type === 'FunctionDeclaration' && node.id?.name === heard.name);
  let uses = 0;
  walk(program, (node) => {
    if (node.type === 'Identifier' && node.name === heard.name) uses += 1;
  });
  return fn && !fn.params.length && uses === 3 ? fn : null;
}

/** 문서를 다 읽은 뒤에 도는 문장이면 그 함수를 준다. `visible` 은 그 자리에서 보이는 문장들이다. */
export function readyFunction(program, statement, visible) {
  const named = namedStart(program, statement, visible);
  if (named) return named;
  const call = callIn(statement);
  const heard = heardWhenReady(call);
  if (isFunction(heard)) return heard;
  const given = call?.callee.type === 'Identifier' && call.arguments.length === 1 ? call.arguments[0] : null;
  if (!isFunction(given)) return null;
  const helper = visible.find((node) => node.type === 'FunctionDeclaration' && node.id?.name === call.callee.name);
  return helper && isReadyHelper(helper) && isOnlyCalled(program, helper) ? given : null;
}
