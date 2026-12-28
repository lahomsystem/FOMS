/** 생산 첫 화면의 뿌리와 도면 판 설정. 화면을 갈아 끼울 때마다 스크립트가 새로 돌아 이 값도 새로 읽힌다. */

import { safeJsonParse } from './dom';

/** 파트마다 다른 '기본' 단추 글. */
export interface BasicWords {
  word?: string;
  undo?: string;
  [name: string]: string | undefined;
}

export interface BoardConfig {
  mode?: 'part' | 'admin' | 'sub' | 'view';
  part?: string;
  label?: string;
  me?: string;
  me_id?: number | string;
  today?: string;
  writable?: boolean;
  view_only?: boolean;
  /** 카드를 담으면 옮겨 가는 탭. */
  flow?: { tab?: 'mine' | 'crew'; mine_href?: string } | null;
  basic?: BasicWords;
  pen?: { can_write?: boolean; [name: string]: unknown };
  done_block?: Record<string, unknown>;
}

/** 이 스크립트는 생산 첫 화면에만 실린다. 뿌리가 없으면 `startHome` 이 아무것도 시작하지 않는다. */
export const root = document.querySelector<HTMLElement>('[data-foms-prod-home]') as HTMLElement;

const holder = root?.querySelector('[data-foms-parts-config]') ?? null;

export const hasBoard = holder !== null;

export const cfg: BoardConfig = holder ? safeJsonParse<BoardConfig>(holder.getAttribute('data-foms-parts-config'), {}) : {};
