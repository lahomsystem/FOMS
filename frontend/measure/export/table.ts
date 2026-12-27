/** 화면의 실측 표를 베껴 그림에 맞게 고친다. */
import {
  type ExportDocument,
  EXPORT_ASSIGNEE_GROUP_GAP_HEIGHT,
  EXPORT_BODY_FONT_SIZE,
  EXPORT_EXPANDED_COLUMNS,
  EXPORT_HEADER_FONT_SIZE,
  EXPORT_TABLE_WIDTH,
  EXPORT_TITLE_FONT_SIZE,
  buildExportColumnWidths,
  insertExportAssigneeGroupGaps,
  setExportColumnWidth,
} from './columns';

const LINE_COLOR = '#111827';

/** 표 바탕의 너비 · 테두리 · 글자 크기를 그림에 맞춘다. */
function styleTable(clonedTable: HTMLElement): void {
    /* Bootstrap .table 은 캔버스 래스터 시 인접 셀 테두리가 겹쳐 보이거나 흰 틈이 생길 수 있어 제거 */
    clonedTable.classList.remove('table', 'table-sm', 'table-hover', 'align-middle');
    clonedTable.style.width = EXPORT_TABLE_WIDTH + 'px';
    clonedTable.style.minWidth = EXPORT_TABLE_WIDTH + 'px';
    clonedTable.style.maxWidth = EXPORT_TABLE_WIDTH + 'px';
    clonedTable.style.tableLayout = 'fixed';
    clonedTable.style.borderCollapse = 'collapse';
    clonedTable.style.borderSpacing = '0';
    clonedTable.style.backgroundColor = '#ffffff';
    clonedTable.style.border = '2px solid #111827';
    clonedTable.style.fontSize = EXPORT_BODY_FONT_SIZE;
    clonedTable.style.lineHeight = '1.35';
}

/** 머리 줄 위에 날짜가 적힌 제목 줄을 넣는다. */
function addTitleRow(clonedDoc: ExportDocument, thead: Element, titleText: string): void {
    const titleRow = clonedDoc.createElement('tr');
    const titleCell = clonedDoc.createElement('th');
    const colCount = thead.querySelectorAll('tr:last-child th').length || 9;

    titleCell.colSpan = colCount;
    titleCell.textContent = titleText;
    titleCell.style.padding = '18px 14px';
    titleCell.style.fontSize = EXPORT_TITLE_FONT_SIZE;
    titleCell.style.fontWeight = '900';
    titleCell.style.letterSpacing = '0.12em';
    titleCell.style.textAlign = 'center';
    titleCell.style.backgroundColor = '#ffffff';
    titleCell.style.border = '2px solid #111827';
    titleCell.style.borderBottom = '0';

    titleRow.appendChild(titleCell);
    thead.insertBefore(titleRow, thead.firstChild);
}

function styleHeaderCells(clonedTable: Element): void {
    const headerCells = clonedTable.querySelectorAll<HTMLElement>('thead tr:last-child th');
    headerCells.forEach(function (cell) {
        cell.style.backgroundColor = '#f3f4f6';
        cell.style.border = '1px solid #111827';
        cell.style.color = '#111827';
        cell.style.fontSize = EXPORT_HEADER_FONT_SIZE;
        cell.style.fontWeight = '800';
        cell.style.padding = '10px 8px';
        cell.style.textAlign = 'center';
        cell.style.verticalAlign = 'middle';
        cell.style.whiteSpace = 'nowrap';
    });
}

/** 담당자가 바뀌는 자리에 넣은 틈 줄을 얇게 만든다. */
function styleGapRow(row: Element): void {
    row.querySelectorAll<HTMLElement>('td').forEach(function (cell) {
        cell.style.height = EXPORT_ASSIGNEE_GROUP_GAP_HEIGHT;
        cell.style.padding = '0';
        cell.style.border = 'none';
        cell.style.borderBottom = '1px solid ' + LINE_COLOR;
        cell.style.backgroundColor = '#ffffff';
        cell.style.lineHeight = '0';
    });
}

/**
 * 실측 시간 칸의 바탕색(오전/오후/종일)을 칸에 직접 적어 둔다.
 *
 * 그 색은 페이지 <style> 이 data-daypart 를 보고 칠한다. 그림으로 바꾸는 길에 따라 빠질 수 있어서,
 * 색을 여기에 또 적지 않고 베낀 문서에서 계산된 값을 쓴다.
 */
function keepDaypartColor(clonedDoc: ExportDocument, cell: HTMLElement): void {
    if (cell.classList.contains('meas-time-cell') && cell.dataset.daypart) {
        const win = clonedDoc.defaultView;
        const computedBg = win ? win.getComputedStyle(cell).backgroundColor : '';
        if (computedBg) cell.style.backgroundColor = computedBg;
    }
}

