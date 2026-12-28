/** 자가실측 체크 칸을 저장하고, 줄의 칸이 모두 찼는지에 따라 주문 상태를 옮긴다. */
import { toast, updateOrderStatus, writeToast } from '../status-check';

interface Answer {
    success: boolean;
    message?: string;
}

function bindCheckbox(checkbox: HTMLInputElement): void {
    checkbox.addEventListener('change', () => {
        const { checked: isChecked, dataset: { orderId, field, label } } = checkbox;

        fetch('/api/update_regional_status', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                order_id: orderId,
                field: field,
                value: isChecked
            }),
        })
        .then(response => response.json())
        .then((data: Answer) => {
            if (data.success) {
                writeToast(`자가실측 #${orderId}의 '${label}' 상태가 성공적으로 업데이트되었습니다.`, true);
                checkAndUpdateOrderStatus(checkbox);
            } else {
                writeToast(`오류: ${data.message}`, false);
                // 저장하지 못하면 체크 칸을 되돌린다.
                checkbox.checked = !isChecked;
            }
            toast.show();
        })
        .catch(() => {
            writeToast('서버 통신 중 오류가 발생했습니다.', false);
            toast.show();
            checkbox.checked = !isChecked;
        });
    });
}

/** 모두 찼으면 설치 예정으로, 하나라도 비었으면 실측으로 옮긴다. 지방과 달리 줄의 칸을 모두 본다. */
function checkAndUpdateOrderStatus(checkbox: HTMLInputElement): void {
    const row = checkbox.closest('tr');
    if (!row) return;

    const orderId = checkbox.dataset.orderId;
    const allCheckboxes = row.querySelectorAll<HTMLInputElement>('.self-measurement-checkbox');
    const allChecked = Array.from(allCheckboxes).every(cb => cb.checked);

    if (allChecked) {
        updateOrderStatus(orderId, 'SCHEDULED', '설치 예정');
    } else {
        updateOrderStatus(orderId, 'MEASURED', '실측');
    }
}

/** 체크 칸마다 저장을 단다. */
export function startSelfChecks(): void {
    document.querySelectorAll<HTMLInputElement>('.self-measurement-checkbox').forEach((checkbox) => bindCheckbox(checkbox));
}
