/** 옛 함수가 쓰던 바깥 변수를 함수 밖의 변수로 볼 수 없는 까닭을 사람이 알아듣게 적는다. */
import { calledAtOnce, isFunction, lineAt } from './tree.mjs';

function homeOf(file, { scope }) {
  if (isFunction(scope.node)) return scope.node;
  return [...file.scopes.above(scope.node)].find(isFunction) ?? null;
}

function nameOf(file, fn) {
  return file.units.find((one) => one.node === fn)?.path ?? `${lineAt(file.text, fn.start)}줄의 이름 없는 함수`;
}

/** 문장으로 서서 바로 불리는 함수인가. */
function isCalledAtOnce(file, fn) {
  for (const outer of file.scopes.above(fn)) {
    if (outer.type === 'ExpressionStatement') return calledAtOnce(outer) === fn;
  }
  return false;
}

/** 이 변수가 문서에 하나뿐이라고 볼 수 없는 까닭. 하나뿐이면 null. */
export function whyNotOne(file, binding) {
  const fn = binding && homeOf(file, binding);
  if (!fn) return null;
  const { name } = binding;
  if (file.wrappers.has(fn)) return binding.kinds.has('param') ? `${name} 는 감싼 함수가 받은 값인데, 넘긴 것과 늘 같은지 알 수 없다` : null;
  if (isCalledAtOnce(file, fn)) return `${name} 를 감싼 함수가 가운데서 쉬거나(await) 다시 불릴 수 있어, 함수 밖의 변수로 옮기면 값이 달라질 수 있다`;
  return `${name} 는 ${nameOf(file, fn)} 를 부를 때마다 새로 생기는 값이라, 함수 밖으로 옮기면 모두가 하나를 나눠 쓴다`;
}
