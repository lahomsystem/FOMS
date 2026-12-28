/** 견적서를 불러와 화면에 채운다. */
import { reasonText } from '../../shell/api';
import { offer } from '../../shell/hub';
import { erpIsDraftBackedOrder } from '../shared/order-id';
import { erpSaveStructured } from '../shared/save';
import { MOBILE_ESTIMATE_MQ } from './capture';
import { scheduleEstimateColumnRefresh } from './columns';
import { bindManualRows, renderItems } from './manual-rows';
import {
  type EstimateView,
  type SheetItem,
  type Variants,
  applyEstimateViewMode,
  bindMobilePreview,
  dropImage,
  newEstimateView,
  refreshMobilePreview,
  setImageUrl,
} from './mobile-preview';
import { bindChannelPushButton, bindExportButton } from './send';
import {
  type CompanyInfo,
  type CustomerInfo,
  type PaymentInfo,
  type PaymentSummary,
  applyCompanyInfo,
  applyCustomerInfo,
  applyEstimateLogo,
  applyEstimateStamp,
  applyPaymentAccountsOnly,
  applyPaymentInfo,
} from './sheet';
import {
  type EstimatePreview,
  getOrderId,
  hideSection,
  isEmbeddedEstimate,
  isErpEnabled,
  isMobileEstimateView,
  showSection,
} from './words';

/** 서버가 준 견적서. */
interface Sheet extends CustomerInfo, PaymentSummary {
  is_lahom?: boolean;
  factory2?: boolean;
  company_info?: CompanyInfo | null;
  company_info_variants?: Variants<CompanyInfo> | null;
  payment_info?: PaymentInfo | null;
  payment_info_variants?: Variants<PaymentInfo> | null;
  items?: SheetItem[] | null;
  estimate_preview?: EstimatePreview | null;
}

interface SheetAnswer {
  success?: boolean;
  data?: Sheet | null;
  error?: unknown;
}

/** 지금 화면에 열린 견적서. */
let current: EstimateView | null = null;
let listening = false;

/** 제2공장을 켜고 끄면 다시 받지 않고 회사, 로고, 도장, 계좌만 바꾼다. */
function applyFactory2(view: EstimateView, factory2: unknown): void {
  view.factory2 = !!factory2;
  const kind = factory2 ? 'factory2' : 'default';
  const logo = { isLahom: view.isLahom, factory2: view.factory2 };
  const company = view.companyInfos?.[kind];
  if (company) {
    applyCompanyInfo(company, logo);
  } else {
    applyEstimateLogo(logo);
    applyEstimateStamp(logo);
  }
  const payment = view.paymentInfos?.[kind];
  if (payment) applyPaymentAccountsOnly(payment);
}

async function afterEstimateRendered(view: EstimateView): Promise<void> {
  applyEstimateViewMode(view);
  scheduleEstimateColumnRefresh();
  if (isMobileEstimateView()) await refreshMobilePreview(view);
}

function hideSheet(): void {
  hideSection('est-viewport');
  hideSection('est-mobile-preview');
  hideSection('est-mobile-preview-fallback');
}

function fillSheet(view: EstimateView, sheet: Sheet): void {
  view.isLahom = !!sheet.is_lahom;
  view.factory2 = !!sheet.factory2;
  view.companyInfos = sheet.company_info_variants || null;
  view.paymentInfos = sheet.payment_info_variants || null;
  applyCompanyInfo(sheet.company_info || {}, { isLahom: view.isLahom, factory2: view.factory2 });
  applyCustomerInfo(sheet);
  renderItems(view, sheet.items, sheet.estimate_preview || {});
  applyPaymentInfo(sheet, sheet.payment_info || {});
}

function openToolbar(): void {
  document.getElementById('est-toolbar')?.classList.remove('erp-est-hidden');
  for (const id of ['btn-est-export', 'btn-est-channel-push']) {
    const btn = document.querySelector<HTMLButtonElement>(`#${id}`);
    if (btn) btn.disabled = false;
  }
}

async function fetchSheet(view: EstimateView, orderId: number): Promise<void> {
  const response = await fetch(`/api/orders/${orderId}/estimate-preview`);
  hideSection('est-loading');
  if (!response.ok) {
    showSection('est-empty');
    return;
  }

  const answer = await response.json() as SheetAnswer;
  if (!answer.success) {
    showSection('est-empty');
    const text = document.getElementById('est-empty-msg');
    if (text) text.textContent = reasonText(answer.error) || '견적서 데이터를 불러올 수 없습니다.';
    return;
  }

  fillSheet(view, answer.data || {});
  view.loaded = true;
  view.dirty = false;
  setImageUrl(view, '');
  openToolbar();
  await afterEstimateRendered(view);
}

