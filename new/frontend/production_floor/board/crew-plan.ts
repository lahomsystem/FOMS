/** 여럿이 같이 작업하는 도면의 확인 창에 적을 글. 토씨가 붙는 이름은 서버가 지어 준 글을 쓴다. */

import { attr } from '../lib/dom';
import { cfg } from '../lib/home';
import { type Choice, type CrewView, modal, type ModalPlan } from '../lib/links';
import { BASIC, crewOf, half, LABEL, since } from './crew-view';

type Person = NonNullable<CrewView['people']>[number];
type Plan = ModalPlan | null;

const NAME = cfg.me || '';
/** 제 파트만 보는 직원의 화면. 반장과 관리자가 아니다. */
const MINE = cfg.mode === 'part';

const isMe = (person: Person): boolean => String(person.uid) === String(cfg.me_id);

/** 나 말고 아직 끝내지 않은 사람. */
const othersLeft = (view: CrewView): Person[] => (view.people ?? []).filter((person) => !person.done && !isMe(person));

function joinBasic(card: Element): ModalPlan {
  const by = attr(card, 'data-done-name');
  return {
    title: `${LABEL} 같이 작업할까요?`, line: `${BASIC.word}${by ? ` · ${by}` : ''} → ${NAME} 작업 중`, run: `${LABEL} 같이 작업`, tone: 'need',
    note: `${BASIC.word} 표시는 그대로 남아요.`,
  };
}

const basicBeside = ({ who }: CrewView): ModalPlan => ({
  title: BASIC.ask ?? '', line: `${who} 작업 중 → ${who} 작업 중 · ${BASIC.word} ${NAME}`, run: BASIC.word, tone: 'basic',
});

function joinPlan(view: CrewView): ModalPlan {
  const at = since(view.day, view.at);
  const all = (view.n || 0) + 1 === 2 ? '두 사람 모두' : '모두';
  return {
    title: `${LABEL} 같이 작업할까요?`, line: `${view.who || '다른 사람'} 작업 중 → ${view.join || NAME} 작업 중`, run: `${LABEL} 같이 작업`, tone: 'need',
    note: `${view.who_subj || '다른 사람이'} ${at ? `${at} ` : ''}작업 중인 도면이에요. 같이 작업하면 ${all} [${LABEL} 완료]를 눌러야 완료돼요.`,
  };
}

function swapPlan(view: CrewView, person: Person): ModalPlan {
  const { name, swap, uid, subj, at } = person;
  const dialog = modal();
  return {
    title: `담당을 ${name}에서 ${dialog?.toward(NAME)} 바꿀까요?`, line: `담당 ${view.who} → 담당 ${swap}`, run: '담당 바꾸기', tone: 'taken', target: uid,
    note: `${dialog?.heldSince(null, subj, at)} 바꾸기 전에 ${name}에게 말해 주세요.`,
  };
}

/** 누구와 담당을 바꿀지 고르는 창. 바꿀 사람이 하나면 고르지 않고 바로 묻는다. */
function takeoverPlan(view: CrewView): Plan {
  const left = othersLeft(view);
  const [only] = left;
  if (!only) return null;
  if (left.length === 1) return swapPlan(view, only);
  return {
    title: '누구와 담당을 바꿀까요?', note: '완료를 누른 사람은 바꿀 수 없어요.', line: `담당 ${view.who}`, run: MINE ? '담당 바꾸기' : '다음',
    tone: 'taken', locked: true, next: MINE ? null : 'give',
    who: left.map(({ uid, name, day, at, swap }) => ({
      uid, text: `${name} · ${since(day, at)} 작업 중`, line: `담당 ${view.who}${MINE ? ` → 담당 ${swap}` : ''}`,
    })),
  };
}

