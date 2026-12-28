/** 주문을 메신저로 보낼 글로 바꿔 복사한다. */
import { erpSumItemsSubtotal } from './amount-fields';
import { erpParseDepositValue, erpParseDiscountValue, erpParseFreeInputText } from './amount-text';
import { erpBuildTotals, erpParseFreeInputAmount } from './amounts';
import { erpBalanceConfirmedSuffix } from './balance-method';
import { defaultOrderer } from './company';
import { erpGetItemRows } from './item-rows';
import {
  erpIsBalancePaymentConfirmed,
  erpAppendConversionExtraInputLine,
  erpAppendConversionFreeInputBlock,
  erpAppendConversionMoneyLine,
  erpAppendConversionTextLine,
  erpFormatConversionDateToKorean,
  erpHasConversionTextValue,
  erpReadItemFieldValue,
} from './message-parts';
import { adjustTextareaHeight, erpGetPartnerLoadDate, getOrdererValue } from './orderer';
import { erpReadScheduleTimeValue } from './times';

const cellValue = (id: string): string => {
    const cell = document.getElementById(id) as HTMLInputElement | null;
    return cell ? (cell.value || '').trim() : '';
};

/** 고객과 일정. 값이 없는 줄은 뺀다. */
function headText(): string {
    const line = erpAppendConversionTextLine;
    const factory2 = document.querySelector<HTMLInputElement>('#erp-factory2');
    const constructionDate = cellValue('erp-construction-date');

    let text = factory2?.checked ? '★★\n' : '';
    text = line(text, '실측일', erpFormatConversionDateToKorean(cellValue('erp-measurement-date')));
    text = line(text, '시   간', erpReadScheduleTimeValue('erp-measurement-time-select', 'erp-measurement-time'));
    text = line(text, '실측 특이사항', cellValue('erp-measurement-note'));
    if (text) text += '\n';
    text = line(text, '고객명', cellValue('erp-customer-name'));
    text = line(text, '발주사', getOrdererValue() || defaultOrderer());
    text = line(text, '시공일', constructionDate ? erpFormatConversionDateToKorean(constructionDate) : '상담');
    // 서버가 만드는 글도 상차일을 시공일 바로 아래에 둔다.
    text = line(text, '상차일', erpFormatConversionDateToKorean(erpGetPartnerLoadDate()));
    text = line(text, '시공 특이사항', cellValue('erp-construction-note'));
    text = line(text, '시공시간', erpReadScheduleTimeValue('erp-construction-time-select', 'erp-construction-time'));
    text = line(text, '주  소', cellValue('erp-address'));
    text = line(text, '주소 특이사항', cellValue('erp-address-note'));
    text = line(text, '연락처', cellValue('erp-customer-phone'));
    text = line(text, '연락처 특이사항', cellValue('erp-phone-note'));
    return text.endsWith('\n\n') ? text : text + '\n';
}

/** 규격 칸에 적은 것이 있으면 그것을, 없으면 줄마다 `W*D*H` 로 이은 것을 쓴다. */
function itemSpec(row: Element): string {
    const sizes: string[] = [];
    row.querySelectorAll('.erp-spec-row').forEach((specRow) => {
        const size = ['spec_width', 'spec_depth', 'spec_height']
            .map((key) => (specRow.querySelector<HTMLInputElement>(`[data-erp="${key}"]`)?.value ?? '').trim())
            .filter(Boolean)
            .join('*');
        if (size) sizes.push(size);
    });
    return erpReadItemFieldValue(row, 'spec') || sizes.join(', ');
}

function itemText(row: Element): string {
    const line = erpAppendConversionTextLine;
    let text = line('', '제품명', erpReadItemFieldValue(row, 'product_name'));
    text = line(text, '규 격', itemSpec(row));
    text = line(text, '내 부', erpReadItemFieldValue(row, 'internal'));
    text = line(text, '색 상', erpReadItemFieldValue(row, 'color'));
    text = line(text, '옵 션', erpReadItemFieldValue(row, 'option_detail'));
    text = line(text, '손잡이', erpReadItemFieldValue(row, 'handle'));
    text = line(text, '기 타', erpReadItemFieldValue(row, 'misc'));
    text = erpAppendConversionMoneyLine(text, '항목 견적', erpReadItemFieldValue(row, 'price'));
    return erpAppendConversionExtraInputLine(text, erpReadItemFieldValue(row, 'extra_input'));
}

/** 품목 줄이 둘 넘게 있으면 번호를 붙인다. 적은 것이 없는 품목은 빼고 센다. */
function itemsText(): string {
    const rows = erpGetItemRows();
    const written = rows.map(itemText).filter(Boolean);
    return written.map((text, at) => (rows.length >= 2 ? `${at + 1}.\n` : '') + text + '\n').join('');
}

/** 담당자와 금액. */
function footText(): string {
    const totals = erpBuildTotals(
        erpSumItemsSubtotal(), erpParseDepositValue(), erpParseDiscountValue(), erpParseFreeInputAmount()
    );
    const balanceSuffix = erpIsBalancePaymentConfirmed()
        ? erpBalanceConfirmedSuffix({ ...window.__erpLastStructuredData?.payment, balance_confirmed: true })
        : '';
    const cashReceipt = cellValue('erp-cash-receipt');

    let text = erpAppendConversionTextLine('', '담당자', cellValue('erp-manager'));
    if (text) text += '\n';
    text = erpAppendConversionMoneyLine(text, '출고가', totals.shipping_price);
    text = erpAppendConversionMoneyLine(text, '예약금(선금)', totals.deposit_amount);
    text = erpAppendConversionFreeInputBlock(text, erpParseFreeInputText());
    text = erpAppendConversionMoneyLine(text, '잔금', totals.final_amount, balanceSuffix);
    text = erpAppendConversionTextLine(text, '잔금메모', cellValue('erp-balance-note'));
    if (erpHasConversionTextValue(cashReceipt) && totals.final_amount > 0) text += '\n';
    return erpAppendConversionTextLine(text, '현금영수증', cashReceipt);
}

/** 화면에 적힌 주문을 보낼 글로 바꿔 글 칸에 넣는다. */
export function erpGenerateConversionText(): void {
    const text = (headText() + itemsText() + footText()).replace(/\n+$/, '');
    const textarea = document.querySelector<HTMLTextAreaElement>('#erp-conversion-text');
    if (!textarea) return;
    textarea.value = text;
    adjustTextareaHeight(textarea);
}

/** 고른 글을 브라우저의 옛 복사 명령으로 복사한다. */
function copySelected(onError?: (error: unknown) => void): void {
    try {
        if (document.execCommand('copy')) alert('텍스트가 복사되었습니다.');
        else alert('복사에 실패했습니다. 수동으로 복사해주세요.');
    } catch (err) {
        onError?.(err);
        alert('복사에 실패했습니다. 수동으로 복사해주세요.');
    }
}

export function erpCopyToClipboard(): void {
    const textarea = document.querySelector<HTMLTextAreaElement>('#erp-conversion-text');
    if (!textarea || !textarea.value) return;

    textarea.select();
    // 휴대폰에서는 select 만으로 다 골라지지 않는다.
    textarea.setSelectionRange(0, 99999);

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(textarea.value).then(() => {
            alert('텍스트가 복사되었습니다.');
        }).catch((err) => {
            console.error('Clipboard API 실패, execCommand 시도:', err);
            copySelected();
        });
        return;
    }
    copySelected((err) => console.error('Copy failed:', err));
}
