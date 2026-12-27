// @vitest-environment node
/** var 를 let 으로 바꾼 변수가 선언한 줄보다 먼저 쓰일 수 있는지, 서로 부르는 함수가 많아도 제때 바르게 답하는지 본다. */
import { expect, it } from 'vitest';
import { writeReport } from '../../../tools/qa/same_script/report.mjs';
import { compareAll } from '../../../tools/qa/same_script/run.mjs';
import { readMoves } from '../../../tools/qa/same_script/table.mjs';

interface Fn {
  /** 이 함수를 감싼 함수. 0보다 작으면 없다. */
  inside: number;
  /** 이 함수가 부르는 함수들. */
  calls: number[];
  /** 부르는 것을 한 번 더 감싸는가. */
  wraps: boolean;
  /** 변수를 쓰는가. */
  uses: boolean;
}

interface Program {
  /** 선언한 줄보다 먼저 부르는 함수들. */
  first: number[];
  fns: Fn[];
}

const callOf = (at: number, wraps: boolean): string => (wraps ? `(() => { f${at}(); })();` : `f${at}();`);

function writeFns(fns: Fn[], inside: number): string {
  return fns.map((fn, at) => {
    if (Math.max(fn.inside, -1) !== inside) return '';
    return `function f${at}() { ${fn.uses ? 'use(c);' : ''} ${fn.calls.map((other) => callOf(other, fn.wraps)).join(' ')} ${writeFns(fns, at)} }`;
  }).join('\n');
}

const bodyOf = ({ first, fns }: Program, kind: 'var' | 'let'): string => (
  `${first.map((at) => callOf(at, false)).join(' ')} ${kind} c = 1; ${writeFns(fns, -1)}`
);

/** 바꾼 것이 달라질 수 있다고 하는가. */
async function isRefused(program: Program): Promise<boolean> {
  const files: Record<string, string> = {
    'old.js': `function all(use) { ${bodyOf(program, 'var')} }`,
    'new.ts': `export function all(use: (value: number) => void) { ${bodyOf(program, 'let')} }`,
  };
  const read = (path: string): string => files[path] ?? '';
  const text = writeReport(await compareAll(readMoves({ moves: { 'new.ts': { from: ['old.js:all'] } } }, 'moves.json'), { old: read, now: read }), true);
  const verdict = /\[(다름|선언만 다름)\] old\.js:\d+ all/.exec(text)?.[1];
  if (!verdict) throw new Error(`판정이 없다:\n${text}`);
  return verdict === '다름';
}

/** 먼저 부른 함수에서 시작해 부르는 쪽으로 따라간 답. 도구는 거꾸로 따라간다. */
function canUseEarly({ first, fns }: Program): boolean {
  const found = new Set(first);
  for (const at of found) for (const other of fns[at]?.calls ?? []) found.add(other);
  return fns.some((fn, at) => fn.uses && found.has(at));
}

/** `at` 안에서 이름을 부를 수 있는가. 다른 함수 안에 있는 함수는 밖에서 부를 수 없다. */
function canCall(fns: Fn[], at: number, other: number): boolean {
  const home = fns[other]?.inside ?? -1;
  for (let here = at; here >= 0; here = fns[here]?.inside ?? -1) if (here === home) return true;
  return home < 0;
}

function randomPrograms(count: number): Program[] {
  let seed = 7;
  const next = (): number => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const all = [0, 1, 2, 3, 4, 5, 6, 7];
  return Array.from({ length: count }, () => {
    const fns = all.map((at): Fn => ({ inside: Math.floor(next() * (2 * at + 1)) - at - 1, calls: [], wraps: next() < 0.3, uses: next() < 0.2 }));
    for (const [at, fn] of fns.entries()) fn.calls = all.filter((other) => next() < 0.3 && canCall(fns, at, other));
    return { first: all.filter((at) => next() < 0.2 && canCall(fns, -1, at)), fns };
  });
}

it('서로 부르는 꼴과 감싼 꼴을 무작위로 바꿔도, 먼저 닿을 수 있을 때만 다르다고 한다', async () => {
  const programs = randomPrograms(300);
  const answers = await Promise.all(programs.map(isRefused));
  expect(answers).toEqual(programs.map(canUseEarly));
  expect(new Set(answers).size).toBe(2);
});

it('예순 개가 모두 서로 불러도 끝난다', async () => {
  const all = Array.from({ length: 60 }, (_, at) => at);
  const fns = all.map((at): Fn => ({ inside: -1, calls: all, wraps: false, uses: at === 3 }));
  expect(await isRefused({ first: [], fns })).toBe(false);
  expect(await isRefused({ first: [59], fns })).toBe(true);
});
