/** 화면을 갈아 끼워도 문서는 그대로라, 문서에 거는 듣기는 탭에서 처음 한 번만 건다. */
import { ask, offer } from '../../shell/hub';

/** 옛 목록 스크립트와 같은 이름을 써서, 옛 화면을 보던 탭에 새 화면이 들어와도 두 번 걸리지 않는다. */
const BOUND = '__FOMS_ORDERS_INDEX_BOUND';

/** 이 탭에서 처음 부를 때만 `listen` 을 부른다. */
export function listenOnce(listen: () => void): void {
  if (ask<boolean>(BOUND)) return;
  offer(BOUND, true, { forOldScripts: true });
  listen();
}
