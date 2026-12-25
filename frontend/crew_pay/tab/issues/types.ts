/** 확인 필요 목록의 답. */

import type { Amount } from '../line-types';
import type { Tab } from '../state';

/** 확인할 것 하나. 하루 전체의 문제면 주문과 품목이, 한 달 전체의 문제면 날짜도 비어 있다. */
export interface Issue {
  day?: string | null;
  worker?: string | null;
  order_id?: number | null;
  order_no?: string | null;
  item_ref?: string | null;
  item_name?: string | null;
  item_units?: Amount;
  /** 이 문제에 걸린 옛 기록의 번호. 새로 정하면 갈아 끼운다. */
  entry_id?: number | null;
  customer_name?: string | null;
  address?: string | null;
}

/** 같은 까닭으로 모은 묶음. */
export interface IssueKind {
  code: string;
  reason: string;
  /** 서버가 센 건수. 목록이 길면 `items` 보다 많다. */
  count?: number;
  /** 합계에서 빠진 것. */
  left_out?: string;
  /** 어떻게 푸는지. */
  how?: string;
  items?: Issue[];
}

export interface IssueList {
  kinds?: IssueKind[];
}

export interface FixResult {
  /** 알려만 주고 카드는 그대로 둔다. */
  keep?: boolean;
  /** 달 자료를 다시 받는 일을 고친 쪽이 맡는다. */
  reloads?: boolean;
}

/** 고치기 칸 하나를 그릴 때 쓰는 것. */
export interface Cell {
  tab: Tab;
  kind: IssueKind;
  issue: Issue;
  side: HTMLElement;
  /** 고친 뒤 부른다. 카드에 남길 글을 준다. */
  done(text: string, result?: FixResult): void;
}

/** 서버가 자수를 알려 준 품목인지 본다. */
export function hasUnits(issue: Issue): boolean {
  return issue.item_units !== null && issue.item_units !== undefined && issue.item_units !== '';
}
