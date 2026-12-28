/** 두 나무를 마디끼리 맞춰 본다. 이름이 무엇을 가리키는지는 여기서 따지지 않고 짝만 모은다(meaning.mjs 가 따진다). */
import { chainOf, isFunction, walk } from './tree.mjs';
import { ValuePairs, holdsValue } from './values.mjs';

const SKIPPED = new Set(['type', 'start', 'end']);
const CALLED = { CallExpression: 'callee', NewExpression: 'callee', TaggedTemplateExpression: 'tag' };
const FUNCTION_PARTS = ['async', 'generator', 'params', 'body'];

function shapeOf(item) {
  if (Array.isArray(item)) return 'list';
  if (item?.type) return 'node';
  return item && typeof item === 'object' ? 'fields' : 'plain';
}

/** `X.open` 과 `open` 처럼 한쪽만 점으로 이어 적은 이름인가. 같은 것인지는 표로 따진다. */
function isRenamed(old, now) {
  const isNames = [old, now].every((node) => chainOf(node) && chainOf(node)[0] !== 'this');
  return isNames && (old.type === 'Identifier') !== (now.type === 'Identifier');
}

class Comparison {
  /** 다른 곳. `old` · `now` 는 보여 줄 마디다. */
  spots = [];
  /** 같은 자리에 있는 이름 두 개씩. */
  names = [];
  /** 같은 자리에서 부르는 것 두 개씩(`a.b(…)` 의 `a.b`). */
  calls = [];
  /** 같은 자리에 있는 변수 선언 두 개씩. */
  declarations = [];
  #values = null;

  /** `screen` 은 옛 코드가 템플릿 안의 덩이일 때만 있다. */
  constructor(screen) {
    if (screen) this.#values = new ValuePairs(screen);
  }

  /** 옛 코드에 찍히던 Jinja 값과 새 코드가 읽는 data-* 의 짝. */
  get values() {
    return this.#values?.found ?? [];
  }

  differ(reason, old, now) {
    this.spots.push({ reason, old, now });
  }

  /** `at` 은 비어 있는 자리를 보고할 때 대신 보여 줄 바깥 마디 둘이다. */
  value(old, now, at) {
    const shapes = [shapeOf(old), shapeOf(now)];
    if (shapes[0] !== shapes[1]) this.#differAt(old, now, at);
    else if (shapes[0] === 'list') this.#list(old, now, at);
    else if (shapes[0] === 'node') this.node(old, now);
    else if (shapes[0] === 'fields') this.#fields(old, now, at);
    else if (!Object.is(old ?? null, now ?? null)) this.#differAt(old, now, at);
  }

  #differAt(old, now, at) {
    this.differ('내용이 다르다', old?.type ? old : at[0], now?.type ? now : at[1]);
  }

  #list(old, now, at) {
    const before = this.spots.length;
    const shared = Math.min(old.length, now.length);
    for (let i = 0; i < shared; i += 1) this.value(old[i], now[i], at);
    if (this.spots.length > before || old.length === now.length) return;
    if (old.length > now.length) this.differ('옛 코드에만 있다', old[shared] ?? at[0], null);
    else this.differ('새 코드에만 있다', null, now[shared] ?? at[1]);
  }

  #fields(old, now, at) {
    for (const name of new Set([...Object.keys(old), ...Object.keys(now)])) {
      if (!SKIPPED.has(name)) this.value(old[name], now[name], at);
    }
  }

  #fromScreen(old, now) {
    const reason = this.#values.check(old, now, (before, after) => this.value(before, after, [old, now]));
    if (reason) this.differ(reason, old, now);
  }

  node(old, now) {
    if (this.#values && holdsValue(old)) this.#fromScreen(old, now);
    else if (isRenamed(old, now)) this.names.push({ old, now });
    else if (old.type !== now.type) this.differ('꼴이 다르다', old, now);
    else if (old.type === 'Identifier') this.names.push({ old, now });
    else if (old.type === 'VariableDeclaration') {
      this.declarations.push({ old, now });
      this.value(old.declarations, now.declarations, [old, now]);
    } else if (old.regex || now.regex) this.value(old.regex, now.regex, [old, now]);
    else if (CALLED[old.type]) this.#call(old, now, CALLED[old.type]);
    else this.#fields(old, now, [old, now]);
  }

  #call(old, now, slot) {
    const chains = [chainOf(old[slot]), chainOf(now[slot])];
    if (chains.some((chain) => !chain || chain[0] === 'this')) {
      this.#fields(old, now, [old, now]);
      return;
    }
    this.calls.push({ old: old[slot], now: now[slot] });
    this.#fields({ ...old, [slot]: null }, { ...now, [slot]: null }, [old, now]);
  }
}

/** 함수가 저를 부른 쪽에 기대는가(`this` · `arguments` · `super`). 안쪽 보통 함수의 것은 그 함수의 것이다. */
export function leansOnCaller(fn) {
  let found = false;
  walk(fn.body, (node) => {
    if (isFunction(node) && node.type !== 'ArrowFunctionExpression') return false;
    found ||= ['ThisExpression', 'Super', 'MetaProperty'].includes(node.type) || (node.type === 'Identifier' && node.name === 'arguments');
    return !found;
  });
  return found;
}

function compareFunctions(result, old, now) {
  const arrows = [old, now].filter((node) => node.type === 'ArrowFunctionExpression').length;
  if (arrows === 1 && (leansOnCaller(old) || leansOnCaller(now))) result.differ('화살표 함수로 바뀌면 this · arguments 가 달라진다', old, now);
  FUNCTION_PARTS.forEach((part) => result.value(old[part], now[part], [old, now]));
}

/** 짝지은 두 함수나 값을 견준다. */
export function compareUnits(old, now) {
  const result = new Comparison(old.file.screen);
  if (old.kind !== now.kind) result.differ('하나는 함수이고 하나는 값이다', old.owner, now.owner);
  else if (old.kind === 'function') compareFunctions(result, old.node, now.node);
  else if (old.owner.type === 'ClassDeclaration' && now.owner.type === 'ClassDeclaration') {
    result.value({ ...old.node, id: null }, { ...now.node, id: null }, [old.node, now.node]);
  } else result.value(old.node, now.node, [old.owner, now.owner]);
  return result;
}
