/** 옛 스크립트를 시험 안에서 그대로 돌린다. 옛 코드를 지울 때 이 파일과 `same-as-old.test.ts` 를 함께 지운다. */
import { readFileSync } from 'node:fs';

type OldFunctions = Record<string, (...given: unknown[]) => unknown>;

/** 옛 파일들을 차례로 돌리고 `window` 에 내놓은 묶음 하나를 준다. */
export function oldFunctions(name: string, ...files: string[]): OldFunctions {
  for (const file of files) new Function('module', readFileSync(`static/js/brain/${file}`, 'utf8'))(undefined);
  return (window as unknown as Record<string, OldFunctions>)[name] as OldFunctions;
}

/** 돌릴 때마다 같은 값을 내는 뽑기. */
export class Picker {
  constructor(private seed: number) {}

  number(below: number): number {
    this.seed = (this.seed * 1103515245 + 12345) % 2147483648;
    return Math.floor(this.seed / 65536) % below;
  }

  one<T>(choices: readonly T[]): T {
    return choices[this.number(choices.length)] as T;
  }

  some<T>(choices: readonly T[], most: number): T[] {
    return Array.from({ length: this.number(most + 1) }, () => this.one(choices));
  }
}
