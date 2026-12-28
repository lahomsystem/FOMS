/** 옮길 것 하나. 옛 글을 새 파일에 넣을 꼴로 떼어 낸다. */
import { groupVars } from './vars.mjs';

const FUNCTION_HEAD = /^(?:async\b\s*)?(?:function\b\s*)?\*?\s*[\w$]*\s*/;

export class Piece {
  /** `names` 는 이 안에서 쓴 바깥 이름들이다(names.mjs). */
  constructor(source, entry, unit, names) {
    Object.assign(this, { source, entry, unit, names, isShared: false });
    this.holder = source.holderOf(unit.owner);
    const { owner } = unit;
    if (owner.type === 'VariableDeclarator') this.#asVariable(owner);
    else if (owner.type === 'FunctionDeclaration' || owner.type === 'ClassDeclaration') this.range = owner;
    else this.#asFunction(unit.node);
    this.above = source.commentAbove(this.isLater ? owner.start : source.startOf(this.holder));
    this.groups = groupVars(source, unit);
  }

  /** `var a = 1, b = 2;` 는 하나씩 떼므로 선언 낱말을 새로 적는다. */
  #asVariable(owner) {
    this.declaration = this.source.declarationOf(owner);
    const { node } = this.declaration;
    this.isSplit = node.declarations.length > 1;
    this.isLater = this.isSplit && node.declarations[0].start !== owner.start;
    this.range = this.isSplit ? owner : node;
  }

  /** 객체의 메서드, 다른 이름에 넣은 함수, 이름 없는 함수를 홀로 선 함수로 적는다. 화살표 함수는 화살표로 둔다. */
  #asFunction(node) {
    const { newName } = this.entry;
    this.range = { start: node.start, end: node.end };
    if (node.type === 'ArrowFunctionExpression') {
      this.head = `const ${newName} = `;
      return;
    }
    const [head] = FUNCTION_HEAD.exec(this.source.text.slice(node.start, node.end));
    this.range.start += head.length;
    this.head = `${node.async ? 'async ' : ''}function${node.generator ? '*' : ''} ${newName}`;
  }

  get start() {
    return this.above?.start ?? (this.isLater ? this.range.start : this.source.startOf(this.holder));
  }

  get #needsSemicolon() {
    const isStatement = this.unit.owner.type === 'VariableDeclarator' || this.unit.node?.type === 'ArrowFunctionExpression';
    return isStatement && this.source.text[this.range.end - 1] !== ';';
  }

  /** 새 파일에 넣을 글. */
  get text() {
    const { source, above, range } = this;
    const words = source.declarations.filter(({ node, now }) => node.kind !== now).map(({ node, now }) => ({ start: node.start, end: node.start + node.kind.length, text: now }));
    const comment = above ? `${source.cut(above, source.indentAt(above.start))}\n` : '';
    const head = this.isSplit ? `${this.declaration.now} ` : this.head ?? '';
    const after = source.commentAfter(range.end);
    const body = source.cut(range, source.indentAt(range.start), [...words, ...this.names.edits, ...source.reads]);
    return `${comment}${this.isShared || source.isExported(this.holder) ? 'export ' : ''}${head}${body}${this.#needsSemicolon ? ';' : ''}${after && ` ${after}`}`;
  }

  /** 이 글이 읽는데 새 템플릿에 아직 없는 속성들. */
  get wanted() {
    const inside = this.source.reads.filter((one) => one.start >= this.range.start && one.end <= this.range.end);
    return inside.flatMap((one) => one.wanted ?? []);
  }

  /** 옛 파일에서 바로 앞에 붙어 있던 값인가. 그러면 새 파일에서도 빈 줄 없이 붙인다. */
  follows(other) {
    if (other?.source !== this.source || [other, this].some((one) => one.unit.kind !== 'value')) return false;
    return /^[^\n]*\n?[ \t]*$/.test(this.source.text.slice(other.range.end, this.start));
  }
}
