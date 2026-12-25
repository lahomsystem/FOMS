/**
 * 한 구역이 만든 창이나 함수를 다른 구역의 화면이 쓰게 한다.
 * 화면 스크립트는 파일마다 따로 묶여 모듈 변수가 이어지지 않으므로 window 의 `fomsHub` 한 자리에 모은다.
 * 옛 전역 이름이 있던 것은 그 이름을 그대로 쓴다. 그래야 옛 코드로 도는 구역과도 서로 찾는다.
 */

import type { Stop } from './screen';

interface Hub {
  offered: Map<string, unknown>;
  /** 새 코드가 이름을 넘겨받기 전에 옛 스크립트가 먼저 걸어 두었던 이름. */
  takenOver: Set<string>;
}

type WithHub = Window & { fomsHub?: Hub };

const OFFERED = 'foms:offered';

const NATIVE = /\{\s*\[native code\]\s*\}\s*$/;

const hub = (): Hub => (window as WithHub).fomsHub ??= { offered: new Map(), takenOver: new Set() }; // noqa: FOMS1 — 따로 묶인 스크립트가 함께 볼 자리

/** 스크립트가 window 에 걸어 둔 것. 이름만 부르면 id 가 같은 화면 요소나 `open` 같은 브라우저 함수도 나오므로 가려낸다. */
function hungByScript(name: string): unknown {
  const property = Object.getOwnPropertyDescriptor(window, name);
  if (!property?.enumerable) return undefined;
  const source = property.get ?? property.value;
  // bind 로 만든 함수도 속이 가려져 있지만 이름이 `bound ` 로 시작한다.
  if (typeof source === 'function' && !source.name.startsWith('bound ') && NATIVE.test(Function.prototype.toString.call(source))) return undefined;
  return Reflect.get(window, name);
}

/** 이 탭에서 옛 스크립트가 그 이름을 건 적이 있는지 본다. 새 코드가 같은 이름으로 내놓은 것은 치지 않는다. */
export function oldScriptRan(name: string): boolean {
  const { offered, takenOver } = hub();
  if (takenOver.has(name)) return true;
  const hung = hungByScript(name);
  return hung !== undefined && hung !== offered.get(name);
}

/** 내놓는다. 화면을 떠나도 남으므로 화면 요소를 붙들고 있으면 안 된다. 옛 스크립트도 부르는 것이면 `forOldScripts` 를 켠다. */
export function offer<T>(name: string, value: T, { forOldScripts = false } = {}): void {
  if (forOldScripts && oldScriptRan(name)) hub().takenOver.add(name);
  hub().offered.set(name, value);
  if (forOldScripts) window[name as never] = value as never; // noqa: FOMS1 — 아직 옛 이름으로 부르는 스크립트가 있다
  document.dispatchEvent(new CustomEvent(OFFERED, { detail: name }));
}

/** 내놓은 것을 찾는다. 없으면 옛 스크립트가 window 에 걸어 둔 것을 찾고, 그것도 없으면 null 이다. */
export function ask<T>(name: string): T | null {
  return (hub().offered.get(name) ?? hungByScript(name) ?? null) as T | null;
}

/** 있으면 바로, 없으면 누가 내놓을 때 한 번 부른다. 옛 스크립트가 나중에 거는 것은 알 수 없으니 그때는 쓸 때 `ask` 로 찾는다. */
export function whenOffered<T>(name: string, listener: (value: T) => void): Stop {
  const stop = (): void => document.removeEventListener(OFFERED, look);
  const look = (): void => {
    const value = ask<T>(name);
    if (value === null) return;
    stop();
    listener(value);
  };
  document.addEventListener(OFFERED, look);
  look();
  return stop;
}
