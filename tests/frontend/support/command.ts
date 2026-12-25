/** 명령줄 도구를 빈 폴더에서 진짜로 돌려 본다. */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { execPath } from 'node:process';
import { onTestFinished } from 'vitest';

/** 시험이 끝나면 사라지는 폴더. */
export class Folder {
  readonly path = mkdtempSync(join(tmpdir(), 'foms-tool-'));

  constructor(files: Record<string, string>) {
    for (const [name, text] of Object.entries(files)) this.write(name, text);
    onTestFinished(() => rmSync(this.path, { recursive: true, force: true }));
  }

  write(name: string, text: string): void {
    writeFileSync(join(this.path, name), text);
  }

  has(name: string): boolean {
    return existsSync(join(this.path, name));
  }

  read(name: string): string {
    return readFileSync(join(this.path, name), 'utf8');
  }

  /** 저장소의 도구를 이 폴더에서 돌린다. */
  node(tool: string, ...words: string[]): { status: number | null; stdout: string; stderr: string } {
    return this.run(execPath, resolve(tool), ...words);
  }

  run(command: string, ...words: string[]): { status: number | null; stdout: string; stderr: string } {
    return spawnSync(command, words, { cwd: this.path, encoding: 'utf8' });
  }
}
