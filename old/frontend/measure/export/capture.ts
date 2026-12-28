/** 고친 표를 그림으로 찍는다. */
import { drawCanvas, ensureHtml2canvas } from './canvas-lib';
import type { ExportDocument } from './columns';
import { prepareExportTable } from './table';

/** 화면 크기(배율)를 바꾸는 화면 틀의 함수. */
const page = window as Window & { fomsUiZoom?: () => number; fomsH2cOptions?: (options: object) => object };

/** iOS Safari 캔버스 최대 면적(px). */
const IOS_CANVAS_MAX_AREA = 16777216;

/**
 * 모바일 캡처 배율: min(2, sqrt(한도 / (w*h))). 크기는 살아 있는 문서가 아니라 버리는 복제본을
 * 화면 밖 호스트에서 prepareExportTable 로 PNG 와 같은 모양으로 만든 뒤 잰다.
 */
function measureOffscreenScale(sourceTable: HTMLElement, titleText: string): number {
    const probeHost = document.createElement('div');
    probeHost.className = 'foms-meas-export-host erp-pro';
    probeHost.setAttribute('aria-hidden', 'true');
    const probe = sourceTable.cloneNode(true) as HTMLElement;
    probe.removeAttribute('id');
    // 실제 캡처 대상과 같은 표식을 달아야 호스트 CSS(width:auto 등)가 똑같이 먹는다 — 없으면
    // 인라인 1520px 로 재서 실제보다 작게 보고 iOS 캔버스 한도를 넘길 수 있었다.
    probe.setAttribute('data-meas-export-target', '1');
    probeHost.appendChild(probe);
    document.body.appendChild(probeHost);
    try {
        // prepareExportTable 은 문서 전체에서 행을 지운다 — 살아 있는 문서 대신 호스트로 범위를 좁힌 가짜 문서를 준다.
        const probeDoc: ExportDocument = {
            querySelectorAll: function (sel: string) { return probeHost.querySelectorAll(sel); },
            createElement: function (tag: string) { return document.createElement(tag); },
            defaultView: window
        };
        prepareExportTable(probeDoc, probe, titleText);
        const rect = probe.getBoundingClientRect();
        // rect 는 화면 크기(배율) 뒤 값 — 캡처는 배율 전 크기로 하니 되돌려 잰다
        const z = typeof page.fomsUiZoom === 'function' ? page.fomsUiZoom() : 1;
        const area = Math.max(1, rect.width / z) * Math.max(1, rect.height / z);
        return Math.min(2, Math.sqrt(IOS_CANVAS_MAX_AREA / area));
    } catch (err) {
        console.warn('캡처 크기 측정 실패, 배율 1 로 저장:', err);
        return 1;
    } finally {
        if (probeHost.parentNode) probeHost.parentNode.removeChild(probeHost);
    }
}

/**
 * 보이는 표(PC)는 그대로, 숨은 표(모바일)는 body 밑 화면 밖 호스트의 복제본을 찍는다.
 * onclone 은 표식(data-meas-export-target)으로 대상을 찾는다.
 */
export async function captureMeasurementTable(sourceTable: HTMLElement, titleText: string): Promise<HTMLCanvasElement> {
    const offscreen = sourceTable.getClientRects().length === 0;
    let target = sourceTable;
    let host: HTMLElement | null = null;
    if (offscreen) {
        host = document.createElement('div');
        host.className = 'foms-meas-export-host erp-pro';
        host.setAttribute('aria-hidden', 'true');
        target = sourceTable.cloneNode(true) as HTMLElement;
        target.removeAttribute('id');
        host.appendChild(target);
        document.body.appendChild(host);
    }
    target.setAttribute('data-meas-export-target', '1');
    try {
        // PC 공식은 그대로. offscreen(모바일)만 iOS 캔버스 면적 한도(16,777,216px) 안으로 줄인다
        // — 행이 많으면 모바일 PNG 해상도가 PC 보다 낮다.
        const captureScale = offscreen
            ? measureOffscreenScale(sourceTable, titleText)
            : Math.max(2, Math.min(window.devicePixelRatio || 1, 3));
        await ensureHtml2canvas();
        let h2cOpts: object = {
            scale: captureScale,
            useCORS: true,
            logging: false,
            backgroundColor: '#ffffff',
            onclone: function (clonedDoc: Document) {
                const clonedTable = clonedDoc.querySelector<HTMLElement>('[data-meas-export-target]');
                if (!clonedTable) return;
                const clonedHost = clonedTable.closest('.foms-meas-export-host');
                if (clonedHost) clonedHost.classList.add('is-capturing');
                prepareExportTable(clonedDoc, clonedTable, titleText);
            }
        };
        // 화면 크기(배율) 를 바꾼 사람도 원래 크기로 찍히게 — layout_head 의 fomsH2cOptions
        if (typeof page.fomsH2cOptions === 'function') h2cOpts = page.fomsH2cOptions(h2cOpts);
        return await drawCanvas(target, h2cOpts);
    } finally {
        target.removeAttribute('data-meas-export-target');
        if (host && host.parentNode) host.parentNode.removeChild(host);
    }
}
