/**
 * 템플릿 안에 든 스크립트 덩이를 읽는다. 덩이 밖은 빈칸으로, Jinja 값은 이름 하나로 가려 문법 나무를 만든다.
 * 글자 수를 그대로 두므로 자리와 줄 번호는 템플릿의 것과 같다.
 */
import { blocksIn, dataIn, joined, marksIn, namesIn, scriptsIn, valueOf } from './jinja.mjs';
import { BrokenSource, lineAt, parseOld, walk } from './tree.mjs';

/** 가린 이름의 처음과 끝 글자. 저장소의 스크립트에는 없는 글자다. */
const SIGN = 'ǂ';
const COVER = /ǂ[0-9a-z]+_*ǂ/g;
const TEMPLATE = /^(.+\.html?)(?:#(\d+))?$/;

const blank = (text) => text.replace(/[^\n]/g, ' ');

/** 표에 적은 옛 파일이 템플릿이면 { file, number }, 아니면 null. */
export function templateOf(path) {
  const [, file, number] = TEMPLATE.exec(path) ?? [];
  return file ? { file, number: Number(number ?? 0) } : null;
}

function pickScript(path, text) {
  const { number } = templateOf(path);
  const scripts = scriptsIn(text);
  if (scripts[number - 1]) return scripts[number - 1];
  const places = scripts.map((one, i) => `#${i + 1} 은 ${lineAt(text, one.start)}줄`).join(', ');
  throw new BrokenSource(`${path}: 템플릿은 몇 번째 <script> 인지 "#번호" 로 적는다. ${places || '이 템플릿에는 글이 든 <script> 가 없다'}`);
}

/** Jinja 자리를 가린 글. 값마다 가린 이름을 `values` 에 적는다. */
function cover(text, script, marks, values) {
  let at = script.start;
  let result = blank(text.slice(0, at));
  for (const mark of marks) {
    result += text.slice(at, mark.start);
    if (mark.kind === 'value') {
      const name = `${`${SIGN}${values.size.toString(36)}`.padEnd(mark.all.length - 1, '_')}${SIGN}`;
      values.set(name, { ...valueOf(mark), all: mark.all });
      result += name;
    } else result += blank(mark.all);
    at = mark.end;
  }
  return result + text.slice(at, script.end) + blank(text.slice(script.end));
}

/** 옛 덩이가 받던 Jinja 값과, 새 화면이 내놓는 data-* 를 함께 안다. */
export class Screen {
  /** `pages` 는 [경로, 글] 로 된 새 템플릿들이다. */
  constructor({ values, blocks, around, marks, given }, pages) {
    Object.assign(this, { values, blocks, around, marks, given });
    this.data = pages.flatMap(([path, text]) => dataIn(path, text));
  }

  /** 가린 이름이 들었으면 글자와 식의 줄로 나눈다. 없으면 글자 하나다. */
  partsOf(text) {
    const parts = [];
    let at = 0;
    for (const found of text.matchAll(COVER)) {
      parts.push(text.slice(at, found.index), this.values.get(found[0]));
      at = found.index + found[0].length;
    }
    return joined([...parts, text.slice(at)]);
  }

  /** 이 식이 쓰는, 옛 템플릿이 스스로 정한 이름들. 새 템플릿의 같은 식이 다른 값일 수 있다. */
  givenIn({ value }) {
    const words = value.replace(/'[^']*'/g, '').match(/[\p{L}_][\p{L}\p{N}_]*/gu) ?? [];
    return [...new Set(words)].filter((word) => this.given.has(word));
  }

  /** 이 마디를 감싸거나 이 마디 안에 든 Jinja 조건 · 반복 · include. */
  blocksAt({ start, end }) {
    return this.blocks.filter((one) => one.start < end && one.end > start);
  }
}

export const isCovered = (text) => typeof text === 'string' && text.includes(SIGN);

/** 글자 안에 든 Jinja 주석이나 태그. 빈칸으로 가렸으니 그 글자는 믿을 수 없다. */
function hiddenInText(program, marks) {
  const found = [];
  walk(program, (node) => {
    if (node.type !== 'TemplateElement' && typeof node.value !== 'string') return;
    found.push(...marks.filter((one) => one.kind !== 'value' && one.start >= node.start && one.end <= node.end));
  });
  return found;
}

function explain(error, path, blocks) {
  if (!(error instanceof BrokenSource) || !blocks.length) return error;
  return new BrokenSource(`${error.message}. Jinja 조건이나 include 를 빼고 읽어서 그럴 수 있다: ${blocks[0].all}`);
}

/** 템플릿의 스크립트 덩이 하나를 옛 파일처럼 읽는다. */
export function parseScript(path, text, pages) {
  const script = pickScript(path, text);
  const marks = marksIn(text);
  const inside = marks.filter((one) => one.start >= script.start && one.end <= script.end);
  const blocks = blocksIn(inside);
  const around = blocksIn(marks).filter((one) => ['if', 'for', 'macro'].includes(one.word) && one.start < script.start && one.end > script.end);
  const values = new Map();
  const covered = cover(text, script, inside, values);
  try {
    const file = parseOld(path, covered, script.isModule);
    blocks.push(...hiddenInText(file.program, inside));
    const lines = text.slice(script.start, script.end).trim().split('\n').length;
    return Object.assign(file, { text, covered, lines, screen: new Screen({ values, blocks, around, marks: inside.filter((one) => one.kind !== 'value'), given: namesIn(marks) }, pages) });
  } catch (error) {
    throw explain(error, path, blocks);
  }
}

/** 사람이 볼 것: 덩이를 감싼 조건, 덩이 안의 조건, 새 화면에서 읽는 값. */
export function screenLines(file) {
  const { screen, path, text } = file;
  if (!screen) return [];
  const show = (one) => `${path}:${lineAt(text, one.start)} ${one.all.replace(/\s+/g, ' ')}`;
  return [
    ...screen.around.map((one) => `${show(one)} 안에 있던 스크립트다. 새 화면에서도 그럴 때만 도는지 본다`),
    ...screen.blocks.map((one) => `${show(one)}. ${one.word === 'include' ? '여기에 끼워 넣던 코드는 견주지 않았다' : '이 안의 코드는 같다고 하지 않는다'}`),
  ];
}
