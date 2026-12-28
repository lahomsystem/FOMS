/** 쓰기 화면이 `data-notice` 로 받는 공지. */
import type { Picked } from './audience';
import type { Photo } from './images';

export interface Notice {
  id?: number;
  title?: string;
  body?: string;
  audience?: Partial<Picked>;
  display_mode?: string;
  pinned?: boolean;
  starts_at?: string;
  ends_at?: string;
  images?: Photo[];
  /** 맡아 둔 글을 되살린 것이면 참이다. 새 공지에는 `id` 가 없어 이것으로 가린다. */
  draft?: boolean;
}

/** 읽지 못하면 빈 공지로 본다. */
export function readNotice(root: HTMLElement): Notice {
  try {
    const value: unknown = JSON.parse(root.getAttribute('data-notice') || '{}');
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch {
    return {};
  }
}
