// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 화면에서 찾아 둔 칸과 단추. */

/* ========================================================================
 * [3] form render
 * ====================================================================== */
export const els = {};

export function cacheDom() {
  els.customer = document.getElementById('dws-customer');
  els.readonlyBanner = document.getElementById('dws-readonly-banner');
  els.autosaveBanner = document.getElementById('dws-autosave-banner');
  els.autosaveBannerReason = document.getElementById('dws-autosave-banner-reason');
  els.saveStatus = document.getElementById('dws-save-status');
  els.restoreBanner = document.getElementById('dws-restore-banner');
  els.restoreText = document.getElementById('dws-restore-text');
  els.restoreBtn = document.getElementById('dws-btn-restore');
  els.restoreDiscardBtn = document.getElementById('dws-btn-restore-discard');
  els.products = document.getElementById('dws-products');
  els.productList = document.getElementById('dws-product-list');
  els.productToggle = document.getElementById('dws-products-toggle');
  els.panelBtn = document.getElementById('dws-btn-panel');
  els.productsBackdrop = document.getElementById('dws-products-backdrop');
  els.photos = document.getElementById('dws-photos');
  els.photosTitle = document.getElementById('dws-photos-title');
  els.photosToggle = document.getElementById('dws-photos-toggle');
  els.photoGrid = document.getElementById('dws-photo-grid');
  els.pending = document.getElementById('dws-pending');
  els.pendingTitle = document.getElementById('dws-pending-title');
  els.pendingToggle = document.getElementById('dws-pending-toggle');
  els.pendingGrid = document.getElementById('dws-pending-grid');
  els.delSavedBtn = document.getElementById('dws-btn-delete-saved');
  els.orderToggle = document.getElementById('dws-orderlist-toggle');
  els.orderOn = document.getElementById('dws-orderlist-on');
  els.lightbox = document.getElementById('dws-lightbox');
  els.lightboxImg = document.getElementById('dws-lightbox-img');
  els.lightboxClose = document.getElementById('dws-lightbox-close');
  els.help = document.getElementById('dws-help');
  els.helpClose = document.getElementById('dws-help-close');
  els.helpBtn = document.getElementById('dws-btn-help');
  els.tabbar = document.getElementById('dws-tabbar');
  els.canvas = document.getElementById('dws-canvas');
  els.empty = document.getElementById('dws-empty');
  els.emptyAdd = document.getElementById('dws-empty-add');
  els.wrap = document.getElementById('dws-stage-wrap');
  els.stage = document.getElementById('dws-stage');
  els.form = document.getElementById('dws-form');
  els.anno = document.getElementById('dws-anno');
  els.logoCell = document.getElementById('dws-logo-cell');
  els.logoImg = document.getElementById('dws-logo-img');
  els.logoPopup = document.getElementById('dws-logo-popup');
  els.saveBtn = document.getElementById('dws-btn-save');
  els.saveAllBtn = document.getElementById('dws-btn-save-all');
  els.roomPushBtn = document.getElementById('dws-btn-room-push');
  els.zoomRange = document.getElementById('dws-zoom-range');
  els.zoomLabel = document.getElementById('dws-zoom-label');
  els.fileInput = document.getElementById('dws-file-input');
  els.mtTrim = document.getElementById('dws-mt-trim');
  els.mtFlipX = document.getElementById('dws-mt-flip-x');
  els.mtFlipY = document.getElementById('dws-mt-flip-y');
  els.mtLockBtns = ['text', 'image', 'shape'].map(function (k) { return document.getElementById('dws-mt-lock-' + k); }).filter(Boolean);
  els.mtEyedropBtns = ['text', 'shape'].map(function (k) { return document.getElementById('dws-mt-eyedrop-' + k); }).filter(Boolean);
  els.presetMenu = document.getElementById('dws-preset-menu');
  els.shapeMenu = document.getElementById('dws-shape-menu');
  els.exportMenu = document.getElementById('dws-export-menu');
  els.toolsMenu = document.getElementById('dws-tools-menu');   // 앱바 '도구 ▾'(좁은 폭 묶음, wizard-chrome.js)
  els.mt = document.getElementById('dws-minitoolbar');
  els.mtText = document.getElementById('dws-mt-text');
  els.mtPresetBtn = document.getElementById('dws-mt-preset-btn');
  els.mtPresetMenu = document.getElementById('dws-mt-preset-menu');
  els.mtImage = document.getElementById('dws-mt-image');
  els.mtPart = document.getElementById('dws-mt-part');
  els.mtShape = document.getElementById('dws-mt-shape');
  els.mtSize = document.getElementById('dws-mt-size');
  els.mtBold = document.getElementById('dws-mt-bold');
  els.mtAlign = document.getElementById('dws-mt-align');
  els.mtRatio = document.getElementById('dws-mt-ratio');
  els.mtStroke = document.getElementById('dws-mt-stroke');
  els.versionDialog = document.getElementById('dws-version-dialog');
  els.versionList = document.getElementById('dws-version-list');
  els.toastHost = document.getElementById('dws-toast-host');
  els.mobileNotice = document.getElementById('dws-mobile-notice');
  els.modeHint = document.getElementById('dws-mode-hint');
  els.penPalette = document.getElementById('dws-pen-palette');
  els.fontDecBtn = document.getElementById('dws-btn-font-dec');
  els.fontIncBtn = document.getElementById('dws-btn-font-inc');
  els.tableResetBtn = document.getElementById('dws-btn-table-reset');
  els.dividers = document.getElementById('dws-dividers');
  els.alignToolbar = document.getElementById('dws-aligntoolbar');
}
