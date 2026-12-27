// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 이전 버전 보기와 되돌리기. */
import { markDirty } from './backup';
import { API_BASE } from './config';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory } from './history';
import { canSave } from './load';
import { closeMenus } from './menus';
import { rid } from './rules';
import { normalizeState } from './saved-shape';
import { deselect, rebuildAnno } from './selection';
import { jsonFetch, serverErrorText } from './server';
import { syncProductActive } from './side-lists';
import { wiz } from './state';
import { renderTabs, uniqueSheetName } from './tabs';
import { toast } from './toast';

function openVersionDialog() {
  closeMenus();
  renderVersionList([{ __loading: true }]);
  if (els.versionDialog.showModal) {
    try { els.versionDialog.showModal(); } catch (_) { els.versionDialog.setAttribute('open', ''); }
  } else {
    els.versionDialog.setAttribute('open', '');
  }
  jsonFetch(API_BASE + '/drawing-wizard/versions', { headers: { 'Accept': 'application/json' } })
    .then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
        renderVersionList([]); toast(serverErrorText(r, '버전 목록을 불러오지 못했습니다.')); return;
      }
      renderVersionList(r.data.data.versions || []);
    }, function (err) { console.warn('[dws] versions', err); renderVersionList([]); toast('버전 목록 오류'); });
}

function closeVersionDialog() {
  if (els.versionDialog.close) {
    try { els.versionDialog.close(); } catch (_) { els.versionDialog.removeAttribute('open'); }
  } else {
    els.versionDialog.removeAttribute('open');
  }
}

/** 버전 목록 렌더(최신 우선). 라벨/시각/작성자는 textContent 로만 삽입(XSS 안전). */
function renderVersionList(versions) {
  const list = els.versionList;
  if (!list) { return; }
  list.textContent = '';
  if (versions.length === 1 && versions[0] && versions[0].__loading) {
    const loading = document.createElement('p');
    loading.className = 'dws-version-empty';
    loading.textContent = '불러오는 중…';
    list.appendChild(loading);
    return;
  }
  if (!versions.length) {
    const empty = document.createElement('p');
    empty.className = 'dws-version-empty';
    empty.textContent = '아직 저장된 버전이 없습니다. 도면을 전달하면 버전이 기록됩니다.';
    list.appendChild(empty);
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

/** 버전 스냅샷 내용을 새 시트로 복원(id 재발급·attachment_id/product_index 제거·전환·dirty). */
function restoreVersion(p) {
  if (!canSave) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  jsonFetch(API_BASE + '/drawing-wizard/version-content?key=' + encodeURIComponent(p.key),
    { headers: { 'Accept': 'application/json' } })
    .then(function (r) {
      if (r.status !== 200 || !r.data || !r.data.success || !r.data.data || !r.data.data.sheet) {
        toast(serverErrorText(r, '버전 내용을 불러오지 못했습니다.')); return;
      }
      if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
      const norm = normalizeState({ v: 1, sheets: [r.data.data.sheet] });
      const sheet = norm.sheets[0];
      sheet.id = rid('s-');
      sheet.name = uniqueSheetName((String(p.sheet_name || sheet.name || '도면')).slice(0, 40) + ' (v' + (p.v || '?') + ' 복원)');
      delete sheet.attachment_id;
      delete sheet.product_index;
      (sheet.objects || []).forEach(function (o) { o.id = rid('o-'); });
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
      toast('v' + (p.v || '?') + ' 을(를) 새 시트로 복원했습니다.');
    }, function (err) { console.warn('[dws] version-content', err); toast('버전 복원 오류'); });
}
