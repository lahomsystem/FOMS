/** 추천 창의 조각들이 함께 보는 것. 화면을 새로 받아도 이어진다. */

interface Shared {
  /** 추천을 넣거나 뺐다. 화면이 새로 오면 열린 창도 다시 받는다. */
  needsReload: boolean;
  /** 미리 계산해 달라고 부탁하는 중인 것. */
  warming: Set<string>;
  /** 본문 밖으로 옮겨 둔 창. */
  moved: Set<Element>;
}

export const shared: Shared = { needsReload: false, warming: new Set(), moved: new Set() };
