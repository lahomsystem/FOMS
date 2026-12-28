/** 화면을 갈아 끼워도 이어져야 하는 값. 화면 스크립트는 그때마다 처음부터 다시 돌아 모듈 변수로는 이을 수 없다. */
import { ask, offer } from '../../shell/hub';

/** 처음 부르면 `first` 를 두고, 그 뒤로는 같은 물건을 돌려준다. 값만 담고 화면 요소는 담지 않는다. */
export function kept<T extends object>(name: string, first: T): T {
  const before = ask<T>(name);
  if (before) return before;
  offer(name, first);
  return first;
}

/** 이 문서에서 처음 부를 때만 참. 화면을 갈아 끼운 뒤에는 다시 하지 않는 준비에 쓴다. */
export function firstTime(name: string): boolean {
  const mark = kept(name, { done: false });
  const first = !mark.done;
  mark.done = true;
  return first;
}
