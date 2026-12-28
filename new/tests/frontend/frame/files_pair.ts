/** 옛 파일과 새 모듈을 빈 문서에 하나씩 실어 같은 일을 시키고, 적힌 것을 견주게 한다. */
import { vi } from 'vitest';
import { clean, put, runOld, watch } from './pieces_pair';

export const win = window as unknown as Record<string, any>;

const NAMES = ['FOMS_SCHEDULE_MAP', 'FomsInspectViewer', 'FomsSaveImage', '__FOMS_INSPECT_OPEN_BOUND', '__fomsKakaoSdkPromise',
  'FomsTabletApp', 'FomsProdLang', 'kakao', 'bootstrap', 'fomsHub'];

export function cleanFiles(): void {
  clean();
  vi.unstubAllGlobals();
  NAMES.forEach((name) => { delete win[name]; });
}

/** 옛것과 새것에 같은 일을 시켜 두 기록을 돌려준다. */
export async function compare<T>(oldText: string, load: () => Promise<unknown>, act: () => T | Promise<T>): Promise<[T, T]> {
  const results: T[] = [];
  for (const start of [async () => { runOld(oldText); }, load]) {
    cleanFiles();
    watch();
    await start();
    results.push(await act());
  }
  cleanFiles();
  return [results[0]!, results[1]!];
}

/** 기다리는 약속이 다 풀리게 한다. */
export const flush = async (): Promise<void> => { for (let i = 0; i < 30; i += 1) await Promise.resolve(); };

export { put, runOld };
