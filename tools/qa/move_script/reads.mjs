/**
 * 템플릿 안의 덩이를 떼어 낼 때, Jinja 값이 찍히던 자리를 data-* 를 읽는 코드로 바꾸는 고침을 만든다.
 * 같은 값을 내놓는 data-* 가 새 템플릿에 있으면 그것을 읽고, 없으면 이름을 지어 더할 속성을 알려 준다.
 */
import { WrongTable } from '../same_script/table.mjs';
import { isCovered } from '../same_script/screen.mjs';
import { lineAt, walk } from '../same_script/tree.mjs';
import { JSON_FILTER, SAFE_JSON, YES_OR_NO, camel } from '../same_script/values.mjs';

const EXPRESSION = /^\{\{[-+]?\s*([\s\S]*?)(?:\s*\|\s*safe)?\s*[-+]?\}\}$/;
const KEYED = new Set(['Property', 'MethodDefinition', 'PropertyDefinition']);
/** 이 자리들은 식이 길어져도 괄호가 없어도 된다. */
const ROOMY = { VariableDeclarator: 'init', AssignmentExpression: 'right', ReturnStatement: 'argument', Property: 'value', IfStatement: 'test', ArrayExpression: 'elements', CallExpression: 'arguments', NewExpression: 'arguments' };

