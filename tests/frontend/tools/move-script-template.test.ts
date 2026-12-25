// @vitest-environment node
/** 템플릿 안에 든 스크립트를 떼어 낼 때, Jinja 값이 찍히던 자리를 data-* 를 읽는 코드로 바꾸는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { Plan, compareTexts } from '../../../tools/qa/move_script/plan.mjs';
import { writeReport } from '../../../tools/qa/move_script/report.mjs';
import { WrongTable, readMoves, readOldFiles } from '../../../tools/qa/same_script/table.mjs';
import { Folder } from '../support/command';

interface Moved { text: string; report: string; verdicts: string[]; wanted: string[] }

async function move(script: string, names: string[], page = ''): Promise<Moved> {
  const old = `<p>{{ title }}</p>\n<script>\n${script}\n</script>`;
  const entries = readMoves({ moves: { 'new.ts': { from: names.map((name) => `old.html#1:${name}`) } } }, 'moves.json');
  const pages: [string, string][] = [['new.html', page]];
  const plan = new Plan(entries, await readOldFiles(entries, () => old, pages));
  const texts = await plan.finish();
  const found = await compareTexts(entries, () => old, texts, pages);
  return { text: texts.get('new.ts') ?? '', report: writeReport(plan, found, null), verdicts: found.pairs.map((one) => one.verdict), wanted: plan.pieces.flatMap((piece) => piece.wanted) };
}

const read = (name: string, key: string): string => `document.querySelector<HTMLElement>('[${name}]')?.dataset.${key}`;

describe('읽는 코드로 바꾸기', () => {
  test.each([
    ['const a = "{{ user.name }}";', `const a = ${read('data-user-name', 'userName')} ?? '';`, 'data-user-name="{{ user.name }}"'],
    ['const a = {{ rows|tojson|safe }};', `const a = JSON.parse(${read('data-rows', 'rows')} ?? 'null');`, 'data-rows=\'{{ rows|tojson }}\''],
    ['const a = {{ \'true\' if ok else \'false\' }};', `const a = ${read('data-ok', 'ok')} === 'true';`, 'data-ok="{{ \'true\' if ok else \'false\' }}"'],
    ['const a = {{ limit }};', `const a = Number(${read('data-limit', 'limit')});`, 'data-limit="{{ limit }}"'],
    ['const a = \'/x`/{{ id }}/y\';', `const a = \`/x\\\`/\${${read('data-id', 'id')} ?? ''}/y\`;`, 'data-id="{{ id }}"'],
    ['const a = `/x/{{ id }}/${1}`;', `const a = \`/x/\${${read('data-id', 'id')} ?? ''}/\${1}\`;`, 'data-id="{{ id }}"'],
    ['const a = "{{ id }}".trim();', `const a = (${read('data-id', 'id')} ?? '').trim();`, 'data-id="{{ id }}"'],
  ])('%s', async (script, text, attribute) => {
    const first = await move(script, ['a']);
    expect(first.text).toBe(`${text}\n`);
    expect(first.wanted).toEqual([attribute]);
    expect(first.verdicts).toEqual(['다름']);
    expect((await move(script, ['a'], `<main ${attribute}></main>`)).verdicts).toEqual(['화면 값만 다름']);
  });

  it('새 템플릿에 같은 값이 있으면 그 이름을 읽는다', async () => {
    const { text, wanted } = await move('const a = "{{ day }}";', ['a'], '<main data-when="{{day}}"></main>');
    expect(text).toContain('dataset.when');
    expect(wanted).toEqual([]);
  });

  it('이름이 다른 값에 쓰였으면 번호를 붙인다', async () => {
    const { wanted } = await move('const a = "{{ day }}";', ['a'], '<main data-day="{{ other }}"></main>');
    expect(wanted).toEqual(['data-day-2="{{ day }}"']);
  });

  it('여러 줄에 걸친 값과 주석, 조건 태그도 읽히는 글이 된다', async () => {
    const { text, verdicts } = await move('function a() {\n    {# 설명 #}\n    {% if ok %}\n    go({{ rows\n        |tojson }});\n    {% endif %}\n}', ['a']);
    expect(text).toContain('/* {% if ok %} */');
    expect(text).not.toContain('설명');
    expect(text).toContain('go(JSON.parse(');
    expect(verdicts).toEqual(['다름']);
  });

  it('더할 속성을 보고에 적는다', async () => {
    const { report } = await move('const a = {{ limit }};', ['a']);
    expect(report).toContain('새 템플릿에 더할 속성 (더한 뒤 same_script.mjs 로 다시 견준다)\n  data-limit="{{ limit }}"');
  });

  test.each(['const a = { {{ key }}: 1 };', 'const a = /{{ word }}/;', 'const a = b.{{ key }};', 'const a = go_{{ key }}();'])('읽을 수 없는 자리는 거절한다: %s', async (script) => {
    await expect(move(script, ['a'])).rejects.toThrow(WrongTable);
  });
});

describe('명령으로 돌리기', () => {
  it('표의 "screens" 에 적은 새 템플릿을 읽어 옮기고 견준다', () => {
    const folder = new Folder({
      'old.html': '<script>\nconst a = "{{ day }}";\n</script>',
      'new-x.html': '<main data-day="{{ day }}"></main>',
      'moves.json': JSON.stringify({ moves: { 'n/a.ts': { from: ['old.html#1:a'] } }, screens: ['new-*.html'] }),
    });
    expect(folder.node('tools/qa/move_script.mjs', 'moves.json').status).toBe(0);
    const { status, stdout } = folder.node('tools/qa/same_script.mjs', 'moves.json');
    expect(status).toBe(0);
    expect(stdout).toContain('{{ day }} → data-day (new-x.html:1)');
  });
});
