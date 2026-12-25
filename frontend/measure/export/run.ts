/** 그림 저장 단추를 눌렀을 때 하는 일을 차례대로 한다. */
import { captureMeasurementTable } from './capture';
import { resolveExportDate } from './export-day';
import type { ExportMode } from './export-day';
import { findExportTable } from './find-table';
import type { ExportSource } from './find-table';
import { open as openSheet } from './save-sheet';

/** PC 에서 그림을 저장하는 화면 틀의 함수. */
const page = window as unknown as {
    FomsSaveImage: { fromCanvas(canvas: HTMLCanvasElement, filename: string): Promise<void> };
};

/**
 * 모바일: 캡처가 끝난 PNG 를 저장 시트로 넘긴다. 저장(공유·다운로드)은 시트의
 * 버튼 클릭 안에서 첫 동작으로 부른다 — 캡처를 기다린 뒤 부르면 탭 효력이 끝나 막힌다.
 * 공유 대상 앱에 따라 한글·공백 파일명이 깨지므로 공유용 이름은 영문, 다운로드는 기존 이름.
 */
async function openSaveSheet(
    canvas: HTMLCanvasElement, filename: string, labelYyMmDd: string, btn: HTMLElement,
): Promise<void> {
    const blob = await new Promise<Blob | null>(function (resolve) { canvas.toBlob(resolve, 'image/png'); });
    if (!blob) {
        throw new Error('휴대폰 메모리가 부족해 이미지를 만들지 못했어요.');
    }
    const shareName = 'measure-' + String(labelYyMmDd).replace(/[^0-9]/g, '') + '.png';
    const file = new File([blob], shareName, { type: 'image/png' });
    openSheet({ file: file, downloadName: filename, returnFocus: btn });
}

/** 표를 구해 그림으로 찍고 저장한다. 끝나면 단추를 처음 모습으로 돌린다. */
async function runExport(btn: HTMLButtonElement, mode: ExportMode): Promise<void> {
    const originalText = btn.innerHTML;
    let source: ExportSource | null = null;

    try {
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
        btn.disabled = true;

        // 태블릿 가로 화면엔 표가 없다 — 그때는 표만 따로 받아 온다.
        source = await findExportTable();
        const sourceTable = source.table;

        if ((mode === 'glance' || source.doc !== document) && sourceTable.querySelectorAll('tr.measurement-row').length === 0) {
            alert('캡처할 실측 일정이 없습니다.');
            return;
        }

        const exportDate = resolveExportDate(mode, source.doc);
        const canvas = await captureMeasurementTable(sourceTable, exportDate.titleText);
        const filename = exportDate.labelYyMmDd + ' 실측 일정.png';

        if (mode === 'glance') {
            await openSaveSheet(canvas, filename, exportDate.labelYyMmDd, btn);
        } else {
            await page.FomsSaveImage.fromCanvas(canvas, filename);
        }
    } catch (err) {
        console.error('이미지 저장 실패:', err);
        alert('이미지 저장 중 오류가 발생했습니다.\n' + (err instanceof Error && err.message ? err.message : String(err)));
    } finally {
        if (source) source.release();
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

/** 화면에 있는 그림 저장 단추에 할 일을 붙인다. 이미 붙은 단추는 건너뛴다. */
export function initMeasurementImageExport(): void {
    const exportBtn = document.querySelector<HTMLButtonElement>('#btn-export-image');
    if (exportBtn && exportBtn.dataset.fomsExportBound !== '1') {
        exportBtn.dataset.fomsExportBound = '1';
        exportBtn.addEventListener('click', function () { runExport(exportBtn, 'pc'); });
    }
    document.querySelectorAll<HTMLButtonElement>('[data-meas-export-image]').forEach(function (btn) {
        if (btn.dataset.fomsExportBound === '1') return;
        btn.dataset.fomsExportBound = '1';
        btn.addEventListener('click', function () { runExport(btn, 'glance'); });
    });
}
