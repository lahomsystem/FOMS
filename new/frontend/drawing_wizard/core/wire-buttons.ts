/**
 * 단추 · 메뉴 · 글쇠를 마법사에 잇는다. 같은 자리에 듣기가 여럿이라 붙이는 차례가 곧 도는 차례다. 차례를 바꾸지 않는다.
 */
import { init as initAppbar } from '../frame/appbar';
import { initToolsMenu, watchLayout } from '../frame/chrome';
import { positionAlignToolbar } from './align';
import { autofill, wireAutofillDialog } from './autofill';
import { discardBackup, restoreBackup } from './backup';
import { initBomPanel } from './calc-panel';
import { els } from './els';
import { exportAll, exportPng } from './export';
import { changeExportDir } from './export-folder';
import { suppressLogoHideUntil } from './form';
import { bumpCellFont, resetTableLayout } from './form-layout';
import { currentSheet, redo, undo } from './history';
import { addImagesFromFiles, bindCanvasDnd } from './image-add';
import { canSave } from './load';
import { hideLogoPopup } from './logo';
import { closeHelp, closeLightbox, closeMenus, fitZoom, openHelp, setZoom, toggleMenu } from './menus';
import { positionMiniToolbar } from './mini-toolbar';
import { autoArrangeImages } from './part-arrange';
import { confirmDeleteQueued, deletePending, togglePending } from './pending';
import { renderPresetMenu } from './preset-menu';
import { pushDrawingRoom } from './room-push';
import { openSaveSend, save, saveAll } from './save';
import { exitWizard, leaving } from './server';
import { closeDrawer, toggleDrawer, togglePhotos, toggleProducts } from './side-lists';
import { syncAltCopyCursor } from './stage';
import { wiz } from './state';
import { addSheet } from './tabs';
import { annoMode, setAnnoMode, setHiColor, setHiWidth, setPenColor, setPenMode, setPenWidth } from './tool-mode';
import type { ToolMode } from './types';
import { closeVersionDialog, openVersionDialog } from './versions';
import { onKeyDown } from './wire-keys';
import { onClick, wireMiniToolbar } from './wire-minibar';
import { onCopyCut, onPaste } from './wire-paste';
import { onWheelZoom, wirePan, wireTouchNav } from './wire-view';

const button = (name: string): HTMLElement | null => document.getElementById('dws-btn-' + name);

/** 켜져 있으면 고르기로 돌아가고, 아니면 그 도구를 켠다. */
function flipTool(mode: ToolMode): void { setAnnoMode(annoMode === mode ? 'select' : mode); }

function wireEditButtons(): void {
  onClick(button('exit'), exitWizard);
  onClick(button('autofill'), autofill);
  onClick(button('arrange'), function () { autoArrangeImages(false); });
  initBomPanel();
  wireAutofillDialog();
  onClick(button('select'), function () { setAnnoMode('select'); });
  onClick(button('add-text'), function () { flipTool('text'); });
  onClick(button('undo'), undo);
  onClick(button('redo'), redo);
}

/** 저장 단추는 저장 뒤 보내기 창을 먼저 연다. 창이 뜨지 않는 화면이면 바로 저장한다. */
function wireSaveButtons(): void {
  onClick(els.saveBtn, function () { if (!openSaveSend('one')) { void save(); } });
  onClick(els.saveAllBtn, function () { if (!openSaveSend('all')) { void saveAll(); } });
  onClick(els.restoreBtn, restoreBackup);
  onClick(els.restoreDiscardBtn, discardBackup);
  onClick(els.roomPushBtn, function () { void pushDrawingRoom(); });
}

/** 지금 시트의 저장한 도면을 물어보고 지운다. */
function deleteSavedOfSheet(): void {
  const cs = currentSheet();
  if (cs && confirmDeleteQueued(cs.name)) { deletePending(cs.id); }
}

/** 창 바깥의 어두운 데를 눌렀을 때만 닫는다. */
function closeOnBackdrop(cover: HTMLElement | null, close: () => void): void {
  onClick(cover, function (e) { if (e.target === cover) { close(); } });
}

function wireSidePanels(): void {
  onClick(els.emptyAdd, function () { addSheet(); });
  onClick(els.productToggle, toggleProducts);
  onClick(els.panelBtn, toggleDrawer);
  onClick(els.productsBackdrop, closeDrawer);
  onClick(els.photosToggle, togglePhotos);
  onClick(els.pendingToggle, togglePending);
  onClick(els.delSavedBtn, deleteSavedOfSheet);
  onClick(els.lightboxClose, closeLightbox);
  onClick(els.helpBtn, openHelp);
  onClick(els.helpClose, closeHelp);
  closeOnBackdrop(els.help, closeHelp);
  closeOnBackdrop(els.lightbox, closeLightbox);
}

/** 메뉴를 여닫는 단추. 바깥을 누른 것으로 쳐서 곧바로 닫히지 않게 위로 올려보내지 않는다. */
function onMenuButton(name: string, menu: HTMLElement): void {
  onClick(button(name), function (e) { e.stopPropagation(); toggleMenu(menu); });
}

