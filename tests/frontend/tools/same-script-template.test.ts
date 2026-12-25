// @vitest-environment node
/** 템플릿 안에 든 스크립트를 옮길 때, 찍히던 Jinja 값과 새 코드가 읽는 data-* 의 짝을 제대로 맞추는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { writeReport } from '../../../tools/qa/same_script/report.mjs';
import { compareAll } from '../../../tools/qa/same_script/run.mjs';
import { WrongTable, readMoves } from '../../../tools/qa/same_script/table.mjs';

const OLD = `<div data-day="옛 화면"></div>
<!-- <script>var hidden = 1;</script> -->
<script src="{{ url_for('static', filename='a.js') }}"></script>
<script type="application/json">{"a": 1}</script>
<script>'use strict'; function first() { return 1; }</script>
<script>
'use strict';
const day = "{{ day }}";
const rows = {{ rows|tojson|safe }};
const word = {{ (word or "")|tojson }};
const isBoss = {{ 'true' if role == "A" else 'false' }};
const limit = {{ limit }};
const link = (id) => \`/a/{{ area }}/\${id}/{{ day }}\`;
const load = () => fetch('/x/{{ area }}?d=' + day);
function maybe() { {% if ok %}first();{% endif %} return 1; }
function noted() { {# 설명 #} return 1; }
function hidden() { return 'a{# 설명 #}b'; }
</script>`;
const PAGE = `<main id="m" data-day="{{ day }}" data-rows='{{ rows | tojson }}' data-word="{{ word or '' }}"
  data-boss="{{ 'true' if role == 'A' else 'false' }}" data-limit="{{limit}}" data-area="{{ area }}" data-path="/a/{{ area }}/"></main>`;
const NEW = `const root = document.getElementById('m') as HTMLElement;
export const day: string = root.dataset.day ?? '';
export const rows = JSON.parse(root.dataset.rows ?? '[]') as string[];
export const word = root.dataset.word ?? '';
export const isBoss = root.dataset.boss === 'true';
export const limit = Number(root.dataset.limit);
export const link = (id: string): string => \`\${root.dataset.path}\${id}/\${root.getAttribute('data-day')}\`;
export const load = () => fetch('/x/' + root.dataset.area + '?d=' + day);
export function maybe(): number { return 1; }
export function noted(): number { return 1; }
export function hidden(): string { return 'ab'; }
`;
const NAMES = ['day', 'rows', 'word', 'isBoss', 'limit', 'link', 'load'];

type Result = Awaited<ReturnType<typeof compareAll>>;

function compare(now: string, page: string, names: string[], old = OLD): Promise<Result> {
  const entries = readMoves({ moves: { 'new.ts': { from: names.map((name) => `old.html#2:${name}`) } } }, 'moves.json');
  return compareAll(entries, { old: () => old, now: () => now, pages: [['new.html', page]] });
}

async function verdictOf(name: string, now = NEW, page = PAGE): Promise<string> {
  const { pairs } = await compare(now, page, [...new Set(['day', name])]);
  return pairs.find((one) => one.now?.path === name)?.verdict ?? '없음';
}

/** 글의 한 곳을 바꾼다. 바꿀 곳이 없으면 시험이 틀린 것이다. */
function swap(text: string, from: string, to: string): string {
  expect(text).toContain(from);
  return text.replace(from, () => to);
}

describe('같은 값을 읽는 것', () => {
  test.each(NAMES)('%s 은 화면 값만 다르다', async (name) => {
    expect(await verdictOf(name)).toBe('화면 값만 다름');
  });

  it('Jinja 주석은 코드가 아니니 보지 않는다', async () => {
    expect(await verdictOf('noted')).toBe('같음');
  });

  test.each([
    ['day', 'root.dataset.day ?? \'\'', 'root.dataset.day || \'\''],
    ['day', 'root.dataset.day ?? \'\'', 'document.querySelector<HTMLElement>(\'[data-day]\')?.dataset.day ?? \'\''],
    ['isBoss', 'root.dataset.boss === \'true\'', 'JSON.parse(root.dataset.boss ?? \'false\') as boolean'],
    ['limit', 'Number(root.dataset.limit)', 'parseInt(root.dataset.limit ?? \'\', 10)'],
    ['load', '\'/x/\' + root.dataset.area + \'?d=\'', '`/x/${root.dataset.area}?d=`'],
  ])('%s 은 다르게 읽어도 같은 값이다: %s', async (name, from, to) => {
    expect(await verdictOf(name, swap(NEW, from, to))).toBe('화면 값만 다름');
  });
});

