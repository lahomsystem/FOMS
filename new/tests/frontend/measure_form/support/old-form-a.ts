/** 옛 실측 양식을 불러 그 안의 함수를 꺼낸다. 새 함수와 같은 입력을 넣어 답을 견줄 때 쓴다. */

import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';

const OLD_FILE = 'static/js/foms/tablet-measure-form.js';
const BOUND = '__FOMS_TABLET_MEASURE_FORM_BOUND';

type OldFunction = (...given: unknown[]) => unknown;
export type OldForm = Record<string, OldFunction> & {
  setState(next: unknown): void;
  getState(): Record<string, unknown> | null;
};

/** 옛 파일이 문서와 창에 다는 귀를 모아 두었다가 시험이 끝나면 뗀다. */
function run(code: string): void {
  const stop = new AbortController();
  const spies = [document, window].map((target) => {
    const add = target.addEventListener.bind(target) as EventTarget['addEventListener'];
    const spy = vi.spyOn(target as EventTarget, 'addEventListener');
    return spy.mockImplementation((type, listener, options) => {
      const given = typeof options === 'object' ? options : { capture: options === true };
      add(type, listener, { ...given, signal: stop.signal });
    });
  });
  (0, eval)(code);
  spies.forEach((spy) => { spy.mockRestore(); });
  onTestFinished(() => { stop.abort(); });
}

/** `names` 는 옛 파일 안의 함수 이름이다. 부를 때마다 처음 상태의 새 양식이 나온다. */
export function oldForm(names: string[]): OldForm {
  const text = readFileSync(OLD_FILE, 'utf8').replace(/\r\n/g, '\n');
  const end = text.lastIndexOf('})();');
  if (end < 0) throw new Error(`${OLD_FILE} 의 끝을 찾지 못했습니다`);
  const outlet = `window.__old = { ${names.join(', ')},
    setState: function (next) { state = next; }, getState: function () { return state; } };\n`;
  Reflect.deleteProperty(window, BOUND);
  run(text.slice(0, end) + outlet + text.slice(end));
  const form = Reflect.get(window, '__old') as OldForm;
  Reflect.deleteProperty(window, '__old');
  Reflect.deleteProperty(window, BOUND);
  return form;
}
