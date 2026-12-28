/** 표 안에서 고른 상태를 묻고 저장한다. 지방과 달리 바꾸기 전에 묻고, 저장하지 못하면 되돌린다. */
import { bindInlineEdit, saveField } from '../inline-edit';

interface Answer {
    success?: boolean;
    message?: string;
    error?: string;
}

/** 줄이 다른 묶음으로 옮겨 가 화면을 새로 고치는 상태와, 새로 고친 뒤 보여 줄 자리. */
const MOVES_ROW = new Map([
    ['AS_RECEIVED', '#as-section'],
    ['AS_COMPLETED', '#completed-orders-title'],
    ['COMPLETED', '#completed-orders-title'],
    ['SCHEDULED', ''],
]);

/** 상태를 바꿀 때만 묻는다. */
function agreesToChange(select: HTMLSelectElement): boolean {
    if (select.dataset.field !== 'status') return true;
    const label = (select.options[select.selectedIndex]?.text || select.value).trim();
    return window.confirm('상태를 "' + label + '"(으)로 변경할까요?');
}

/** 저장하지 못하면 까닭을 알리고, 고른 상태면 고르기 전 값(`previous`)으로 되돌린다. */
function updateOrderFieldInline(input: HTMLSelectElement, previous?: string): void {
    const { orderId, field } = input.dataset;
    const value = input.value.trim();
    const paint = (color: string): void => { input.style.backgroundColor = color; };
    const clearLater = (): void => { setTimeout(() => paint(''), 2000); };
    const fail = (message: string): void => {
        paint('#f8d7da');
        window.alert(message);
        if (field === 'status' && previous !== undefined) input.value = previous;
        clearLater();
    };

    paint('#fff3cd');
    saveField(orderId, field, value)
        .then((data: Answer | null) => {
            if (!data?.success) {
                fail(data?.message || data?.error || '상태 변경에 실패했습니다.');
                return;
            }
            paint('#d4edda');
            if (field === 'status' && MOVES_ROW.has(value)) showMovedRow(value);
            else clearLater();
        })
        .catch((error: unknown) => {
            console.error('Error:', error);
            fail('서버 통신 중 오류가 발생했습니다.');
        });
}

function showMovedRow(status: string): void {
    const spot = MOVES_ROW.get(status);
    if (spot) location.hash = spot;
    setTimeout(() => { location.reload(); }, 150);
}

/** 고칠 수 있는 칸마다 저장을 단다. */
export function startSelfInlineEdits(): void {
    document.querySelectorAll<HTMLSelectElement>('.inline-edit').forEach((input) => {
        bindInlineEdit(input, (previous) => updateOrderFieldInline(input, previous), () => agreesToChange(input));
    });
}
