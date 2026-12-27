/** 도면팀이 함께 쓰는 문구 묶음. */
import { el } from '../el';
import { dataOf, succeeded, type Answer, type Reply } from './answer';
import { PRESETS } from './config';
import { els } from './els';
import { findObj } from './history';
import { canSave } from './load';
import { closeMenus } from './menus';
import { addPreset, insertPresetText } from './new-sheet';
import { jsonFetch, serverErrorText } from './server';
import { wiz } from './state';
import { toast } from './toast';

/** 사람이 저장한 문구. 메뉴에는 `label` 이 보이고 도면에는 `text` 가 들어간다. */
export interface UserPreset { label: string; text: string }

/** `version` 은 저장할 때 돌려보내, 그 사이 남이 고쳤는지 가린다. */
interface PresetList { presets?: UserPreset[] | null; version?: number | null }

/** `code` 가 'REVISION_CONFLICT' 면 남이 먼저 고친 것이다. */
interface PresetAnswer extends Answer<PresetList> { code?: string }

export let userPresets: UserPreset[] = []; // 회사가 함께 쓴다
let presetsVersion = 0;

const PRESETS_ENDPOINT = '/api/orders/drawing-wizard/presets';

/* ---- 메뉴 ---- */

/** 메뉴에 넣을 단추. 적은 글이 태그로 읽히지 않게 글자로만 넣는다. */
export function menuButton(cls: string, text: string): HTMLButtonElement {
  const b = el('button', cls, text);
  b.type = 'button';
  return b;
}

/** 늘 있는 문구. 지울 수 없다. */
function basicRow(kind: string): HTMLElement {
  const b = menuButton('dws-menu-item', PRESETS[kind]!);
  b.setAttribute('data-preset', kind);
  b.addEventListener('click', function () { closeMenus(); addPreset(kind); });
  return b;
}

/** 사람이 저장한 문구. 고칠 수 있는 사람에게만 지우는 단추가 보인다. */
function userRow(p: UserPreset, idx: number): HTMLElement {
  const row = el('div', 'dws-preset-row');
  const ins = menuButton('dws-menu-item dws-preset-ins', p.label || p.text);
  ins.title = p.text;
  ins.addEventListener('click', function () { closeMenus(); insertPresetText(p.text, false); });
  row.appendChild(ins);
  if (canSave) {
    const del = menuButton('dws-preset-del', '×');
    del.title = '삭제';
    del.setAttribute('aria-label', '프리셋 삭제');
    del.addEventListener('click', function (e) { e.stopPropagation(); deleteUserPreset(idx); });
    row.appendChild(del);
  }
  return row;
}

/** 위쪽 막대의 문구 메뉴를 다시 채운다. */
export function renderPresetMenu(): void {
  const menu = els.presetMenu;
  if (!menu) { return; }
  menu.textContent = '';
  menu.append(...Object.keys(PRESETS).map(basicRow), ...userPresets.map(userRow));
  if (!canSave) { return; }
  const addBtn = menuButton('dws-menu-item dws-preset-add', '+ 현재 텍스트를 프리셋으로 저장');
  addBtn.addEventListener('click', function () { closeMenus(); saveCurrentAsPreset(); });
  menu.append(el('div', 'dws-preset-sep'), addBtn);
}

/* ---- 서버 ---- */

/** 문구를 받아 와 메뉴를 다시 채운다. 받지 못하면 늘 있는 문구만 보인다. */
export function loadUserPresets(): void {
  jsonFetch(PRESETS_ENDPOINT, { headers: { 'Accept': 'application/json' } }).then(function (r: Reply<PresetAnswer>) {
    const got = dataOf(r);
    userPresets = (got && got.presets) || [];
    if (got) { presetsVersion = got.version ?? 0; }
    renderPresetMenu();
  });
}

/** 문구를 통째로 저장한다. 남이 먼저 고쳤으면 덮어쓰지 않고, 새로 받아 와 다시 하게 한다. */
function persistUserPresets(list: UserPreset[], okMsg: string): void {
  jsonFetch(PRESETS_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ presets: list, settings_version: presetsVersion })
  }).then(function (r: Reply<PresetAnswer>) {
    if (!succeeded(r)) { tellNotSaved(r); return; }
    const got = r.data.data || {};
    userPresets = got.presets || [];
    presetsVersion = got.version ?? presetsVersion;
    renderPresetMenu();
    toast(okMsg, undefined);
  });
}

function tellNotSaved(r: Reply<PresetAnswer>): void {
  if (r.data.code === 'REVISION_CONFLICT') {
    loadUserPresets();
    toast('다른 사용자가 먼저 프리셋을 수정했습니다. 목록을 새로고침했으니 다시 시도해주세요.', undefined);
    return;
  }
  toast(serverErrorText(r, '프리셋 저장에 실패했습니다.'), undefined);
}

/* ---- 저장하고 지우기 ---- */

/** 저장할 글. 고른 글이 있으면 그것이고, 없으면 물어본다. */
function textToSave(): string {
  const o = findObj(wiz.selected);
  const chosen = o && o.type === 'text' ? String(o.text || '').trim() : '';
  return chosen || String(window.prompt('프리셋으로 저장할 텍스트를 입력하세요.') || '').trim();
}

function saveCurrentAsPreset(): void {
  if (!canSave) { return; }
  const text = textToSave();
  if (!text) { return; }
  const defaultLabel = text.split('\n')[0]!.slice(0, 20);
  const label = String(window.prompt('프리셋 이름(라벨)을 입력하세요.', defaultLabel) || '').trim() || defaultLabel;
  persistUserPresets(userPresets.concat([{ label: label, text: text }]), '프리셋을 저장했습니다.');
}

function deleteUserPreset(idx: number): void {
  if (!canSave) { return; }
  persistUserPresets(userPresets.filter(function (_, i) { return i !== idx; }), '프리셋을 삭제했습니다.');
}
