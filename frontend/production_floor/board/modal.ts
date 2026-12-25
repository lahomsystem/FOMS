/** 도면 카드의 확인 창을 띄우고 닫는다. 저장은 카드 쪽이 한다. */

import { offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { type Modal, type ModalPlan, board, cards } from '../lib/links';
import { box, closeButton, nextTurn, parts, runButton, setText, turnNow } from './modal-box';
import { listenDirect, pickPerson } from './modal-choices';
import { askComplete, fill, setBusy, showError, showLost } from './modal-draw';
import { listItem } from './modal-item';
import { bulkPlan, firstLine, heldSince, heldTitle, nowLine, ownerNote, planFor, toward } from './modal-words';

interface Opened {
  opener: Element | null;
  /** 창을 연 카드. 저장하면 카드 칸이 다시 그려져 단추를 새로 찾아야 한다. */
  key: [orderId: string, drawing: string] | null;
  act: string | null;
  /** 창이 떠 있는 동안 못 누르게 막은 뒤쪽 화면. */
  behind: HTMLElement[];
}

let opened: Opened | null = null;

function blockBehind(): HTMLElement[] {
  const siblings = Array.from((box.parentNode as HTMLElement).children) as HTMLElement[];
  const behind = siblings.filter((node) => node !== box && !node.inert);
  for (const node of behind) node.inert = true;
  return behind;
}

/** 이미 떠 있으면 처음 연 단추를 그대로 기억한 채 글만 바꾼다. */
function open(plan: ModalPlan, items: Node[], opener: Element | null, card: HTMLElement | null): void {
  opened ??= {
    opener,
    key: card && [attr(card, 'data-order-id'), attr(card, 'data-key')],
    act: opener && opener.getAttribute('data-pp-act'),
    behind: blockBehind(),
  };
  fill(plan, items, plan.body);
  box.hidden = false;
  box.classList.add('is-open');
  closeButton().focus();
}

/** 문서에 있어도 숨은 칸에는 초점을 줄 수 없다. */
const isShown = (node: HTMLElement | null | undefined): boolean => (
  !!node && document.contains(node) && node.offsetParent !== null && !node.closest('[hidden]'));

/** 연 단추로 초점을 돌린다. 사라졌으면 같은 카드의 단추, 그것도 없으면 늘 보이는 판 머리의 고른 칸이다. */
function focusBack({ opener, key, act }: Opened): void {
  const card = key && cards()?.find(key[0], key[1])[0];
  const inCard = [`[data-pp-act="${act}"]`, '[data-pp-actbox] button', '.pp-sheetlink'].map((selector) => card?.querySelector<HTMLElement>(selector));
  const tab = root.querySelector<HTMLElement>('.fph-parts:not([hidden]) [data-pp-view].is-on');
  [opener as HTMLElement | null, ...inCard, tab].find(isShown)?.focus();
}

function close(): void {
  nextTurn();
  box.classList.remove('is-open', 'is-lost');
  box.hidden = true;
  if (!opened) return;
  for (const node of opened.behind) node.inert = false;
  focusBack(opened);
  opened = null;
}

/** Tab 으로 창 밖에 나가지 않게 끝에서 처음으로 돌린다. */
function keepTabInside(event: KeyboardEvent): void {
  if (event.key !== 'Tab' || box.hidden) return;
  const list = parts<HTMLButtonElement>('button, a[href]').filter((node) => !node.hidden && !node.disabled && node.offsetParent !== null);
  const [first] = list;
  const last = list[list.length - 1];
  const edge = event.shiftKey ? first : last;
  if (!edge || document.activeElement !== edge) return;
  event.preventDefault();
  (event.shiftKey ? last : first)?.focus();
}

export function startModal(): void {
  if (!board() || !box) return;
  listenDirect();
  box.addEventListener('keydown', keepTabInside);
  offer<Modal>('FomsPartsModal', {
    plan: planFor, bulkPlan, ownerNote, firstLine, listItem, open, close, busy: setBusy, error: showError, lost: showLost, nowLine,
    complete: askComplete, pick: pickPerson, heldSince, heldTitle, toward, turn: turnNow, runBtn: runButton, setText,
  });
}
