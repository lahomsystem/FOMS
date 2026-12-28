/** 화면에서 찾아 둔 칸과 단추. */
import type { Divider } from './types';

/** 두 화면 갈래의 템플릿에 늘 있는 요소를 찾는다. */
function at<T extends HTMLElement = HTMLElement>(id: string): T { return document.getElementById(id) as T; }

/** 고른 것의 종류마다 하나씩 있는 단추들. */
function eachKind(prefix: string, kinds: string[]): HTMLButtonElement[] {
  return kinds.map(function (k) { return at<HTMLButtonElement>(prefix + k); }).filter(Boolean);
}

/** 위쪽 띠와 저장 상태. */
function findNotices() {
  return {
    customer: at('dws-customer'),
    readonlyBanner: at('dws-readonly-banner'),
    autosaveBanner: at('dws-autosave-banner'),
    autosaveBannerReason: at('dws-autosave-banner-reason'),
    saveStatus: at('dws-save-status'),
    restoreBanner: at('dws-restore-banner'),
    restoreText: at('dws-restore-text'),
    restoreBtn: at<HTMLButtonElement>('dws-btn-restore'),
    restoreDiscardBtn: at<HTMLButtonElement>('dws-btn-restore-discard'),
  };
}

/** 왼쪽의 제품 · 실측 사진 · 저장한 도면 목록. */
function findSideLists() {
  return {
    products: at('dws-products'),
    productList: at('dws-product-list'),
    productToggle: at<HTMLButtonElement>('dws-products-toggle'),
    panelBtn: at<HTMLButtonElement>('dws-btn-panel'),
    productsBackdrop: at('dws-products-backdrop'),
    photos: at('dws-photos'),
    photosTitle: at('dws-photos-title'),
    photosToggle: at<HTMLButtonElement>('dws-photos-toggle'),
    photoGrid: at('dws-photo-grid'),
    pending: at('dws-pending'),
    pendingTitle: at('dws-pending-title'),
    pendingToggle: at<HTMLButtonElement>('dws-pending-toggle'),
    pendingGrid: at('dws-pending-grid'),
    delSavedBtn: at<HTMLButtonElement>('dws-btn-delete-saved'),
    orderToggle: at('dws-orderlist-toggle'),
    orderOn: at<HTMLInputElement>('dws-orderlist-on'),
  };
}

/** 화면을 덮는 창. */
function findOverlays() {
  return {
    lightbox: at('dws-lightbox'),
    lightboxImg: at<HTMLImageElement>('dws-lightbox-img'),
    lightboxClose: at<HTMLButtonElement>('dws-lightbox-close'),
    help: at('dws-help'),
    helpClose: at<HTMLButtonElement>('dws-help-close'),
    helpBtn: at<HTMLButtonElement>('dws-btn-help'),
  };
}

/** 시트 탭과 도면. */
function findSheetArea() {
  return {
    tabbar: at('dws-tabbar'),
    canvas: at('dws-canvas'),
    empty: at('dws-empty'),
    emptyAdd: at<HTMLButtonElement>('dws-empty-add'),
    wrap: at('dws-stage-wrap'),
    stage: at('dws-stage'),
    form: at('dws-form'),
    anno: at('dws-anno'),
    logoCell: at('dws-logo-cell'),
    logoImg: at<HTMLImageElement>('dws-logo-img'),
    logoPopup: at('dws-logo-popup'),
  };
}

/** 저장 단추와 배율. */
function findActions() {
  return {
    saveBtn: at<HTMLButtonElement>('dws-btn-save'),
    saveAllBtn: at<HTMLButtonElement>('dws-btn-save-all'),
    roomPushBtn: at<HTMLButtonElement>('dws-btn-room-push'),
    zoomRange: at<HTMLInputElement>('dws-zoom-range'),
    zoomLabel: at('dws-zoom-label'),
    fileInput: at<HTMLInputElement>('dws-file-input'),
  };
}

/** 펼치는 메뉴. */
function findMenus() {
  return {
    presetMenu: at('dws-preset-menu'),
    shapeMenu: at('dws-shape-menu'),
    exportMenu: at('dws-export-menu'),
    toolsMenu: at('dws-tools-menu'),
  };
}

