/** 고친 단가표를 새 판으로 저장한다. */
import type { VersionDetail } from './model';
import { $, api, message, state, status } from './page';
import { requestJson } from './request';
import { load } from './versions';

export function openSaveForm(): void {
  const now = new Date();
  if (!$<HTMLInputElement>('[data-pl-label]').value) $<HTMLInputElement>('[data-pl-label]').value = (now.getMonth() + 1) + '월판';
  if (!$<HTMLInputElement>('[data-pl-from]').value) $<HTMLInputElement>('[data-pl-from]').value = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  $('[data-pl-save-form]').hidden = false;
  $('[data-pl-label]').focus();
}

export function closeSaveForm(): void { $('[data-pl-save-form]').hidden = true; }

export async function save(e: Event): Promise<void> {
  e.preventDefault();
  const body = { sheet: state.sheet, label: $<HTMLInputElement>('[data-pl-label]').value, effective_from: $<HTMLInputElement>('[data-pl-from]').value,
               base_id: state.active ? state.active.id : null };
  status('저장하는 중…');
  const res = await requestJson<VersionDetail>(api, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) { status('● 저장하지 못했습니다', 'dirty'); message('danger', res.error, res.errors); return; }
  closeSaveForm();
  message('success', res.data.label + ' 저장했습니다. ' + res.data.effective_from + ' 출고부터 이 단가로 계산하고, 이미 나간 명세서는 바뀌지 않습니다.');
  await load('✓ ' + res.data.label + ' 저장');
}
