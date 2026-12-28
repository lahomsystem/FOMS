/** 주문서를 화면에 올린다. */
import { ask } from '../../shell/hub';
import { erpMountChannelPushResendModal } from '../panels/push-confirm';
import { erpBindAttachmentPasteUpload } from './attachment-paste';
import { erpUploadSelectedAttachments } from './attachment-upload';
import { erpLoadAttachments } from './attachments';
import { bindChannelPush } from './channel-push';
import { initErpMainDatePickers, offerItemRowCalendar } from './date-pickers';
import { rememberFirstFill } from './first-fill';
import { erpRenderItemAttachmentPanels } from './item-attachments';
import { erpBindAutosizeTextareas } from './item-rows';
import { erpConsumeBootstrap, erpLoadStructured, type OrderAnswer } from './load';
import { loadMeasurementPanel, markSelectedDay } from './measure-days';
import { keepMeasurementFresh } from './measure-refresh';
import { erpCopyToClipboard, erpGenerateConversionText } from './message';
import { ERP_ORDER_ENABLED, ORDER_ID, getErpOrderConfigElement, isErpOrderDraftMode, syncErpOrderGlobalsFromDom } from './order-id';
import { syncWorkflowStageByOrderer } from './orderer';
import {
    erpBindReceivedTimeControl,
    erpBindScheduleTimeControl,
    erpBindUrgentReasonControl,
    erpFormatHalfHourTime,
    erpSetReceivedTimeControlValue,
} from './times';

interface Autosave {
    isDirty?: () => boolean;
    recaptureBaseline?: () => void;
}

/** 이 시간이 지나면 무엇이 잘못됐더라도 주문서를 보여 준다. */
const SHOW_ANYWAY_MS = 3000;

/** 채우는 동안 가려 둔 주문서를 보여 준다. 어느 길로 끝나든 꼭 불러야 빈 화면으로 남지 않는다. */
export function erpMarkSurfaceReady(): void {
    const pane = document.getElementById('erp-order');
    if (pane && !pane.dataset.erpReady) pane.dataset.erpReady = '1';
}

/** 첨부는 주문서를 보여 준 뒤에 받는다. */
export function erpLoadDeferredSurfaceDecorations(): void {
    if (!ERP_ORDER_ENABLED || !ORDER_ID) return;
    void erpLoadAttachments().then(erpRenderItemAttachmentPanels);
}

/** 화면이 한 번 그려질 때까지 기다린다. */
function _erpYieldForFirstPaint(): Promise<unknown> {
    return new Promise((resolve) => {
        window.requestAnimationFrame(() => window.requestAnimationFrame(resolve));
    });
}

export function bindTimeControls(): void {
    erpBindReceivedTimeControl();
    erpBindScheduleTimeControl('erp-measurement-time-select', 'erp-measurement-time');
    erpBindScheduleTimeControl('erp-construction-time-select', 'erp-construction-time');
    erpBindUrgentReasonControl();
}

function bindUploads(): void {
    const button = document.getElementById('erp-attachments-upload-btn');
    button?.addEventListener('click', () => erpUploadSelectedAttachments(button));
    for (const id of ['erp-attachments-input', 'erp-attachments-gallery-input']) {
        const input = document.querySelector<HTMLInputElement>(`#${id}`);
        input?.addEventListener('change', () => {
            if (input.files?.length) void erpUploadSelectedAttachments(input);
        });
    }
    erpBindAttachmentPasteUpload();
}

function orderTabOpen(): boolean {
    const pane = document.getElementById('erp-order');
    return !!document.getElementById('erp-order-tab')?.classList.contains('active')
        || !!pane?.classList.contains('active') || !!pane?.classList.contains('show');
}

async function loadFirst(received: OrderAnswer | null, showAnyway: number): Promise<void> {
    window.clearTimeout(showAnyway);
    erpMarkSurfaceReady();
    await _erpYieldForFirstPaint();
    await erpLoadStructured(received || undefined, { deferAttachments: true });
    markSelectedDay();
    erpLoadDeferredSurfaceDecorations();
}

/** 새 주문의 접수 날짜와 시각을 지금으로 맞춘다. */
function setReceivedNow(): void {
    const now = new Date();
    const dateBox = document.querySelector<HTMLInputElement>('#erp-received-date');
    const timeBox = document.querySelector<HTMLInputElement>('#erp-received-time');
    if (dateBox) dateBox.value = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')].join('-');
    if (timeBox) {
        timeBox.value = erpFormatHalfHourTime(now);
        erpSetReceivedTimeControlValue(timeBox.value);
    }
    const stage = document.querySelector<HTMLSelectElement>('#erp-workflow-stage');
    if (stage && !stage.value) stage.value = 'RECEIVED';
    syncWorkflowStageByOrderer();
}

/** 다른 탭에 갔다가 주문 탭으로 돌아왔을 때. 고치던 것이 있으면 다시 받지 않는다. 받으면 적은 글이 지워진다. */
async function showOrderTab(): Promise<void> {
    initErpMainDatePickers();
    void loadMeasurementPanel();
    const fileInput = document.querySelector<HTMLInputElement>('#erp-attachments-input');
    if (fileInput) fileInput.value = '';
    erpBindAttachmentPasteUpload();
    const saved = ORDER_ID > 0;
    if (!saved && isErpOrderDraftMode()) setReceivedNow();
    if (!saved) return;
    const autosave = ask<Autosave>('fomsErpAutosave');
    if (!autosave?.isDirty?.()) {
        await erpLoadStructured();
        autosave?.recaptureBaseline?.();
    }
    void loadMeasurementPanel();
}

/** 한 화면에 한 번만 묶는다. */
function mountOnce(mountRoot: HTMLElement): void {
    erpMountChannelPushResendModal();
    bindTimeControls();
    erpBindAutosizeTextareas(mountRoot);
    const showAnyway = window.setTimeout(erpMarkSurfaceReady, SHOW_ANYWAY_MS);
    offerItemRowCalendar();
    bindUploads();
    document.getElementById('erp-gen-text-btn')?.addEventListener('click', erpGenerateConversionText);
    document.getElementById('erp-copy-text-btn')?.addEventListener('click', erpCopyToClipboard);
    bindChannelPush();
    initErpMainDatePickers();
    void loadMeasurementPanel();
    keepMeasurementFresh();

    // 서버가 화면에 넣어 둔 주문이 있으면 그것으로 채워 한 번 덜 받는다.
    const received = erpConsumeBootstrap();
    if (ORDER_ID > 0 && orderTabOpen()) {
        rememberFirstFill(loadFirst(received, showAnyway));
    } else {
        window.clearTimeout(showAnyway);
        erpMarkSurfaceReady();
    }
    document.getElementById('erp-order-tab')?.addEventListener('shown.bs.tab', showOrderTab);
}

export function fomsMountErpOrderSurface(): void {
    const config = getErpOrderConfigElement();
    if (config) syncErpOrderGlobalsFromDom();
    const mountRoot = document.getElementById('erp-order') || config;
    if (!config || !mountRoot || !ERP_ORDER_ENABLED || mountRoot.dataset.erpOrderMounted === '1') {
        erpMarkSurfaceReady();
        return;
    }
    mountRoot.dataset.erpOrderMounted = '1';
    mountOnce(mountRoot);
}
