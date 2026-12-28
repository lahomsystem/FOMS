// @vitest-environment node
/** 화면 스크립트를 글자 그대로 옮기는 도구가, 옛 글을 살리고 뜻이 달라질 것은 바꾸지 않는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { Plan, compareTexts } from '../../../tools/qa/move_script/plan.mjs';
import { writeReport } from '../../../tools/qa/move_script/report.mjs';
import { errorLines, readErrors } from '../../../tools/qa/move_script/types.mjs';
import { WrongTable, readMoves, readOldFiles } from '../../../tools/qa/same_script/table.mjs';
import { Folder } from '../support/command';

interface Moved { files: Record<string, string>; report: string }

/** 옛 파일들을 표대로 옮긴 글과 보고. 디스크에는 쓰지 않는다. */
async function moveAll(old: Record<string, string>, moves: Record<string, string[]>, abouts = {}): Promise<Moved> {
  const table = Object.fromEntries(Object.entries(moves).map(([target, from]) => [target, { from }]));
  const read = (path: string): string => old[path] ?? '';
  const entries = readMoves({ moves: table }, 'moves.json');
  const plan = new Plan(entries, await readOldFiles(entries, read), abouts);
  const texts = await plan.finish();
  return { files: Object.fromEntries(texts), report: writeReport(plan, await compareTexts(entries, read, texts), null) };
}

/** 옛 파일 하나에서 새 파일 하나로 옮긴 글. */
async function move(old: string, ...names: string[]): Promise<string> {
  const { files } = await moveAll({ 'old.js': old }, { 'new.ts': names.map((name) => `old.js:${name}`) });
  return files['new.ts'] ?? '';
}

const OLD = `(function () {
    'use strict';

    // 한 번에 보여 줄 수.
    var LIMIT = 3;
    var shown = 0; // 지금까지 보인 수

    /**
     * 목록을 그린다.
     */
    function draw(box, rows) {
        var html = \`
  <b>\${rows.length}</b>
        \`;
        box.innerHTML = html;
        shown += LIMIT;
    }

    // 떨어진 주석

    function clear(box) { draw(box, []); }
})();
`;

test('주석과 줄을 그대로 두고 들여쓰기만 벗긴다', async () => {
  expect(await move(OLD, 'clear', 'draw', 'shown', 'LIMIT')).toBe(`// 한 번에 보여 줄 수.
const LIMIT = 3;
let shown = 0; // 지금까지 보인 수

/**
 * 목록을 그린다.
 */
function draw(box, rows) {
    const html = \`
  <b>\${rows.length}</b>
        \`;
    box.innerHTML = html;
    shown += LIMIT;
}

function clear(box) { draw(box, []); }
`);
});

test('다른 새 파일이 쓰는 것에만 export 를 붙이고 import 를 만든다', async () => {
  const { files, report } = await moveAll(
    { 'old.js': OLD }, { 'a/list.ts': ['old.js:draw', 'old.js:LIMIT', 'old.js:shown'], 'b/clear.ts': ['old.js:clear'] }, { 'b/clear.ts': '목록 비우기.' },
  );
  expect(files['b/clear.ts']).toBe("/** 목록 비우기. */\nimport { draw } from '../a/list';\n\nfunction clear(box) { draw(box, []); }\n");
  expect(files['a/list.ts']).toContain('\nexport function draw(box, rows)');
  expect(files['a/list.ts']).toContain('\nconst LIMIT = 3;\nlet shown = 0;');
  expect(report).toContain('함수 2개 8줄: 같음 1개 1줄 · 선언만 다름 1개 7줄');
});

