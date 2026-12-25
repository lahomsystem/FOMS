/** `tools/qa` 의 스크립트와 Node 를 시험에서 부를 때 쓰는 만큼만 적은 타입. */
declare module '*/tools/qa/same_script/run.mjs' {
  interface Texts { old(path: string): string; now(path: string): string; pages?: [string, string][] }
  interface Pair { verdict: string; now?: { path: string } }
  interface Found { gone: unknown[]; pairs: Pair[] }
  export function compareAll(entries: unknown[], texts: Texts): Promise<Found>;
}
declare module '*/tools/qa/same_script/report.mjs' {
  export function writeReport(found: { gone: unknown[] }, showAll?: boolean): string;
}
declare module '*/tools/qa/same_script/table.mjs' {
  export class WrongTable extends Error {}
  export function readMoves(table: unknown, path: string): unknown[];
  export function readOldFiles(entries: unknown[], readText: (path: string) => string, pages?: [string, string][]): Promise<Map<string, unknown>>;
}
declare module '*/tools/qa/move_script/plan.mjs' {
  export class Plan {
    pieces: { wanted: string[] }[];
    constructor(entries: unknown[], oldFiles: Map<string, unknown>, abouts?: Record<string, string>);
    finish(): Promise<Map<string, string>>;
  }
  export function compareTexts(entries: unknown[], readOld: (path: string) => string, texts: Map<string, string>, pages?: [string, string][]): Promise<{ gone: unknown[]; pairs: { verdict: string }[] }>;
}
declare module '*/tools/qa/move_script/report.mjs' {
  export function writeReport(plan: unknown, found: { gone: unknown[] }, errors: unknown[] | null): string;
}
declare module '*/tools/qa/move_script/types.mjs' {
  interface TypeError { path: string; line: string; code: string; message: string }
  export function readErrors(output: string, targets: string[]): TypeError[];
  export function errorLines(errors: TypeError[]): string[];
}
declare module 'node:fs' {
  export function existsSync(path: string): boolean;
  export function mkdtempSync(prefix: string): string;
  export function readFileSync(path: string, encoding: 'utf8'): string;
  export function writeFileSync(path: string, text: string): void;
  export function rmSync(path: string, options: { recursive: boolean; force: boolean }): void;
}
declare module 'node:os' {
  export function tmpdir(): string;
}
declare module 'node:path' {
  export function join(...parts: string[]): string;
  export function resolve(...parts: string[]): string;
}
declare module 'node:process' {
  export const execPath: string;
}
declare module 'node:child_process' {
  interface Ended { status: number | null; stdout: string; stderr: string }
  export function spawnSync(command: string, words: string[], options: { cwd: string; encoding: 'utf8' }): Ended;
}
