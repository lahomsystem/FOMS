/** 짝지은 이름들이 정말 같은 것을 가리키는지 따진다. 글자가 같아도 가리키는 것이 다르면 다르다. */
import { posix } from 'node:path';
import { splitsCleanly } from './declare.mjs';
import { whyNotOne } from './reasons.mjs';
import { chainOf, rootOf } from './tree.mjs';
import { memberOf, unitOf } from './units.mjs';
import { isSteady, resolve } from './wrappers.mjs';

const WINDOW = new Set(['window', 'globalThis', 'self']);

/** 함수나 값 안에서 선언한 이름인가(매개변수, 안쪽 함수 식의 제 이름 포함). */
export function isInside(unit, { scope, owner, kinds }) {
  const isIn = (node) => unit.node && node.start >= unit.node.start && node.end <= unit.node.end;
  if (owner.type === 'FunctionExpression' && kinds.has('function')) return owner !== unit.node && isIn(owner);
  return scope.node.type !== 'Program' && isIn(scope.node);
}

/** 밖으로 내놓은 이름이 파일 안에서 무엇인지. `export { a as b }` 를 따라간다. */
function exportedUnit(file, name) {
  const specifiers = file.program.body.flatMap((node) => (node.type === 'ExportNamedDeclaration' ? node.specifiers : []));
  const local = specifiers.find((one) => (one.exported.name ?? one.exported.value) === name)?.local.name ?? name;
  return file.units.find((unit) => unit.path === local && !unit.parent);
}

/** 이름이 가리키는 곳. */
class Place {
  constructor(text, { isGlobal = false, unit = null, rest = [], problem = null } = {}) {
    Object.assign(this, { text, isGlobal, unit, rest, problem });
  }

  /** `X.open` 이 가리키는 것을 깊은 쪽부터 준다: 함수 X.open, 그다음 X 와 남은 이름 open. */
  *readings() {
    for (let i = this.rest.length; this.unit && i >= 0; i -= 1) {
      const unit = memberOf(this.unit, this.rest.slice(0, i));
      if (unit) yield { unit, rest: this.rest.slice(i).join('.') };
    }
  }
}

export class Meaning {
  /** `files` 는 새 파일들(경로 → 파일), `links` 는 표로 이어진 짝(새 것 → 옛 것)이다. */
  constructor(files, links) {
    this.files = files;
    this.links = links;
  }

