/** 이어쓸지 묻고 아직 답을 못 받은 작업본을 맡아 둔다. */
import {
  type KeptWork,
  MAX_WAITING_SNAPS,
  isEditMode,
  isMine,
  readJson,
  removeKey,
  waitingStorageKey,
  workStorageKey,
  writeWaiting,
} from './kept';
import { relTime } from './restore';
import { showRestoreBanner } from './resume';

/** 안내만 띄우고 아직 답([이어쓰기] · [버리기])을 못 받은 작업본(새것부터). 지금 고치는 내용과 자리를 따로 쓴다. */
export let waiting: KeptWork[] = [];

function readWaiting(): KeptWork[] {
  return readJson<KeptWork[]>(waitingStorageKey()) || [];
}

/**
 * 답을 기다리는 작업본을 하나씩 change 에 넘기고, 돌려받은 것만 남긴다. 브라우저에 적힌 목록은 다시 읽어 고친다 —
 * 그사이 다른 창이 저장하며 지운 작업본을 되살리지 않게.
 */
export function updateWaiting(change: (snap: KeptWork) => KeptWork | null): void {
  waiting = waiting.flatMap((snap) => change(snap) ?? []);
  writeWaiting(readWaiting().flatMap((snap) => change(snap) ?? []));
}

/**
 * 브라우저에 적힌 작업본 가운데 안내할 것(keep)을 모아 기다리는 자리로 옮긴다 — 쓰는 자리에 그대로 두면 이 화면이
 * 새로 쓴 것을 적거나 지울 때 함께 사라진다. 이 화면이 이미 적은 것은 지금 쓰는 글이라 그 자리에 둔다.
 */
export function collectWaiting(keep: (snap: KeptWork) => boolean): void {
  const working = readJson<KeptWork>(workStorageKey());
  const writers: string[] = [];
  waiting = [isMine(working) ? null : working, ...readWaiting()]
    .filter((snap) => {
      if (!snap || !snap.payload || writers.includes(snap.payload.draft_token)) return false;
      writers.push(snap.payload.draft_token); // 다른 창이 아직 쓰고 있으면 옮긴 뒤에 또 적는다 — 새것 하나만 남긴다
      return keep(snap);
    })
    .slice(0, MAX_WAITING_SNAPS) as KeptWork[];
  if (writeWaiting(waiting) && !isMine(working)) removeKey(workStorageKey());
}

/** 기다리는 작업본 가운데 가장 새것을 안내한다. 안내했으면 true. */
export function offerWaiting(): boolean {
  const [newest] = waiting;
  if (!newest) return false;
  showRestoreBanner(isEditMode() ? 'local-edit' : 'local', { snap: newest, timeText: relTime(newest.ts) });
  return true;
}

/** 작업본 하나를 기다리는 자리 맨 앞에 둔다. */
export function addWaiting(snap: KeptWork): void {
  waiting = [snap, ...waiting].slice(0, MAX_WAITING_SNAPS);
  writeWaiting([snap, ...readWaiting()].slice(0, MAX_WAITING_SNAPS));
}

/** 작업본 하나를 치운다. 저장 공간이 차서 자리를 못 옮겼으면 쓰는 자리에 그대로 있으니 거기서도 지운다. */
export function dropWaiting(snap: KeptWork): void {
  // [이어쓰기]는 두 작업본을 같은 순간에 적을 수 있어, 적은 시각만으로는 가려지지 않는다.
  const isSnap = (other: KeptWork | null): boolean =>
    !!other && other.ts === snap.ts && other.payload.draft_token === snap.payload.draft_token;
  updateWaiting((other) => (isSnap(other) ? null : other));
  if (isSnap(readJson<KeptWork>(workStorageKey()))) removeKey(workStorageKey());
}

/**
 * 푸시나 AS 도면 확인이 주문 번호를 from 에서 to 로 올렸다. 이 폼에 없는 기록만 적으니, 그 앞 번호를 보고 쓴 작업본은
 * 새 번호를 본 것과 같다 — 안 옮기면 이어쓴 뒤 저장할 때 고친 사람이 없는데 덮어쓸지 묻는다.
 */
export function followRecordVersion(from: number, to: number): void {
  if (!isEditMode()) return;
  const move = (snap: KeptWork): KeptWork => {
    if (snap.base_version === from) snap.base_version = to;
    return snap;
  };
  const working = readJson<KeptWork>(workStorageKey());
  if (working && working.base_version === from) {
    try {
      localStorage.setItem(workStorageKey(), JSON.stringify(move(working)));
    } catch (e) {
      // 못 적으면 옛 번호로 남는다. 이어쓴 뒤 저장할 때 한 번 더 물을 뿐이다.
    }
  }
  updateWaiting(move);
}
