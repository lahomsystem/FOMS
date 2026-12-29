/** 물음을 하나씩 차례로 띄우고 고른 답을 기다린다. */
import { askMany, askNext } from '../dialog/next';
import type { Asker } from '../dialog/open';
import { openHold } from '../dialog/open';
import type { Frame } from '../dialog/frame';
import { toastAcrossReload } from '../lib/toast';
import type { Choice, HeldOrder, Question } from '../lib/types';

let last: Promise<unknown> = Promise.resolve();

/** 앞 물음이 끝난 뒤에 묻는다. 창이 하나뿐이라 겹쳐 띄우면 앞 물음이 닫힌다. */
function inTurn<T>(ask: () => Promise<T>): Promise<T> {
  const mine = last.then(ask, ask);
  last = mine.catch(() => undefined);
  return mine;
}

const presser = (): (() => HTMLElement | null) => {
  const pressed = document.activeElement;
  return () => (pressed instanceof HTMLElement && pressed.isConnected ? pressed : null);
};

function choosing(open: (answering: { returnTo: () => HTMLElement | null; onChoose: (choice: Choice, frame: Frame) => void; onClosed: () => void }) => void): Promise<Choice | null> {
  return inTurn(() => new Promise((resolve) => {
    open({
      returnTo: presser(),
      onChoose: (choice, frame) => { frame.finish(); resolve(choice); },
      onClosed: () => resolve(null),
    });
  }));
}

/** 어떻게 넘길지 묻는다. 닫으면 null 이다. */
export const askOne = (order: Question): Promise<Choice | null> => choosing((answering) => askNext(order, answering));

export const askSeveral = (orders: readonly HeldOrder[], move: { completes: boolean; to: string }, about: string): Promise<Choice | null> => (
  choosing((answering) => askMany(orders, move, about, answering)));

/** 저장한 뒤 지금 화면을 새로 읽는다. */
export const reloadAfter: Asker['onSaved'] = (_order, words) => {
  toastAcrossReload(words);
  window.location.reload();
};

/** 보류 창을 띄운다. 그냥 닫으면 끝나고, 보류하면 화면을 새로 읽으므로 끝나지 않는다. */
export const askToHold = (orderId: number): Promise<void> => inTurn(() => new Promise((resolve) => {
  void openHold('hold', orderId, { returnTo: presser(), onSaved: reloadAfter, onClosed: resolve });
}));
