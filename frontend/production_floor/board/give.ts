/** 담당을 바꾸거나 반장이 시작할 때, 창에서 도면을 받을 사람을 고른다. 목록은 읽기만 하고 저장은 카드 쪽이 한다. */

import { reasonText } from '../../shell/api';
import { offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { cfg, root } from '../lib/home';
import { type Give, type Modal, type ModalPlan, type Pending, board, crew, modal } from '../lib/links';
import { raw } from '../lib/words';

const PEOPLE_URL = '/api/production/part-marks/receivers';
const WAIT_MS = 3000;
const BODY = '[data-pp-modal-body]';
const WAITING = '받을 사람을 불러오는 중…';
const FAILED = '받을 사람을 못 불러왔어요. 닫고 다시 눌러 주세요.';
const NOBODY_ELSE = '이 도면을 받을 수 있는 다른 사람이 없어요.';

interface Receiver {
  user_id: number;
  name: string;
  /** 고르면 창에 보일 줄. 서버가 준 글 그대로 쓴다. */
  line?: string;
  me?: boolean;
}

interface Reply {
  success?: boolean;
  data?: { people?: Receiver[] };
  error?: string;
}

/** 창에 적을 글. `seat` 는 자리를 내줄 사람이고, 비었으면 아직 작업 중인 한 사람이다. */
function planOf(win: Modal, card: HTMLElement, seat: unknown): ModalPlan {
  const me = String(cfg.me_id);
  const { people = [], who } = crew()?.of(card) ?? {};
  const wanted = seat == null ? null : String(seat);
  const left = people.filter((one) => !one.done && (wanted === me || String(one.uid) !== me));
  const from = left.find((one) => String(one.uid) === wanted) ?? (left.length === 1 ? left[0] : undefined);
  return {
    title: '누구에게 줄까요?',
    line: `담당 ${who || attr(card, 'data-picked-name') || '미정'}`,
    run: '담당 바꾸기',
    tone: 'taken',
    locked: true,
    target: from ? from.uid : null,
    note: from ? win.heldSince(null, from.subj, from.at) : win.heldSince(card),
  };
}

/** 사람 단추 하나. 시작 창(`start`)은 아무도 고르지 않으면 내가 맡으므로 내 단추가 처음부터 눌려 있다. */
function personButton(person: Receiver, start: boolean): HTMLButtonElement {
  const picked = start && !!person.me;
  const node = document.createElement('button');
  node.type = 'button';
  node.className = 'foms-prod-change-modal__btn pp-mbtn pp-mwho';
  node.textContent = person.me ? `나 (${person.name})` : person.name;
  node.setAttribute('data-pp-who', String(person.user_id));
  node.setAttribute('data-pp-give', '');
  node.setAttribute('data-pp-line', start ? `미정 → 작업 중 · ${person.name}` : person.line || '');
  node.setAttribute('aria-pressed', String(picked));
  if (picked) node.classList.add('is-on');
  return person.me ? node : raw(node);
}

function drawPeople(win: Modal, people: Receiver[], start: boolean): void {
  const box = root.querySelector<HTMLElement>('[data-pp-modal-choices]') as HTMLElement;
  const others = people.some((person) => !person.me);
  const shown = start && !others ? [] : people;
  box.textContent = '';
  box.className = 'pp-mchoices pp-mchoices--who pp-mchoices--give';
  box.setAttribute('aria-label', '누구에게 줄지');
  box.append(...shown.map((person) => personButton(person, start)));
  box.hidden = !shown.length;
  if (!start) win.setText(BODY, others ? '' : NOBODY_ELSE);
}

function urlFor(pending: Pending, card: HTMLElement): string {
  const query: Record<string, string> = {
    order_id: attr(card, 'data-order-id'), drawing_key: attr(card, 'data-key'), part: board()?.cfg.part ?? '',
  };
  if (pending.target != null) query.target_user_id = String(pending.target);
  return `${PEOPLE_URL}?${Object.entries(query).map(([name, value]) => `${name}=${encodeURIComponent(value)}`).join('&')}`;
}

/** 답이 JSON 이 아니면 null 이다. 인터넷이 끊기면 던진다. */
async function read(url: string): Promise<Reply | null> {
  const response = await fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
  return response.json().catch(() => null) as Promise<Reply | null>;
}

/** 창이 열릴 때 한 번 받을 사람을 읽는다. `start` 는 반장의 시작 창이고, 목록을 못 받아도 창을 그대로 쓸 수 있다. */
function loadPeople(win: Modal, pending: Pending, card: HTMLElement, start: boolean): void {
  const turn = win.turn();
  let waiting = true;
  // 이미 끝났거나 그사이 창이 닫히고 다른 글로 바뀌었으면 늦은 답을 버린다.
  const settle = (people: Receiver[] | null, error?: string): void => {
    if (!waiting || turn !== win.turn()) return;
    waiting = false;
    if (people) drawPeople(win, people, start);
    if (people || start) return;
    win.setText(BODY, '');
    win.error(reasonText(error) || FAILED);
  };
  if (!start) win.setText(BODY, WAITING);
  window.setTimeout(() => settle(null), WAIT_MS);
  read(urlFor(pending, card)).then((reply) => {
    const people = reply?.success === true ? reply.data?.people : null;
    settle(Array.isArray(people) ? people : null, reply?.error);
  }).catch(() => settle(null));
}

export function startGive(): void {
  const win = modal();
  if (!win || board()?.root !== root || !root.querySelector('[data-pp-modal]')) return;
  offer<Give>('FomsPartsGive', {
    plan: (card, seat) => planOf(win, card, seat),
    load: (pending, card, start) => loadPeople(win, pending, card, start),
  });
}
