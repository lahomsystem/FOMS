/** 연 공정의 도면 목록과 바뀐 기록을 받아 그린다. */

import { reasonText } from '../../shell/api';
import type { PartSheet } from '../lib/sheet-links';
import { OFFLINE } from '../lib/write';
import { drawHead, drawHistory, drawRows, type History, type Received, updateHomeRows } from './sheet-draw';
import { box, say, state } from './sheet-page';

interface Body<T> {
  success?: boolean;
  data?: T | null;
  error?: string;
}

async function receive<T>(url: string): Promise<Received<T>> {
  try {
    const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const body = await response.json().catch(() => null) as Body<T> | null;
    return { status: response.status, data: (body?.success === true && body.data) || null, error: body?.error };
  } catch {
    return { status: 0, data: null };
  }
}

/** 저장한 뒤에는 `saved` 로 불러 첫 화면 줄까지 고친다. 그사이 창을 닫았거나 다른 칸을 열었으면 버린다. */
export async function load(saved: boolean): Promise<void> {
  const { turn } = state;
  const query = `order_id=${encodeURIComponent(state.id)}&part=${encodeURIComponent(state.part)}`;
  const [answer, history] = await Promise.all([
    receive<PartSheet>(`/api/production/part-sheet?${query}`), receive<History>(`/api/production/part-history?${query}`)]);
  if (turn !== state.turn || box.hidden) return;
  const { data: sheet } = answer;
  if (!sheet) {
    say(answer.status === 0 ? OFFLINE : reasonText(answer.error) || '불러오지 못했어요. 다시 눌러 주세요.');
    return;
  }
  state.sheet = sheet;
  say('');
  drawHead(sheet);
  drawRows(sheet);
  drawHistory(sheet, history);
  if (saved) updateHomeRows(sheet);
}
