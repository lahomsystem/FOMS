/** 표의 칸을 고쳐 저장하고 줄을 차례대로 세운다. */
import { stopWhenRemoved } from '../../shell/screen';
import { listenOnDocument, pressFirst } from '../lib/listen';
import { closeAddButtons, wireAddButtons } from './add-buttons';
import { fillAllSuggestions, loadSettings } from './choices';
import { wireSiteExtras } from './site-extra';
import { paintFromServer, sortRows, sortRowsSoon } from './sort-rows';
import { inputLeft, pressStarted, textPresses } from './text-cells';
import { tintTimes } from './text-row';

/** 휴대폰에서 이미지를 저장할 때 표를 늦게 받아 끼우고 알린다. */
const TABLE_LOADED = 'foms:ship-pc-table-loaded';

async function useSettings(): Promise<void> {
  const answered = await loadSettings();
  fillAllSuggestions();
  if (answered) sortRows();
}

/** 고치던 시공자 칸을 떠나면 저장하지 않더라도 줄을 다시 세운다. */
function sortWhenWorkerLeft(): void {
  document.querySelector('.shipment-table')?.addEventListener('blur', ({ target }) => {
    if (target instanceof Element && target.getAttribute('data-field') === 'construction_workers') sortRowsSoon();
  }, true);
}

/** 칸을 누르기 시작한 때와 입력 칸을 떠난 때는 다른 이벤트보다 먼저 듣는다. */
function listenFirst(root: HTMLElement): void {
  document.addEventListener('mousedown', pressStarted, true);
  document.addEventListener('blur', inputLeft, true);
  document.addEventListener(TABLE_LOADED, sortRows);
  stopWhenRemoved(root, [
    () => document.removeEventListener('mousedown', pressStarted, true),
    () => document.removeEventListener('blur', inputLeft, true),
    () => document.removeEventListener(TABLE_LOADED, sortRows),
  ]);
}

/** 화면 위쪽의 저장 단추들은 표 위의 [이미지 저장] 을 대신 누른다. */
function wireExportButtons(): void {
  for (const button of document.querySelectorAll('.js-shipment-export-trigger')) {
    button.addEventListener('click', () => document.getElementById('btn-export-image')?.click());
  }
}

export function startBoard(root: HTMLElement): void {
  paintFromServer();
  void useSettings();
  sortWhenWorkerLeft();
  wireSiteExtras();
  tintTimes();
  listenFirst(root);
  listenOnDocument(root, {
    click: (event) => {
      const target = event.target as Element;
      closeAddButtons(target);
      if (!pressFirst(target, textPresses)) return;
      event.preventDefault();
      event.stopPropagation();
    },
  });
  wireAddButtons();
  wireExportButtons();
}
