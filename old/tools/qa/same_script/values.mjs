/**
 * 옛 스크립트에 찍히던 Jinja 값과, 새 코드가 data-* 에서 읽는 값을 짝지어 견준다.
 * 새 템플릿의 그 data-* 에 같은 식이 찍혀 있어야 같다고 한다.
 */
import { joined, plainExpression } from './jinja.mjs';
import { isCovered } from './screen.mjs';
import { chainOf } from './tree.mjs';

export const YES_OR_NO = /^'true' if (?!.*\b(?:if|else)\b.*\belse\b)(.+) else 'false'$/;
export const JSON_FILTER = / \| tojson$/;
export const SAFE_JSON = / \| tojson( \| forceescape)?$/;
const FINDERS = new Set(['document.querySelector', 'document.getElementById', 'document.body.querySelector']);

/** 값을 짝짓지 못한 까닭. */
class Unpaired extends Error {}

const ESCAPES = { n: '\n', r: '\r', t: '\t', '\\': '\\', '`': '`', $: '$', "'": "'", '"': '"' };

/** 글자 틀의 글을 보통 글자로 푼다. 드문 표기(\u 따위)는 그대로 두어 '다름'이 되게 한다. */
const cooked = ({ value }) => value.raw.replace(/\\([\s\S])/g, (all, letter) => ESCAPES[letter] ?? all);

const isBare = (node) => node?.type === 'Identifier' && isCovered(node.name);

/** 옛 마디에 Jinja 값이 찍히는가. 글자 틀은 제 글자만 본다. */
export function holdsValue(node) {
  if (node.type === 'TemplateLiteral') return node.quasis.some((one) => isCovered(one.value.raw));
  return isBare(node) || (node.type === 'Literal' && isCovered(node.value));
}

export const camel = (name) => name.slice('data-'.length).replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());

const withoutChain = (node) => (node?.type === 'ChainExpression' ? withoutChain(node.expression) : node);

/** 요소를 가리키는 식인가: 이름, 또는 document 에서 정해진 글자로 찾는 부름. */
function isElement(node) {
  const plain = withoutChain(node);
  if (chainOf({ ...plain, optional: false })) return true;
  return plain?.type === 'CallExpression' && FINDERS.has(chainOf(plain.callee)?.join('.')) && plain.arguments.every((one) => one.type === 'Literal');
}

/** `x.dataset.userId` 나 `x.getAttribute('data-user-id')` 가 읽는 data-* 를 고르는 함수. 아니면 null. */
function attributeOf(node) {
  if (node?.type === 'MemberExpression' && !node.computed) {
    const holder = withoutChain(node.object);
    const isData = holder?.type === 'MemberExpression' && holder.property.name === 'dataset' && isElement(holder.object);
    return isData ? (one) => camel(one.name) === node.property.name : null;
  }
  if (node?.type !== 'CallExpression' || node.callee.type !== 'MemberExpression') return null;
  const [name, ...rest] = node.arguments;
  const isRead = node.callee.property.name === 'getAttribute' && !rest.length && typeof name?.value === 'string' && isElement(node.callee.object);
  return isRead ? (one) => one.name === name.value.toLowerCase() : null;
}

const isEmptyText = (node) => node.type === 'Literal' && node.value === '';

/** data-* 를 읽는 식이면 { picks, never } 를 준다. `never` 는 값이 없을 때 대신 쓰는 것이라 돌지 않는다. */
function readOf(node) {
  const plain = withoutChain(node);
  if (plain?.type === 'LogicalExpression' && plain.right.type === 'Literal') {
    const picks = attributeOf(withoutChain(plain.left));
    return picks && plain.operator !== '&&' ? { picks, isOr: plain.operator === '||' && !isEmptyText(plain.right) } : null;
  }
  const picks = attributeOf(plain);
  return picks && { picks, isOr: false };
}

export class ValuePairs {
  /** 짝지은 값들: { from, to, note }. */
  found = [];

  constructor(screen) {
    this.screen = screen;
  }

