/** 문서와 창에 다는 듣기를 계산기와 함께 거둔다. 셸이 다른 화면으로 갈아 끼울 때 떼지 않으면 열 때마다 쌓인다. */
import { listen } from '../../shell/listen';
import { stopWhenRemoved } from '../../shell/screen';

const leaving = new AbortController();

/** `root` 가 화면에서 떨어져 나가면 {@link hear} 로 단 듣기를 모두 뗀다. */
export function stopHearingWithout(root: HTMLElement): void {
  stopWhenRemoved(root, [() => leaving.abort()]);
}

export function hear<Name extends string>(...[target, type, handler, options]: HearArguments<Name>): void {
  listen(leaving.signal, target, type, handler, options);
}

type HearArguments<Name extends string> = Parameters<typeof listen<Name>> extends [AbortSignal, ...infer Rest] ? Rest : never;