function styleBodyCell(cell: HTMLElement, idx: number): void {
    /*
     * html2canvas 는 td 네 면에 border 를 주면 행 사이에 이중선·흰 간극처럼 보이는 경우가 많다.
     * 엑셀처럼 한 줄만 보이게: 가로는 bottom 만, 세로는 좌측열에 left + 각 셀 right 로 겹침 최소화.
     */
    cell.style.border = 'none';
    cell.style.borderBottom = '1px solid ' + LINE_COLOR;
    cell.style.borderRight = '1px solid ' + LINE_COLOR;
    if (idx === 0) {
        cell.style.borderLeft = '1px solid ' + LINE_COLOR;
    }
    cell.style.padding = '10px 8px';
    cell.style.fontSize = EXPORT_BODY_FONT_SIZE;
    cell.style.fontWeight = '600';
    cell.style.color = cell.style.color || '#111827';
    cell.style.verticalAlign = 'middle';
    cell.style.textAlign = 'center';
    cell.style.whiteSpace = 'nowrap';
}

/** 줄 하나를 고친다. 첫 칸은 줄 번호로 바꾸고, 손님 칸에서는 그림에 필요 없는 표시를 뺀다. */
function styleDataRow(clonedDoc: ExportDocument, row: Element, rowNumber: number): void {
    const cells = row.querySelectorAll('td');
    cells.forEach(function (cell, idx) {
        styleBodyCell(cell, idx);
        keepDaypartColor(clonedDoc, cell);
    });

    const detailCell = cells[0];
    if (detailCell) {
        detailCell.textContent = String(rowNumber);
        detailCell.style.fontWeight = '700';
    }

    const customerCell = cells[1];
    if (customerCell) {
        customerCell.querySelectorAll('.erp-payment-badge-row, .measurement-chevron').forEach(function (node) {
            node.remove();
        });
    }
}

function styleBodyRows(clonedDoc: ExportDocument, clonedTable: Element): void {
    const bodyRows = Array.from(clonedTable.querySelectorAll('tbody tr'));
    let exportDataRowIndex = 0;
    bodyRows.forEach(function (row) {
        if (row.classList.contains('measurement-export-assignee-gap')) {
            styleGapRow(row);
            return;
        }
        exportDataRowIndex += 1;
        styleDataRow(clonedDoc, row, exportDataRowIndex);
    });
}

/** 주소 · 제품 칸은 왼쪽에 맞추고, 글이 긴 제품 칸만 줄을 바꾼다. */
function styleLongTextCells(clonedTable: Element): void {
    clonedTable.querySelectorAll<HTMLElement>('.measurement-address-cell').forEach(function (cell) {
        cell.style.textAlign = 'left';
        cell.style.whiteSpace = 'nowrap';
        cell.style.wordBreak = 'normal';
        cell.style.lineHeight = '1.3';
        cell.style.fontSize = EXPORT_BODY_FONT_SIZE;
        cell.style.overflow = 'hidden';
    });

    EXPORT_EXPANDED_COLUMNS.forEach(function (colKey) {
        const header = clonedTable.querySelector<HTMLElement>('thead tr:last-child th[data-col-key="' + colKey + '"]');
        if (header) {
            header.style.textAlign = 'center';
        }
    });

    clonedTable.querySelectorAll<HTMLElement>('.measurement-product-cell').forEach(function (cell) {
        cell.style.textAlign = 'left';
        cell.style.whiteSpace = 'normal';
        cell.style.wordBreak = 'keep-all';
        cell.style.lineHeight = '1.35';
        cell.style.fontSize = EXPORT_BODY_FONT_SIZE;
    });
}

/** 담당자 칸에 화면에서 고른 색을 되살린다. */
function styleManagerCells(clonedTable: Element): void {
    clonedTable.querySelectorAll<HTMLElement>('.manager-cell').forEach(function (cell) {
        if (!cell.style.backgroundColor && cell.dataset.bg) {
            cell.style.backgroundColor = cell.dataset.bg;
        }
        if (!cell.style.color && cell.dataset.color) {
            cell.style.color = cell.dataset.color;
        }
        cell.style.fontWeight = '800';
        cell.style.letterSpacing = '0.02em';
        cell.style.fontSize = EXPORT_BODY_FONT_SIZE;
    });
}

/** 베낀 표를 그림에 맞게 고친다. 열과 줄을 빼고 넣는 차례가 그림의 줄 수와 크기를 정한다. */
export function prepareExportTable(clonedDoc: ExportDocument, clonedTable: HTMLElement, titleText: string): void {
    clonedDoc
        .querySelectorAll(
            'tr.measurement-gap-row, tr.measurement-detail-row, tr.measurement-manager-group-gap'
        )
        .forEach(function (row) {
            row.remove();
        });

    styleTable(clonedTable);

    const headColCount =
        clonedTable.querySelectorAll('thead tr:last-child th').length || 8;
    insertExportAssigneeGroupGaps(clonedDoc, clonedTable, headColCount);

    const exportWidths = buildExportColumnWidths();
    Object.entries(exportWidths).forEach(function ([key, width]) {
        setExportColumnWidth(clonedTable, key, width);
    });

    const thead = clonedTable.querySelector('thead');
    if (thead) addTitleRow(clonedDoc, thead, titleText);
    styleHeaderCells(clonedTable);
    styleBodyRows(clonedDoc, clonedTable);

    const detailHeader = clonedTable.querySelector('thead tr:last-child th[data-col-key="detail"]');
    if (detailHeader) {
        detailHeader.textContent = '번호';
    }

    styleLongTextCells(clonedTable);
    styleManagerCells(clonedTable);
}
