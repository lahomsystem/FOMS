/** 새 묶음이 옛 묶음과 같은 차례로 조각을 켜는지 본다. 차례가 바뀌면 같은 누름을 받는 조각의 앞뒤가 바뀐다. */
import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { PIECES } from '../../../frontend/ship_board/main';

/** 옛 파일이 하던 일을 맡은 새 조각. 앞뒤 조각에 합친 파일은 비어 있다. */
const NEW_PIECE: Record<string, string[]> = {
  'shipment-dashboard': ['startBoard', 'startRecommendations'],
  'shipment-as-note': ['startAsNote'],
  'shipment-focus-mark': ['startFocusMark'],
  'shipment-change-alert': ['startChangeAlert'],
  'image-export': ['startImageExport'],
  'dashboard-columns': ['startColumns'],
  'partner-request-board': ['startPartnerBoard'],
  'ship-save-line': [],
  'ship-item-load': ['startItemLoad'],
  'ship-item-load-both': [],
  'tablet-ship-expand': ['startExpand'],
  'tablet-prb-drop': ['startPartnerDrop'],
  'tablet-ship-assign-sep': [],
  'ship-item-workers': ['startItemWorkers'],
  'tablet-ship-assign': ['startNameBoard'],
  'tablet-ship-capstrip': ['startSpareStrip'],
  'tablet-ship-datebar': ['startDateBar'],
  'tablet-ship-sheet': ['startRowDrawer'],
  'pc-ship-sheet': ['startSideSheet'],
  'phone-ship-sheet': ['startPhoneSheet'],
};

/** 다른 구역이 만들어 새 화면에서도 그대로 싣는 파일. */
const STAYS = ['dayoff-admin-views', 'dayoff-admin', 'shipment-entry', 'foms-packing'];

const oldFiles = (template: string): string[] =>
  Array.from(readFileSync(template, 'utf8').matchAll(/asset_url\('js\/shipment\/([\w-]+)\.js'\)/g), (match) => match[1] ?? '');

test('옛 화면이 싣던 차례대로 켠다', () => {
  const old = [
    ...oldFiles('templates/shipment/partials/dashboard_main.html'),
    ...oldFiles('templates/partials/shared/js_chains/shipment-entry.html'),
  ].filter((name) => !STAYS.includes(name));

  expect(old.filter((name) => !(name in NEW_PIECE))).toEqual([]);
  expect(PIECES.map((piece) => piece.name)).toEqual(old.flatMap((name) => NEW_PIECE[name] ?? []));
});
