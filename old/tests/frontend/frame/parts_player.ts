/** 옛 스크립트와 새 스크립트를 빈 문서에 번갈아 싣고 같은 일을 시킨다. */
import { vi } from 'vitest';

type Page = Record<string, unknown>;
export const page = window as unknown as Page;
export type Which = 'old' | 'new';

const NAMES = ['getErpMineOnlyCookie', 'setErpMineOnlyCookie', 'toggleGlobalMineOnly', 'FOMS_ERP_MINE_ONLY', '__FOMS_ERP_MINE_ONLY_BOOTED',
  'FOMS_ERP_SHELL', 'FomsFragmentLoader', '__FOMS_TABLET_SHEET_BOUND', 'fomsHub'];

let undo: (() => void)[] = [];

/** 시험이 단 듣기는 다음 차례에 남지 않게 적어 두었다가 뗀다. */
export function watchListeners(): void {
  for (const target of [document, window] as EventTarget[]) {
    const add = target.addEventListener.bind(target);
    const spy = vi.spyOn(target, 'addEventListener').mockImplementation((type: string, heard: EventListenerOrEventListenerObject | null, options?: boolean | AddEventListenerOptions) => {
      if (!heard) return;
      add(type, heard, options);
      undo.push(() => target.removeEventListener(type, heard, options));
    });
    undo.push(() => spy.mockRestore());
  }
}

export function clearPage(): void {
  for (const step of undo.reverse()) step();
  undo = [];
  for (const name of NAMES) delete page[name];
  document.body.className = '';
  document.body.innerHTML = '';
  vi.clearAllTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
}

export async function load(which: Which, old: string, now: () => Promise<unknown>): Promise<void> {
  if (which === 'old') {
    new Function(old)();
    return;
  }
  vi.resetModules();
  await now();
}
