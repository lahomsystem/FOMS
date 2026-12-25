/** 도면 카드의 확인 창에 적을 글. */

import { attr } from '../lib/dom';
import { cfg } from '../lib/home';
import { type CrewView, type Mark, type ModalPlan, crew } from '../lib/links';
import { josa } from './claim-block';
import { sinceAt } from './claim-dates';

type Card = HTMLElement;

const label = cfg.label ?? '';
const me = cfg.me ?? '';
/** 재단의 '기본'과 조립의 '조립 없음'. 서버가 파트마다 정해 준다. */
const basic = cfg.basic ?? {};
/** 남의 카드도 다루는 반장과 관리자. */
const isLead = cfg.mode === 'admin' || cfg.mode === 'sub';

/** 주문의 첫 도면이면 제작도 함께 시작되는 일. */
const STARTS = ['take', 'basic', 'bulk', 'check'];

const crewOf = (card: Card): CrewView => crew()?.of(card) ?? {};

const holderOf = (card: Card): string => crewOf(card).who || attr(card, 'data-picked-name');

const withSubject = (name: string): string => (name ? josa(name, '가', '이') : '');

/** 이름에 이나 가를 붙인 글. 여럿이 같이 작업하면 서버가 다 지어 준다. */
const holderSubject = (card: Card): string => crewOf(card).who_subj || withSubject(attr(card, 'data-picked-name'));

const isMine = (card: Card): boolean => attr(card, 'data-picked-me') === '1';

/** 이름에 로나 으로를 붙인다. 받침이 ㄹ 이면 로다. */
export function toward(name: string): string {
  const code = name.charCodeAt(name.length - 1) - 0xAC00;
  const final = code >= 0 && code < 11172 ? code % 28 : -1;
  return name + (final === 0 || final === 8 ? '로' : '으로');
}

const fromText = (iso: string): string => {
  const at = sinceAt(iso);
  return at ? `${at}부터 ` : '';
};

/** 누가 언제부터 작업 중인지 한 줄. `subject` 와 `iso` 를 비우면 카드에서 읽는다. */
export function heldSince(card: Card | null, subject?: string, iso?: string): string {
  const holder = subject || (card ? holderSubject(card) : '');
  if (!holder) return '';
  return `${holder} ${fromText(iso || (card ? attr(card, 'data-picked-at') : ''))}작업 중인 도면이에요.`;
}

export const heldTitle = (card: Card, names: string): string => `${names} ${fromText(attr(card, 'data-picked-at'))}작업 중`;

/** 반장이 아직 아무도 맡지 않은 카드를 시작하면 이미 끝난 작업을 바로 완료할 수도 있다. */
const takePlan = (card: Card): ModalPlan => ({
  title: `${label} 시작할까요?`, line: `미정 → 작업 중 · ${me}`, run: `${label} 시작`, tone: 'need',
  direct: isLead && attr(card, 'data-state') === 'none',
});

const basicPlan = (): ModalPlan => ({ title: basic.ask as string, line: `미정 → ${basic.word} · ${me}`, run: basic.word, tone: 'basic' });

function donePlan(card: Card): ModalPlan {
  const from = attr(card, 'data-state') === 'none' ? '미정' : '작업 중';
  return { title: `${label} 완료할까요?`, line: `${from} → ${label} 완료 · ${me}`, run: `${label} 완료`, tone: 'done' };
}

function releasePlan(card: Card): ModalPlan {
  const holder = holderOf(card) || '다른 사람';
  const { basic: basicBy } = crewOf(card);
  // 기본으로 처리한 사람도 있던 카드는 미정이 아니라 기본으로 돌아간다.
  const back = basicBy ? `${basic.word} · ${basicBy}` : '미정';
  const run = `${label} 시작 취소`;
  if (isMine(card)) return { title: `${label} 시작을 취소할까요?`, line: `담당 ${me} → ${back}`, run, tone: 'release' };
  return { title: `${holder} ${label} 시작을 취소할까요?`, line: `담당 ${holder} → ${back}`, run, tone: 'release', note: heldSince(card) };
}

