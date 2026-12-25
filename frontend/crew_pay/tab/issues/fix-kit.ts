/** 고치기 칸에 쓰는 단추와 입력 칸, 저장을 한 번만 하게 막는 도우미. */

import { add, make } from '../dom';
import type { Child } from '../dom';
import { reload } from '../load';
import { groupDigits } from '../number-box';
import { toast } from '../toast';
import type { Cell, Issue } from './types';

export interface Option {
  value: string;
  text: string;
}

const BUTTON_CLASS = { plain: '', main: ' s-ipi-btn--pri', small: ' s-ipi-btn--sm' } as const;

export function cardButton(text: string, look: keyof typeof BUTTON_CLASS, onClick: () => void): HTMLButtonElement {
  const button = make('button', `s-ops-btn s-ipi-btn${BUTTON_CLASS[look]}`, text);
  button.type = 'button';
  button.addEventListener('click', onClick);
  return button;
}

export function option(value: string, text: string): HTMLOptionElement {
  const node = make('option', '', text);
  node.value = value;
  return node;
}

/** 고르는 칸. 맨 위에 아직 고르지 않았다는 줄이 있다. */
export function picker(label: string, first: string, options: readonly Option[]): HTMLSelectElement {
  const box = make('select', 's-ipi-in');
  box.setAttribute('aria-label', label);
  return add(box, option('', first), ...options.map(({ value, text }) => option(value, text)));
}

export function textBox(label: string, placeholder: string, mode: 'text' | 'numeric' | 'decimal' = 'text'): HTMLInputElement {
  const box = make('input', 's-ipi-in');
  box.type = 'text';
  box.inputMode = mode;
  box.placeholder = placeholder;
  box.setAttribute('aria-label', label);
  if (mode === 'numeric') groupDigits(box);
  return box;
}

export function fixRow(...children: readonly Child[]): HTMLDivElement {
  return add(make('div', 's-ipi-fix'), ...children);
}

function say(side: HTMLElement, text: string): void {
  let line = side.querySelector<HTMLElement>('.s-ipi-msg');
  if (!line) {
    line = make('p', 's-ipi-msg');
    line.setAttribute('role', 'alert');
    side.appendChild(line);
  }
  line.textContent = text;
  line.hidden = !text;
}

/** 칸의 단추를 모두 잠그고 저장한다. 저장하는 동안 또 누른 것은 버리고, 틀리면 까닭을 카드 안에 적는다. */
export async function saveOnce(side: HTMLElement, save: () => Promise<void>): Promise<void> {
  if (side.dataset.busy) return;
  const buttons = side.querySelectorAll('button');
  side.dataset.busy = '1';
  buttons.forEach((button) => { button.disabled = true; });
  say(side, '');
  try {
    await save();
  } catch (error) {
    say(side, (error as Error).message);
  } finally {
    delete side.dataset.busy;
    buttons.forEach((button) => { button.disabled = false; });
  }
}

/** 알림을 띄우고 카드를 고친 것으로 바꾼 뒤 달 자료를 다시 받는다. */
export function finish({ tab, done }: Cell, text: string): void {
  toast(tab.root, text);
  done(text, { reloads: true });
  void reload(tab);
}

export interface Visit {
  day?: string | null;
  orderId?: number | null;
  worker?: string | null;
  /** 일정표에 적힌 기사님 칸. */
  slot: string;
  /** 갈아 끼울 옛 기록. */
  entryId?: number | null;
}

/** AS 방문을 정하는 기록. */
export function visitEntry(visit: Visit, decided: object): object {
  return {
    kind: 'AS_VISIT',
    work_date: visit.day,
    order_id: visit.orderId,
    worker_name: visit.worker,
    slot_worker: visit.slot,
    ...decided,
    ...(visit.entryId ? { replaces: visit.entryId } : {}),
  };
}

/** 정할 때의 품목 이름과 자수. 뒤에 품목이 바뀌면 서버가 이것으로 알아챈다. */
export function snapshotOf(issue: Issue): object {
  return { item_name: issue.item_name, item_units: issue.item_units };
}
