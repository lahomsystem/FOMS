/** 검수 사진 창에 모아 둔 사진. 저장을 눌러야 서버로 간다. */

import type { Pending } from '../lib/links';

/** 서버에 있는 사진. */
export interface SavedPhoto {
  id: string;
  url: string;
  thumb?: string;
  mid?: string;
  /** 올린 사람과 때. */
  by?: string;
  at?: string;
  fresh?: undefined;
}

/** 골랐지만 아직 올리지 않은 사진. */
export interface FreshPhoto {
  fresh: true;
  file: File;
  url: string;
  /** 처음 올릴 때 정한 번호. 다시 눌러도 같은 번호로 보내 두 장이 되지 않는다. */
  key?: string;
}

export type Photo = SavedPhoto | FreshPhoto;

export interface Draft {
  card: HTMLElement;
  /** 사진 칸을 그리는 자리. */
  box: HTMLElement;
  /** [검수 완료] 확인 창 안에 연 것인지. 아니면 올리기 창이다. */
  fin: boolean;
  /** 확인 창이 들고 있는 할 일. */
  pending?: Pending;
  items: Photo[];
  /** 뺐지만 서버에는 아직 있는 사진. */
  removed: SavedPhoto[];
  busy: boolean;
  /** 저장을 한 번이라도 눌렀는지. 그 뒤에 온 사진 목록은 옛것이라 쓰지 않는다. */
  sent?: boolean;
}

export const isDirty = (draft: Draft): boolean => draft.removed.length > 0 || draft.items.some((photo) => photo.fresh);
