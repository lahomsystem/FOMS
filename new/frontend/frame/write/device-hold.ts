/** 화면이 스스로 저장할 key 를 맡아 두어, 모아 둔 것을 보내는 쪽이 같은 것을 또 보내지 않게 한다. */

const HOLD_LOCK = 'foms-offline-hold:';

const heldHere = new Set<string>(); // noqa: FOMS1 — 탭을 닫을 때까지 맡아 두는 key

/** 다른 탭도 알도록 브라우저 잠금을 함께 잡는다. 탭을 닫으면 저절로 풀린다. */
export function hold(key: string): void {
  if (heldHere.has(key)) return;
  heldHere.add(key);
  navigator.locks?.request(HOLD_LOCK + key, { mode: 'shared' }, () => new Promise(() => {})).catch(() => {
    // 잠금을 못 잡아도 이 탭 안에서는 heldHere 가 막는다.
  });
}

export async function isHeld(key?: string | null): Promise<boolean> {
  if (!key) return false;
  if (heldHere.has(key)) return true;
  if (!navigator.locks) return false;
  const { held = [] } = await navigator.locks.query();
  return held.some((lock) => lock.name === HOLD_LOCK + key);
}
