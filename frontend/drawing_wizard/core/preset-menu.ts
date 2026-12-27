// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면팀이 함께 쓰는 문구 묶음. */
import { PRESETS } from './config';
import { els } from './els';
import { findObj } from './history';
import { canSave } from './load';
import { closeMenus } from './menus';
import { addPreset, insertPresetText } from './new-sheet';
import { jsonFetch, serverErrorText } from './server';
import { wiz } from './state';
import { toast } from './toast';

export let userPresets = []; // 도면팀 공유 사용자 프리셋 [{label,text}] (전역 SystemSetting)
let presetsVersion = 0; // preset SystemSetting optimistic-lock version (GET 로 갱신, 저장 If-Match)

/* ---- 프리셋 메뉴: 기본 4개(코드 상수) + 사용자 프리셋(전역) 동적 렌더 ---- */
const PRESETS_ENDPOINT = '/api/orders/drawing-wizard/presets';

/** 프리셋 메뉴를 재구성한다. 기본 프리셋은 삭제 불가, 사용자 프리셋만 ×·저장 노출.
    모든 라벨/본문은 textContent 로만 삽입한다(XSS 안전, innerHTML 금지). */
function renderPresetMenu() {
  const menu = els.presetMenu;
  if (!menu) { return; }
  menu.textContent = '';

  Object.keys(PRESETS).forEach(function (kind) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'dws-menu-item';
    b.setAttribute('data-preset', kind);
    b.textContent = PRESETS[kind];
    b.addEventListener('click', function () { closeMenus(); addPreset(kind); });
    menu.appendChild(b);
  });

  userPresets.forEach(function (p, idx) {
    const row = document.createElement('div');
    row.className = 'dws-preset-row';
    const ins = document.createElement('button');
    ins.type = 'button';
    ins.className = 'dws-menu-item dws-preset-ins';
    ins.textContent = p.label || p.text;
    ins.title = p.text;
    ins.addEventListener('click', function () { closeMenus(); insertPresetText(p.text, false); });
    row.appendChild(ins);
    if (canSave) {
      const del = document.createElement('button');
      del.type = 'button';
      del.className = 'dws-preset-del';
      del.title = '삭제';
      del.setAttribute('aria-label', '프리셋 삭제');
      del.textContent = '×';
      del.addEventListener('click', function (e) { e.stopPropagation(); deleteUserPreset(idx); });
      row.appendChild(del);
    }
    menu.appendChild(row);
  });

  if (canSave) {
    const sep = document.createElement('div');
    sep.className = 'dws-preset-sep';
    menu.appendChild(sep);
    const addBtn = document.createElement('button');
    addBtn.type = 'button';
    addBtn.className = 'dws-menu-item dws-preset-add';
    addBtn.textContent = '+ 현재 텍스트를 프리셋으로 저장';
    addBtn.addEventListener('click', function () { closeMenus(); saveCurrentAsPreset(); });
    menu.appendChild(addBtn);
  }
}

/** 전역 프리셋 목록을 로드해 메뉴를 갱신한다(실패 시 기본 프리셋만). version 도 갱신. */
export function loadUserPresets() {
  jsonFetch(PRESETS_ENDPOINT, { headers: { 'Accept': 'application/json' } }).then(function (r) {
    if (r.status === 200 && r.data && r.data.success && r.data.data) {
      userPresets = r.data.data.presets || [];
      presetsVersion = (r.data.data.version != null) ? r.data.data.version : 0;
    } else {
      userPresets = [];
    }
    renderPresetMenu();
  });
}

/** 프리셋 목록을 서버에 저장(POST)하고 성공 시 메뉴 갱신 + 토스트.
    version(If-Match)을 함께 보내 silent overwrite 를 차단한다. 다른 사용자가 먼저
    저장한 경우(409 REVISION_CONFLICT) 목록을 새로고침해 사용자가 재시도하게 한다. */
function persistUserPresets(list, okMsg) {
  jsonFetch(PRESETS_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ presets: list, settings_version: presetsVersion })
  }).then(function (r) {
    if (r.status !== 200 || !r.data || !r.data.success) {
      if (r.data && r.data.code === 'REVISION_CONFLICT') {
        loadUserPresets();
        toast('다른 사용자가 먼저 프리셋을 수정했습니다. 목록을 새로고침했으니 다시 시도해주세요.');
        return;
      }
      toast(serverErrorText(r, '프리셋 저장에 실패했습니다.'));
      return;
    }
    userPresets = (r.data.data && r.data.data.presets) || [];
    if (r.data.data && r.data.data.version != null) { presetsVersion = r.data.data.version; }
    renderPresetMenu();
    toast(okMsg);
  });
}

/** 선택된 텍스트(없으면 prompt)를 라벨과 함께 새 프리셋으로 저장. */
function saveCurrentAsPreset() {
  if (!canSave) { return; }
  let text = '';
  const o = findObj(wiz.selected);
  if (o && o.type === 'text' && String(o.text || '').trim()) {
    text = String(o.text).trim();
  } else {
    text = String(window.prompt('프리셋으로 저장할 텍스트를 입력하세요.') || '').trim();
  }
  if (!text) { return; }
  const defaultLabel = text.split('\n')[0].slice(0, 20);
  let label = String(window.prompt('프리셋 이름(라벨)을 입력하세요.', defaultLabel) || '').trim();
  if (!label) { label = defaultLabel; }
  persistUserPresets(userPresets.concat([{ label: label, text: text }]), '프리셋을 저장했습니다.');
}

/** 인덱스의 사용자 프리셋을 제외하고 저장(삭제). */
function deleteUserPreset(idx) {
  if (!canSave) { return; }
  persistUserPresets(userPresets.filter(function (_, i) { return i !== idx; }), '프리셋을 삭제했습니다.');
}