  /** 새 코드가 읽는 data-*. 여러 곳에 있으면 모두 같은 값이어야 한다. */
  #attribute({ picks, isOr }, canBeEmpty = true) {
    const all = this.screen.data.filter(picks);
    if (!all.length) throw new Unpaired('새 코드가 읽는 data-* 가 새 템플릿에 없다. 그 템플릿을 표나 "screens" 에 적었는지 본다');
    const [first] = all;
    const place = `${first.name} (${first.path}:${first.line})`;
    if (all.some((one) => !one.parts || one.isOptional)) throw new Unpaired(`${place} 가 Jinja 조건에 따라 달라져 늘 같은 값인지 알 수 없다`);
    if (all.some((one) => JSON.stringify(one.parts) !== JSON.stringify(first.parts))) throw new Unpaired(`${first.name} 이 새 템플릿 여러 곳에 서로 다른 값으로 있다`);
    if (isOr && canBeEmpty) throw new Unpaired(`${place} 가 빈 글자일 때 || 뒤의 값이 대신 쓰인다. ?? 로 적는다`);
    return { ...first, place, isDouble: all.some((one) => one.isDouble) };
  }

  #pair(old, { place }, remark = '') {
    const given = this.screen.givenIn(old).join(', ');
    const note = [remark, given && `옛 템플릿이 정한 이름(${given})을 쓴다. 새 템플릿도 똑같이 정하는지 본다`].filter(Boolean).join(' · ');
    const from = old.all.replace(/\s+/g, ' ');
    if (!this.found.some((one) => one.from === from && one.to === place)) this.found.push({ from, to: place, note });
  }

  /** 따옴표 없이 찍히던 값. */
  bare(name, now) {
    const [old, ...rest] = this.screen.partsOf(name);
    if (rest.length || typeof old === 'string') throw new Unpaired('Jinja 값이 이름의 한 토막이라 견줄 수 없다');
    if (JSON_FILTER.test(old.value)) this.#json(old, now);
    else if (YES_OR_NO.test(old.value)) this.#yesOrNo(old, now);
    else this.#number(old, now);
  }

  /** `JSON.parse(data-* ?? '…')` 를 읽는다. 아니면 null. */
  #parsed(now) {
    const isParse = now?.type === 'CallExpression' && chainOf(now.callee)?.join('.') === 'JSON.parse' && now.arguments.length === 1;
    const read = isParse && readOf(now.arguments[0]);
    return read ? this.#attribute(read, false) : null;
  }

  #json(old, now) {
    const parsed = this.#parsed(now);
    if (!parsed) {
      this.#plainText(old, now);
      return;
    }
    const [value, ...rest] = parsed.parts;
    const isSame = !rest.length && value?.value?.replace(SAFE_JSON, '') === old.value.replace(JSON_FILTER, '');
    if (!isSame || !SAFE_JSON.test(value.value)) throw new Unpaired(`${parsed.place} 에 ${old.all} 와 같은 식이 찍히지 않는다`);
    if (parsed.isDouble && !value.value.endsWith('forceescape')) throw new Unpaired(`${parsed.place} 의 값이 큰따옴표에서 잘린다. 작은따옴표로 감싸거나 |tojson|forceescape 로 적는다`);
    this.#pair(old, parsed);
  }

  /** `|tojson` 으로 찍던 글자를 data-* 에서 그대로 읽는다. */
  #plainText(old, now) {
    const read = readOf(now);
    if (!read) throw new Unpaired(`${old.all} 와 짝지을 data-* 읽기가 새 코드에 없다. JSON.parse(….dataset.이름) 꼴로 읽는다`);
    this.#match([{ ...old, value: plainExpression(old.value.replace(JSON_FILTER, '')) }], this.#attribute(read), '글자일 때만 같다. 숫자 · 목록 · None 이면 달라진다');
  }

  #yesOrNo(old, now) {
    const parsed = this.#parsed(now);
    const isAsked = now?.type === 'BinaryExpression' && now.operator === '===' && now.right.type === 'Literal' && now.right.value === 'true';
    const read = isAsked && readOf(now.left);
    if (!parsed && !read) throw new Unpaired(`${old.all} 와 짝지을 data-* 읽기가 새 코드에 없다. ….dataset.이름 === 'true' 꼴로 읽는다`);
    this.#match([old], parsed ?? this.#attribute(read, false));
  }

  #number(old, now) {
    const name = now?.type === 'CallExpression' && !now.optional ? chainOf(now.callee)?.join('.') : '';
    const isTen = name?.endsWith('parseInt') && now.arguments.length === 2 && now.arguments[1].value === 10;
    const isNumber = (name === 'Number' && now.arguments.length === 1) || (['parseInt', 'Number.parseInt'].includes(name) && isTen);
    const read = isNumber && readOf(now.arguments[0]);
    if (!read) throw new Unpaired(`${old.all} 와 짝지을 data-* 읽기가 새 코드에 없다. Number(….dataset.이름) 꼴로 읽는다`);
    this.#match([old], this.#attribute(read), isTen ? '정수일 때만 같다' : '숫자일 때만 같다');
  }

  /** 옛 글과 data-* 의 글이 글자와 식까지 같은지 본다. */
  #match(oldParts, attribute, note = '') {
    this.#checkParts(oldParts, attribute.parts, attribute.place);
    oldParts.filter((one) => typeof one !== 'string').forEach((one) => this.#pair(one, attribute, note));
  }

  #checkParts(oldParts, newParts, place) {
    const isSame = oldParts.length === newParts.length && oldParts.every((one, i) => this.#isSamePart(one, newParts[i]));
    if (!isSame) throw new Unpaired(`${place} 에 옛것과 같은 글이 찍히지 않는다`);
  }

  #isSamePart(old, now) {
    if (typeof old === 'string' || typeof now === 'string') return old === now;
    if (JSON_FILTER.test(old.value) || old.value.includes('| safe')) throw new Unpaired(`따옴표 안에 ${old.all} 로 찍던 값은 견줄 수 없다`);
    return old.value === now.value && old.trims === now.trims;
  }

  /** 새 식을 글자 · 식 · 마디의 줄로 편다. data-* 를 읽는 곳에는 거기에 찍히는 글을 넣는다. */
  #newParts(node, used) {
    const read = readOf(node);
    if (read) {
      const attribute = this.#attribute(read);
      used.push(attribute);
      return attribute.parts;
    }
    if (node.type === 'Literal' && typeof node.value === 'string') return [node.value];
    if (node.type === 'TemplateLiteral') return node.quasis.flatMap((one, i) => [cooked(one), ...(node.expressions[i] ? this.#newParts(node.expressions[i], used) : [])]);
    if (node.type === 'BinaryExpression' && node.operator === '+') return [...this.#newParts(node.left, used), ...this.#newParts(node.right, used)];
    return [{ node }];
  }

  /** 따옴표나 글자 틀 안에 찍히던 값. 글자 틀에 끼운 식은 `compare` 로 견준다. */
  text(old, now, compare) {
    const oldParts = joined(old.type === 'Literal' ? this.screen.partsOf(old.value)
      : old.quasis.flatMap((one, i) => [...this.screen.partsOf(cooked(one)), ...(old.expressions[i] ? [{ node: old.expressions[i] }] : [])]));
    const used = [];
    const newParts = joined(this.#newParts(now, used));
    if (!used.length) throw new Unpaired('Jinja 값과 짝지을 data-* 읽기가 새 코드에 없다');
    const hidden = (parts) => parts.map((one) => (one.node ? '\0' : one));
    this.#checkParts(hidden(oldParts), hidden(newParts), used.map((one) => one.place).join(', '));
    oldParts.forEach((one, i) => {
      if (one.node) compare(one.node, newParts[i].node);
      else if (one.value) this.#pair(one, used.find((data) => data.parts.some((part) => part.value === one.value)));
    });
  }

  /** 짝이 맞으면 null, 아니면 까닭. */
  check(old, now, compare) {
    try {
      if (isBare(old)) this.bare(old.name, now);
      else this.text(old, now, compare);
      return null;
    } catch (error) {
      if (!(error instanceof Unpaired)) throw error;
      return error.message;
    }
  }
}