  #place(file, node) {
    const { name, binding } = resolve(file, rootOf(node));
    const chain = [name ?? 'this', ...chainOf(node).slice(1)];
    if (!binding) {
      const plain = WINDOW.has(chain[0]) && chain.length > 1 ? chain.slice(1) : chain;
      return new Place(plain.join('.'), { isGlobal: true });
    }
    if (binding.kinds.has('import')) return this.#imported(file, binding, chain);
    if (binding.kinds.has('param')) return this.#param(file, binding, chain);
    const problem = whyNotOne(file, binding);
    // 함수를 담은 변수라도, 부를 때마다 새로 생기고 다른 것으로 갈아 끼우면 표의 짝만으로는 같다고 할 수 없다.
    const unit = problem && !isSteady(binding) ? null : unitOf(file, binding);
    return new Place(chain.join('.'), { unit, rest: chain.slice(1), problem });
  }

  /** 바깥 함수의 매개변수. 그 함수끼리 짝이고 이름도 같을 때만 같은 것이 되게 적는다. */
  #param(file, binding, chain) {
    const unit = file.units.find((one) => one.node === binding.owner) ?? null;
    return new Place(chain.join('.'), { unit, rest: [`(${chain[0]})`, ...chain.slice(1)], problem: whyNotOne(file, binding) });
  }

  #imported(file, binding, chain) {
    const { source } = file.scopes.parents.get(binding.owner);
    const name = binding.owner.imported?.name ?? 'default';
    const path = source.value.startsWith('.') ? posix.join(posix.dirname(file.path), source.value) : source.value;
    const target = this.files.get(path) ?? this.files.get(`${path}.ts`);
    const unit = target && binding.owner.type !== 'ImportNamespaceSpecifier' ? exportedUnit(target, name) : null;
    return new Place(`${chain.join('.')} (${path})`, { unit, rest: chain.slice(1) });
  }

  #isSame(old, now) {
    if (old.isGlobal || now.isGlobal) return old.isGlobal && now.isGlobal && old.text === now.text;
    const readings = [...old.readings()];
    return [...now.readings()].some((one) => readings.some((other) => this.links.get(one.unit) === other.unit && one.rest === other.rest));
  }

  /** 표에 짝이 따로 있는 것끼리 바뀌었는가. 그러면 이름을 바꾼 것이 아니라 잘못 부른 것이다. */
  #isCrossed(old, now) {
    const targets = new Set(this.links.values());
    return [...now.readings()].some((one) => this.links.has(one.unit)) || [...old.readings()].some((one) => targets.has(one.unit));
  }

  /** 두 이름을 견줘 { same } · { pair } · { reason } 가운데 하나를 준다. 둘 다 함수 밖의 이름일 때만 부른다. */
  outside(oldFile, newFile, { old, now }, isCall) {
    const places = [this.#place(oldFile, old), this.#place(newFile, now)];
    const [from, to] = places;
    // 부르지 않고 읽기만 할 때, 없는 이름은 `window.x` 로 읽으면 undefined 이고 `x` 로 읽으면 오류다.
    if (!isCall && old.type !== now.type && (from.isGlobal || to.isGlobal)) return { reason: '꼴이 다르다' };
    const names = [chainOf(old).join('.'), chainOf(now).join('.')];
    if (!this.#isSame(from, to)) return this.#unproven(places, names, isCall);
    return names[0] === names[1] ? {} : { pair: { from: names[0], to: names[1], isProven: true } };
  }

  /** 표로 증명되지 않는 두 이름. 부르는 이름일 때만 짝으로 넘겨, 한결같이 바뀌었는지 따로 본다. */
  #unproven([from, to], names, isCall) {
    if (from.problem) return { reason: from.problem };
    if (to.isGlobal) return { reason: `${names[0]} 가 새 파일에서는 전역 이름 ${names[1]} 이 된다` };
    if (this.#isCrossed(from, to)) return { reason: `표에는 ${names[0]} 의 짝이 ${names[1]} 이 아니다` };
    if (!isCall) return { reason: `${names[0]} 와 ${names[1]} 이 같은 것인지 표에 없다` };
    return { pair: { from: from.text, to: to.text, isProven: false } };
  }
}

/** 함수 안에서 선언한 이름들이 하나씩 짝이 맞는지 본다. */
class InsideNames {
  #toNew = new Map();
  #toOld = new Map();

  /** 짝이 안 맞는 까닭. 맞으면 null. */
  add(old, now) {
    if (old.name !== now.name) return `안에서 쓰는 이름이 다르다: ${old.name} → ${now.name}`;
    if ((this.#toOld.get(now) ?? old) !== old) return `${old.name} 이 가리키는 변수가 다르다`;
    this.#toOld.set(now, old);
    this.#toNew.set(old, (this.#toNew.get(old) ?? new Set()).add(now));
    const group = [...this.#toNew.get(old)];
    const isOneVar = old.kinds.size === 1 && old.kinds.has('var');
    return group.length === 1 || (isOneVar && splitsCleanly(group)) ? null : `${old.name} 이 가리키는 변수가 다르다`;
  }

  /** 옛 var 하나에서 나뉜 새 변수들. */
  get split() {
    return new Set([...this.#toNew.values()].filter((group) => group.size > 1).flatMap((group) => [...group]));
  }
}

/** 한 이름이 두 가지로 바뀌었거나 두 이름이 하나로 합쳐졌으면 까닭을 준다. */
function mixedPair(pairs, pair) {
  const other = pairs.find((one) => (one.from === pair.from) !== (one.to === pair.to));
  return other ? `이름이 하나씩 바뀌지 않았다: ${other.from} → ${other.to}, ${pair.from} → ${pair.to}` : null;
}

/** 짝지은 두 단위의 이름을 하나씩 따진다. */
class NameCheck {
  pairs = [];
  inside = new InsideNames();

  constructor(meaning, old, now) {
    Object.assign(this, { meaning, old, now });
  }

  /** 증명이 안 되는 까닭. 증명되면 null. */
  reasonFor(item, isCall) {
    const from = this.old.file.scopes.bindings.get(rootOf(item.old));
    const to = this.now.file.scopes.bindings.get(rootOf(item.now));
    const isIn = [Boolean(from && isInside(this.old, from)), Boolean(to && isInside(this.now, to))];
    if (isIn[0] !== isIn[1]) return `${rootOf(item.old).name} 가 한쪽에서만 함수 안의 이름이다`;
    if (isIn[0]) return this.#within(item, from, to);
    if (from === undefined && to === undefined) return item.old.name === item.now.name ? null : '이름이 다르다';
    return this.#outside(item, isCall);
  }

  #within(item, from, to) {
    const [oldRest, newRest] = [item.old, item.now].map((node) => chainOf(node).slice(1).join('.'));
    return oldRest === newRest ? this.inside.add(from, to) : '부르는 이름이 다르다';
  }

  #outside(item, isCall) {
    const { reason, pair } = this.meaning.outside(this.old.file, this.now.file, item, isCall);
    if (!pair) return reason ?? null;
    const mixed = mixedPair(this.pairs, pair);
    if (!mixed && !this.pairs.some((one) => one.from === pair.from)) this.pairs.push(pair);
    return mixed;
  }
}

/** 짝지은 이름을 모두 따져 { spots, pairs, split } 로 준다. */
export function checkNames(meaning, old, now, { names, calls }) {
  const check = new NameCheck(meaning, old, now);
  const items = [...names.map((item) => [item, false]), ...calls.map((item) => [item, true])];
  const spots = items.map(([item, isCall]) => ({ reason: check.reasonFor(item, isCall), ...item })).filter((spot) => spot.reason);
  return { spots, pairs: check.pairs, split: check.inside.split };
}
