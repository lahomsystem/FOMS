/** 표 안에서 고친 칸을 저장한다. */

/** 화면 틀이 먼저 싣는 부트스트랩. */
declare const bootstrap: { Toast: new (element: Element | null) => { show(): void } };

interface Answer {
    success: boolean;
    message?: string;
}

/** 고치면 줄이 다른 묶음으로 옮겨 갈 수 있어 화면을 새로 고치는 칸. */
const MOVES_ROW = ['construction_type', 'shipping_scheduled_date', 'status'];

/** 주문의 칸 하나를 저장한다. 통신이 끊기거나 답을 읽지 못하면 던진다. */
export async function saveField(orderId: string | undefined, field: string | undefined, value: string): Promise<Answer> {
    const response = await fetch('/api/update_order_field', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            order_id: orderId,
            field_name: field,
            new_value: value
        })
    });
    return response.json() as Promise<Answer>;
}

/** 저장한 색을 잠깐 보여 준 뒤 새로 고친다. 그사이 다른 화면으로 옮겼으면 그만둔다. */
export function reloadSoon(leaving: AbortSignal): void {
    setTimeout(() => { if (!leaving.aborted) location.reload(); }, 500);
}

/**
 * 칸을 떠나거나 고르면 `save` 를 부른다. 고른 때에는 고르기 전 값도 넘긴다.
 * `agrees` 가 아니라고 하면 고르기 전 값으로 되돌리고 저장하지 않는다.
 */
export function bindInlineEdit(
    input: HTMLInputElement | HTMLSelectElement,
    save: (previous?: string) => void,
    agrees: () => boolean = () => true,
): void {
    let originalValue = input.value;

    input.addEventListener('focus', () => { originalValue = input.value; });

    input.addEventListener('blur', () => {
        if (input.value !== originalValue) save();
    });

    input.addEventListener('keypress', (e) => {
        if ((e as KeyboardEvent).key === 'Enter') input.blur();
    });

    // 고르는 칸은 고르자마자 저장한다.
    if (input.tagName.toLowerCase() === 'select') {
        input.addEventListener('change', () => {
            if (input.value === originalValue) return;
            const previous = originalValue;
            if (!agrees()) {
                input.value = previous;
                return;
            }
            originalValue = input.value; // 칸을 떠날 때 또 저장하지 않게 한다.
            save(previous);
        });
    }
}

function updateOrderFieldInline(input: HTMLInputElement, leaving: AbortSignal): void {
    const { orderId, field = '' } = input.dataset;
    const paint = (color: string): void => { input.style.backgroundColor = color; };
    const clearLater = (): void => { setTimeout(() => paint(''), 2000); };
    const fail = (message: string): void => {
        paint('#f8d7da');
        showToast(message, 'error');
        clearLater();
    };

    paint('#fff3cd');
    saveField(orderId, field, input.value.trim())
        .then((data) => {
            if (!data.success) {
                fail(`오류: ${data.message}`);
                return;
            }
            paint('#d4edda');
            showToast(`주문 #${orderId}의 ${getFieldDisplayName(field)}이 성공적으로 업데이트되었습니다.`, 'success');
            if (MOVES_ROW.includes(field)) reloadSoon(leaving);
            else clearLater();
        })
        .catch((error: unknown) => {
            console.error('Error:', error);
            fail('서버 통신 중 오류가 발생했습니다.');
        });
}

/** 안내 글에 쓰는 칸 이름. */
function getFieldDisplayName(field: string): string {
    const fieldNames: Record<string, string> = {
        'completion_date': '설치완료일',
        'construction_type': '시공 구분',
        'status': '상태',
        'manager_name': '담당자',
        'scheduled_date': '설치예정일',
        'shipping_scheduled_date': '상차예정일'
    };
    return fieldNames[field] || field;
}

/** 오른쪽 위에 안내 글을 3초 동안 띄운다. 서버가 보낸 글도 들어오므로 글자로만 넣는다. */
function showToast(message: string, type: 'success' | 'error'): void {
    document.querySelector('.toast-container')?.remove();

    const container = document.createElement('div');
    container.className = 'toast-container position-fixed top-0 end-0 p-3';
    container.innerHTML = `
        <div class="toast ${type === 'success' ? 'bg-success' : 'bg-danger'} text-white" role="alert">
            <div class="toast-body"></div>
        </div>
    `;
    (container.querySelector('.toast-body') as Element).textContent = message;
    document.body.append(container);

    new bootstrap.Toast(document.querySelector('.toast')).show();
    setTimeout(() => document.querySelector('.toast-container')?.remove(), 3000);
}

/** 고칠 수 있는 칸마다 저장을 단다. `leaving` 이 울린 뒤에는 옮겨 간 화면을 새로 고치지 않는다. */
export function startInlineEdits(leaving: AbortSignal): void {
    const inlineEditInputs = document.querySelectorAll<HTMLInputElement>('.inline-edit');
    inlineEditInputs.forEach((input) => bindInlineEdit(input, () => updateOrderFieldInline(input, leaving)));
}