/** 고른 것 옆에 뜨는 막대. */
function findMiniToolbar() {
  return {
    mt: at('dws-minitoolbar'),
    mtText: at('dws-mt-text'),
    mtPresetBtn: at<HTMLButtonElement>('dws-mt-preset-btn'),
    mtPresetMenu: at('dws-mt-preset-menu'),
    mtImage: at('dws-mt-image'),
    mtPart: at<HTMLSelectElement>('dws-mt-part'),
    mtShape: at('dws-mt-shape'),
    mtSize: at<HTMLSelectElement>('dws-mt-size'),
    mtBold: at<HTMLButtonElement>('dws-mt-bold'),
    mtAlign: at<HTMLButtonElement>('dws-mt-align'),
    mtRatio: at<HTMLButtonElement>('dws-mt-ratio'),
    mtStroke: at<HTMLSelectElement>('dws-mt-stroke'),
    mtTrim: at<HTMLButtonElement>('dws-mt-trim'),
    mtFlipX: at<HTMLButtonElement>('dws-mt-flip-x'),
    mtFlipY: at<HTMLButtonElement>('dws-mt-flip-y'),
    mtLockBtns: eachKind('dws-mt-lock-', ['text', 'image', 'shape']),
    mtEyedropBtns: eachKind('dws-mt-eyedrop-', ['text', 'shape']),
  };
}

/** 버전 창 · 알림 · 펜 · 표 도구. */
function findTableTools() {
  return {
    versionDialog: at<HTMLDialogElement>('dws-version-dialog'),
    versionList: at('dws-version-list'),
    toastHost: at('dws-toast-host'),
    mobileNotice: at('dws-mobile-notice'),
    modeHint: at('dws-mode-hint'),
    penPalette: at('dws-pen-palette'),
    fontDecBtn: at<HTMLButtonElement>('dws-btn-font-dec'),
    fontIncBtn: at<HTMLButtonElement>('dws-btn-font-inc'),
    tableResetBtn: at<HTMLButtonElement>('dws-btn-table-reset'),
    dividers: at('dws-dividers'),
    alignToolbar: at('dws-aligntoolbar'),
  };
}

function findAll() {
  return {
    ...findNotices(),
    ...findSideLists(),
    ...findOverlays(),
    ...findSheetArea(),
    ...findActions(),
    ...findMenus(),
    ...findMiniToolbar(),
    ...findTableTools(),
  };
}

/** 표에서 자리와 크기를 바꾸는 칸과 선. 이름은 `form-layout.ts` 가 붙인다. */
type CellName =
  | 'aL1' | 'aL2' | 'aL3' | 'aL4' | 'aProduct' | 'aL5' | 'aSite' | 'aL6' | 'aSales'
  | 'bCdate' | 'bCname' | 'bPhone' | 'bL1' | 'bColor' | 'bL2' | 'bW300' | 'bL3' | 'bMphone'
  | 'addrLabel' | 'addr' | 'handleLabel' | 'handle' | 'drawerLabel' | 'drawer' | 'etcLabel' | 'misc' | 'logo'
  | 'topFrame' | 'hAb' | 'hBc' | 'hCd' | 'vC1' | 'vC2' | 'vC3' | 'vC4' | 'vC5' | 'vC6' | 'vC7' | 'vC8' | 'vAddr';

/** 화면을 띄운 뒤에 다른 파일이 만들어 넣는 것. 만들기 전에는 없다. */
interface MadeLater {
  lay?: Record<CellName, HTMLElement> & { cells: NodeListOf<HTMLElement> };
  /** 표의 칸 경계를 끄는 손잡이. */
  divEls?: { el: HTMLElement; meta: Divider }[];
  mtPartNote?: HTMLElement;
  mtPartOk?: HTMLButtonElement;
}

/** `cacheDom` 이 채운다. 그 전에는 비어 있다. */
export const els = {} as ReturnType<typeof findAll> & MadeLater;

export function cacheDom(): void { Object.assign(els, findAll()); }
