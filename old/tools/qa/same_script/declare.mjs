/** var 를 let · const 로 바꾸면 뜻이 달라지는 자리를 찾는다. 까닭이 하나도 없을 때만 '선언만 다름'이다. */
import { isFunction, isLoop, walk } from './tree.mjs';

const EACH = new Set(['ForInStatement', 'ForOfStatement']);

const within = (node, outer) => node.start >= outer.start && node.end <= outer.end;

/** 새 코드의 변수 하나를 살핀다. 쓰는 자리는 옛 코드와 이미 하나씩 짝지어져 있다. */
class NewVariable {
  constructor(scopes, declaration, one, binding) {
    Object.assign(this, { scopes, declaration, one, binding });
    this.around = [];
    for (const node of scopes.above(declaration)) {
      if (isFunction(node)) {
        this.home = node;
        break;
      }
      this.around.push(node);
    }
  }

  /** 이 변수를 선언한 함수 안에서, 마디를 감싸고 있는 함수들. */
  #holders(node) {
    const found = [];
    for (const outer of this.scopes.above(node)) {
      if (outer === this.home) break;
      if (isFunction(outer)) found.push(outer);
    }
    return found;
  }

  /** 선언한 줄보다 먼저 돌 수 있는 자리인가. 함수 안이면 그 함수가 먼저 불릴 수 있는지까지 따라간다. */
  #mayRunBefore(node, known) {
    const holders = this.#holders(node);
    if (!holders.length) return node.start < this.one.end;
    return holders.every((fn) => this.#runsBefore(fn, known));
  }

  /**
   * 함수마다 한 번만 따라가 답을 `known` 에 적어 둔다. 서로 부르는 함수가 많아도 갈래마다 다시 걷지 않는다.
   * 따라가는 중인 함수는 '아직 아니다'로 답해도 된다. 먼저 불리는 함수가 하나라도 나오면 그 자리에서 답이 정해진다.
   */
  #runsBefore(fn, known) {
    if (fn.type !== 'FunctionDeclaration') return this.#mayRunBefore(fn, known);
    if (!known.has(fn)) {
      known.set(fn, false);
      known.set(fn, this.scopes.bindings.get(fn.id).refs.some((ref) => this.#mayRunBefore(ref, known)));
    }
    return known.get(fn);
  }

  get #isEachHead() {
    const parent = this.scopes.parents.get(this.declaration);
    return EACH.has(parent?.type) && parent.left === this.declaration;
  }

  get isCaptured() {
    return this.binding.refs.some((ref) => this.#holders(ref).length);
  }

  get startsWithValue() {
    return Boolean(this.one.init) || this.#isEachHead;
  }

  get #leavesCase() {
    const parent = this.scopes.parents.get(this.declaration);
    return parent?.type === 'SwitchCase' && this.binding.refs.some((ref) => !within(ref, parent));
  }

  /** 선언한 줄이 돌기 전에 이 변수를 읽거나 쓸 수 있는가. */
  get isUsedEarly() {
    const known = new Map();
    return this.binding.refs.some((ref) => this.#mayRunBefore(ref, known));
  }

  /** var 를 이것으로 바꿔서 달라지는 까닭. 없으면 null. */
  problem() {
    const isLooped = this.around.some(isLoop);
    if (isLooped && this.isCaptured) return '반복문 안의 변수를 안쪽 함수가 쓴다. var 는 하나를 나눠 쓰고 let · const 는 돌 때마다 새로 생긴다';
    if (isLooped && !this.startsWithValue) return '반복문 안에서 값 없이 선언했다. var 는 앞서 돈 값이 남고 let 은 비워진다';
    if (this.isUsedEarly) return '선언보다 먼저 쓰일 수 있다. var 는 undefined 이고 let · const 는 오류가 난다';
    return this.#leavesCase ? 'case 안에서 선언한 변수를 다른 case 에서도 쓴다' : null;
  }
}

function variablesOf(scopes, declaration) {
  return declaration.declarations.flatMap((one) => {
    const found = [];
    walk(one.id, (node) => {
      const binding = scopes.bindings.get(node);
      if (binding?.ids.includes(node)) found.push(new NewVariable(scopes, declaration, one, binding));
    });
    return found;
  });
}

/** 이 이름을, 선언한 줄이 돌기 전에 쓸 수 있는가. 변수가 아니면 아니다. */
export function isUsedEarly({ file: { scopes }, owner }) {
  const binding = owner.type === 'VariableDeclarator' && scopes.bindings.get(owner.id);
  return Boolean(binding) && new NewVariable(scopes, scopes.parents.get(owner), owner, binding).isUsedEarly;
}

/** 선언 낱말이 다른 한 자리를 살핀다. `split` 은 옛 var 하나가 새 변수 여럿으로 나뉜 새 변수들이다. */
function problemOf(scopes, { old, now }, split) {
  if (now.kind === 'var') return `${old.kind} 를 var 로 바꿨다. 쓸 수 있는 범위가 달라진다`;
  const variables = variablesOf(scopes, now);
  if (now.kind === 'const' && variables.some((one) => one.binding.written)) return 'const 로 바꿨는데 값을 다시 넣는다';
  if (old.kind !== 'var') return null;
  if (variables.some((one) => split.has(one.binding) && (one.isCaptured || !one.startsWithValue))) return '같은 이름의 var 여럿이 따로따로 나뉘었다';
  return variables.map((one) => one.problem()).find(Boolean) ?? null;
}

const contains = (outer, inner) => outer !== inner && within(inner.scope.node, outer.scope.node);

/** 옛 var 하나가 새 변수 여럿이 되었을 때, 서로 겹치지 않는 블록에 있고 모두 let · const 인가. */
export const splitsCleanly = (group) => group.every((one) => !one.kinds.has('var') && !group.some((other) => contains(one, other)));

/** 선언 낱말이 달라진 자리를 살펴 { changed, spots } 로 준다. */
export function checkDeclarations(scopes, declarations, split) {
  const changed = declarations.filter(({ old, now }) => old.kind !== now.kind);
  const spots = changed.flatMap((pair) => {
    const reason = problemOf(scopes, pair, split);
    return reason ? [{ reason, ...pair }] : [];
  });
  return { changed: changed.length > 0, spots };
}