function takeoverPlan(card: Card): ModalPlan {
  const holder = holderOf(card) || '다른 사람';
  const tell = attr(card, 'data-picked-name') ? ` 바꾸기 전에 ${holder}에게 말해 주세요.` : '';
  return {
    title: `담당을 ${holder}에서 ${toward(me)} 바꿀까요?`, line: `담당 ${holder} → 담당 ${me}`, run: '담당 바꾸기', tone: 'taken',
    note: heldSince(card) + tell,
  };
}

const heldPlan = (card: Card): ModalPlan => ({
  title: heldTitle(card, holderOf(card) || '다른 사람'), line: '', run: '', tone: 'taken',
  choices: [['release', '시작 취소', 'release'], ['give', '담당 바꾸기 ›', 'taken', null, true], ['done', '대신 완료', 'done']],
});

function undoPlan(card: Card): ModalPlan {
  if (attr(card, 'data-state') === 'basic') {
    return { title: basic.undo_ask as string, line: `${basic.word} → 미정`, run: basic.undo, tone: 'unbasic' };
  }
  return { title: `${label} 완료를 취소할까요?`, line: `${label} 완료 → 작업 중 · ${me}`, run: `${label} 완료 취소`, tone: 'need' };
}

const PLANS: Record<string, (card: Card) => ModalPlan> = {
  take: takePlan, basic: basicPlan, done: donePlan, check: donePlan, release: releasePlan, takeover: takeoverPlan, held: heldPlan,
};

/** 카드의 단추를 눌렀을 때 열 창. 여럿이 같이 작업하는 카드의 글은 그 부품이 먼저 짓는다. */
export const planFor = (action: string, card: Card): ModalPlan => crew()?.plan(action, card) ?? (PLANS[action] ?? undoPlan)(card);

export function bulkPlan(list: Card[]): ModalPlan {
  const run = `${list.length}장 ${basic.toward}`;
  return { title: `${list.length}장을 ${basic.toward} 할까요?`, line: `미정 → ${basic.word} · ${me}`, run, tone: 'basic' };
}

function finishedNote(card: Card, state: string): string {
  if (attr(card, 'data-done-me') === '1') return '';
  const together = state === 'done' ? crewOf(card).done_subj as string | undefined : '';
  const by = together || withSubject(attr(card, 'data-done-name'));
  if (!by) return '';
  return state === 'basic' ? `${by} ${basic.toward} 한 도면이에요` : `${by} 완료한 도면이에요`;
}

/** 반장과 관리자가 남이 맡았거나 끝낸 카드를 누르면 누구 것인지 알린다. */
export function ownerNote(card: Card): string {
  if (!isLead) return '';
  const state = attr(card, 'data-state');
  if (state === 'done' || state === 'basic') return finishedNote(card, state);
  const holder = state === 'need' && !isMine(card) ? holderSubject(card) : '';
  return holder ? `${holder} 작업 중인 도면이에요` : '';
}

export function firstLine(action: string, list: Card[]): string {
  const first = list.some((card) => attr(card, 'data-pp-first') === '1');
  return first && STARTS.includes(action) ? '이 주문 첫 도면이라 제작 시작도 같이 돼요.' : '';
}

/** 저장이 거절됐을 때 서버가 알려 준 지금 모습. */
export function nowLine(mark: Mark | null | undefined): string {
  if (!mark) return '';
  const { who, done } = mark.crew ?? {};
  const by = (name: string | null | undefined): string => (name ? ` · ${name}` : '');
  if (mark.state === 'need') return `지금: ${who || mark.picked_by_name || '다른 사람'} 작업 중`;
  if (mark.state === 'done') return `지금: ${label} 완료${by(done || mark.done_by_name)}`;
  if (mark.state === 'basic') return `지금: ${basic.word}${by(mark.done_by_name)}`;
  return '지금: 담당 미정';
}
