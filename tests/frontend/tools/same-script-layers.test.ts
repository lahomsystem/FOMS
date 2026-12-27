// @vitest-environment node
/** 겹겹이 감싼 옛 파일을 풀어 옮겼을 때, 문서에 하나뿐인 값만 함수 밖의 변수로 인정하는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { writeReport } from '../../../tools/qa/same_script/report.mjs';
import { compareAll } from '../../../tools/qa/same_script/run.mjs';
import { readMoves } from '../../../tools/qa/same_script/table.mjs';

/** 표대로 견준 보고 글. */
async function compare(old: string, now: string, names: string[]): Promise<string> {
  const entries = readMoves({ moves: { 'new.ts': { from: names.map((name) => `old.js:${name}`) } } }, 'moves.json');
  return writeReport(await compareAll(entries, { old: () => old, now: () => now }), true);
}

/** 보고에서 그 이름에 내린 판정과 까닭. 이름 붙은 함수 안의 것은 앞에 그 함수 이름이 온다. */
function found(text: string, name: string): string {
  const [, part = `${name} 이 없다:\n${text}`] = text.split(new RegExp(`(\\[[^\\]]+\\] old\\.js:\\d+ (?:\\w+\\.)?${name.replace(/\./g, '\\.')} →[^[]*)`));
  return part;
}

/** `count` 와 그것을 쓰는 `next` 를 감싼 옛 파일. 새 파일은 언제나 둘 다 함수 밖에 있다. */
const layered = (before: string, after: string, inner = 'var count = 0; function next() { count += 1; return count; }'): string =>
  `(function () { 'use strict'; ${before} ${inner} ${after} })();`;
const FLAT = 'let count = 0;\nexport function next() { count += 1; return count; }';

describe('안쪽 겹의 변수', () => {
  it.each([
    ['바로 부른 함수', layered('(function () {', '})();')],
    ['call 로 부른 함수', layered('(function () {', '}).call(window);')],
    ['세 겹', layered('(function () { !function () {', '}(); })();')],
    ['뒤에서 그만두는 함수', layered('(function () {', 'if (window.off) return; window.next = next; })();')],
    ['앞에서 그만두지만 값이 늘 같은 변수', layered('(function () { if (window.off) return;', 'window.next = next; })();')],
    ['문서를 다 읽은 뒤에 도는 함수', layered("document.addEventListener('DOMContentLoaded', function () {", '});')],
  ])('한 번만 돌면 함수 밖으로 옮겨도 같다: %s', async (_name, old) => {
    const text = await compare(old, FLAT, ['count', 'next']);
    expect(found(text, 'next')).toMatch(/^\[같음\]/);
    expect(found(text, 'count')).toMatch(/^\[선언만 다름\]/);
  });

  it.each([
    ['이름을 붙여 두 번 부른 함수', layered('function set() {', '} set(); set();'), '부를 때마다 새로 생기는 값'],
    ['변수에 담아 부른 함수', layered('var set = function () {', '}; set();'), '부를 때마다 새로 생기는 값'],
    ['누를 때마다 도는 함수', layered("document.addEventListener('click', function () {", '});'), '부를 때마다 새로 생기는 값'],
    ['줄마다 도는 함수', layered('[1, 2].forEach(function () {', '});'), '부를 때마다 새로 생기는 값'],
    ['반복문 안에서 부른 함수', layered('for (var i = 0; i < 2; i += 1) { (function () {', '})(); }'), '다시 불릴 수 있어'],
    ['가운데서 쉬는 함수', layered('(async function () { await window.ready;', 'window.next = next; })();'), '가운데서 쉬거나'],
    ['저를 다시 부르는 함수', layered('(function set() {', 'if (window.again) set(); })();'), '다시 불릴 수 있어'],
    ['arguments.callee 로 다시 부르는 함수', layered('(function () {', 'if (window.again) arguments.callee(); })();'), '다시 불릴 수 있어'],
  ])('여러 번 돌거나 때를 알 수 없으면 다르다: %s', async (_name, old, reason) => {
    const text = await compare(old, FLAT, ['next']);
    expect(found(text, 'next')).toMatch(/^\[다름\]/);
    expect(text).toContain(reason);
  });

  const SWAPPED = 'var next = function () {}; function configure(given) { next = given.next; } function run() { return next(); }';
  const FLAT_SWAPPED = 'let next = function () {};\nexport function configure(given) { next = given.next; }\nexport function run() { return next(); }';

  test('함수를 담아 두고 갈아 끼우는 변수도 하나뿐일 때만 같다', async () => {
    const once = await compare(layered('(function () {', '})();', SWAPPED), FLAT_SWAPPED, ['next', 'configure', 'run']);
    const twice = await compare(layered('function set() {', '} set(); set();', SWAPPED), FLAT_SWAPPED, ['next', 'configure', 'run']);
    expect(found(once, 'run')).toMatch(/^\[같음\]/);
    expect(found(twice, 'run')).toMatch(/^\[다름\]/);
    expect(found(twice, 'run')).toContain('부를 때마다 새로 생기는 값');
  });

  test('겹마다 같은 이름이 있으면 줄 번호로 가려 적고, 뒤바꾸면 다르다', async () => {
    const old = `(function () {
      var size = 1; function a() { return size; }
      (function () {
        var size = 2; function b() { return size; }
      })();
    })();`;
    const names = ['size@2 as outer', 'size@4 as inner', 'a', 'b'];
    const flat = (inA: string, inB: string): string => `const outer = 1; const inner = 2;
      export function a() { return ${inA}; } export function b() { return ${inB}; }`;
    const right = await compare(old, flat('outer', 'inner'), names);
    const wrong = await compare(old, flat('inner', 'outer'), names);
    for (const name of ['a', 'b']) {
      expect(found(right, name)).toMatch(/^\[(?:같음|부르는 이름만 다름)\]/);
      expect(found(wrong, name)).toMatch(/^\[다름\]/);
    }
    await expect(compare(old, flat('outer', 'inner'), ['size'])).rejects.toThrow('"size@2" 처럼 줄번호를 붙인다');
  });
});

