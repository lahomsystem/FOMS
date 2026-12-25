/** 저장해 둔 판을 고르고, 고른 판을 화면에 띄운다. */
import { el } from '../lib/dom';
import type { Version, VersionDetail } from './model';
import { $, api, message, state, status } from './page';
import { clearPanel } from './panel';
import { requestJson } from './request';
import { renderSheet } from './sheet';
import { clone } from './values';

function renderVersions(): void {
  const box = $('[data-pl-version]');
  box.textContent = '';
  if (!state.versions.length) box.appendChild(el('option', null, '저장한 판 없음'));
  state.versions.forEach(function (v) {
    const o = el('option', null, v.label + ' (' + v.version + '번째) · ' + (v.effective_from || '') + '부터' + (v.status === 'ACTIVE' ? ' · 지금 쓰는 판' : ''));
    o.value = String(v.id);
    if (state.viewing && state.viewing.id === v.id) o.selected = true;
    box.appendChild(o);
  });
}

function show(detail: VersionDetail | null, note?: string): void {
  Object.assign(state, { viewing: detail, sheet: detail ? clone(detail.sheet) : null, editing: false, dirty: false, sel: null, imported: null });
  clearPanel();
  renderVersions();
  renderSheet();
  status(note || (detail ? (detail.status === 'ACTIVE' ? '지금 쓰는 판' : '옛 판 — 볼 수만 있음') + (detail.created_by ? ' · ' + detail.created_by + ' 저장' : '') : ''));
}

export async function load(note?: string): Promise<void> {
  const res = await requestJson<{ versions?: Version[]; active: VersionDetail | null }>(api);
  if (!res.ok) { message('danger', res.error); return; }
  state.versions = res.data.versions || [];
  state.active = res.data.active;
  show(state.active, note);
}

export async function openVersion(this: HTMLSelectElement): Promise<void> {
  if (state.dirty && !window.confirm('저장하지 않은 변경이 사라집니다. 다른 판을 열까요?')) { renderVersions(); return; }
  const res = await requestJson<VersionDetail>(api + '/' + this.value);
  if (res.ok) show(res.data); else message('danger', res.error);
}
