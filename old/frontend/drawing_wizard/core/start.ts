/** 마법사 시작하기. */
import { AUTOSAVE_INTERVAL_MS, UI } from './config';
import { exposeCore } from './core';
import { cacheDom, els } from './els';
import { loadSavedDirHandle } from './export-folder';
import { buildDividers, cacheLayoutEls } from './form-layout';
import { load } from './load';
import { loadUserPresets } from './preset-menu';
import { tickAutosave } from './save';
import { createKonva } from './stage';
import { toast } from './toast';
import { wireStatic } from './wire-buttons';

/** 화면을 켜고 도면을 불러온다. 문서마다 한 번만 부른다. */
export function init(): void {
  cacheDom();
  if (typeof Konva === 'undefined') {
    console.error('[dws] Konva 라이브러리를 불러오지 못했습니다.');
    if (els.toastHost) { toast('주석 엔진(Konva)을 불러오지 못했습니다. 새로고침해 주세요.'); }
    return;
  }
  createKonva();
  if (UI === 'v1') {   // 새 화면의 아래 띠는 칸 폭을 끌어 바꾸지 않는다
    cacheLayoutEls();
    buildDividers();
  }
  wireStatic();
  exposeCore();
  load();
  loadUserPresets();
  setInterval(tickAutosave, AUTOSAVE_INTERVAL_MS);
  loadSavedDirHandle();   // 누른 뒤에 읽으면 브라우저가 폴더 고르는 창을 막는다
}
