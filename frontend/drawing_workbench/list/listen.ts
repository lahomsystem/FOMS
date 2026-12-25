/** 듣기를 걸면서 떼는 일을 적어 둔다. 목록을 다시 켤 때 앞서 건 것을 한꺼번에 뗀다. */
import type { Stop } from '../../shell/screen';

export type Listen = <E extends Event>(target: EventTarget, name: string, listener: (e: E) => void) => void;

export interface Listeners {
  listen: Listen;
  stopAll: Stop;
}

export function newListeners(): Listeners {
  let stops: Stop[] = [];
  return {
    listen: (target, name, listener) => {
      const handler = listener as (e: Event) => void;
      target.addEventListener(name, handler);
      stops.push(() => target.removeEventListener(name, handler));
    },
    stopAll: () => {
      stops.forEach((stop) => stop());
      stops = [];
    },
  };
}
