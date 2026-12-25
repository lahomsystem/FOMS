/** 그림 표의 열 너비와 담당자 사이 틈을 정한다. */

/** 표를 고칠 때 쓰는 문서의 일부. 크기만 잴 때는 화면 밖 상자를 문서처럼 넘긴다. */
export type ExportDocument = Pick<Document, 'createElement' | 'defaultView'> & ParentNodeQuery;
type ParentNodeQuery = { querySelectorAll(selector: string): NodeListOf<Element> };

export const EXPORT_TABLE_WIDTH = 1520;
export const EXPORT_TITLE_FONT_SIZE = '38px';
export const EXPORT_HEADER_FONT_SIZE = '15px';
export const EXPORT_BODY_FONT_SIZE = '20px';
const EXPORT_MIN_COLUMN_WIDTHS = {
    detail: 40,
    customer: 72,
    orderer: 72,
    phone: 124,
    meas_time: 86,
    product: 320,
    manager: 90
};
export const EXPORT_EXPANDED_COLUMNS = ['address'];
/** PNG 전용: 담당자 그룹 사이만 넣는 여백(같은 담당자 연속 행 사이에는 없음) */
export const EXPORT_ASSIGNEE_GROUP_GAP_HEIGHT = '14px';

/**
 * 클론된 행에서 담당자 비교용 키 (measurement.js 의 normalizeManagerKey 와 동일 규칙)
 */
function normalizeExportManagerKey(tr: Element): string {
    const cell = tr.querySelector('td.manager-cell');
    const raw = cell ? String(cell.textContent || '').trim() : '';
    if (!raw || raw === '-') return '';
    return raw.toLowerCase();
}

/**
 * 이미지 저장용: 담당자가 바뀔 때만 얇은 간격 행 삽입. 동일 담당자 사이에는 삽입하지 않음.
 */
export function insertExportAssigneeGroupGaps(clonedDoc: ExportDocument, tableEl: Element, colSpan: number): void {
    const tbody = tableEl.querySelector('tbody');
    if (!tbody) return;
    tbody.querySelectorAll('tr.measurement-export-assignee-gap').forEach(function (r) {
        r.remove();
    });
    const mainRows = Array.from(tbody.querySelectorAll('tr.measurement-row'));
    let prevKey: string | null = null;
    mainRows.forEach(function (tr) {
        const key = normalizeExportManagerKey(tr);
        if (prevKey !== null && key !== prevKey) {
            const gap = clonedDoc.createElement('tr');
            gap.className = 'measurement-export-assignee-gap';
            gap.setAttribute('aria-hidden', 'true');
            const td = clonedDoc.createElement('td');
            td.colSpan = colSpan;
            gap.appendChild(td);
            tbody.insertBefore(gap, tr);
        }
        prevKey = key;
    });
}

/** 열 하나의 너비를 칸 묶음과 머리 칸에 함께 준다. */
export function setExportColumnWidth(tableEl: Element, colKey: string, widthPx: number): void {
    const col = tableEl.querySelector<HTMLElement>('colgroup col[data-col-key="' + colKey + '"]');
    const th = tableEl.querySelector<HTMLElement>('thead tr:last-child th[data-col-key="' + colKey + '"]');
    const widthValue = Math.round(widthPx) + 'px';

    if (col) {
        col.style.width = widthValue;
    }
    if (th) {
        th.style.width = widthValue;
        th.style.minWidth = widthValue;
        th.style.maxWidth = widthValue;
    }
}

/** 다른 열이 쓰고 남은 너비를 주소 열에 준다. */
export function buildExportColumnWidths(): Record<string, number> {
    let fixedWidth = 0;
    Object.values(EXPORT_MIN_COLUMN_WIDTHS).forEach(function (width) {
        fixedWidth += width;
    });

    const remainingWidth = Math.max(760, EXPORT_TABLE_WIDTH - fixedWidth);

    return {
        detail: EXPORT_MIN_COLUMN_WIDTHS.detail,
        customer: EXPORT_MIN_COLUMN_WIDTHS.customer,
        orderer: EXPORT_MIN_COLUMN_WIDTHS.orderer,
        address: remainingWidth,
        phone: EXPORT_MIN_COLUMN_WIDTHS.phone,
        meas_time: EXPORT_MIN_COLUMN_WIDTHS.meas_time,
        product: EXPORT_MIN_COLUMN_WIDTHS.product,
        manager: EXPORT_MIN_COLUMN_WIDTHS.manager
    };
}
