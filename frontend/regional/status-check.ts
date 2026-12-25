/** 체크 칸을 저장하고, 필요한 칸이 다 차면 주문 상태를 옮긴다. */

/** 화면 틀이 먼저 싣는 부트스트랩. */
declare const bootstrap: { Toast: new (element: Element) => { show(): void } };

interface Answer {
    success: boolean;
    message?: string;
}

const checkboxes = document.querySelectorAll<HTMLInputElement>('.regional-checkbox');
const toastElement = document.getElementById('status-toast') as HTMLElement;
const toastBody = toastElement.querySelector('.toast-body') as Element;
let shownToast: { show(): void } | null = null;

/** 부트스트랩은 처음 띄울 때 찾는다. 받지 못했으면 알림만 뜨지 않고, 저장과 다른 단추는 그대로 움직인다. */
export const toast = {
    show(): void {
        if (typeof bootstrap === 'undefined') return;
        shownToast ??= new bootstrap.Toast(toastElement);
        shownToast.show();
    },
};

/** 알림 글과 색을 정한다. 띄우는 것은 부른 쪽이 한다. */
export function writeToast(text: string, saved: boolean): void {
    toastBody.textContent = text;
    toastElement.classList.remove(saved ? 'bg-danger' : 'bg-success');
    toastElement.classList.add(saved ? 'bg-success' : 'bg-danger', 'text-white');
}

/** 저장된 뒤 줄의 표시를 맞추고, 필요한 칸이 다 찼는지 본다. */
function afterSaved(checkbox: HTMLInputElement, isChecked: boolean): void {
    writeToast(`주문 #${checkbox.dataset.orderId}의 '${checkbox.dataset.label}' 상태가 성공적으로 업데이트되었습니다.`, true);
    // 거르기 단추가 이 값으로 줄을 고른다.
    if (checkbox.dataset.field === 'measurement_completed') {
        checkbox.closest('tr')?.setAttribute('data-measurement-status', isChecked ? 'completed' : 'pending');
    }
    checkAllCompleted(checkbox);
}

function bindCheckbox(checkbox: HTMLInputElement): void {
    checkbox.addEventListener('change', function() {
        const isChecked = this.checked;

        fetch('/api/update_regional_status', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                order_id: this.dataset.orderId,
                field: this.dataset.field,
                value: isChecked
            }),
        })
        .then(response => response.json())
        .then((data: Answer) => {
            if (data.success) {
                afterSaved(this, isChecked);
            } else {
                writeToast(`오류: ${data.message}`, false);
                // 저장하지 못하면 체크 칸을 되돌린다.
                this.checked = !isChecked;
            }
            toast.show();
        })
        .catch(() => {
            writeToast('서버 통신 중 오류가 발생했습니다.', false);
            toast.show();
            this.checked = !isChecked;
        });
    });
}

/** 체크 칸마다 저장을 단다. */
export function startStatusChecks(): void {
    checkboxes.forEach((checkbox) => bindCheckbox(checkbox));
}

function checkAllCompleted(checkbox: HTMLInputElement): void {
    const row = checkbox.closest('tr');
    if (!row) return;

    const orderId = checkbox.dataset.orderId;

    // AS 를 받은 주문은 칸을 모두 채워도 단계를 저절로 넘기지 않는다. 묶음마다 표시가 달라 셋을 다 본다.
    // 서버도 막지만, 거절될 요청은 보내지 않는다.
    if (row.classList.contains('as-order-row')
        || row.classList.contains('regional-as-shipping-row')
        || row.dataset.asShippingSchedule === 'true') {
        return;
    }

    const constructionType = row.dataset.constructionType;
    const allCheckboxes = row.querySelectorAll<HTMLInputElement>('.regional-checkbox');
    
    // 시공 구분에 따른 필요한 체크박스 결정
    let requiredFields = ['measurement_completed', 'regional_sales_order_upload', 'regional_blueprint_sent', 'regional_order_upload'];
    if (constructionType === '협력사 시공') {
        requiredFields.push('regional_cargo_sent', 'regional_construction_info_sent');
    }
    
    // 필요한 체크박스만 확인
    const requiredCheckboxes = Array.from(allCheckboxes).filter(cb => requiredFields.includes(cb.dataset.field as string));
    const allRequiredChecked = requiredCheckboxes.every(cb => cb.checked);
    const anyRequiredUnchecked = requiredCheckboxes.some(cb => !cb.checked);

    if (allRequiredChecked) {
        // 모든 필요한 체크박스가 체크된 경우 - 설치예정 상태로 변경
        updateOrderStatus(orderId, 'SCHEDULED', '설치 예정');
    } else if (anyRequiredUnchecked && row.classList.contains('scheduled-order-row')) {
        // 설치 예정 칸에 있는 주문의 체크를 풀면 진행 중으로 되돌린다. 지금 어느 칸에 있는지는
        // 줄의 클래스로 안다. 'PENDING' 은 주문 상태에 없는 값이라 서버가 받지 않으므로
        // 'MEASURED' 로 되돌린다.
        updateOrderStatus(orderId, 'MEASURED', '진행 중');
    }
}

export function updateOrderStatus(orderId: string | undefined, newStatus: string, statusLabel: string): void {
    fetch('/api/update_order_field', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            order_id: orderId,
            field_name: 'status',
            new_value: newStatus
        })
    })
    .then(response => response.json())
    .then((data: Answer) => {
        if(data.success) {
            console.log(`주문 #${orderId}이(가) ${statusLabel} 상태로 변경되었습니다.`);
            // 약간의 지연 후 페이지 새로고침
            setTimeout(() => {
                location.reload();
            }, 500);
        } else {
            alert(`상태 업데이트 실패: ${data.message}`);
        }
    })
    .catch(error => {
        console.error('Error updating status:', error);
        alert('상태 업데이트 중 오류가 발생했습니다.');
    });
}
