/** 도면 마법사에서 시공 체크리스트를 적는 칸과 도면 위 번호. 마법사가 창구를 내놓으면 시작한다. */
import { whenOffered } from '../../shell/hub';
import type { Spot } from '../paper';
import { board, findRow, NEW, type Wizard } from './board';
import { readChecked } from './checked';
import { keepFitted } from './fit';
import { followCalc } from './fold';
import { buildPanel, drawPanel, growWithPanel, textBox } from './panel';
import { buildHint, buildLayer, drawPins, listenToLayer } from './pins';
import { drawProductTags } from './product-tags';
import { addRow, MOST_ROWS } from './rows';
import { listenToTools, stopWaiting } from './tool';
import { listenToPanel } from './typing';

/** 받은 자리를 줄에 적는다. [체크]로 찍었으면 새 줄을 만든다. 적은 줄의 id 를 준다. */
function takeSpot(wizard: Wizard, spot: Spot): string | null {
  const sheet = wizard.sheet();
  if (!sheet) return null;
  if (board.waiting !== NEW) {
    const row = findRow(wizard, board.waiting);
    if (row) Object.assign(row, spot);
    return row?.id ?? null;
  }
  const id = wizard.rid('c-');
  if (addRow(sheet, { id, text: '', ...spot })) return id;
  wizard.toast(`한 시트에 ${MOST_ROWS}줄까지 적을 수 있습니다.`);
  return null;
}

function start(wizard: Wizard, panel: HTMLElement, stage: HTMLElement, canvas: HTMLElement): void {
  const layer = buildLayer(stage), hint = buildHint(canvas);
  let shownSheet: string | undefined;
  const redraw = (): void => {
    keepFitted(wizard, canvas, () => drawPanel(panel, wizard));
    drawPins(layer, hint, wizard);
    drawProductTags(wizard);
  };
  const readAgain = (): void => { void readChecked(wizard.orderId).then(redraw); };
  const type = (id: string): void => textBox(panel, id)?.focus();

  const open = (): void => {
    buildPanel(panel, wizard.canSave());
    redraw();
    readAgain();
  };
  wizard.on('loaded', open);
  if (wizard.hydrated()) open();
  wizard.on('pending', readAgain);
  wizard.on('sheet', () => {
    // 같은 시트의 탭만 다시 그린 것이면 고른 줄을 그대로 둔다.
    const id = wizard.sheet()?.id;
    if (id !== shownSheet) { board.selected = board.waiting = null; stopWaiting(redraw); }
    shownSheet = id;
    redraw();
  });

  followCalc(redraw);
  growWithPanel(panel);
  listenToTools(wizard, redraw);
  listenToPanel(panel, wizard, redraw);
  listenToLayer(layer, wizard, {
    onPlaced(spot) {
      const isNew = board.waiting === NEW;
      const id = takeSpot(wizard, spot);
      board.selected = id;
      board.isFolded = false;
      stopWaiting(redraw);
      if (!id) return;
      wizard.markDirty();
      redraw();
      if (isNew) type(id);
    },
    onMoved: () => { wizard.markDirty(); redraw(); },
    onPicked(id) {
      board.selected = id;
      board.isFolded = false;
      redraw();
      type(id);
    },
  });
}

const panel = document.getElementById('ck-panel');
const stage = document.getElementById('dws-stage');
const canvas = document.getElementById('dws-canvas');
if (panel && stage && canvas) whenOffered<Wizard>('FomsWizardCore', (wizard) => start(wizard, panel, stage, canvas));
