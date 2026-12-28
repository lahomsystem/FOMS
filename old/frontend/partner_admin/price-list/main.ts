/** 협력사 단가표 화면의 시작 파일. 판을 받아 통합 단가표 모양으로 그리고 단추를 잇는다. */
import { startScreen } from '../../shell/start';
import { readFile, useImported } from './import';
import { $, readPage, state } from './page';
import { closeSaveForm, openSaveForm, save } from './save';
import { renderSheet } from './sheet';
import { load, openVersion } from './versions';

function start(root: HTMLElement): void {
  readPage(root);
  $('[data-pl-import-btn]').addEventListener('click', function () { $('[data-pl-import-file]').click(); });
  $<HTMLInputElement>('[data-pl-import-file]').addEventListener('change', readFile);
  $<HTMLSelectElement>('[data-pl-brand]').addEventListener('change', function () { if (state.imported) useImported(this.value); });
  $('[data-pl-edit]').addEventListener('click', function () { state.editing = !state.editing; renderSheet(); });
  $<HTMLSelectElement>('[data-pl-version]').addEventListener('change', openVersion);
  $('[data-pl-save-open]').addEventListener('click', openSaveForm);
  $('[data-pl-save-cancel]').addEventListener('click', closeSaveForm);
  $('[data-pl-save-form]').addEventListener('submit', save);
  window.addEventListener('beforeunload', function (e) { if (state.dirty) { e.preventDefault(); e.returnValue = ''; } });
  void load();
}

startScreen('[data-pl-root]', 'FomsPriceListPanel', start);
