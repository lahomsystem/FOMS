/** 옛 파일의 원문에서 자리를 찾는다. 견줄 때 쓰는 나무는 꼴을 맞추느라 바뀌어 있어서, 여기서는 원문을 그대로 읽은 나무를 쓴다. */
import { parseSync } from 'vite';
import { readEdits } from './reads.mjs';
import { walk } from '../same_script/tree.mjs';

const HOLDER = /Statement$|Declaration$|^(?:Property|MethodDefinition|PropertyDefinition)$/;
const EACH = new Set(['ForInStatement', 'ForOfStatement']);

/** 줄바꿈이 뜻을 갖는 글자인가: 글자 틀과, 줄 끝에 \ 를 두고 이어 쓴 문자열. */
const isText = (node) => node.type === 'TemplateElement' || (node.type === 'Literal' && typeof node.value === 'string');

export class Source {
  /** 원문의 변수 선언들. `now` 는 새 파일에 적을 선언 낱말이다. */
  declarations = [];
  #holders = [];
  /** 선언 → 그것을 밖으로 내놓는 export 문장. */
  #exports = new Map();
  #texts = [];

  constructor(file) {
    const { path, text, program } = file;
    const parsed = parseSync(path, file.covered ?? text, { lang: path.endsWith('.ts') ? 'ts' : 'js', sourceType: program.sourceType });
    Object.assign(this, { path, text, comments: parsed.comments });
    const heads = new Set();
    walk(parsed.program, (node) => {
      if (EACH.has(node.type)) heads.add(node.left);
      if (HOLDER.test(node.type)) this.#holders.push(node);
      if (node.declaration) this.#exports.set(node.declaration, node);
      if (isText(node) && text.slice(node.start, node.end).includes('\n')) this.#texts.push(node);
      if (node.type === 'VariableDeclaration') this.declarations.push({ node, now: node.kind, isEach: heads.has(node) });
    });
    /** 템플릿에서 떼어 낼 때 Jinja 자리를 바꾸는 고침들. */
    this.reads = readEdits(file, parsed);
  }

  /** 그 자리를 담은 가장 안쪽 문장(객체 안이면 그 항목). */
  holderOf({ start, end }) {
    return this.#holders.filter((node) => node.start <= start && node.end >= end).at(-1);
  }

  /** 문장이 시작하는 자리. 앞에 export 가 있으면 거기부터다. */
  startOf(holder) {
    return (this.#exports.get(holder) ?? holder).start;
  }

  isExported(holder) {
    return this.#exports.has(holder);
  }

  declarationOf(node) {
    return this.declarations.find((one) => one.node === this.holderOf(node));
  }

  #lineStart(offset) {
    return this.text.lastIndexOf('\n', offset - 1) + 1;
  }

  indentAt(offset) {
    return /^[ \t]*/.exec(this.text.slice(this.#lineStart(offset)))[0].length;
  }

  /** 바로 위에 빈 줄 없이 붙은 주석의 처음과 끝. 없으면 null. */
  commentAbove(start) {
    let range = null;
    for (const one of this.comments.filter((comment) => comment.end <= start).reverse()) {
      const gap = this.text.slice(one.end, range?.start ?? start);
      const isAlone = !this.text.slice(this.#lineStart(one.start), one.start).trim();
      if (!isAlone || !/^[ \t\r]*\n?[ \t]*$/.test(gap)) break;
      range = { start: one.start, end: range?.end ?? one.end };
    }
    return range;
  }

  /** 같은 줄 끝에 달린 주석. */
  commentAfter(end) {
    const next = this.comments.find((one) => one.start >= end);
    return next && /^[;,) \t]*$/.test(this.text.slice(end, next.start)) ? this.text.slice(next.start, next.end) : '';
  }

  /** 줄마다 앞 빈칸을 `width` 만큼 벗기는 고침들. 글자 틀 안의 줄은 건드리지 않는다. */
  #unindent(start, end, width) {
    const edits = [];
    for (let at = this.text.indexOf('\n', start) + 1; at > 0 && at < end; at = this.text.indexOf('\n', at) + 1) {
      if ([...this.#texts, ...this.reads].some((node) => node.start < at && at <= node.end)) continue;
      edits.push({ start: at, end: at + Math.min(width, this.indentAt(at)), text: '' });
    }
    return edits;
  }

  /** 원문을 떼어 앞 빈칸을 벗기고 `edits` 대로 고친 글. */
  cut({ start, end }, width, edits = []) {
    const inside = [...edits.filter((one) => one.start >= start && one.end <= end), ...this.#unindent(start, end, width)];
    let at = start;
    let result = '';
    for (const edit of inside.sort((a, b) => a.start - b.start)) {
      result += this.text.slice(at, edit.start) + edit.text;
      at = edit.end;
    }
    return result + this.text.slice(at, end);
  }
}
