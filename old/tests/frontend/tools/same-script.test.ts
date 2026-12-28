// @vitest-environment node
/** 옮긴 화면 스크립트가 옛것과 같은지 맞춰 보는 도구가, 틀리게 옮긴 것을 '같음'이라 하지 않는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { writeReport } from '../../../tools/qa/same_script/report.mjs';
import { compareAll } from '../../../tools/qa/same_script/run.mjs';
import { WrongTable, readMoves } from '../../../tools/qa/same_script/table.mjs';

const OLD = `
(function () {
  'use strict';
  var loaded = false;
  function text(value, fallback) { return value === null ? fallback || '-' : String(value); }
  function draw(box, rows) {
    if (!rows.length) return;
    rows.forEach(function (row) { box.append(text(row.name, 'x')); });
  }
  async function load(url, limit = 20) {
    const answer = await fetch(url + '?limit=' + limit);
    loaded = true;
    return answer.json();
  }
})();
`;
const NEW = `
/** 읽었는가. */
let loaded = false;
export function text(value: string | null, fallback: string): string { return value === null ? fallback || "-" : String(value); }
export function draw(box: HTMLElement, rows: { name: string }[]): void {
  if (!rows.length) { return; }
  rows.forEach(function (row) { box.append(text(row.name, "x")); });
}
export async function load(url: string, limit: number = 20): Promise<unknown> {
  const answer = await fetch(url + "?limit=" + limit);
  loaded = true;
  return answer!.json() as unknown;
}
`;
const NAMES = ['old.js:loaded', 'old.js:text', 'old.js:draw', 'old.js:load'];

type Files = Record<string, string>;

/** 표대로 견준 보고 글. 파일은 디스크에 쓰지 않는다. */
async function report(files: Files, moves: unknown): Promise<string> {
  const read = (path: string): string => {
    const text = files[path];
    if (text === undefined) throw new WrongTable(`${path} 가 없다`);
    return text;
  };
  return writeReport(await compareAll(readMoves({ moves }, 'moves.json'), { old: read, now: read }), true);
}

const compare = (old: string, now: string, from: string[], others: Files = {}): Promise<string> =>
  report({ 'old.js': old, 'new.ts': now, ...others }, { 'new.ts': { from } });

/** 보고에서 그 함수에 내린 판정. */
function verdict(text: string, name: string): string {
  const line = text.split('\n').find((one) => new RegExp(`old\\.js:\\d+ ${name.replace(/\./g, '\\.')} →`).test(one));
  return /^ {2}\[(.+?)\]/.exec(line ?? '')?.[1] ?? `${name} 의 판정이 없다:\n${text}`;
}

/** 함수 하나의 몸통만 바꿔 견준다. */
const verdictOfBody = async (old: string, now: string): Promise<string> =>
  verdict(await compare(`function f(a, b) { ${old} }`, `export function f(a: any, b: any) { ${now} }`, ['old.js:f']), 'f');

test('타입만 단 코드는 같다', async () => {
  const text = await compare(OLD, NEW, NAMES);
  expect(['text', 'draw', 'load', 'loaded'].map((name) => verdict(text, name))).toEqual(['같음', '같음', '같음', '선언만 다름']);
  expect(text).toContain('함수 3개 10줄: 같음 3개 10줄');
});

it.each([
  ['text', 'value === null', 'value == null'],
  ['text', '"-"', '"–"'],
  ['text', 'fallback ||', 'fallback ??'],
  ['text', 'return value', 'value'],
  ['load', 'limit: number = 20', 'limit: number = 30'],
  ['load', 'limit: number = 20', 'limit: number'],
  ['load', 'await fetch', 'fetch'],
  ['load', 'return answer!', 'answer!'],
  ['load', 'loaded = true;', ''],
  ['load', 'url + "?limit="', '"?limit=" + url'],
  ['draw', '!rows.length', 'rows.length'],
  ['draw', 'box.append(text(', 'box.append(draw('],
  ['draw', 'box.append(', 'box.prepend('],
  ['draw', 'function (row)', 'async function (row)'],
  ['draw', 'rows.forEach', 'rows?.forEach'],
])('한 군데만 틀려도 다르다: %s 의 %s → %s', async (name, right, wrong) => {
  expect(NEW).toContain(right);
  expect(verdict(await compare(OLD, NEW.replace(right, () => wrong), NAMES), name)).toBe('다름');
});

it.each([
  ['if (a) return b; else return 1;', 'if (a) { return b; } else { return 1; }'],
  ["return { 'x-y': a, 'b': b, c: a['name'] };", 'return { "x-y": a, b, c: a.name };'],
  ['var c = 1, d = 2; return c + d;', 'var c = 1; var d = 2; return c + d;'],
  ['return a.map(x => x.id);', 'return a.map((x: any) => { return x.id; });'],
  ['return (a && b) || `${a}\\n`;', 'return a && b || `${a}\\n`;'],
  ['return a && (b && !a) && (b || (a || 1));', 'return a && b && !a && (b || a || 1);'],
])('적는 법만 다르면 같다: %s', async (old, now) => {
  expect(await verdictOfBody(old, now)).toBe('같음');
});

it.each([
  ['return a?.b.c;', 'return (a?.b)!.c;'],
  ['return a.map(function (x) { return this; });', 'return a.map((x: any) => { return this; });'],
  ['return a - (b - 1);', 'return a - b - 1;'],
  ['return a || (b && 1);', 'return (a || b) && 1;'],
  ['return a || (b || 1);', 'return b || a || 1;'],
  ['return window.none;', 'return none;'],
  ['return /x/g.test(a);', 'return /x/gi.test(a);'],
  ['return `${a} `;', 'return `${a}`;'],
  ['if (a) return b; return 1;', 'if (a) { return b; return 1; }'],
  ['return function () { var a = 1; return a; };', 'return function () { var c = 1; return a; };'],
  ['return new Map(a);', 'return new Set(a);'],
  ['return parseInt(a, 10);', 'return parseFloat(a, 10);'],
  ['return eval(a);', 'return eval(a);'],
])('뜻이 다르면 다르다: %s', async (old, now) => {
  expect(await verdictOfBody(old, now)).toBe('다름');
});

it.each([
  ['var c = a; c += 1; return c;', 'let c = a; c += 1; return c;'],
  ['for (var i = 0; i < a; i++) b(i); for (var i = 9; i; i--) b(i);', 'for (let i = 0; i < a; i++) b(i); for (let i = 9; i; i--) b(i);'],
  ['var c = a; function g() { return c; } return g();', 'const c = a; function g() { return c; } return g();'],
  ['function g() { return c; } var c = a; return g();', 'function g() { return c; } const c = a; return g();'],
  ['for (var k in a) { var v = a[k]; b(v); }', 'for (const k in a) { const v = a[k]; b(v); }'],
])('달라질 것이 없으면 var 를 let · const 로 바꿔도 된다: %s', async (old, now) => {
  expect(await verdictOfBody(old, now)).toBe('선언만 다름');
});

it.each([
  ['for (var i = 0; i < 3; i++) setTimeout(function () { b(i); });', 'for (let i = 0; i < 3; i++) setTimeout(function () { b(i); });'],
  ['for (var k in a) { var v = a[k]; b(function () { return v; }); }', 'for (var k in a) { const v = a[k]; b(function () { return v; }); }'],
  ['while (b()) { var c; if (a) c = 1; b(c); }', 'while (b()) { let c; if (a) c = 1; b(c); }'],
  ['if (a) { var c = 1; } return c;', 'if (a) { let c = 1; } return c;'],
  ['b(c); var c = 1; return c;', 'b(c); let c = 1; return c;'],
  ['g(); var c = 1; function g() { b(c); }', 'g(); let c = 1; function g() { b(c); }'],
  ['h(); var c = 1; function g() { b(c); } function h() { g(); }', 'h(); let c = 1; function g() { b(c); } function h() { g(); }'],
  ['var c = 1; c = 2; return c;', 'const c = 1; c = 2; return c;'],
  ['switch (a) { case 1: var c = 1; break; default: b(c); }', 'switch (a) { case 1: let c = 1; break; default: b(c); }'],
  ['var c = 1; if (a) { var c = 2; } return c;', 'let c = 1; if (a) { let c = 2; } return c;'],
  ['let c = 1; return c;', 'var c = 1; return c;'],
])('let · const 로 바꾸면 달라지는 var 는 다르다: %s', async (old, now) => {
  expect(await verdictOfBody(old, now)).toBe('다름');
});

test('어떤 꼴로 적었든 함수를 찾는다', async () => {
  const old = `
    window.FomsBox = { open(id) { return id; }, close: function () { return 1; }, hide: () => 2 };
    (function () { var show = function (a) { return a; }; const move = (a) => a + 1; })();
    document.addEventListener('click', function (event) {
      event.preventDefault();
    });`;
  const now = `
    export function open(id: number) { return id; }
    export const shut = (): number => 1;
    export const hide = () => 2;
    export function show(a: string) { return a; }
    export const move = (a: number) => a + 1;
    export function onClick(event: Event) { event.preventDefault(); }`;
  const names = ['FomsBox.open', 'FomsBox.close as shut', 'hide', 'show', 'move', '@4 as onClick'];
  const text = await compare(old, now, names.map((name) => `old.js:${name}`));
  for (const name of ['window.FomsBox.open', 'window.FomsBox.close', 'show', '@4']) expect(verdict(text, name)).toBe('선언만 다름');
  for (const name of ['window.FomsBox.hide', 'move']) expect(verdict(text, name)).toBe('같음');
});

describe('부르는 이름', () => {
  test('이름을 바꿔 부른 것은 짝으로 보인다', async () => {
    const old = 'function esc(a) { return a; }\nfunction row(a) { return esc(a) + window.FomsMoney.won(a); }';
    const now = `import { won } from './money';
      export function html(a: string) { return a; }
      export function row(a: string) { return html(a) + won(a); }`;
    const text = await compare(old, now, ['old.js:esc as html', 'old.js:row'], { 'money.ts': 'export const won = (a: string) => a;' });
    expect(verdict(text, 'row')).toBe('부르는 이름만 다름');
    expect(text).toContain('esc → html (같은 것이 맞다)');
    expect(text).toContain('FomsMoney.won → won (money) (같은 일을 하는지 직접 본다)');
  });

  it.each([
    ['두 이름이 하나로', 'return html(html(a));'],
    ['전역 이름으로', 'return status(name(a));'],
    ['부르지 않는 자리', 'return esc(name);'],
  ])('증명되지 않는 이름 바꿈은 다르다: %s', async (_, body) => {
    const old = '(function () { function status(a) { return a; } function name(a) { return a; } function row(a) { return status(name(a)); } })();';
    const now = `import { html, esc } from './text';\nexport function row(a: string) { ${body} }`;
    const text = await compare(old, now, ['old.js:row'], { 'text.ts': 'export const html = (a: any) => a; export const esc = html;' });
    expect(verdict(text, 'row')).toBe('다름');
  });

  it.each([['won', '부르는 이름만 다름'], ['pay', '다름']])('부르지 않고 넘긴 함수도 표로 따진다: %s', async (passed, expected) => {
    const old = 'var M = {}; M.won = function (a) { return a; }; M.pay = function (a) { return -a; }; function row(a) { return a.map(M.won); }';
    const now = `export function won(a: number) { return a; }
      export function pay(a: number) { return -a; }
      export function row(a: number[]) { return a.map(${passed}); }`;
    const text = await compare(old, now, ['old.js:M.won', 'old.js:M.pay', 'old.js:row']);
    expect(verdict(text, 'row')).toBe(expected);
  });

  test('같은 낱말은 같은 것을 가리켜야 한다', async () => {
    const old = 'var limit = 3; function text(a) { return a; } function row(a) { return text(a) + limit; }';
    const now = "import { text } from './other';\nconst limit = 3;\nexport function row(a: string) { return text(a) + limit; }";
    const others = { 'other.ts': 'export function text(a: string) { return a + a; }' };
    expect(verdict(await compare(old, now, ['old.js:row'], others), 'row')).toBe('다름');
    const withLimit = await compare(old, now, ['old.js:row', 'old.js:limit'], others);
    expect(verdict(withLimit, 'row')).toBe('부르는 이름만 다름');
    expect(withLimit).toContain('text → text (other) (같은 일을 하는지 직접 본다)');
  });

  test('옮긴 것 말고 다른 것을 부르면 다르다', async () => {
    const old = 'function text(a) { return a; } function row(a) { return text(a); }';
    const now = `import { text as other } from './other';
      export function text(a: string) { return a; }
      export function row(a: string) { return other(a); }`;
    const others = { 'other.ts': 'export function text(a: string) { return a; }' };
    expect(verdict(await compare(old, now, ['old.js:text', 'old.js:row'], others), 'row')).toBe('다름');
  });

  test('두 파일로 나눠도 import 를 따라간다', async () => {
    const files = {
      'old.js': 'function text(a) { return a; } function row(a) { return text(a); }',
      'text.ts': 'function text(a: string) { return a; }\nexport { text };',
      'row.ts': "import { text } from './text';\nexport function row(a: string) { return text(a); }",
    };
    const text = await report(files, { 'text.ts': { from: ['old.js:text'] }, 'row.ts': { from: ['old.js:row'] }, 'rows.py': { from: ['old.py:row'] } });
    expect(['text', 'row'].map((name) => verdict(text, name))).toEqual(['같음', '같음']);
  });
});

describe('빠진 것과 볼 것', () => {
  test('없어진 것과 새로 생긴 것을 알린다', async () => {
    const now = `${NEW.replace('function draw', 'function paint')}export function extra() {}`;
    const text = await compare(OLD, now, ['old.js:draw', 'old.js:text', 'old.js:loaded']);
    expect(text).toContain('[없어짐] old.js:draw → new.ts 에 draw 이 없다');
    expect(text).toContain('[표에 없음] old.js:10 load');
    expect(text).toMatch(/\[새것\] new\.ts:\d+ extra/);
    expect(text).toMatch(/\[새것\] new\.ts:5 paint/);
  });

  test('객체의 일부만 옮기면 나머지를 알린다', async () => {
    const text = await compare('var X = { a() { return 1; }, b() { return 2; } };', 'export function a() { return 1; }', ['old.js:X.a']);
    expect(text).toContain('[표에 없음] old.js:1 X 의 나머지 줄');
    expect(text).toContain('[표에 없음] old.js:1 X.b');
  });

  it.each([
    'old.js:3 [이벤트]', 'new.ts:2 [이벤트]', 'tap (옛 tap) 이 this', 'old.js: FomsTap, tap', '엄격 모드가 아니었다',
  ])('증명하지 못하는 것은 눈으로 보라고 적는다: %s', async (line) => {
    const old = "function tap() { return this.id; }\nwindow.FomsTap = tap;\ndocument.addEventListener('click', tap);";
    const now = "export function tap(this: Element) { return this.id; }\ndocument.addEventListener('click', tap);";
    const text = await compare(old, now, ['old.js:tap']);
    expect(text.split('눈으로 볼 것')[1]).toContain(line);
  });
});

it.each(['count = a;', 'if (a) { function g() {} } g();'])('모듈에서 달라지는 느슨한 코드는 다르다: %s', async (body) => {
  expect(await verdictOfBody(body, body)).toBe('다름');
});

it.each([
  [undefined, '"moves" 가 없다'],
  [{}, '옮길 스크립트가 없다'],
  [{ 'new.ts': { from: ['old.js'] } }, '읽을 수 없다'],
  [{ 'new.ts': { from: ['old.js:nothing'] } }, 'nothing 이 없다'],
  [{ 'new.ts': { from: ['none.js:text'] } }, 'none.js 가 없다'],
  [{ 'new.ts': { from: ['old.js:text', 'old.js:text'] } }, '두 번 있다'],
  [{ 'new.ts': { from: ['twice.js:init'] } }, '2개다'],
  [{ 'broken.ts': { from: ['old.js:text'] } }, '읽지 못했다'],
])('틀린 표는 까닭을 대고 멈춘다: %j', async (moves, message) => {
  const twice = 'function a() { function init() {} } function b() { function init() {} }';
  const files = { 'old.js': OLD, 'new.ts': NEW, 'twice.js': twice, 'broken.ts': 'function (' };
  const failed = report(files, moves);
  await expect(failed).rejects.toBeInstanceOf(WrongTable);
  await expect(failed).rejects.toThrow(message);
});
