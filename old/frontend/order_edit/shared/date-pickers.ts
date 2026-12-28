/** 실측일과 시공일 칸에 달력을 붙이고 날짜마다 잡힌 건수를 보여 준다. */
import { ask, offer } from '../../shell/hub';
import { syncWorkflowStageByMeasurementDate } from './orderer';

interface Calendar {
    currentYear: number;
    currentMonth: number;
    redraw(): void;
    formatDate(date: Date, format: string): string;
}

type CalendarEvent = (picked: Date[], text: string, calendar: Calendar) => void;

interface CalendarOptions {
    onReady?: CalendarEvent;
    onOpen?: CalendarEvent;
    onMonthChange?: CalendarEvent;
    onYearChange?: CalendarEvent;
    onDayCreate?: (picked: Date[], text: string, calendar: Calendar, day: HTMLElement & { dateObj: Date }) => void;
    onChange?: () => void;
}

interface OpenedPicker {
    open(): void;
}

interface DateMulti {
    attach(input: HTMLElement, options?: CalendarOptions): OpenedPicker | undefined;
}

type CountKey = 'days' | 'measure_days';
type PickerName = '_erpMeasurementDatePicker' | '_erpConstructionDatePicker';
type PickerPage = Window & { flatpickr?: unknown } & { [name in PickerName]?: OpenedPicker | undefined };
type MarkedBox = HTMLElement & { _flatpickr?: unknown; _erpDateBound?: boolean; _erpStageSyncBound?: boolean };

const dateMulti = (): DateMulti | null =>
    typeof (window as PickerPage).flatpickr === 'function' ? ask<DateMulti>('ErpDateMulti') : null;

/** 달력 칸마다 그날 건수를 붙인다. 달마다 한 번만 받고, 받지 못한 달은 다음에 다시 받는다. */
function erpConstructionCountOptions(key: CountKey): CalendarOptions {
    const days: Record<string, number> = {};
    const loaded: Record<string, boolean> = {};
    async function load(calendar: Calendar): Promise<void> {
        const month = calendar.currentYear + '-' + String(calendar.currentMonth + 1).padStart(2, '0');
        if (loaded[month]) return;
        loaded[month] = true;
        try {
            const resp = await fetch('/erp/dashboard/construction-day-counts?month=' + month, { credentials: 'same-origin' });
            const answer = await resp.json() as { success?: boolean; data?: { [name in CountKey]?: Record<string, number> } } | null;
            if (!answer?.success) {
                loaded[month] = false;
                return;
            }
            Object.assign(days, answer.data?.[key]);
            calendar.redraw();
        } catch {
            // 건수는 덤이라 받지 못해도 날짜는 고를 수 있다.
            loaded[month] = false;
        }
    }
    const loadShown: CalendarEvent = (_picked, _text, calendar) => { void load(calendar); };
    return {
        onReady: loadShown,
        onOpen: loadShown,
        onMonthChange: loadShown,
        onYearChange: loadShown,
        onDayCreate: (_picked, _text, calendar, day) => {
            const count = days[calendar.formatDate(day.dateObj, 'Y-m-d')];
            if (!count) return;
            const tag = document.createElement('span');
            tag.className = 'erp-fp-count';
            tag.textContent = count + '건';
            day.appendChild(tag);
        },
    };
}

/** 붙인 달력은 window 에 적어 둔다. 주문을 채우는 코드와 옛 스크립트가 그 이름으로 찾는다. */
function attachPicker(input: MarkedBox | null, name: PickerName, options: CalendarOptions): void {
    if (!input || input._flatpickr) return;
    (window as PickerPage)[name] = dateMulti()?.attach(input, options);
}

function bindOpenButton(buttonId: string, name: PickerName): void {
    const button: MarkedBox | null = document.getElementById(buttonId);
    if (!button || !(window as PickerPage)[name] || button._erpDateBound) return;
    button._erpDateBound = true;
    button.addEventListener('click', () => (window as PickerPage)[name]?.open());
}

export function initErpMainDatePickers(): void {
    if (!dateMulti()) return;
    const measured: MarkedBox | null = document.getElementById('erp-measurement-date');
    attachPicker(measured, '_erpMeasurementDatePicker', {
        ...erpConstructionCountOptions('measure_days'),
        onChange: () => syncWorkflowStageByMeasurementDate(),
    });
    attachPicker(document.getElementById('erp-construction-date'), '_erpConstructionDatePicker', erpConstructionCountOptions('days'));
    bindOpenButton('erp-measurement-date-open', '_erpMeasurementDatePicker');
    bindOpenButton('erp-construction-date-open', '_erpConstructionDatePicker');
    if (!measured || measured._erpStageSyncBound) return;
    measured._erpStageSyncBound = true;
    measured.addEventListener('change', syncWorkflowStageByMeasurementDate);
    measured.addEventListener('input', syncWorkflowStageByMeasurementDate);
}

/** 품목 줄의 날짜 칸에 달력을 붙인다. */
function erpInitFlatpickrForItemRow(row: HTMLElement): void {
    const calendars = dateMulti();
    if (!calendars) return;
    row.querySelectorAll<HTMLElement>('.erp-item-date-multiple').forEach((input) => calendars.attach(input));
}

export function offerItemRowCalendar(): void {
    offer('erpInitFlatpickrForItemRow', erpInitFlatpickrForItemRow, { forOldScripts: true });
}
