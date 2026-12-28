// @vitest-environment node
/** 맞춰 보는 도구를 명령줄에서 돌렸을 때의 끝난 값과 글. */
import { expect, test } from 'vitest';
import { Folder } from '../support/command';

const TOOL = 'tools/qa/same_script.mjs';
const OLD = 'function text(a) { return a; }';
const NEW = 'export function text(a: string) { return a; }';
const MOVES = JSON.stringify({ moves: { 'new.ts': { from: ['old.js:text'] } } });

test('견주기를 마치면 0, 옮긴다던 함수가 없으면 1 로 끝난다', () => {
  const folder = new Folder({ 'old.js': OLD, 'new.ts': NEW, 'moves.json': MOVES });
  const right = folder.node(TOOL, 'moves.json', '--show');
  expect(right.stdout).toContain('[같음] old.js:1 text → new.ts:1 text');
  expect(right.status).toBe(0);
  folder.write('new.ts', 'export const other = 1;');
  const lost = folder.node(TOOL, 'moves.json');
  expect(lost.stdout).toContain('[없어짐] old.js:text');
  expect(lost.status).toBe(1);
});

test('표나 파일을 읽지 못하면 까닭을 적고 1 로 끝난다', () => {
  const folder = new Folder({ 'moves.json': MOVES });
  const said = (...words: string[]): [number | null, string] => {
    const { status, stderr } = folder.node(TOOL, ...words);
    return [status, stderr];
  };
  expect(said()).toEqual([1, expect.stringContaining('쓰는 법')]);
  expect(said('none.json')).toEqual([1, expect.stringContaining('none.json 를 읽지 못했다')]);
  expect(said('moves.json')).toEqual([1, expect.stringContaining('old.js 를 읽지 못했다')]);
  folder.write('old.js', OLD);
  expect(said('moves.json')).toEqual([1, expect.stringContaining('새 파일 new.ts 가 없다')]);
});

test('옛 코드는 지운 뒤에도 커밋에서 읽는다', () => {
  const folder = new Folder({ 'old.js': OLD });
  const git = (...words: string[]): void => {
    expect(folder.run('git', '-c', 'user.name=t', '-c', 'user.email=t@t', ...words).status).toBe(0);
  };
  git('init', '-q');
  git('add', 'old.js');
  git('commit', '-q', '-m', 'old');
  folder.write('old.js', '// 지웠다');
  folder.write('new.ts', NEW);
  folder.write('moves.json', MOVES);
  expect(folder.node(TOOL, 'moves.json').status).toBe(1);
  const report = folder.node(TOOL, 'moves.json', '--old', 'HEAD');
  expect(report.status).toBe(0);
  expect(report.stdout).toContain('같음 1개');
});