/** 반장이 고를 일. */
function leadChoices(view: CrewView, me: Person[], left: Person[]): Choice[] {
  const seats = [...me, ...left];
  const choices: Choice[] = me.length ? [['release', '시작 취소', 'release']] : [];
  for (const { name, uid } of left) choices.push(['remove', `${name} 시작 취소`, 'release', uid]);
  if (seats.length === 1) choices.push(['give', '담당 바꾸기 ›', 'taken', seats[0]?.uid, true]);
  else if (left.length) choices.push(['takeover', '담당 바꾸기 ›', 'taken', null, true]);
  if (view.me === 'none') choices.push(['join', '같이 작업', 'join', null, true]);
  choices.push(['check', left.length ? '대신 완료' : `${LABEL} 완료`, 'done']);
  return choices;
}

function heldPlan(view: CrewView, card: HTMLElement): ModalPlan {
  const me = view.me === 'held' ? (view.people ?? []).filter(isMe) : [];
  const title = view.d ? null : modal()?.heldTitle(card, view.who as string);
  return {
    title: title ?? `${view.who} 작업 중`, line: '', run: '', tone: 'taken', choices: leadChoices(view, me, othersLeft(view)),
    note: view.d ? `${half(view)} — ${view.done} 완료 · ${view.left} 작업 중` : '',
  };
}

/** 남이 아직 작업 중일 때의 내 [완료]. */
function donePlan(view: CrewView): Plan {
  if (view.me !== 'held' || !view.others_left) return null;
  const others = view.others_left_subj;
  return {
    title: `${LABEL} 완료할까요?`, line: `작업 중 → ${LABEL} ${Number(view.d) + 1}/${view.n} 완료 · ${NAME}`, run: `${LABEL} 완료`, tone: 'done',
    note: `${others} 아직 작업 중이라 ${others} 완료해야 도면이 완료돼요.`,
  };
}

/** 같이 작업하던 내 [시작 취소]. 남은 사람이 모두 끝냈으면 도면이 완료된다. */
function releasePlan(view: CrewView): Plan {
  const { me, n = 0, d, who, done, people = [] } = view;
  if (me !== 'held' || n <= 1) return null;
  const completes = d === n - 1;
  const after = completes ? `${LABEL} 완료 · ${done}` : `${people.find(isMe)?.drop || ''} 작업 중`;
  return {
    title: `${LABEL} 시작을 취소할까요?`, run: `${LABEL} 시작 취소`, tone: 'release', line: `${who} 작업 중 → ${after}`,
    note: completes ? '남은 사람이 모두 완료라 도면이 완료돼요.' : '',
  };
}

/** 완료를 취소하면 어떻게 바뀌는지. 여기서 정할 창이 아니면 null 이다. */
function undoLine(view: CrewView, state: string): string | null {
  if (state === 'need') return view.me === 'done' ? `${half(view)} → 작업 중 · ${NAME}` : null;
  if (state !== 'done') return null;
  if (view.once && !MINE) return `${LABEL} 완료 → 미정`;
  return view.me === 'done' && MINE ? null : `${LABEL} 완료 → ${view.who} 작업 중`;
}

function undoPlan(view: CrewView, state: string): Plan {
  const line = undoLine(view, state);
  if (line === null) return null;
  const plan = { title: `${LABEL} 완료를 취소할까요?`, line, run: `${LABEL} 완료 취소`, tone: 'need' };
  // 작업 중인 도면에서는 반장도 제 몫만 되돌린다.
  return state === 'need' ? { ...plan, target: Number(cfg.me_id) } : plan;
}

const WHILE_WORKING: Record<string, (view: CrewView, card: HTMLElement) => Plan> = {
  takeover: takeoverPlan, held: heldPlan, done: donePlan, release: releasePlan,
};

/** 같이 작업하는 도면의 창 글. null 이면 확인 창이 혼자 작업할 때의 글을 쓴다. */
export function planFor(action: string, card: HTMLElement): Plan {
  const view = crewOf(card);
  const state = attr(card, 'data-state');
  if (action === 'join') return state === 'basic' ? joinBasic(card) : joinPlan(view);
  if (action === 'basic' && state === 'need') return basicBeside(view);
  if (!view.n) return null;
  if (action === 'undo') return undoPlan(view, state);
  return state === 'need' ? WHILE_WORKING[action]?.(view, card) ?? null : null;
}
