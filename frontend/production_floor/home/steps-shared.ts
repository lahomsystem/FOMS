/** 공정을 저장하고, 셸이 화면을 갈아 끼워도 이어져야 하는 저장 사정을 함께 본다. */

import { ask, offer } from '../../shell/hub';
import { T } from '../lib/words';
import { OFFLINE, write, type Written } from '../lib/write';

/** 방금 완료해서 취소할 수 있는 공정. */
export interface Undo {
  id: string;
  key: string;
  name: string;
  label: string;
  /** 단추를 보이는 마지막 때(밀리초). */
  until: number;
  busy: boolean;
  error: string;
}

/** 지금 떠 있는 화면. 앞 화면에서 걸어 둔 타이머와 답도 이 화면에 적는다. */
export interface StepScreen {
  showUndo: () => void;
  clearUndo: (undo: Undo) => void;
  say: (text: string) => void;
  releaseLock: () => void;
}

interface Shared {
  saving: boolean;
  /** 저장이 끝나 새 화면을 받는 중이다. */
  leaving: boolean;
  /** 이때까지 완료 단추를 잠근다(밀리초). */
  lockedUntil: number;
  lockTimer?: number;
  undo: Undo | null;
  undoTimer?: number;
  screen: StepScreen | null;
}

const NAME = 'FomsProdStepsShared';

export const shared: Shared = ask<Shared>(NAME) ?? { saving: false, leaving: false, lockedUntil: 0, undo: null, screen: null };

export function keepShared(): void {
  offer(NAME, shared);
}

/** 완료하거나(`done`) 완료를 취소한다. */
export function saveStep({ id, key }: { id: string; key: string }, done: boolean): Promise<Written<unknown>> {
  return write(`/api/orders/${encodeURIComponent(id)}/production/steps`, { key, done });
}

export function failText({ kind, status, message }: Written<unknown>): string {
  const cut = kind === 'network' || kind === 'timeout' || status === 0;
  return T(cut ? OFFLINE : message || '처리하지 못했어요');
}