describe('감싼 함수가 받은 값', () => {
  const now = 'const Box = window.Box || {};\nexport function open() { return Box.size; }';
  const old = (inner: string, given = 'Box', before = ''): string =>
    `var Box = window.Box || {};\n${before}(function (ns) { ${inner} })(${given});`;

  test('넘긴 이름과 늘 같으면 그 이름으로 본다', async () => {
    const text = await compare(old('function open() { return ns.size; }'), now, ['Box', 'open']);
    expect(found(text, 'open')).toMatch(/^\[(?:같음|부르는 이름만 다름)\]/);
  });

  it.each([
    ['받은 값을 다시 넣는다', old('ns = {}; function open() { return ns.size; }')],
    ['넘긴 이름에 다시 넣는다', old('function open() { return ns.size; }', 'Box', 'Box = {};')],
    ['arguments 로 바꿀 수 있다', old('arguments[0] = {}; function open() { return ns.size; }')],
    ['펼쳐 넘겨 차례를 알 수 없다', old('function open() { return ns.size; }', '...[1], Box')],
    ['다른 것을 넘겼다', old('function open() { return ns.size; }', 'window.Other')],
    ['넘길 때 아직 값이 없었다', '(function (ns) { function open() { return ns.size; } window.open = open; })(Box);\nvar Box = window.Box || {};'],
  ])('같다고 볼 수 없으면 다르다: %s', async (_name, wrong) => {
    expect(found(await compare(wrong, now, ['Box', 'open']), 'open')).toMatch(/^\[다름\]/);
  });

  test('window 로 받은 이름은 window 다', async () => {
    const wrapped = "(function (root) { function open() { return root.Box; } })(typeof window !== 'undefined' ? window : globalThis);";
    expect(found(await compare(wrapped, 'export function open() { return window.Box; }', ['open']), 'open')).toMatch(/^\[(?:같음|부르는 이름만 다름)\]/);
  });
});

