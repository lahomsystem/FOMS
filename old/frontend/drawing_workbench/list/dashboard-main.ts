/**
 * 작업실 목록 화면을 켠다. 목록을 열 때마다 처음부터 다시 돈다.
 *
 * 앞서 돈 것도 남아서 새로 온 목록을 함께 켠다. 그래서 목록을 두 번째 열면 담당 저장 단추를 두 스크립트가 듣는다.
 * 옛 화면이 그렇게 움직이므로 똑같이 둔다.
 */
import { ask, offer, oldScriptRan } from '../../shell/hub';
import { openBatchAssignModal, openSingleAssignModal, saveBatchAssign, saveSingleAssign } from './assign';
import { bindFilterForm, bindPipelineDelegation, buildPageUrl, buildSortUrl } from './go';
import { newListeners } from './listen';
import { clearAllSelections, toggleSelectAll, updateBatchBar } from './pick-rows';
import { bindTablePresses } from './press';
import { bindMobileCards, bindRowNavigation } from './row-open';

/** 표의 단추와 태블릿 스크립트, 날짜 판이 이 이름으로 부른다. */
const FOR_SCREENS = {
  toggleSelectAll,
  updateBatchBar,
  clearAllSelections,
  openBatchAssignModal,
  openSingleAssignModal,
  build_sort_url: buildSortUrl,
  build_page_url: buildPageUrl,
};

const { listen, stopAll } = newListeners();
let saving: AbortController | null = null;

function isDrawingWorkbenchDashboard(): boolean {
  return Boolean(document.querySelector('.dw-process-map, .b4-root[data-board-rows]'));
}

/** 스위치를 끈 뒤에 온 화면은 옛 스크립트를 싣고 있어 그것이 맡는다. */
function hasOldScript(): boolean {
  return Boolean(document.querySelector('script[src*="/js/drawing/workbench-dashboard.js"]'));
}

/** 문서에서 듣는 것은 한 번만 건다. 표시는 옛 스크립트도 알아보게 옛 이름으로 남긴다. */
function bindOnce(mark: string, bind: () => void): void {
  if (ask(mark) === '1') return;
  offer(mark, '1', { forOldScripts: true });
  bind();
}

function bindSaveButton(id: string, save: (signal: AbortSignal) => Promise<void>, signal: AbortSignal): void {
  const button = document.getElementById(id);
  if (button) listen(button, 'click', () => { void save(signal); });
}

function init(): void {
  if (!isDrawingWorkbenchDashboard() || hasOldScript()) return;
  // 스위치를 켜기 전에 돌던 옛 스크립트가 이 탭에 남아 있으면 화면을 새로 읽어 걷어 낸다.
  if (oldScriptRan('openBatchAssignModal')) {
    window.location.reload();
    return;
  }
  Object.entries(FOR_SCREENS).forEach(([name, value]) => offer(name, value, { forOldScripts: true }));
  bindOnce('__DW_WORKBENCH_PIPELINE_BOUND', bindPipelineDelegation);
  bindOnce('__DW_WORKBENCH_ROW_NAV_BOUND', bindRowNavigation);
  bindOnce('__DW_WORKBENCH_TABLE_BOUND', bindTablePresses);

  stopAll();
  saving?.abort();
  saving = new AbortController();
  bindSaveButton('btn-save-batch-assign', saveBatchAssign, saving.signal);
  bindSaveButton('btn-save-single-assign', saveSingleAssign, saving.signal);
  bindMobileCards(listen);
  bindFilterForm(listen);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); // perf-ok: 문서를 읽는 동안 한 번만 불린다
else init();
document.addEventListener('foms:erp-shell-fragment-swapped', init); // perf-ok: 옛 화면도 열 때마다 쌓인다. 동작을 같게 두려고 그대로 옮겼다
