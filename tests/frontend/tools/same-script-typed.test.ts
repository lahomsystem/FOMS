// @vitest-environment node
/** 옛 파일에 벌써 타입이 있을 때(.ts 에서 .ts 로 옮길 때)도 자바스크립트처럼 견주는지 본다. */
import { describe, expect, it, test } from 'vitest';
import { Plan, compareTexts } from '../../../tools/qa/move_script/plan.mjs';
import { writeReport } from '../../../tools/qa/same_script/report.mjs';
import { compareAll } from '../../../tools/qa/same_script/run.mjs';
import { readMoves, readOldFiles } from '../../../tools/qa/same_script/table.mjs';

const OLD = `
interface Reply {
  ok: boolean;
  text: string;
}

export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const LIMIT: number = 3;

export function read(reply: Reply): string {
  return reply.ok ? reply.text : String(LIMIT);
}

const each = (list: string[]): string[] => list.map((one) => one.trim());
`;
const NAMES = ['Refused', 'LIMIT', 'read', 'each'];

const entriesOf = (names: string[]): unknown[] => readMoves({ moves: { 'new.ts': { from: names.map((name) => `old.ts:${name}`) } } }, 'moves.json');

/** 표대로 견준 보고 글. */
async function compare(now: string, names = NAMES): Promise<string> {
  return writeReport(await compareAll(entriesOf(names), { old: () => OLD, now: () => now }), true);
}

describe('타입이 있는 옛 파일', () => {
  test('타입만 달라졌으면 같고, 줄 번호는 타입을 지우기 전 파일의 것이다', async () => {
    const text = await compare(OLD.replace('interface Reply', 'export interface Reply').replace('reply: Reply)', 'reply: Readonly<Reply>)'));
    expect(text).toContain('[같음] old.ts:7 Refused → new.ts:7 Refused');
    expect(text).toContain('[같음] old.ts:15 read → new.ts:15 read');
    expect(text).toContain('함수 2개 4줄: 같음 2개');
    expect(text).not.toMatch(/\[(?:다름|표에 없음|새것)\]/);
  });

  it.each([
    ['함수 안', 'reply.ok ?', '!reply.ok ?', 'read'],
    ['함수 밖의 값', 'number = 3', 'number = 4', 'LIMIT'],
    ['매개변수로 만드는 칸', 'readonly status: number', 'status: number', 'Refused'],
  ])('도는 코드가 달라지면 다르다: %s', async (_name, before, after, changed) => {
    const now = OLD.replace(before, after);
    expect(now).not.toBe(OLD);
    const text = await compare(now);
    expect(text).toMatch(new RegExp(`\\[다름\\] old\\.ts:\\d+ ${changed} `));
    expect(text).not.toMatch(/\(옛 old\.ts:/);
  });

  test('표에 빠진 것을 원래 줄 번호로 알린다', async () => {
    expect(await compare(OLD, ['read', 'LIMIT', 'Refused'])).toContain('[표에 없음] old.ts:19 each');
  });

  test('이름에 붙인 줄 번호는 원래 파일의 줄이다', async () => {
    expect(await compare(OLD, ['LIMIT', 'read@15'])).toContain('[같음] old.ts:15 read');
    await expect(compare(OLD, ['read@7'])).rejects.toThrow('old.ts 에 read@7 이 없다');
  });

  test('이름 없는 함수는 줄 번호로 짐작하지 않는다', async () => {
    await expect(compare(OLD, ['@19 as each'])).rejects.toThrow('타입이 있는 파일');
  });

  test('떼어 옮겨도 타입과 export 와 주석이 남고, 옛것과 같다', async () => {
    const old = OLD.replace('export function read', '/** 답에서 글을 꺼낸다. */\nexport function read');
    const entries = entriesOf(['Refused', 'LIMIT', 'read', 'each']);
    const plan = new Plan(entries, await readOldFiles(entries, () => old));
    const texts = await plan.finish();
    expect(texts.get('new.ts')).toBe(`export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const LIMIT: number = 3;

/** 답에서 글을 꺼낸다. */
export function read(reply: Reply): string {
  return reply.ok ? reply.text : String(LIMIT);
}

const each = (list: string[]): string[] => list.map((one) => one.trim());
`);
    const text = writeReport(await compareTexts(entries, () => old, texts), true);
    expect(text).toContain('[같음] old.ts:16 read → new.ts:10 read');
    expect(text).not.toMatch(/\[(?:다름|표에 없음|새것)\]/);
  });

  test('타입에 적은 이름은 값의 이름으로 보지 않고, 이름을 바꿔도 타입은 남는다', async () => {
    const old = `const LIMIT: number = 3;
type Box = { LIMIT: number };
export function cut({ LIMIT: most }: Box, ...rest: LIMIT[]): number {
  return Math.min(most, LIMIT) + rest.length;
}
`;
    const entries = entriesOf(['LIMIT as MOST', 'cut']);
    const texts = await new Plan(entries, await readOldFiles(entries, () => old)).finish();
    expect(texts.get('new.ts')).toBe(`const MOST: number = 3;

export function cut({ LIMIT: most }: Box, ...rest: LIMIT[]): number {
  return Math.min(most, MOST) + rest.length;
}
`);
  });

  test('다른 새 파일로 갈라 옮기면 타입이 있는 옛 파일도 import 로 이어 준다', async () => {
    const entries = readMoves({ moves: { 'limit.ts': { from: ['old.ts:LIMIT'] }, 'read.ts': { from: ['old.ts:read'] } } }, 'moves.json');
    const texts = await new Plan(entries, await readOldFiles(entries, () => OLD)).finish();
    expect(texts.get('limit.ts')).toBe('export const LIMIT: number = 3;\n');
    expect(texts.get('read.ts')).toMatch(/^import \{ LIMIT \} from '\.\/limit(?:\.ts)?';\n\nexport function read\(reply: Reply\): string \{/);
  });
});