describe('틀리게 읽는 것', () => {
  test.each([
    ['day', 'root.dataset.day ??', 'root.dataset.area ??'],
    ['day', 'root.dataset.day ??', 'root.dataset.none ??'],
    ['day', 'root.dataset.day ?? \'\'', 'root.dataset.day || \'오늘\''],
    ['day', 'root.dataset.day ?? \'\'', 'root.dataset.day && \'\''],
    ['day', 'root.dataset.day ?? \'\'', '(root.dataset.day ?? \'\').trim()'],
    ['day', 'root.dataset.day ?? \'\'', '\'{{ day }}\''],
    ['day', 'root.dataset.day ?? \'\'', '\'\''],
    ['rows', 'JSON.parse(root.dataset.rows ?? \'[]\')', 'root.dataset.rows'],
    ['rows', 'root.dataset.rows', 'root.dataset.day'],
    ['word', 'root.dataset.word', 'root.dataset.day'],
    ['isBoss', '=== \'true\'', '=== \'false\''],
    ['isBoss', '=== \'true\'', '!== \'true\''],
    ['isBoss', 'root.dataset.boss === \'true\'', 'Boolean(root.dataset.boss)'],
    ['isBoss', 'root.dataset.boss === \'true\'', 'root.dataset.boss'],
    ['limit', 'Number(root.dataset.limit)', 'root.dataset.limit'],
    ['limit', 'Number(root.dataset.limit)', 'parseInt(root.dataset.limit ?? \'\', 8)'],
    ['limit', 'Number(root.dataset.limit)', 'Number(root.dataset.limit) + 1'],
    ['limit', 'Number(root.dataset.limit)', '10'],
    ['link', '${id}/${root', '${root'],
    ['link', '${id}/', '${day}/'],
    ['link', '\'data-day\'', '\'data-area\''],
    ['link', '\'data-day\'', '\'day\''],
    ['load', '\'?d=\'', '\'?e=\''],
    ['load', '\'?d=\' + day', '\'?d=\''],
    ['load', '\'/x/\' + root.dataset.area', 'root.dataset.area + \'/x/\''],
  ])('%s: %s → %s', async (name, from, to) => {
    expect(await verdictOf(name, swap(NEW, from, to))).toBe('다름');
  });
});

describe('새 템플릿이 다른 값을 내놓는 것', () => {
  test.each([
    ['day', ' data-day="{{ day }}"', ''],
    ['day', '{{ day }}', '{{ today }}'],
    ['day', '{{ day }}', '{{ day|upper }}'],
    ['day', '{{ day }}', '{{ day|safe }}'],
    ['day', '{{ day }}', ' {{ day }}'],
    ['day', '{{ day }}', '{% if day %}{{ day }}{% endif %}'],
    ['day', 'data-day="{{ day }}"', '{% if ok %}data-day="{{ day }}"{% endif %}'],
    ['day', '</main>', '<i data-day="{{ other }}"></i></main>'],
    ['day', '<main id="m" data-day="{{ day }}"', '<!-- <i data-day="{{ day }}"> --><main id="m"'],
    ['rows', '\'{{ rows | tojson }}\'', '"{{ rows | tojson }}"'],
    ['rows', '{{ rows | tojson }}', '{{ rows }}'],
    ['rows', '{{ rows | tojson }}', '{{ rows[1:] | tojson }}'],
    ['word', 'word or \'\'', 'word or \'-\''],
    ['isBoss', 'role == \'A\'', 'role != \'A\''],
    ['isBoss', 'role == \'A\'', 'role == \'B\''],
    ['isBoss', '\'true\' if', '\'yes\' if'],
    ['limit', '{{limit}}', '{{ limit + 1 }}'],
    ['limit', '{{limit}}', '1{{ limit }}'],
    ['link', '/a/{{ area }}/', '/b/{{ area }}/'],
    ['link', '/a/{{ area }}/', '/a/{{ area }}'],
    ['load', 'data-area="{{ area }}"', 'data-area="{{ day }}"'],
  ])('%s: %s → %s', async (name, from, to) => {
    expect(await verdictOf(name, NEW, swap(PAGE, from, to))).toBe('다름');
  });

  it('큰따옴표 안의 JSON 도 |forceescape 를 붙이면 받는다', async () => {
    expect(await verdictOf('rows', NEW, swap(PAGE, '\'{{ rows | tojson }}\'', '"{{ rows|tojson|forceescape }}"'))).toBe('화면 값만 다름');
  });
});

