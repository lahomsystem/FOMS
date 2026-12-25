/** 화면을 새로 받아 스크립트가 다시 돌아도 이어져야 하는 것. */
import { ask, offer } from '../../shell/hub';

interface Shared {
  /** 추천을 넣거나 뺐다. 화면이 새로 오면 열린 창도 다시 받는다. */
  needsReload: boolean;
  /** 미리 계산해 달라고 부탁하는 중인 것. */
  warming: Set<string>;
  /** 본문 밖으로 옮겨 둔 창. */
  moved: Set<Element>;
}

const NAME = 'shipRecommend';

export function shared(): Shared {
  const kept = ask<Shared>(NAME);
  if (kept) return kept;
  const made: Shared = { needsReload: false, warming: new Set(), moved: new Set() };
  offer(NAME, made);
  return made;
}