const inTemplate = (text) => text.replace(/[`\\]|\$(?=\{)/g, '\\$&').replaceAll('\r', '\\r').replaceAll('\n', '\\n');

/** 식에서 속성 이름을 짓는다: `current_user.role|upper` → current-user-role. */
function nameFor(value) {
  const plain = value.replace(YES_OR_NO, '$1').split(' | ')[0].replace(/'[^']*'/g, ' ');
  const words = plain.match(/[A-Za-z][A-Za-z0-9]*/g)?.filter((word) => !['if', 'else', 'is', 'and', 'or', 'not', 'none', 'None'].includes(word)) ?? [];
  return `data-${words.slice(0, 4).join('-').toLowerCase() || 'value'}`;
}

function isRoomy(parent, node) {
  const slot = parent && parent[ROOMY[parent.type]];
  return Array.isArray(slot) ? slot.includes(node) : Boolean(slot) && slot === node;
}

class Reads {
  /** 원문을 바꿀 자리들: { start, end, text, wanted }. `wanted` 는 새 템플릿에 더해야 하는 속성이다. */
  edits = [];
  texts = [];

  #parents = new Map();
  #made = new Map();

  constructor({ path, text, covered, screen }, program, comments) {
    Object.assign(this, { path, text, covered, screen });
    walk(program, (node) => this.#noteChildren(node));
    walk(program, (node) => this.#read(node));
    const isFree = (one) => ![...comments, ...this.texts].some(({ start, end }) => start < one.start && one.end < end);
    this.edits.push(...screen.marks.filter(isFree).map((one) => ({ start: one.start, end: one.end, text: one.kind === 'tag' ? `/* ${one.all} */` : '' })));
  }

  #noteChildren(node) {
    for (const child of Object.values(node).flat()) if (child?.type) this.#parents.set(child, node);
  }

  #read(node) {
    if (node.type === 'TemplateElement' || (node.type === 'Literal' && typeof node.value === 'string')) this.texts.push(node);
    const isValue = node.type === 'Identifier' ? isCovered(node.name) : node.type === 'Literal' && isCovered(node.raw);
    if (node.type === 'TemplateElement') this.#inQuasi(node);
    else if (isValue) this.#replace(node);
  }

  #refuse(node, why) {
    throw new WrongTable(`${this.path}: ${lineAt(this.text, node.start)}줄의 ${this.text.slice(node.start, node.end)} 는 ${why}. 이 함수는 손으로 옮긴다`);
  }

  #inQuasi(node) {
    let at = node.start;
    for (const part of this.screen.partsOf(this.covered.slice(node.start, node.end))) {
      const { length } = typeof part === 'string' ? part : part.all;
      if (typeof part !== 'string') this.edits.push({ start: at, end: at + length, ...this.#text(part, (read) => `\${${read}}`) });
      at += length;
    }
  }

  #replace(node) {
    const parent = this.#parents.get(node);
    const isName = (KEYED.has(parent.type) && parent.key === node) || (parent.type === 'MemberExpression' && parent.property === node && !parent.computed);
    if (isName || node.regex || parent.type.startsWith('Import')) this.#refuse(node, 'data-* 에서 읽을 수 없는 자리에 찍힌 Jinja 값이다');
    const parts = this.screen.partsOf(node.type === 'Identifier' ? node.name : node.value);
    const wrap = (code) => (isRoomy(parent, node) ? code : `(${code})`);
    let made;
    if (node.type === 'Literal') made = parts.length === 1 ? this.#text(parts[0], wrap) : this.#joined(parts);
    else if (parts.length > 1) this.#refuse(node, '이름의 한 토막에 Jinja 값이 찍힌다');
    else made = this.#bare(parts[0], wrap);
    this.edits.push({ start: node.start, end: node.end, ...made });
  }

  /** 글자 사이에 값이 낀 문자열은 글자 틀로 적는다. */
  #joined(parts) {
    const wanted = [];
    const text = parts.map((part) => {
      if (typeof part === 'string') return inTemplate(part);
      const made = this.#text(part, (read) => `\${${read}}`);
      wanted.push(...made.wanted);
      return made.text;
    });
    return { text: `\`${text.join('')}\``, wanted };
  }

  #text(part, wrap) {
    const { read, wanted } = this.#attribute(part, false);
    return { text: wrap(`${read} ?? ''`), wanted };
  }

  #bare(part, wrap) {
    const isJson = JSON_FILTER.test(part.value);
    const { read, wanted } = this.#attribute(part, isJson);
    if (isJson) return { text: `JSON.parse(${read} ?? 'null')`, wanted };
    return { text: YES_OR_NO.test(part.value) ? wrap(`${read} === 'true'`) : `Number(${read})`, wanted };
  }

  /** 새 템플릿에 이미 있는, 같은 값을 내놓는 속성. */
  #existing(value, isJson) {
    const isSame = ({ parts, isDouble, isOptional }) => {
      const now = parts?.length === 1 && !isOptional ? parts[0].value : null;
      if (!now || !isJson) return now === value;
      return SAFE_JSON.test(now) && now.replace(SAFE_JSON, '') === value.replace(JSON_FILTER, '') && (!isDouble || now.endsWith('forceescape'));
    };
    const { data } = this.screen;
    return data.find((one) => isSame(one) && data.every((other) => other.name !== one.name || isSame(other)))?.name;
  }

  #newName(value, attribute) {
    const name = nameFor(value);
    const isTaken = (one) => this.screen.data.some((other) => other.name === one) || [...this.#made.values()].some((other) => other.name === one);
    let picked = name;
    for (let i = 2; isTaken(picked); i += 1) picked = `${name}-${i}`;
    return { name: picked, wanted: [`${picked}=${attribute}`] };
  }

  #attribute({ value, all }, isJson) {
    const key = `${isJson}${value}`;
    if (!this.#made.has(key)) {
      const name = this.#existing(value, isJson);
      const shown = `{{ ${EXPRESSION.exec(all)[1]} }}`;
      this.#made.set(key, name ? { name, wanted: [] } : this.#newName(value, isJson ? `'${shown}'` : `"${shown}"`));
    }
    const { name, wanted } = this.#made.get(key);
    return { read: `document.querySelector<HTMLElement>('[${name}]')?.dataset.${camel(name)}`, wanted };
  }
}

/** 옛 파일이 템플릿의 덩이일 때 원문에 할 고침들. 보통 스크립트면 없다. */
export const readEdits = (file, { program, comments }) => (file.screen ? new Reads(file, program, comments).edits : []);
