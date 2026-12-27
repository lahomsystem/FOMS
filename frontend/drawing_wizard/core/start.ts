// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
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

let autosaveTimer = null; // setInterval 핸들(단일)

function init() {
  cacheDom();
  // 모바일/태블릿도 편집 허용(펜슬 프리핸드 + 두 손가락 팬/핀치). 기존 "데스크톱
  // 전용" 전체화면 차단(dws-mobile-notice)은 폐지 — 종이 수기 마크업의 태블릿 DX가
  // 본 기능의 목적이다. 작은 화면 크롬 밀집은 확대/팬으로 흡수(반응형 셸 정돈은 후속).
  if (typeof window.Konva === 'undefined') {
    console.error('[dws] Konva 라이브러리를 불러오지 못했습니다.');
    if (els.toastHost) { toast('주석 엔진(Konva)을 불러오지 못했습니다. 새로고침해 주세요.'); }
    return;
  }
  createKonva();
  if (UI === 'v1') {   // V2 아래 띠는 칸 폭을 끌어 바꾸지 않는다(새 양식 — 표 엔진·경계선 손잡이 없음)
    cacheLayoutEls();
    buildDividers();
  }
  wireStatic();
  exposeCore();
  load();
  loadUserPresets();
  // 자동 저장 타이머(단일). 실제 저장 여부는 tickAutosave 내부 게이트가 판단(canSave 포함).
  if (!autosaveTimer) { autosaveTimer = setInterval(tickAutosave, AUTOSAVE_INTERVAL_MS); }
  loadSavedDirHandle();   // 기억한 저장 폴더를 미리 읽어 둔다(클릭 제스처 보존)
}
