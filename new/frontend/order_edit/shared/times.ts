/** 접수 · 실측 · 시공 시각 칸과 긴급 사유 칸을 맡는다. */
import { erpAutosizeTextarea } from './item-rows';
import { erpFocusWithoutScroll } from './save';

const ERP_RECEIVED_TIME_DIRECT_VALUE = '__direct__';

const selectOf = (id: string) => document.querySelector<HTMLSelectElement>(`#${id}`);
const inputOf = (id: string) => document.querySelector<HTMLInputElement | HTMLTextAreaElement>(`#${id}`);

export function erpFormatHalfHourTime(date: Date): string {
    const d = date instanceof Date ? new Date(date.getTime()) : new Date();
    let hours = d.getHours();
    const minutes = d.getMinutes();
    let roundedMinutes = 0;
    if (minutes >= 15 && minutes < 45) {
        roundedMinutes = 30;
    } else if (minutes >= 45) {
        hours = (hours + 1) % 24;
    }
    return String(hours).padStart(2, '0') + ':' + String(roundedMinutes).padStart(2, '0');
}

/** 접수 시각 고르기 칸에 30분 간격 시각을 한 번 채운다. */
function erpEnsureReceivedTimeOptions(): HTMLSelectElement | null {
    const select = selectOf('erp-received-time-select');
    if (!select || select.dataset.erpTimeOptionsBuilt === '1') return select;
    const directOption = select.querySelector(`option[value="${ERP_RECEIVED_TIME_DIRECT_VALUE}"]`);
    if (!select.querySelector('option[value="00:00"]')) {
        for (let hour = 0; hour < 24; hour += 1) {
            for (let minute = 0; minute < 60; minute += 30) {
                const value = String(hour).padStart(2, '0') + ':' + String(minute).padStart(2, '0');
                const option = document.createElement('option');
                option.value = value;
                option.textContent = value;
                select.insertBefore(option, directOption || null);
            }
        }
    }
    select.dataset.erpTimeOptionsBuilt = '1';
    return select;
}

export function erpSetReceivedTimeControlValue(value: string | null | undefined): void {
    const select = erpEnsureReceivedTimeOptions();
    const input = inputOf('erp-received-time');
    const normalized = String(value || '').trim();
    if (input) input.value = normalized;
    if (!select) return;

    const hasPreset = normalized
        ? Array.from(select.options).some((opt) => opt.value === normalized)
        : false;
    if (!normalized) {
        select.value = '';
        select.closest('.erp-mobile-time-inline')?.classList.remove('is-direct');
        input?.classList.add('d-none');
        return;
    }
    if (hasPreset) {
        select.value = normalized;
        select.closest('.erp-mobile-time-inline')?.classList.remove('is-direct');
        input?.classList.add('d-none');
        return;
    }
    select.value = ERP_RECEIVED_TIME_DIRECT_VALUE;
    select.closest('.erp-mobile-time-inline')?.classList.add('is-direct');
    input?.classList.remove('d-none');
}

/** '직접 입력'을 고르면 입력 칸을 열고, 다른 것을 고르면 닫는다. `closedText` 는 닫을 때 입력 칸에 남길 글이다. */
function openInputOnDirect(select: HTMLSelectElement, input: HTMLInputElement | HTMLTextAreaElement, closedText: () => string): void {
    select.addEventListener('change', () => {
        const inline = select.closest('.erp-mobile-time-inline');
        if (select.value === ERP_RECEIVED_TIME_DIRECT_VALUE) {
            inline?.classList.add('is-direct');
            input.classList.remove('d-none');
            erpFocusWithoutScroll(input);
            return;
        }
        inline?.classList.remove('is-direct');
        input.value = closedText();
        input.classList.add('d-none');
    });
}

export function erpBindReceivedTimeControl(): void {
    const select = erpEnsureReceivedTimeOptions();
    const input = inputOf('erp-received-time');
    if (!select || !input || select.dataset.erpBound === '1') return;
    select.dataset.erpBound = '1';
    openInputOnDirect(select, input, () => select.value);
    input.addEventListener('input', function () {
        if (!input.classList.contains('d-none')) {
            select.value = ERP_RECEIVED_TIME_DIRECT_VALUE;
        }
    });
    erpSetReceivedTimeControlValue(input.value || '');
}

export function erpSetScheduleTimeControlValue(selectId: string, inputId: string, value: string | null | undefined): void {
    const select = selectOf(selectId);
    const input = inputOf(inputId);
    if (!select || !input) return;
    const normalized = String(value || '').trim();
    const isPreset = normalized === '오전' || normalized === '오후' || normalized === '종일';
    if (!normalized) {
        select.value = '';
        input.value = '';
        input.classList.add('d-none');
        select.closest('.erp-mobile-time-inline')?.classList.remove('is-direct');
        return;
    }
    if (isPreset) {
        select.value = normalized;
        input.value = '';
        input.classList.add('d-none');
        select.closest('.erp-mobile-time-inline')?.classList.remove('is-direct');
        return;
    }
    select.value = ERP_RECEIVED_TIME_DIRECT_VALUE;
    input.value = normalized;
    input.classList.remove('d-none');
    select.closest('.erp-mobile-time-inline')?.classList.add('is-direct');
    erpAutosizeTextarea(input);
}

export function erpBindScheduleTimeControl(selectId: string, inputId: string): void {
    const select = selectOf(selectId);
    const input = inputOf(inputId);
    if (!select || !input || select.dataset.erpBound === '1') return;
    select.dataset.erpBound = '1';
    openInputOnDirect(select, input, () => '');
}

export function erpReadScheduleTimeValue(selectId: string, inputId: string): string {
    const select = selectOf(selectId);
    const input = inputOf(inputId);
    if (!select) return '';
    if (select.value === ERP_RECEIVED_TIME_DIRECT_VALUE) {
        return input ? String(input.value || '').trim() : '';
    }
    return String(select.value || '').trim();
}

export function erpSyncUrgentReasonVisibility(options: { clear?: boolean } = {}): void {
    const urgent = document.querySelector<HTMLInputElement>('#erp-urgent-flag');
    const field = document.getElementById('erp-urgent-reason-field');
    const input = inputOf('erp-urgent-reason');
    if (!urgent || !field || !input) return;
    if (urgent.checked) {
        field.classList.remove('d-none');
        return;
    }
    field.classList.add('d-none');
    if (options.clear !== false) input.value = '';
}

export function erpBindUrgentReasonControl(): void {
    const urgent = document.querySelector<HTMLInputElement>('#erp-urgent-flag');
    if (!urgent || urgent.dataset.erpUrgentBound === '1') return;
    urgent.dataset.erpUrgentBound = '1';
    urgent.addEventListener('change', function () {
        erpSyncUrgentReasonVisibility({ clear: true });
    });
    erpSyncUrgentReasonVisibility({ clear: !urgent.checked });
}

/** 비어 있는 접수 날짜와 시각을 지금으로 채운다. */
export function fillErpDateTime(): void {
    const rDate = inputOf('erp-received-date');
    const rTime = inputOf('erp-received-time');
    if (rDate && !rDate.value) {
        const now = new Date();
        const yyyy = now.getFullYear();
        const mm = String(now.getMonth() + 1).padStart(2, '0');
        const dd = String(now.getDate()).padStart(2, '0');
        rDate.value = `${yyyy}-${mm}-${dd}`;
    }
    if (rTime && !rTime.value) {
        const now = new Date();
        const timeValue = erpFormatHalfHourTime(now);
        rTime.value = timeValue;
        erpSetReceivedTimeControlValue(timeValue);
    }
}