it.each([
  ['var X = { open(id) { return id; } };', 'X.open', 'function open(id) { return id; }\n'],
  ['var X = { async open(id) { return id; } };', 'X.open as show', 'async function show(id) { return id; }\n'],
  ['X.open = function (id) { return id; };', 'X.open', 'function open(id) { return id; }\n'],
  ['var X = { open: (id) => id, };', 'X.open', 'const open = (id) => id;\n'],
  ['var open = function (id) { return id; };', 'open as show', 'const show = function (id) { return id; };\n'],
  ['box.addEventListener("click", async function (e) {\n  var a = e.stop();\n});', '@1 as onClick', 'async function onClick(e) {\n  const a = e.stop();\n}\n'],
  ['var a = 1,\n  b = 2;', 'b', 'const b = 2;\n'],
  ['var a = 1, b;', 'b', 'let b;\n'],
  ['var a = 1\nfunction b() { return a }', 'a', 'const a = 1;\n'],
])('어떤 꼴이든 홀로 선 코드로 뗀다: %s', async (old, name, expected) => {
  expect(await move(old, name)).toBe(expected);
});

it.each([
  ['var X = {}; X.esc = function (a) { return a; }; function row(a) { return X.esc(a) + X.other; }', ['X.esc'], 'return esc(a) + X.other;'],
  ['function esc(a) { return a; } function row(a) { return { esc, b: a.map(esc) }; }', ['esc as html'], 'return { esc: html, b: a.map(html) };'],
  ['function esc(a) { return a; } function row(esc) { return esc.esc(1); }', ['esc as html'], 'return esc.esc(1);'],
])('바뀐 이름을 부르는 곳도 고친다: %s', async (old, names, expected) => {
  expect(await move(old, ...names, 'row')).toContain(expected);
});

describe('var 는 뜻이 같을 때만 바꾼다', () => {
  const body = (text: string): string => `function f(a, b) {\n  ${text}\n}`;

  it.each([
    ['for (var i = 0; i < a; i++) b(i);', 'for (let i = 0; i < a; i++) b(i);'],
    ['for (var k in a) b(k);', 'for (const k in a) b(k);'],
    ['var c = 1, d = 2; d += c; return d;', 'let c = 1, d = 2; d += c; return d;'],
    ['b(c); var c = 1; var d = 2; return c + d;', 'b(c); var c = 1; const d = 2; return c + d;'],
    ['for (var i = 0; i < 3; i++) a(function () { b(i); });', 'for (var i = 0; i < 3; i++) a(function () { b(i); });'],
    ['if (a) { var c = 1; } else { var c = 2; } return c;', 'if (a) { var c = 1; } else { var c = 2; } return c;'],
    ['b("var x = 1"); /* var y */', 'b("var x = 1"); /* var y */'],
  ])('%s', async (old, now) => {
    expect(await move(body(old), 'f')).toBe(`${body(now)}\n`);
  });

  test('남긴 까닭을 적는다', async () => {
    const { report } = await moveAll({ 'old.js': body('b(c); var c = 1;') }, { 'new.ts': ['old.js:f'] });
    expect(report).toContain('new.ts f 의 c (옛 old.js:2): 선언보다 먼저 쓰일 수 있다');
  });
});

describe('사람이 손볼 것을 알린다', () => {
  const old = `var count = 0;
    var S = {};
    S.box = function () { return 1; };
    function add() { count += 1; other(); }
    function make() { var box = S.box(); return box; }
    function deep(a) { if (a) { for (;;) { while (a) { if (a.b) { break; } } } } }
    function chain(a) { if (a) add(); else if (a.b) add(); else if (a.c) add(); else if (a.d) add(); }
    function other() {}
    document.addEventListener('click', add);`;
  const moves = { 'a.ts': ['old.js:count', 'old.js:S.box'], 'b.ts': ['old.js:add', 'old.js:make', 'old.js:deep', 'old.js:chain'] };

  it.each([
    ['표에 없어 옮기지 않은 것', 'old.js:8 other'],
    ['표에 없는데 옮긴 코드가 쓰는 이름', 'old.js:4 other (add 이 쓴다)'],
    ['이름이 겹치는 것', 'old.js make: 안에 box 이라는 이름이 따로 있어'],
    ['다른 파일로 갈라져', 'count: b.ts 의 add 이 값을 넣는다'],
    ['읽자마자 돌던 줄', "old.js:9 [이벤트] document.addEventListener('click', add);"],
    ['손볼 함수', 'b.ts:7 deep | 1줄 갈래 5 깊이 4 | 같음 | 깊이 넘음'],
  ])('%s', async (title, line) => {
    const { report } = await moveAll({ 'old.js': old }, moves);
    const [, section = ''] = report.split(title);
    expect(section.split('\n\n')[0]).toContain(line);
    expect(report).not.toContain('chain |');
  });

  test('타입을 달 곳을 짧게 모은다', () => {
    const output = "a.ts(3,7): error TS7006: Parameter 'x' implicitly has an 'any' type.\n"
      + "a.ts(3,9): error TS7006: Parameter 'y' implicitly has an 'any' type.\nother.ts(1,1): error TS1: no\na.ts(5,1): error TS2531: Object is possibly 'null'.";
    expect(errorLines(readErrors(output, ['a.ts']))).toEqual(['a.ts:3 매개변수 x, y', "a.ts:5 Object is possibly 'null'."]);
  });
});

