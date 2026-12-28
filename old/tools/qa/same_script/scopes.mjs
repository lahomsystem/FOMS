/** 이름마다 어디서 선언한 것을 가리키는지 찾는다. */
import { childrenOf, isFunction } from './tree.mjs';

const BLOCKS = new Set(['BlockStatement', 'ForStatement', 'ForInStatement', 'ForOfStatement', 'SwitchStatement', 'StaticBlock']);
/** 타입만 적은 마디인가. 거기 적힌 이름은 값이 아니다. `x as Y` 처럼 식에 덧댄 것은 안의 식을 보아야 하니 아니다. */
const isType = (node) => node.type.startsWith('TS') && !node.expression;

const NO_NAMES = new Set(['BreakStatement', 'ContinueStatement', 'MetaProperty', 'ExportAllDeclaration']);

class Scopes {
  /** 이름 마디 → 그 이름의 선언(없으면 전역이라 null). */
  bindings = new Map();
  /** 마디 → 감싼 마디. */
  parents = new Map();
  #uses = [];
  /** 보통 마디와 다르게 읽어야 하는 것. */
  #special = {
    Identifier: (node, scope) => this.#uses.push([node, scope]),
    VariableDeclaration: (node, scope) => this.#variables(node, scope),
    ClassDeclaration: (node, scope) => this.#class(node, scope),
    ClassExpression: (node, scope) => this.#class(node, scope),
    CatchClause: (node, scope) => this.#catch(node, scope),
    ExportSpecifier: (node, scope) => this.#visit(node.local, scope),
    LabeledStatement: (node, scope) => this.#visit(node.body, scope),
  };

  constructor(program) {
    this.#visitAll(childrenOf(program), this.#open(program, null, true));
    for (const [node, scope] of this.#uses) this.#resolve(node, scope);
    this.#markWrites(program);
  }

  #open(node, parent, holdsVar = false) {
    return { node, parent, holdsVar, names: new Map() };
  }

  #declare(node, kind, owner, scope) {
    let home = scope;
    while (kind === 'var' && !home.holdsVar) home = home.parent;
    const found = home.names.get(node.name) ?? { name: node.name, scope: home, ids: [], refs: [], kinds: new Set(), owner, written: false };
    found.ids.push(node);
    found.kinds.add(kind);
    home.names.set(node.name, found);
    this.bindings.set(node, found);
  }

  #resolve(node, scope) {
    let home = scope;
    while (home && !home.names.has(node.name)) home = home.parent;
    const found = home?.names.get(node.name) ?? null;
    this.bindings.set(node, found);
    found?.refs.push(node);
  }

  #visitAll(nodes, scope) {
    nodes.forEach((node) => this.#visit(node, scope));
  }

  #visit(node, scope) {
    childrenOf(node).forEach((child) => this.parents.set(child, node));
    if (isFunction(node)) this.#function(node, scope);
    else if (node.type.startsWith('Import') && node.local) this.#declare(node.local, 'import', node, scope);
    else if (this.#special[node.type]) this.#special[node.type](node, scope);
    else if (!NO_NAMES.has(node.type) && !isType(node)) this.#visitAll(childrenOf(node), BLOCKS.has(node.type) ? this.#open(node, scope) : scope);
  }

  #function(node, scope) {
    let outer = scope;
    if (node.type === 'FunctionDeclaration') this.#declare(node.id, 'function', node, scope);
    else if (node.id) {
      // 함수 식의 제 이름은 함수 밖의 것으로 본다. 그래야 `x = function open() {}` 와 `function open() {}` 의 자기 부름이 같다.
      outer = this.#open(scope.node, scope);
      this.#declare(node.id, 'function', node, outer);
    }
    const inner = this.#open(node, outer, true);
    node.params.forEach((param) => this.#pattern(param, 'param', node, inner));
    childrenOf(node.body).forEach((child) => this.parents.set(child, node.body));
    this.#visitAll(node.body.body, inner);
  }

  #variables(node, scope) {
    for (const one of node.declarations) {
      childrenOf(one).forEach((child) => this.parents.set(child, one));
      this.#pattern(one.id, node.kind, one, scope);
      if (one.init) this.#visit(one.init, scope);
    }
  }

  #class(node, scope) {
    if (node.id) this.#declare(node.id, 'class', node, scope);
    if (node.superClass) this.#visit(node.superClass, scope);
    this.#visit(node.body, scope);
  }

  #catch(node, scope) {
    const inner = this.#open(node, scope);
    if (node.param) this.#pattern(node.param, 'catch', node, inner);
    this.#visit(node.body, inner);
  }

  /** 풀어서 받는 자리(`{ a, b = 1 }`)의 이름을 선언하고, 기본값과 계산한 열쇠는 보통 식으로 본다. */
  #pattern(node, kind, owner, scope) {
    childrenOf(node).forEach((child) => this.parents.set(child, node));
    const next = (inner) => this.#pattern(inner, kind, owner, scope);
    if (node.type === 'Identifier') this.#declare(node, kind, owner, scope);
    else if (node.type === 'AssignmentPattern') {
      next(node.left);
      this.#visit(node.right, scope);
    } else if (node.type === 'Property') {
      if (node.computed) this.#visit(node.key, scope);
      next(node.value);
    } else childrenOf(node).filter((child) => !isType(child)).forEach(next);
  }

  /** 선언한 뒤에 값을 다시 넣는 이름을 표시한다. */
  #markWrites(node) {
    const isEach = node.type === 'ForInStatement' || node.type === 'ForOfStatement';
    const target = { AssignmentExpression: node.left, UpdateExpression: node.argument }[node.type] ?? (isEach ? node.left : null);
    if (target && target.type !== 'VariableDeclaration') this.#markTarget(target);
    childrenOf(node).forEach((child) => this.#markWrites(child));
  }

  #markTarget(node) {
    if (node.type === 'Identifier' && this.bindings.get(node)) this.bindings.get(node).written = true;
    else if (node.type === 'AssignmentPattern') this.#markTarget(node.left);
    else if (node.type === 'Property') this.#markTarget(node.value);
    else if (node.type !== 'MemberExpression') childrenOf(node).forEach((child) => this.#markTarget(child));
  }

  /** 감싼 마디를 안쪽부터 차례로 준다. */
  *above(node) {
    for (let at = this.parents.get(node); at; at = this.parents.get(at)) yield at;
  }
}

export const readScopes = (program) => new Scopes(program);
