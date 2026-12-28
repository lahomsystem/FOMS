/** 옛 스크립트와 같은 이름의 표시를 세워, 옛것과 함께 실려도 한쪽만 처리기를 단다. */

import { ask, offer } from '../../shell/hub';

export function once(mark: string, bind: () => void): void {
  if (ask(mark)) return;
  offer(mark, true, { forOldScripts: true });
  bind();
}