describe('값을 셈하는 때', () => {
  const READ = "var box = document.getElementById('box'); function open() { return box; }";
  const now = "const box = document.getElementById('box');\nexport function open() { return box; }";
  const ready = "document.addEventListener('DOMContentLoaded', function () {";

  it.each([
    ['문서를 다 읽은 뒤에 셈하던 값', layered(ready, '});', READ), '파일을 읽자마자 셈한다'],
    ['앞에서 그만두면 셈하지 않던 값', layered('(function () { if (window.off) return;', '})();', READ), '앞에서 그만두면(return) 셈하지 않던 값'],
    ['선언하기 전에 불린 함수가 읽던 값', `open(); ${READ}`, '선언한 줄이 돌기 전에도 쓸 수 있던 변수'],
  ])('달라지면 값이 다르다: %s', async (_name, old, reason) => {
    const value = found(await compare(old, now, ['box', 'open']), 'box');
    expect(value).toMatch(/^\[다름\]/);
    expect(value).toContain(reason);
  });

  test('새 파일에서 선언보다 먼저 읽으면 다르다', async () => {
    const text = await compare(`${READ} open();`, `open();\n${now}`, ['box', 'open']);
    expect(found(text, 'box')).toContain('새 파일에서는 선언한 줄이 돌기 전에 쓰일 수 있다');
  });
});

describe('문서를 다 읽은 뒤에 부르는 도우미', () => {
  const HELPER = "function ready(fn) { if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); } }";
  const use = (helper: string, more = ''): string => layered(`${helper} ready(function () {`, `}); ${more}`);

  test('넘긴 함수를 꼭 한 번 부르면 그 안의 변수는 하나뿐이다', async () => {
    expect(found(await compare(use(HELPER), FLAT, ['count', 'next']), 'next')).toMatch(/^\[같음\]/);
  });

  it.each([
    ['두 번 부른다', use(HELPER.replace('fn(); }', 'fn(); fn(); }'))],
    ['읽는 중에도 부른다', use(HELPER.replace("'loading'", "'complete'"))],
    ['다른 일에 부른다', use(HELPER.replace("'DOMContentLoaded'", "'click'"))],
    ['도우미를 바꿔치기한다', use(HELPER, 'ready = window.run;')],
  ])('그렇지 않으면 다르다: %s', async (_name, old) => {
    expect(found(await compare(old, FLAT, ['next']), 'next')).toMatch(/^\[다름\]/);
  });

  test('안에서 읽자마자 돌던 줄도 볼 것에 적는다', async () => {
    const text = await compare(use(HELPER, 'window.last = 1;').replace('return count; }', 'return count; } next();'), FLAT, ['count', 'next']);
    expect(text).toMatch(/old\.js:1 \[DOMContentLoaded\] next\(\)/);
    expect(text).toMatch(/old\.js:1 window\.last = 1/);
  });
});

describe('이름을 붙여 둔 시작 함수', () => {
  const started = (start: string): string => layered('function init() {', `} ${start}`);
  const LISTEN = "document.addEventListener('DOMContentLoaded', init";
  const START = `if (document.readyState === 'loading') ${LISTEN}); else init();`;

  it.each([
    ['읽는 중이면 기다린다', started(START)],
    ['읽는 중이 아니면 바로 부른다', started(`if (document.readyState !== 'loading') { init(); } else { ${LISTEN}); }`)],
    ['다 읽었으면 바로 부른다', started(`if (document.readyState === 'complete') { init(); } else { ${LISTEN}, { once: true }); }`)],
  ])('문서를 다 읽은 뒤에 한 번만 부르면 그 안의 변수는 하나뿐이다: %s', async (_name, old) => {
    expect(found(await compare(old, FLAT, ['count', 'next']), 'next')).toMatch(/^\[같음\]/);
  });

  it.each([
    ['다른 데서도 부른다', started(`${START} window.again = init;`)],
    ['두 갈래에서 모두 바로 부른다', started("if (document.readyState === 'loading') init(); else init();")],
    ['읽는 중에 부르고 다 읽으면 기다린다', started(`if (document.readyState === 'complete') ${LISTEN}); else init();`)],
    ['다른 일에 부른다', started(START.replace("'DOMContentLoaded'", "'click'"))],
    ['가운데서 쉰다', started(START).replace('function init() {', 'async function init() { await window.ready;')],
  ])('그렇지 않으면 다르다: %s', async (_name, old) => {
    expect(found(await compare(old, FLAT, ['next']), 'next')).toMatch(/^\[다름\]/);
  });
});

test('다른 파일에서 가져온 이름에 값을 넣으면 다르다', async () => {
  const text = await compare('let count = 0; function next() { count += 1; }', "import { count } from './state';\nexport function next() { count += 1; }", ['next']);
  expect(found(text, 'next')).toContain('다른 파일에서 가져온 이름이라 값을 넣을 수 없다');
});
