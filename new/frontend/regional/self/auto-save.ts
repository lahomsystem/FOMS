/** 메모와 글 칸을 고치면 저절로 저장하고 높이를 글에 맞춘다. */
import { saveField } from '../inline-edit';
import { bindAutoHeight, bindMemo } from '../memo';

const saveTimeouts = new Map<string, number>();

/** 저장하지 못해도 직원에게 알리지 않고 기록만 남긴다. */
function saveQuietly(orderId: string | undefined, field: string | undefined, value: string): void {
    saveField(orderId, field, value)
        .then((data) => {
            if (!data.success) {
                console.error('필드 저장 실패:', data.message);
            }
        })
        .catch((error: unknown) => {
            console.error('필드 저장 중 오류:', error);
        });
}

function bindAutoSave(field: HTMLTextAreaElement): void {
    const { orderId, field: fieldName } = field.dataset;
    const key = `${orderId}_${fieldName}`;
    const forgetTimer = (): void => {
        clearTimeout(saveTimeouts.get(key));
        saveTimeouts.delete(key);
    };

    // 멈춘 뒤 1초가 지나면 저장한다.
    field.addEventListener('input', () => {
        const { value } = field;
        forgetTimer();
        saveTimeouts.set(key, setTimeout(() => {
            saveQuietly(orderId, fieldName, value);
            saveTimeouts.delete(key);
        }, 1000));
    });

    // 칸을 떠나면 바로 저장한다.
    field.addEventListener('blur', () => {
        forgetTimer();
        saveQuietly(orderId, fieldName, field.value);
    });
}

/**
 * 글 칸마다 저장과 높이 맞추기를 단다.
 * 메모 칸은 두 가지 저장이 모두 달려, 메모 저장 다음에 칸 이름이 없는 칸 저장도 나간다. 옛 화면이 그렇게 보냈다.
 */
export function startAutoSaves(): void {
    const autoSaveFields = document.querySelectorAll<HTMLTextAreaElement>('.auto-resize-textarea');
    document.querySelectorAll<HTMLTextAreaElement>('.self-measurement-memo').forEach((textarea) => bindMemo(textarea));
    autoSaveFields.forEach((textarea) => bindAutoHeight(textarea));
    autoSaveFields.forEach((field) => bindAutoSave(field));
}
