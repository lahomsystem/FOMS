/** 화면을 켜는 동안 건 듣기를 모두 적는다. 어느 요소에 · 무슨 일을 · 어떻게 듣는지까지 적어 옛것과 새것을 세어 견준다. */
import { vi } from 'vitest';

type Listen = (this: EventTarget, type: string, listener: unknown, options?: boolean | AddEventListenerOptions) => void;
interface Heard { target: EventTarget; type: string; how: string }

function howOf(options: boolean | AddEventListenerOptions | undefined): string {
  if (typeof options === 'boolean') return options ? ' (내려가는 길)' : '';
  return `${options?.capture ? ' (내려가는 길)' : ''}${options?.passive === false ? ' (막을 수 있음)' : ''}${options?.once ? ' (한 번)' : ''}`;
}

/** 요소를 부르는 이름. id 가 없으면 가까운 id 부터 내려오며 몇째인지 적는다. */
function nameOf(target: EventTarget): string {
  if (target === window) return 'window';
  if (target === document) return 'document';
  if (!(target instanceof Element)) return target.constructor.name;
  if (target.id) return `#${target.id}`;
  const parent = target.parentElement;
  const tag = target.tagName.toLowerCase();
  return parent ? `${nameOf(parent)} > ${tag}:${[...parent.children].indexOf(target)}` : `떨어진 ${tag}.${target.className}`;
}

/** 화면 요소가 `addEventListener` 를 물려받는 자리. happy-dom 의 것은 전역 `EventTarget` 과 다르다. */
function homeOfListen(): { addEventListener: Listen } {
  let home: object = document.body;
  while (!Object.getOwnPropertyDescriptor(home, 'addEventListener')) home = Reflect.getPrototypeOf(home)!;
  return home as { addEventListener: Listen };
}

/** `run` 이 도는 동안 건 듣기를 `이름 · 일` 로 돌려준다. 같은 자리에 건 것은 건 차례대로다.
    `window` 와 `document` 는 `openWizard` 가 이미 지켜보고 있어 거기 적힌 것을 읽는다. */
export async function listenersOf(run: () => Promise<unknown>): Promise<string[]> {
  const heard: Heard[] = [], home = homeOfListen(), real = home.addEventListener;
  const pages = [window, document].map((target) => ({ target, calls: vi.mocked(target.addEventListener as Listen).mock.calls, from: 0 }));
  pages.forEach((one) => { one.from = one.calls.length; });
  home.addEventListener = function (this: EventTarget, type, listener, options) {
    if (this !== window && this !== document) heard.push({ target: this, type, how: howOf(options) });
    real.call(this, type, listener, options);
  };
  try { await run(); } finally { home.addEventListener = real; }
  pages.forEach(({ target, calls, from }) => { calls.slice(from).forEach(([type, , options]) => { heard.push({ target, type, how: howOf(options) }); }); });
  return heard.map((one) => `${nameOf(one.target)} · ${one.type}${one.how}`);
}