/** `attr` 이 붙은 단추마다, 누르면 그 값을 건넨다. */
function onPick(home: HTMLElement, attr: string, pick: (value: string) => void): void {
  home.querySelectorAll<HTMLElement>('[' + attr + ']').forEach(function (b) {
    onClick(b, function () { pick(b.getAttribute(attr)!); });
  });
}

function wireDrawTools(): void {
  onMenuButton('preset', els.presetMenu);
  renderPresetMenu();
  onMenuButton('shape', els.shapeMenu);
  onPick(els.shapeMenu, 'data-shape', function (shape) { closeMenus(); setAnnoMode(shape as ToolMode); });
  onClick(button('pen'), function () { closeMenus(); flipTool('pen'); });
  if (els.penPalette) {
    onPick(els.penPalette, 'data-pen-mode', setPenMode);
    onPick(els.penPalette, 'data-pen-color', setPenColor);
    onPick(els.penPalette, 'data-pen-width', function (w) { setPenWidth(parseInt(w, 10)); });
    onPick(els.penPalette, 'data-hi-color', setHiColor);
    onPick(els.penPalette, 'data-hi-width', function (w) { setHiWidth(parseInt(w, 10)); });
  }
  onClick(button('eraser'), function () { closeMenus(); flipTool('eraser'); });
  els.fileInput.addEventListener('change', function () {
    addImagesFromFiles(els.fileInput.files);
    els.fileInput.value = '';   // 같은 파일을 다시 골라도 알림이 오게
  });
}

function wireTableTools(): void {
  onClick(button('zoom-fit'), fitZoom);
  els.zoomRange.addEventListener('input', function () { setZoom((parseInt(els.zoomRange.value, 10) || 100) / 100); });
  onClick(els.fontDecBtn, function () { bumpCellFont(-1); });
  onClick(els.fontIncBtn, function () { bumpCellFont(1); });
  onClick(els.tableResetBtn, resetTableLayout);
}

function wireAppbarMenus(): void {
  onMenuButton('export', els.exportMenu);
  onClick(button('export-png'), exportPng);
  onClick(button('export-all'), exportAll);
  onClick(button('export-dir-change'), changeExportDir);
  onClick(button('version-history'), openVersionDialog);
  initToolsMenu({ toggleMenu: toggleMenu, closeMenus: closeMenus });
  initAppbar({ closeMenus: closeMenus });
}

/** 메뉴와 로고 창은 바깥을 누르면 닫는다. 로고 창을 연 그 누름은 여기까지 올라오므로 잠깐 봐준다. */
export function closeOnOutsideClick(e: MouseEvent): void {
  const at = e.target as Element;
  if (!at.closest('.dws-dropdown')) { closeMenus(); }
  if (Date.now() < suppressLogoHideUntil) { return; }
  if (!at.closest('#dws-logo-popup') && !at.closest('#dws-logo-cell')) { hideLogoPopup(); }
}

function wireDocument(): void {
  onClick(document.getElementById('dws-version-close'), closeVersionDialog);
  document.addEventListener('click', closeOnOutsideClick);
  document.addEventListener('paste', onPaste);
  document.addEventListener('copy', function (e) { onCopyCut(e, false); });
  document.addEventListener('cut', function (e) { if (canSave) { onCopyCut(e, true); } });
  document.addEventListener('keydown', onKeyDown);
}

function placeToolbars(): void { positionMiniToolbar(); positionAlignToolbar(); }

/** Alt 를 누르고 있으면 끌어서 복사하는 커서를 보인다. Alt 만 누르면 브라우저가 제 메뉴를 열어 버리므로 막는다. */
function wireAltKey(): void {
  window.addEventListener('keydown', function (e) {
    if (e.key !== 'Alt') { return; }
    if (!e.ctrlKey && !e.shiftKey && !e.metaKey) { e.preventDefault(); }
    syncAltCopyCursor(true);
  });
  window.addEventListener('keyup', function (e) { if (e.key === 'Alt') { syncAltCopyCursor(false); } });
  window.addEventListener('blur', function () { syncAltCopyCursor(false); });
}

function wireCanvas(): void {
  els.canvas.addEventListener('scroll', placeToolbars);
  window.addEventListener('resize', placeToolbars);
  watchLayout(placeToolbars, els.canvas, [document.getElementById('dws-calc')]);   // 창 크기는 그대로인데 계산 칸이나 목록 때문에 폭이 바뀔 때
  wirePan();
  els.canvas.addEventListener('wheel', onWheelZoom, { passive: false });
  wireAltKey();
  wireTouchNav();
  bindCanvasDnd();
}

/** 저장하지 않은 것이 있으면 화면을 떠날 때 브라우저가 묻게 한다. */
function askBeforeLeaving(e: BeforeUnloadEvent): void {
  if (wiz.dirty && !leaving) { e.preventDefault(); e.returnValue = ''; }
}

export function wireStatic(): void {
  wireEditButtons();
  wireSaveButtons();
  wireSidePanels();
  wireDrawTools();
  wireTableTools();
  wireAppbarMenus();
  wireMiniToolbar();
  wireDocument();
  wireCanvas();
  window.addEventListener('beforeunload', askBeforeLeaving);
}
