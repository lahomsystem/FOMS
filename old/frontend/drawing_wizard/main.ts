/**
 * 도면 마법사를 켠다. 문서마다 한 번만 돈다.
 * 화면 갈래(v1 · v2) · AS 도면 · 공장 줄은 화면이 받은 설정이 가르고, 설정에 없으면 그 조각은 아무 일도 하지 않는다.
 */
import { offer } from '../shell/hub';
import { root } from './core/config';
import { core } from './core/core';
import { init } from './core/start';
import { watchShift } from './core/stage';
import { connect } from './frame/alert-bridge';
import { initAs } from './frame/as';
import { initFactory } from './frame/factory';
import { initUiSwitch, type SwitchCore } from './frame/ui-switch';
import { initCrop } from './image/crop';
import { initSaveSend } from './save/send';
import * as blankSheet from './sheet/blank';
import { init as initV2 } from './v2/shell';

/** 조각 하나를 켠다. 하나가 넘어져도 다음 것은 켠다. */
function start(run: () => void): void {
  try { run(); } catch (e) { console.error('[dws] 시작하지 못한 조각이 있습니다.', e); }
}

/** 그림 판을 켜지 못한 화면. 저장할 것이 없으니 화면 갈아타기만 된다. */
const NOTHING_OPEN: SwitchCore = {
  canSave: function () { return false; }, hydrated: function () { return false; }, isDirty: function () { return false; },
  save: function () { return Promise.resolve(false); },
};

function startParts(): void {
  const given = core;
  if (!given) { start(function () { initUiSwitch(NOTHING_OPEN); }); return; }
  start(function () { initAs(given); });
  start(function () { initFactory(given); });
  start(function () { initSaveSend(given); });
  start(function () { initCrop(given); });
  start(function () { initUiSwitch(given); });
  start(function () { initV2(given); });
}

/** 알림 창 스크립트는 마법사 뒤에 실린다. 모두 돈 다음에 이어야 첫 번에 붙는다. */
function connectAfterScripts(): void {
  if (document.readyState === 'complete') { start(connect); return; }
  document.addEventListener('DOMContentLoaded', function () { start(connect); }, { once: true });
}

offer('FomsBlankSheet', { ...blankSheet }, { forOldScripts: true });
if (root) {
  watchShift();
  start(init);
  startParts();
}
connectAfterScripts();