async function loadEstimatePreview(view: EstimateView): Promise<void> {
  if (!isErpEnabled()) return;
  const orderId = getOrderId();
  if (!orderId) {
    hideSection('est-loading');
    hideSheet();
    showSection('est-empty');
    return;
  }
  if (view.loaded) return;

  hideSection('est-empty');
  hideSheet();
  view.showsOriginal = false;
  showSection('est-loading');
  try {
    await fetchSheet(view, orderId);
  } catch (err) {
    hideSection('est-loading');
    showSection('est-empty');
    console.error('[estimate-preview] fetch error:', err);
  }
}

function forgetEstimate(view: EstimateView): void {
  view.loaded = false;
  view.dirty = true;
  view.companyInfos = null;
  view.paymentInfos = null;
  dropImage(view);
}

/** 처음 저장하기 전이거나 고객 이름이 비었으면 저장하지 않고 서버에 있는 것을 보인다. */
function shouldSaveFirst(view: EstimateView): boolean {
  if (!view.dirty || getOrderId() <= 0 || erpIsDraftBackedOrder()) return false;
  return !!document.querySelector<HTMLInputElement>('#erp-customer-name')?.value.trim();
}

/** 견적서 탭을 열면 고친 주문을 먼저 저장하고 받아 온다. */
async function openTab(view: EstimateView): Promise<void> {
  if (!view.dirty && view.loaded) {
    await afterEstimateRendered(view);
    return;
  }

  view.loaded = false;
  dropImage(view);
  if (shouldSaveFirst(view)) {
    try {
      await erpSaveStructured({ redirect: false, _skipValidation: true });
    } catch {
      // 저장하지 못했으면 서버에 있던 것을 보인다. 못 한 까닭은 저장하는 쪽이 알린다.
    }
  }
  await loadEstimatePreview(view);
}

/** 주문서를 고치면 받아 둔 견적서와 떠 둔 그림이 낡은 것이 된다. */
function noticeEdit(e: Event): void {
  const target = e.target as HTMLElement;
  const isErpField = !!target.dataset && 'erp' in target.dataset;
  const isExtraItem = target.id === 'erp-free-input-text' || target.id === 'erp-free-input-amount'
    || !!target.closest?.('#erp-extra-items .order-extras__rows');
  if (!isErpField && !isExtraItem) return;
  if (!current) return;
  current.dirty = true;
  dropImage(current);
}

/** 창 너비가 휴대폰과 PC 사이를 오가면 보이는 것을 바꾼다. */
function followWidth(): void {
  if (!current) return;
  applyEstimateViewMode(current);
  if (current.loaded && isMobileEstimateView()) void refreshMobilePreview(current);
}

/** 문서와 창 너비는 화면을 갈아 끼워도 그대로라 한 번만 듣는다. */
function listenOnce(): void {
  if (listening) return;
  listening = true;
  window.matchMedia(MOBILE_ESTIMATE_MQ).addEventListener('change', followWidth);
  document.addEventListener('input', noticeEdit, true); // perf-ok: 위 listening 표시로 탭마다 한 번만 묶는다
}

function openEstimate(view: EstimateView): void {
  const tab = document.getElementById('erp-estimate-tab');
  if (!tab) return;

  // 앞 화면은 이미 사라졌으니 떠 둔 그림을 놓아준다.
  if (current) dropImage(current);
  current = view;
  bindExportButton(view);
  bindChannelPushButton();
  bindManualRows(view);
  bindMobilePreview(view);
  listenOnce();
  tab.addEventListener('shown.bs.tab', () => { void openTab(view); });

  // 다른 화면에 끼워 넣은 견적서는 탭을 여는 일이 없어 스스로 받아 온다.
  if (isEmbeddedEstimate()) {
    setTimeout(() => { if (!view.loaded) void loadEstimatePreview(view); }, 50);
  }
}

/** 주소가 견적서를 열라고 해서 탭이 저절로 열리는 화면. */
const opensByAddress = (): boolean => new URLSearchParams(window.location.search).get('open') === 'erp-estimate';

export function startEstimatePreview(): void {
  const view = newEstimateView();
  // 저절로 열릴 때는 사람이 고친 것이 없다. 들여다보기만 했는데 주문이 저장되면 안 된다.
  if (opensByAddress()) view.dirty = false;
  const changeFactory2 = (factory2: unknown): void => applyFactory2(view, factory2);
  offer('erpApplyEstimateFactory2Variant', changeFactory2, { forOldScripts: true });
  // 계좌만 바꾸던 때의 이름으로 부르는 곳이 있어 함께 내놓는다.
  offer('erpApplyEstimatePaymentVariant', changeFactory2, { forOldScripts: true });
  offer('erpInvalidateEstimateCache', () => forgetEstimate(view), { forOldScripts: true });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => openEstimate(view)); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    openEstimate(view);
  }
}
