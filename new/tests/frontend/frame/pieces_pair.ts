/** 옛 스크립트와 새 모듈을 빈 문서에 하나씩 실어 같은 일을 시키고, 적힌 것을 견주게 한다. */
import { vi } from 'vitest';

export const win = window as unknown as Record<string, any>;

const NAMES = ['__FOMS_REASON_SHEET_BOUND', 'FomsReasonSheet', '__FOMS_QR_SCAN_BOUND', '__FOMS_VOICE_INPUT_SWAP_BOUND', 'FomsVoiceInput',
  '__FOMS_HAPTIC_BOUND', 'fomsHapticTap', '__FOMS_KV_COPY_BOUND', 'fomsShowToast', 'fomsHub', 'FomsProdLang'];

let undo: (() => void)[] = [];

/** 시험하는 동안만 값을 바꿔 둔다. */
export function put(target: object, name: string, value: unknown): void {
  const before = Object.getOwnPropertyDescriptor(target, name);
  Object.defineProperty(target, name, { configurable: true, writable: true, value });
  undo.push(() => {
    if (before) Object.defineProperty(target, name, before);
    else Reflect.deleteProperty(target, name);
  });
}

/** 달린 처리기를 적어 두었다가 치울 때 떼어, 앞서 실은 쪽이 남아 있지 않게 한다. */
export function watch(): void {
  const add = document.addEventListener;
  put(document, 'addEventListener', (type: string, listener: EventListener, options?: boolean | AddEventListenerOptions) => {
    add.call(document, type, listener, options);
    undo.push(() => { document.removeEventListener(type, listener, options); });
  });
}

export function clean(): void {
  undo.reverse().forEach((step) => { step(); });
  undo = [];
  NAMES.forEach((name) => { delete win[name]; });
  document.body.innerHTML = '';
  document.body.className = '';
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.resetModules();
}

export const runOld = (text: string): void => { new Function(text)(); };

/** 옛것과 새것에 같은 일을 시켜 두 기록을 돌려준다. */
export async function both<T>(oldText: string, load: () => Promise<unknown>, prepare: () => void, act: () => T | Promise<T>): Promise<[T, T]> {
  const results: T[] = [];
  for (const start of [async () => { runOld(oldText); }, load]) {
    clean();
    watch();
    prepare();
    await start();
    results.push(await act());
  }
  clean();
  return [results[0]!, results[1]!];
}

export const click = (selector: string): boolean => {
  const event = new MouseEvent('click', { bubbles: true, cancelable: true });
  document.querySelector(selector)!.dispatchEvent(event);
  return event.defaultPrevented;
};

export const press = (key: string, target: EventTarget = document): boolean => {
  const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
  target.dispatchEvent(event);
  return event.defaultPrevented;
};

export const settle = async (): Promise<void> => { for (let i = 0; i < 10; i += 1) await Promise.resolve(); };
