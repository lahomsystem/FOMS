/** 줄마다의 표시와 본품, 확인 완료를 저장한다. */

import { effectiveMain, findRow, shown } from './dock';
import { render } from './panel/panel';
import { applyRowChecked, saving, syncStatus } from './panel/status';
import type { Row } from './types';

interface Answer {
  success?: boolean;
  error?: unknown;
}

async function post(url: string, body: object): Promise<Answer | null> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return await response.json() as Answer | null;
}

/** 저장하지 못했으면 던진다. */
async function saveRow(row: Row, body: { checked: boolean } | { assigned_main: string | null }): Promise<void> {
  const answer = await post(`/admin/naver-ingest/${row.link_id}/dock-state`, body);
  if (!answer?.success) throw new Error(String(answer?.error || '저장하지 못했습니다'));
}

/** 저장하지 못하면 표시를 앞의 값으로 되돌린다. */
export async function saveChecked(box: HTMLInputElement): Promise<void> {
  const row = shown.dock && findRow(shown.dock, box.getAttribute('data-naver-dock-check'));
  if (!row) return;
  const next = box.checked;
  try {
    await saveRow(row, { checked: next });
    row.checked = next;
  } catch (error) {
    console.error('반영 표시를 저장하지 못했습니다.', error);
  }
  applyRowChecked(row.link_id, !!row.checked);
  syncStatus();
}

/** 저장하지 못하면 고른 본품을 앞의 값으로 되돌린다. */
export async function saveAssigned(select: HTMLSelectElement): Promise<void> {
  const row = shown.dock && findRow(shown.dock, select.getAttribute('data-naver-dock-assign'));
  if (!row) return;
  const value = select.value || null;
  try {
    await saveRow(row, { assigned_main: value });
    row.assigned_main = value;
    render();
  } catch (error) {
    console.error('본품을 저장하지 못했습니다.', error);
    select.value = effectiveMain(row) || '';
    syncStatus();
  }
}

/** 아직 확인하지 않은 줄을 하나씩 저장한다. 도중에 끊기면 거기서 멈추고, 다시 누르면 남은 줄부터 저장한다. */
export async function saveReviewed(): Promise<void> {
  if (!shown.dock || saving.done) return;
  saving.done = true;
  syncStatus();
  try {
    for (const row of shown.dock.rows.filter((one) => !one.reviewed)) {
      const answer = await post(`/admin/naver-ingest/${row.link_id}/review`, {});
      if (answer?.success) row.reviewed = true;
    }
  } catch (error) {
    console.error('확인 완료를 저장하지 못했습니다.', error);
  }
  saving.done = false;
  syncStatus();
}