describe('증명할 수 없는 자리', () => {
  test.each(['maybe', 'hidden'])('%s 은 같다고 하지 않는다', async (name) => {
    expect(await verdictOf(name)).toBe('다름');
  });

  test.each([
    ['이름의 한 토막', 'const {{ a }}_x = 1;\nconst a = () => go_{{ a }}();', 'const a = () => go_1();'],
    ['열쇠 이름', 'const a = { {{ a }}: 1 };', 'const a = { b: 1 };'],
    ['정규식', 'const a = /{{ a }}/;', 'const a = /b/;'],
    ['따옴표 안의 JSON', 'const a = \'{{ a|tojson }}\';', 'const a = document.body.dataset.a;'],
    ['빈칸을 지우는 표시', 'const a = \'x {{- a }}\';', 'const a = `x ${document.body.dataset.a}`;'],
    ['Jinja set', 'function a() { {% set b = 1 %} return \'{{ b }}\'; }', 'function a() { return document.body.dataset.b; }'],
  ])('%s', async (_, old, now) => {
    const page = '<body data-a="{{ a }}" data-b="{{ b }}">';
    const { pairs } = await compare(now, page, ['a'], `<script>1;</script><script>\n${old}\n</script>`);
    expect(pairs.map((one) => one.verdict)).toEqual(['다름']);
  });
});

describe('보고', () => {
  it('옛 템플릿이 정한 이름으로 찍던 값은 새 템플릿도 그렇게 정하는지 보라고 한다', async () => {
    const old = '{% set b = rows[0] %}<script>1;</script><script>const a = "{{ b.id }}";</script>';
    const report = writeReport(await compare('const a = document.body.dataset.b;', '<body data-b="{{ b.id }}">', ['a'], old), false);
    expect(report).toContain('옛 템플릿이 정한 이름(b)을 쓴다');
  });

  it('짝지은 값과 조건을 템플릿의 줄 번호로 적는다', async () => {
    const report = writeReport(await compare(NEW, PAGE, [...NAMES, 'maybe']), false);
    expect(report).toContain('[화면 값만 다름] old.html#2:8 day → new.ts:2 day\n    {{ day }} → data-day (new.html:1)');
    expect(report).toContain('{{ limit }} → data-limit (new.html:2) · 숫자일 때만 같다');
    expect(report).toContain('old.html#2:15 {% if ok %}. 이 안의 코드는 같다고 하지 않는다');
    expect(report).toContain('화면 값만 다름 5개 5줄');
  });

  test.each([['old.html', '"#번호" 로 적는다. #1 은 5줄, #2 는 6줄'], ['old.html#3', '#1 은 5줄']])('%s 처럼 번호가 없거나 틀리면 알린다', async (path, message) => {
    const entries = readMoves({ moves: { 'new.ts': { from: [`${path}:day`] } } }, 'moves.json');
    const found = compareAll(entries, { old: () => OLD, now: () => NEW });
    await expect(found).rejects.toThrow(WrongTable);
    await expect(found).rejects.toThrow(message.replace('#2 는', '#2 은'));
  });
});
