/** 주문을 메신저로 보낼 글로 바꿔 복사한다. */
import { erpSumItemsSubtotal } from './amount-fields';
import { erpParseDepositValue, erpParseDiscountValue, erpParseFreeInputText } from './amount-text';
import { erpBuildTotals, erpParseFreeInputAmount } from './amounts';
import { erpBalanceConfirmedSuffix } from './balance-method';
import { erpGetItemRows } from './item-rows';
import {
  _erpIsBalancePaymentConfirmed,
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

export function erpGenerateConversionText() {
    const getVal = (id) => {
        const el = document.getElementById(id);
        return el ? (el.value || '').trim() : '';
    };

    const formatDateToKorean = erpFormatConversionDateToKorean;

    let measurementDate = getVal('erp-measurement-date');
    measurementDate = formatDateToKorean(measurementDate);

    // 시간: select가 직접입력이면 input 값 사용
    const measurementTime = erpReadScheduleTimeValue('erp-measurement-time-select', 'erp-measurement-time');

    const customerName = getVal('erp-customer-name');
    let orderer = typeof getOrdererValue === 'function' ? getOrdererValue() : getVal('erp-orderer');
    if (!orderer) orderer = '라홈'; // Default

    let constructionDate = getVal('erp-construction-date');
    if (!constructionDate) constructionDate = '상담'; // Default
    else constructionDate = formatDateToKorean(constructionDate);

    const constructionTime = erpReadScheduleTimeValue('erp-construction-time-select', 'erp-construction-time');

    const address = getVal('erp-address');
    const phone = getVal('erp-customer-phone');
    const factory2Checked = !!document.getElementById('erp-factory2')?.checked;

    // Header + customer (값 없는 라인은 제외)
    // 라홈시스템(factory2) 체크 시 실측일 위에 ★★ 표기
    let text = '';
    if (factory2Checked) text += '★★\n';
    text = erpAppendConversionTextLine(text, '실측일', measurementDate);
    text = erpAppendConversionTextLine(text, '시   간', measurementTime);
    // 실측 특이사항 → 실측 블록(실측일/시간) 바로 아래
    text = erpAppendConversionTextLine(text, '실측 특이사항', getVal('erp-measurement-note'));
    if (text) text += '\n';
    text = erpAppendConversionTextLine(text, '고객명', customerName);
    text = erpAppendConversionTextLine(text, '발주사', orderer);
    text = erpAppendConversionTextLine(text, '시공일', constructionDate);
    // 협력사 지방주문 상차일 — 시공일 바로 아래(서버 미러 channel_measure_message._header_block 과 같은 자리)
    text = erpAppendConversionTextLine(text, '상차일', formatDateToKorean(erpGetPartnerLoadDate() || ''));
    // 시공 특이사항 → 시공일 바로 아래 (변환·채널톡 PUSH 공통 텍스트)
    text = erpAppendConversionTextLine(text, '시공 특이사항', getVal('erp-construction-note'));
    text = erpAppendConversionTextLine(text, '시공시간', constructionTime);
    text = erpAppendConversionTextLine(text, '주  소', address);
    // 주소 특이사항 → 주소 바로 아래
    text = erpAppendConversionTextLine(text, '주소 특이사항', getVal('erp-address-note'));
    text = erpAppendConversionTextLine(text, '연락처', phone);
    // 연락처 특이사항 → 연락처 바로 아래
    text = erpAppendConversionTextLine(text, '연락처 특이사항', getVal('erp-phone-note'));
    if (text && !text.endsWith('\n\n')) text += '\n';

    // Items
    const rows = erpGetItemRows();
    const itemCount = rows.length;
    let visibleItemIndex = 0;

    rows.forEach((row) => {
        const getRowVal = (key) => erpReadItemFieldValue(row, key);

        const extraInput = getRowVal('extra_input');

        const pName = getRowVal('product_name');
        // Spec: 다중 행 수집 (W합/표시용은 출고 대시보드에서 처리)
        const rawSpec = getRowVal('spec');
        const specParts = [];
        row.querySelectorAll('.erp-spec-row').forEach(sr => {
            const w = (sr.querySelector('[data-erp="spec_width"]')?.value ?? '').trim();
            const d = (sr.querySelector('[data-erp="spec_depth"]')?.value ?? '').trim();
            const h = (sr.querySelector('[data-erp="spec_height"]')?.value ?? '').trim();
            const one = [w, d, h].filter(Boolean).join('*');
            if (one) specParts.push(one);
        });
        const spec = rawSpec || (specParts.length ? specParts.join(', ') : '');

        const internal = getRowVal('internal');
        const color = getRowVal('color');
        const option = getRowVal('option_detail');
        const handle = getRowVal('handle');
        const misc = getRowVal('misc');
        const itemPrice = getRowVal('price');

        let itemText = '';
        itemText = erpAppendConversionTextLine(itemText, '제품명', pName);
        itemText = erpAppendConversionTextLine(itemText, '규 격', spec);
        itemText = erpAppendConversionTextLine(itemText, '내 부', internal);
        itemText = erpAppendConversionTextLine(itemText, '색 상', color);
        itemText = erpAppendConversionTextLine(itemText, '옵 션', option);
        itemText = erpAppendConversionTextLine(itemText, '손잡이', handle);
        itemText = erpAppendConversionTextLine(itemText, '기 타', misc);
        itemText = erpAppendConversionMoneyLine(itemText, '항목 견적', itemPrice);
        itemText = erpAppendConversionExtraInputLine(itemText, extraInput);
        if (!itemText) return;

        visibleItemIndex += 1;
        if (itemCount >= 2) {
            text += `${visibleItemIndex}.\n`;
        }
        text += itemText;
        text += '\n';
    });

    // Footer: 채널톡/발주방 공유용 고정 포맷 (담당자 + 출고가 + 예약금 + 배송 + 잔금)
    const manager = getVal('erp-manager');
    const itemsTotal = erpSumItemsSubtotal();
    const depositAmount = erpParseDepositValue();
    const discountAmount = erpParseDiscountValue();
    const totals = erpBuildTotals(itemsTotal, depositAmount, discountAmount, erpParseFreeInputAmount());
    const freeInputVal = erpParseFreeInputText();

    const footerStart = text.length;
    text = erpAppendConversionTextLine(text, '담당자', manager);
    if (text.length > footerStart) text += '\n';
    text = erpAppendConversionMoneyLine(text, '출고가', totals.shipping_price);
    text = erpAppendConversionMoneyLine(text, '예약금(선금)', totals.deposit_amount);
    text = erpAppendConversionFreeInputBlock(text, freeInputVal);
    const balanceSuffix = _erpIsBalancePaymentConfirmed()
        ? erpBalanceConfirmedSuffix(Object.assign(
            {}, (window.__erpLastStructuredData && window.__erpLastStructuredData.payment) || {},
            { balance_confirmed: true }))
        : '';
    text = erpAppendConversionMoneyLine(text, '잔금', totals.final_amount, balanceSuffix);
    const balanceNoteVal = getVal('erp-balance-note');
    text = erpAppendConversionTextLine(text, '잔금메모', balanceNoteVal);
    const cashReceiptVal = getVal('erp-cash-receipt');
    if (erpHasConversionTextValue(cashReceiptVal) && totals.final_amount > 0) {
        text += '\n';
    }
    text = erpAppendConversionTextLine(text, '현금영수증', cashReceiptVal);
    text = text.replace(/\n+$/, '');

    const textarea = document.getElementById('erp-conversion-text');
    if (textarea) {
        textarea.value = text;
        adjustTextareaHeight(textarea); // Auto-resize if helper exists
    }
}

export function erpCopyToClipboard() {
    const textarea = document.getElementById('erp-conversion-text');
    if (!textarea || !textarea.value) return;

    textarea.select();
    textarea.setSelectionRange(0, 99999); // Mobile compatibility

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(textarea.value).then(() => {
            alert('텍스트가 복사되었습니다.');
        }).catch(err => {
            console.error('Clipboard API 실패, execCommand 시도:', err);
            try {
                const successful = document.execCommand('copy');
                if (successful) alert('텍스트가 복사되었습니다.');
                else alert('복사에 실패했습니다. 수동으로 복사해주세요.');
            } catch (e) {
                alert('복사에 실패했습니다. 수동으로 복사해주세요.');
            }
        });
    } else {
        try {
            const successful = document.execCommand('copy');
            if (successful) alert('텍스트가 복사되었습니다.');
            else alert('복사에 실패했습니다. 수동으로 복사해주세요.');
        } catch (err) {
            console.error('Copy failed:', err);
            alert('복사에 실패했습니다. 수동으로 복사해주세요.');
        }
    }
}
