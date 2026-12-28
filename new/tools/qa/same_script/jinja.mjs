/** 템플릿 글에서 Jinja 자리와 data-* 를 찾고, 적는 법만 다른 식을 한 꼴로 맞춘다. */

const MARK = /\{#[\s\S]*?#\}|\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}/g;
const WORD = /'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|[\p{L}\p{N}_]+|[=!<>]=|\/\/|\*\*|\S/gsu;
const HIDDEN = /\{#[\s\S]*?#\}|<!--[\s\S]*?-->|(<script\b(?:"[^"]*"|'[^']*'|\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}|[^>"'])*>)([\s\S]*?)<\/script\s*>/gi;
const DATA = /(?<=[\s}])(data-[\w-]+)\s*=\s*(?:"((?:\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}|[^"])*)"|'((?:\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}|[^'])*)')/g;
const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', '#34': '"', '#39': "'" };
const BLOCKS = new Set(['if', 'for', 'macro', 'call', 'filter', 'block', 'with', 'raw', 'autoescape']);

/** 짝 없이 홀로 서는 태그. */
const LONELY = new Set(['include', 'set', 'import', 'from', 'do', 'extends']);

const blank = (text) => text.replace(/[^\n]/g, ' ');

/** 글에 든 Jinja 자리들. `kind` 는 value · tag · comment 가운데 하나다. */
export function marksIn(text) {
  return [...text.matchAll(MARK)].map((found) => {
    const [all] = found;
    const kind = { '{{': 'value', '{%': 'tag', '{#': 'comment' }[all.slice(0, 2)];
    return { kind, all, start: found.index, end: found.index + all.length };
  });
}

/** 태그의 첫 낱말(`{%- if x %}` 의 if). */
export const wordOf = ({ all }) => /^\{%[-+]?\s*(\w+)/.exec(all)?.[1] ?? '';

/** 짝이 맞는 Jinja 덩이들. `{% set x = 1 %}` 처럼 홀로 서는 태그는 저만의 자리를 갖는다. */
export function blocksIn(marks) {
  const open = [];
  const done = [];
  for (const mark of marks.filter((one) => one.kind === 'tag')) {
    const word = wordOf(mark);
    if (word.startsWith('end')) {
      const first = open.pop();
      if (first) done.push({ word: first.word, all: first.all, start: first.start, end: mark.end });
    } else if (BLOCKS.has(word) || (word === 'set' && !mark.all.includes('='))) open.push({ word, ...mark });
    else if (LONELY.has(word)) done.push({ word, all: mark.all, start: mark.start, end: mark.end });
  }
  return [...done, ...open.map(({ word, all, start }) => ({ word, all, start, end: Infinity }))];
}

const plainWord = (word) => (/^"[^'"\\]*"$/.test(word) ? `'${word.slice(1, -1)}'` : word);

/** 식을 통째로 감싼 괄호를 벗긴다. */
function unwrap(words) {
  let depth = 0;
  const closes = words.findIndex((word) => {
    depth += Number(word === '(') - Number(word === ')');
    return depth === 0;
  });
  return words[0] === '(' && closes === words.length - 1 ? unwrap(words.slice(1, -1)) : words;
}

/** 빈칸 · 따옴표 · 겉괄호 차이를 없앤 식. */
export const plainExpression = (text) => unwrap((text.match(WORD) ?? []).map(plainWord)).join(' ');

/** `{{ … }}` 의 식. `{{-` 처럼 둘레 빈칸을 지우는 표시는 `trims` 로 알린다. */
export function valueOf({ all }) {
  const inner = all.slice(2, -2);
  const trims = /^[-+]|[-+]$/.test(inner);
  const expression = plainExpression(inner.replace(/^[-+]/, '').replace(/[-+]$/, ''));
  return { value: expression.replace(/( \| tojson) \| safe$/, '$1'), trims };
}

/** 템플릿이 `{% set %}` · `{% for %}` · 매크로 인자로 정한 이름들. */
export function namesIn(marks) {
  const heads = marks.filter((one) => one.kind === 'tag').map(({ all }) => /^\{%[-+]?\s*(?:set\s+([^=]+)|for\s+(.+?)\s+in\s|macro\s+\w+\s*\(([^)]*)|with\s+([^=]+)|(?:from|import)\s+(.*))/.exec(all));
  return new Set(heads.filter(Boolean).flatMap((found) => found.slice(1).find(Boolean)?.match(/[\p{L}_][\p{L}\p{N}_]*/gu) ?? []));
}

const decode = (text) => text.replace(/&(amp|lt|gt|quot|#34|#39);/g, (_, name) => ENTITIES[name]);

/** 이웃한 글자를 합치고 빈 글자를 뺀다. */
export function joined(parts) {
  const list = [];
  for (const part of parts) {
    if (typeof part === 'string' && typeof list.at(-1) === 'string') list[list.length - 1] += part;
    else if (part !== '') list.push(part);
  }
  return list;
}

/** 속성 값을 글자와 식의 줄로 나눈다. 조건이 들어 있으면 null. */
function partsOf(text) {
  const parts = [];
  let at = 0;
  for (const mark of marksIn(text)) {
    parts.push(decode(text.slice(at, mark.start)));
    if (mark.kind === 'tag') return null;
    if (mark.kind === 'value') parts.push(valueOf(mark));
    at = mark.end;
  }
  return joined([...parts, decode(text.slice(at))]);
}

/** 요소를 여는 태그 안에서 `{% if %}` 로 감싼 속성인가. */
function isOptional(text, at) {
  const inside = text.slice(text.lastIndexOf('<', at), at);
  return (inside.match(/\{%[-+]?\s*if\b/g) ?? []).length > (inside.match(/\{%[-+]?\s*endif\b/g) ?? []).length;
}

/** 템플릿의 data-* 들. 주석과 스크립트 속은 보지 않는다. */
export function dataIn(path, text) {
  const shown = text.replace(HIDDEN, (all, tag) => (tag ? tag + blank(all.slice(tag.length)) : blank(all)));
  return [...shown.matchAll(DATA)].map((found) => ({
    name: found[1].toLowerCase(),
    path,
    line: shown.slice(0, found.index).split('\n').length,
    parts: partsOf(found[2] ?? found[3]),
    isDouble: found[2] !== undefined,
    isOptional: isOptional(shown, found.index),
  }));
}

/** 템플릿 안의 스크립트 덩이들. 다른 파일을 싣는 태그와 JSON 덩이, 주석에 든 것은 세지 않는다. */
export function scriptsIn(text) {
  return [...text.matchAll(HIDDEN)].filter(([, tag, body]) => {
    if (!tag || /\ssrc\s*=/i.test(tag) || !body.trim()) return false;
    const type = /\stype\s*=\s*["']?([^"'\s>]*)/i.exec(tag)?.[1] ?? '';
    return !type || /^(?:module|(?:text|application)\/(?:x-)?(?:java|ecma)script)$/i.test(type);
  }).map((found) => {
    const start = found.index + found[1].length;
    return { start, end: start + found[2].length, isModule: /\stype\s*=\s*["']?module\b/i.test(found[1]) };
  });
}