test('함께 옮길 수 없는 표는 까닭을 대고 멈춘다', async () => {
  await expect(move('function a() { function b() {} }', 'a', 'a.b')).rejects.toThrow('함께 옮기는 a 안에 있다');
  await expect(move(OLD, 'none')).rejects.toBeInstanceOf(WrongTable);
});

test('명령줄: 폴더를 만들어 쓰고, 이미 있는 파일은 --force 없이는 덮지 않는다', () => {
  const moves = JSON.stringify({ moves: { 'a/b/new.ts': { about: '목록.', from: ['old.js:draw', 'old.js:LIMIT', 'old.js:shown'] } } });
  const folder = new Folder({ 'old.js': OLD, 'moves.json': moves });
  const tool = 'tools/qa/move_script.mjs';
  const first = folder.node(tool, 'moves.json');
  expect([first.status, first.stderr]).toEqual([0, '']);
  expect(folder.read('a/b/new.ts')).toMatch(/^\/\*\* 목록\. \*\/\n\n\/\/ 한 번에 보여 줄 수\.\n/);
  folder.write('a/b/new.ts', '// 사람이 고친 글');
  expect(folder.node(tool, 'moves.json').stderr).toContain('이미 있는 파일이다: a/b/new.ts');
  expect(folder.read('a/b/new.ts')).toBe('// 사람이 고친 글');
  expect(folder.node(tool, 'moves.json', '--force').status).toBe(0);
  expect(folder.read('a/b/new.ts')).toContain('function draw');
  expect(folder.node(tool).stderr).toContain('쓰는 법');
});

test('명령줄: --dry 는 정말 쓸 때와 같은 것을 보여 주고 같은 값으로 끝나지만, 아무것도 쓰지 않는다', () => {
  const table = (from: string[]): string => JSON.stringify({ moves: { 'a/new.ts': { from } } });
  const folder = new Folder({ 'old.js': OLD, 'moves.json': table(['old.js:draw', 'old.js:LIMIT', 'old.js:shown']), 'wrong.json': table(['old.js:none']) });
  const run = (...words: string[]): ReturnType<Folder['node']> => folder.node('tools/qa/move_script.mjs', ...words);
  const findings = (text: string): string => text.slice(text.indexOf('표에 없어 옮기지 않은 것'));

  const preview = run('moves.json', '--dry');
  expect([preview.status, preview.stderr]).toEqual([0, '']);
  expect(preview.stdout).toContain('미리 보기');
  expect(preview.stdout).toContain('a/new.ts');
  expect(preview.stdout).toContain('old.js:21 clear');
  expect(folder.has('a')).toBe(false);

  const written = run('moves.json');
  expect(written.status).toBe(0);
  expect(findings(preview.stdout)).toBe(findings(written.stdout));

  folder.write('a/new.ts', '// 사람이 고친 글');
  const taken = run('moves.json', '--dry');
  expect([taken.status, findings(taken.stdout)]).toEqual([1, findings(written.stdout)]);
  expect(taken.stderr).toContain('이미 있는 파일이다: a/new.ts');
  expect(run('moves.json', '--dry', '--force').status).toBe(0);
  expect(folder.read('a/new.ts')).toBe('// 사람이 고친 글');

  const wrong = run('wrong.json', '--dry');
  expect([wrong.status, wrong.stderr]).toEqual([1, run('wrong.json').stderr]);
});
