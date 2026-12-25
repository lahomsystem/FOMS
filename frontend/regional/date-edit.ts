/** 날짜 칸을 저장하고, 상차일이 바뀌면 상태를 맞춘다. */
import { reloadSoon, saveField } from './inline-edit';
import { applyShippingDateColors } from './row-colors';
import { updateOrderStatus } from './status-check';

interface Page {
    /** 서버가 정한 오늘. 'YYYY-MM-DD' */
    today: string;
    leaving: AbortSignal;
}

/**
 * 상차일을 저장하면 줄이 놓일 묶음이 바뀐다. 주문 상태도 그 묶음에 맞춘다.
 *
 * 오늘이나 앞날이면 SHIPPED_PENDING(상차 예정 알림), 지났으면 SCHEDULED(설치 예정)다.
 * 날짜를 지웠으면 정할 근거가 없어 상태를 그대로 둔다. AS 접수 줄은 상태를 따로 다루고,
 * 완료된 주문은 서버가 물류 값을 다시 찍지 않게 상차일만 고친다.
 */
function syncStatusToShippingDate(input: HTMLInputElement, shippingDate: string, { today, leaving }: Page): void {
    const value = shippingDate.trim();
    if (!value || input.closest('tr.as-order-row, #section-completed')) {
        reloadSoon(leaving);
        return;
    }
    const target = value < today ? 'SCHEDULED' : 'SHIPPED_PENDING';
    updateOrderStatus(input.dataset.orderId, target, target === 'SCHEDULED' ? '설치 예정' : '상차예정');
}

/** 칸을 잠깐 칠했다가 되돌린다. */
function flash(input: HTMLInputElement, color: string, ms: number): void {
    input.style.backgroundColor = color;
    setTimeout(() => { input.style.backgroundColor = ''; }, ms);
}

function bindDateInput(input: HTMLInputElement, page: Page): void {
    input.addEventListener('change', () => {
        const { value, dataset: { orderId, field } } = input;
        const isShippingDate = field === 'shipping_scheduled_date';

        // 화면에 적힌 날짜로 칠하므로 저장을 기다리지 않는다.
        if (isShippingDate) applyShippingDateColors();

        saveField(orderId, field, value)
            .then((data) => {
                if (!data.success) {
                    alert('오류: ' + data.message);
                    flash(input, '#f8d7da', 2000);
                } else if (isShippingDate) {
                    input.style.backgroundColor = '#d4edda';
                    syncStatusToShippingDate(input, value, page);
                } else {
                    flash(input, '#d4edda', 1500);
                }
            })
            .catch((error: unknown) => {
                console.error('Error:', error);
                alert('네트워크 오류가 발생했습니다.');
            });
    });
}

/** 날짜 칸마다 저장을 단다. `leaving` 이 울린 뒤에는 옮겨 간 화면을 새로 고치지 않는다. */
export function startDateEdits(today: string, leaving: AbortSignal): void {
    document.querySelectorAll<HTMLInputElement>('.editable-date').forEach((input) => bindDateInput(input, { today, leaving }));
}
