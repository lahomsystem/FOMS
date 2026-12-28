/** HTML 단가표 파일을 불러와 화면에 띄운다. 저장은 하지 않는다. */
import { el } from '../lib/dom';
import type { Imported } from './model';
import { $, api, message, state, status } from './page';
import { clearPanel } from './panel';
import { requestJson } from './request';
import { renderSheet } from './sheet';
import { clone } from './values';

/** 불러온 브랜드 하나를 화면에 띄운다. 파일 하나에 브랜드가 여럿 들어 있을 수 있다. */
export function useImported(brand: string): void {
  Object.assign(state, { sheet: clone(state.imported!.sheets[brand]!), dirty: true, editing: false, sel: null });
  clearPanel();
  renderSheet();
  status('● ' + brand + ' 단가표를 불러왔습니다 — 계산 방법을 확인하고 "저장 (새 판)"을 눌러 주세요', 'dirty');
}

export async function readFile(this: HTMLInputElement): Promise<void> {
  const file = this.files && this.files[0];
  this.value = '';
  if (!file) return;
  const form = new FormData(); form.append('file', file);
  status('불러오는 중…');
  const res = await requestJson<Imported>(api + '/import', { method: 'POST', body: form });
  if (!res.ok) { status(''); message('danger', res.error, res.errors); return; }
  message(null);
  state.imported = res.data;
  const brands = res.data.brands || [];
  const pick = $('[data-pl-brand]');
  pick.textContent = '';
  brands.forEach(function (b) { const o = el('option', null, b); o.value = b; pick.appendChild(o); });
  pick.hidden = brands.length < 2;
  if (brands.length) useImported(brands[0]!);
}
