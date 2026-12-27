/** 한 도면을 같이 작업하는 사람들을 읽는 도구. 이름 줄은 서버가 지어 준 글만 쓴다. */

import { attr, safeJsonParse } from '../lib/dom';
import { cfg } from '../lib/home';
import type { CrewView } from '../lib/links';
import { partNow } from './claim-block';
import { sinceAt, sinceText } from './claim-dates';

export const LABEL = cfg.label || '';
/** 재단은 '기본', 조립은 '조립 없음'처럼 파트마다 다른 글. */
export const BASIC = cfg.basic ?? {};

/** 카드에 적혀 있는 같이 작업하는 사람들. 없으면 빈 객체다. */
export const crewOf = (card: Element | null): CrewView => (card ? safeJsonParse<CrewView>(attr(card, 'data-pp-crew'), {}) : {});

/** 여러 파트가 섞인 화면의 카드에는 제 파트가 적혀 있다. */
export const partOf = (card: Element): string => attr(card, 'data-part') || partNow() || '';

/** 몇 사람이 완료했는지. 아무도 안 했으면 빈 글이다. */
export const half = (view: CrewView): string => (view.d ? `${LABEL} ${view.d}/${view.n} 완료` : '');

/** 오늘 시작했으면 시각을, 그 전이면 날을 적는다. */
export function since(day?: string | null, iso?: string | null): string {
  const old = sinceText(day ?? '');
  if (old) return old;
  const at = sinceAt(iso ?? '');
  return at ? `${at.split(' ')[1]}부터` : '';
}

/** 재단은 한 도면에 [기본]과 작업이 같이 있을 수 있다. 조립의 '조립 없음'은 그렇지 않다. */
export const besideWork = (card: Element): boolean => partOf(card) === 'cut' && Boolean(BASIC.word);
