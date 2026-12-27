/** 이전 버전 보기와 되돌리기. */
import { dataOf, type Answer, type Reply } from './answer';
import { markDirty } from './backup';
import { API_BASE } from './config';
import { closeDialog, openDialog } from './dialog';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory } from './history';
import { canSave } from './load';
import { closeMenus } from './menus';
import type { RawSheet } from './raw-types';
import { rid } from './rules';
import { normalizeState } from './saved-shape';
import { deselect, rebuildAnno } from './selection';
import { jsonFetch, serverErrorText } from './server';
import { syncProductActive } from './side-lists';
import { wiz } from './state';
import { renderTabs, uniqueSheetName } from './tabs';
import { toast } from './toast';
import type { Sheet } from './types';

/** 도면을 전달할 때마다 서버가 남긴 버전. `key` 로 내용을 받는다. */
interface Version { key: string; v?: number; sheet_name?: string; at?: string; by_name?: string }

const MAX_SHEETS = 10;

export function openVersionDialog(): void {
  closeMenus();
  if (els.versionList) { els.versionList.textContent = ''; showNote('불러오는 중…'); }
  openDialog(els.versionDialog);
  jsonFetch(API_BASE + '/drawing-wizard/versions', { headers: { 'Accept': 'application/json' } })
    .then(function (r: Reply<Answer<{ versions?: (Version | null)[] | null }>>) {
      const data = dataOf(r);
      if (!data) {
        renderVersionList([]); toast(serverErrorText(r, '버전 목록을 불러오지 못했습니다.'), undefined); return;
      }
      renderVersionList(data.versions || []);
    }, function (err: unknown) { console.warn('[dws] versions', err); renderVersionList([]); toast('버전 목록 오류', undefined); });
}

export function closeVersionDialog(): void { closeDialog(els.versionDialog); }

/** 목록 자리에 안내 글을 쓴다. */
function showNote(text: string): void {
  const note = document.createElement('p');
  note.className = 'dws-version-empty';
  note.textContent = text;
  els.versionList.appendChild(note);
}

/** 버전 목록을 새것부터 보인다. */
function renderVersionList(versions: (Version | null)[]): void {
  const list = els.versionList;
  if (!list) { return; }
  list.textContent = '';
  if (!versions.length) {
    showNote('아직 저장된 버전이 없습니다. 도면을 전달하면 버전이 기록됩니다.');
    return;
  }
  versions.slice().reverse().forEach(function (p) {
    if (!p || !p.key) { return; }
    const row = document.createElement('div');
    row.className = 'dws-version-row';
    const meta = document.createElement('div');
    meta.className = 'dws-version-meta';
    const title = document.createElement('div');
    title.className = 'dws-version-title';
    title.textContent = 'v' + (p.v || '?') + ' · ' + (p.sheet_name || '도면');
    const sub = document.createElement('div');
    sub.className = 'dws-version-sub';
    sub.textContent = (p.at || '') + (p.by_name ? (' · ' + p.by_name) : '');
    meta.appendChild(title);
    meta.appendChild(sub);
    row.appendChild(meta);
    if (canSave) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dws-btn dws-version-restore';
      btn.textContent = '새 시트로 복원';
      btn.addEventListener('click', function () { restoreVersion(p); });
      row.appendChild(btn);
    }
    list.appendChild(row);
  });
}

/** 시트를 더 만들 수 없으면 알리고 참을 돌려준다. */
function sheetsFull(): boolean {
  if (wiz.state.sheets.length < MAX_SHEETS) { return false; }
  toast('시트는 최대 10장까지 만들 수 있습니다.', undefined);
  return true;
}

/** 고른 버전의 내용을 받아 새 시트로 되살린다. 지금 있는 시트는 그대로 둔다. */
function restoreVersion(p: Version): void {
  if (!canSave) { return; }
  if (sheetsFull()) { return; }
  jsonFetch(API_BASE + '/drawing-wizard/version-content?key=' + encodeURIComponent(p.key),
    { headers: { 'Accept': 'application/json' } })
    .then(function (r: Reply<Answer<{ sheet?: RawSheet | null }>>) {
      const data = dataOf(r);
      if (!data || !data.sheet) {
        toast(serverErrorText(r, '버전 내용을 불러오지 못했습니다.'), undefined); return;
      }
      if (sheetsFull()) { return; }   // 답을 기다리는 사이 시트가 늘었을 수 있다
      showRestored(sheetFromVersion(data.sheet, p));
      toast('v' + (p.v || '?') + ' 을(를) 새 시트로 복원했습니다.', undefined);
    }, function (err: unknown) { console.warn('[dws] version-content', err); toast('버전 복원 오류', undefined); });
}

/** 버전의 내용으로 새 시트를 만든다. id 를 새로 주고, 첨부와 제품에 이어진 것은 끊는다. */
function sheetFromVersion(saved: RawSheet, p: Version): Sheet {
  const sheet = normalizeState({ v: 1, sheets: [saved] }).sheets[0]!;
  sheet.id = rid('s-');
  sheet.name = uniqueSheetName((String(p.sheet_name || sheet.name || '도면')).slice(0, 40) + ' (v' + (p.v || '?') + ' 복원)');
  delete sheet.attachment_id;
  delete sheet.product_index;
  (sheet.objects || []).forEach(function (o) { o.id = rid('o-'); });
  return sheet;
}

/** 되살린 시트를 맨 뒤에 붙이고 그 시트를 연다. */
function showRestored(sheet: Sheet): void {
  wiz.state.sheets.push(sheet);
  wiz.current = wiz.state.sheets.length - 1;
  bindSheetHistory();
  deselect();
  markDirty();
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  closeVersionDialog();
}
