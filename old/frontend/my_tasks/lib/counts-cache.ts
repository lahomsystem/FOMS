/**
 * 방금 받은 숫자를 이 탭에만 잠깐 남긴다. 화면을 옮길 때마다 목록을 다시 받지 않고 숫자부터 보이려는 것이다.
 * 고객 정보는 남기지 않는다.
 */
import type { Counts } from './types';

const KEY = 'foms-mytask-counts';
const FRESH_MS = 60_000;

export interface SavedCounts {
  user: string;
  /** 받은 때(밀리초). */
  at: number;
  counts: Counts;
}

export function saveCounts(user: string, counts: Counts): void {
  const saved: SavedCounts = { user, at: Date.now(), counts };
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify(saved));
  } catch (error) {
    // 저장 공간을 막아 둔 브라우저에서는 화면을 열 때마다 새로 받는다.
    console.warn('my tasks counts not saved', error);
  }
}

/** 이 사람이 1분 안에 받은 숫자. 없으면 null. */
export function savedCounts(user: string): SavedCounts | null {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(KEY) ?? 'null') as SavedCounts | null;
    return saved && saved.user === user && Date.now() - saved.at < FRESH_MS ? saved : null;
  } catch (error) {
    console.warn('my tasks counts not read', error);
    return null;
  }
}
