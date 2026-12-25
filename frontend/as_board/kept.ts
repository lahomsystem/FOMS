/**
 * 화면을 갈아 끼워도 이어지는 값. 스크립트는 화면마다 처음부터 다시 돌지만, 보내는 중이라는 표시나
 * 적다 만 글은 처음 만든 것을 계속 써야 옛 화면과 같다.
 */
import { ask, offer } from '../shell/hub';

export function kept<Value extends object>(name: string, make: () => Value): Value {
  const found = ask<Value>(name);
  if (found !== null) return found;
  const made = make();
  offer(name, made);
  return made;
}
