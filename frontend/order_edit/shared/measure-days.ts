/** 실측 일정을 날짜별로 보여 준다. */
import { escapeHtml } from './words';

interface MeasureCase {
    region_label?: string;
    scope_label?: string;
    time?: string;
    customer_name?: string;
    address?: string;
}

interface MeasureDay {
    date: string;
    day_label: string;
    count?: number;
    count_regional?: number;
    count_metro?: number;
    is_weekend?: boolean;
    is_holiday?: boolean;
    is_today?: boolean;
    cases?: MeasureCase[];
}

interface DayWindow {
    date: string;
    dayLabel: string;
    countsHtml: string;
    bodyHtml: string;
}

type PickerPage = Window & { _erpMeasurementDatePicker?: { selectedDates?: Date[] } | null };

export function renderMeasurementSchedulerCountBadges(item: Pick<MeasureDay, 'count' | 'count_regional' | 'count_metro'>): string {
    const total = Number(item.count) || 0;
    const regional = Number(item.count_regional) || 0;
    const metro = Number(item.count_metro) || 0;
    return (
        '<span class="erp-scheduler-count-group" aria-label="실측 전체 ' + total + ', 지방 ' + regional + ', 수도권 ' + metro + '">' +
        '<span class="badge badge-count erp-scheduler-count erp-scheduler-count--total" title="전체">' + total + '</span>' +
        '<span class="badge badge-count erp-scheduler-count erp-scheduler-count--regional" title="지방">' + regional + '</span>' +
        '<span class="badge badge-count erp-scheduler-count erp-scheduler-count--metro" title="수도권">' + metro + '</span>' +
        '</span>'
    );
}

/** 그날의 실측 목록 창. 카드 안에서 펼치면 좁아 읽기 어려우므로 body 에 한 번 만들어 두고 계속 쓴다. */
function getMeasurementDayModal(): HTMLElement {
    let modal = document.getElementById('erp-measurement-day-modal');
    if (modal) return modal;
    modal = document.createElement('div');
    modal.id = 'erp-measurement-day-modal';
    modal.className = 'erp-measure-day-modal';
    modal.hidden = true;
    modal.innerHTML =
        '<div class="erp-measure-day-modal__backdrop" data-erp-measure-day-close="1"></div>' +
        '<div class="erp-measure-day-modal__dialog" role="dialog" aria-modal="true" aria-labelledby="erp-measure-day-modal-title">' +
        '<div class="erp-measure-day-modal__header">' +
        '<div class="erp-measure-day-modal__title" id="erp-measure-day-modal-title"></div>' +
        '<button type="button" class="btn-close" aria-label="닫기" data-erp-measure-day-close="1"></button>' +
        '</div>' +
        '<div class="erp-measure-day-modal__body"></div>' +
        '</div>';
    document.body.appendChild(modal);
    modal.addEventListener('click', (e) => {
        if ((e.target as Element).closest('[data-erp-measure-day-close]')) closeMeasurementDayModal();
    });
    return modal;
}

export function closeMeasurementDayModal(): void {
    const modal = document.getElementById('erp-measurement-day-modal');
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    document.body.classList.remove('erp-measure-day-modal-open');
    document.removeEventListener('keydown', handleMeasurementDayModalKeydown, true);
}

function handleMeasurementDayModalKeydown(e: KeyboardEvent): void {
    if (e.key === 'Escape' || e.key === 'Esc') {
        e.stopPropagation();
        closeMeasurementDayModal();
    }
}

/** 그날의 실측 목록을 화면 한가운데에 띄운다. */
export function openMeasurementDayModal(payload: DayWindow): void {
    const modal = getMeasurementDayModal();
    const title = modal.querySelector('.erp-measure-day-modal__title');
    const body = modal.querySelector('.erp-measure-day-modal__body');
    if (title) {
        title.innerHTML =
            '<span class="erp-measure-day-modal__date">' + escapeHtml(payload.date || '') + '</span>' +
            '<span class="erp-measure-day-modal__day">' + escapeHtml(payload.dayLabel || '') + '</span>' +
            (payload.countsHtml || '');
    }
    if (body) body.innerHTML = payload.bodyHtml || '';
    modal.hidden = false;
    document.body.classList.add('erp-measure-day-modal-open');
    document.addEventListener('keydown', handleMeasurementDayModalKeydown, true);
    modal.querySelector<HTMLElement>('.btn-close')?.focus();
}

/** 표시할 날짜. 화면에 적힌 것이 없으면 실측일 달력에서 고른 첫날이다. */
function selectedDay(panel: HTMLElement): string {
    const written = (panel.dataset.selectedDate || '').trim();
    const picked = (window as PickerPage)._erpMeasurementDatePicker?.selectedDates?.[0];
    if (written || !picked) return written;
    return picked.getFullYear() + '-' + String(picked.getMonth() + 1).padStart(2, '0') + '-' + String(picked.getDate()).padStart(2, '0');
}

const scopeOf = (one: MeasureCase): string => one.scope_label || '수도권';
const regionOf = (one: MeasureCase): string => one.region_label || '지역 미상';

function caseHtml(one: MeasureCase): string {
    const time = escapeHtml(one.time || '');
    const timeBadge = time
        ? `<span class="erp-measure-day-time">${time}</span>`
        : '<span class="erp-measure-day-time erp-measure-day-time--unknown">시간미정</span>';
    // 시각 글의 폭이 달라도 이름과 주소의 왼쪽 줄이 맞도록 감싸지 않고 셋을 나란히 둔다.
    return `<div class="erp-measure-day-case">${timeBadge}` +
        `<span class="erp-measure-day-case__name">${escapeHtml(one.customer_name || '이름없음')}</span>` +
        `<span class="erp-measure-day-case__addr">${escapeHtml(one.address || '-')}</span>` +
        `</div>`;
}

/** 서버가 지역끼리 모아 시각이 이른 차례로 준다. 권역과 지역이 바뀌는 자리마다 제목과 건수를 넣는다. */
function casesHtml(cases: MeasureCase[]): string {
    const countOf = (nameOf: (one: MeasureCase) => string, name: string): number => cases.filter((one) => nameOf(one) === name).length;
    let html = '<div class="measurement-cases-list d-none mt-2 pt-2 border-top">';
    cases.forEach((one, index) => {
        const before = cases[index - 1];
        const scope = scopeOf(one);
        const region = regionOf(one);
        if (!before || scope !== scopeOf(before)) {
            html += '<div class="erp-measure-day-scope erp-measure-day-scope--' + (scope === '지방' ? 'regional' : 'metro') + '">' +
                escapeHtml(scope) + '<span class="erp-measure-day-scope__count">' + countOf(scopeOf, scope) + '건</span></div>';
        }
        if (!before || region !== regionOf(before)) {
            html += '<div class="erp-measure-day-region">' + escapeHtml(region) +
                '<span class="erp-measure-day-region__count">' + countOf(regionOf, region) + '건</span></div>';
        }
        html += caseHtml(one);
    });
    return html + '</div>';
}

function dayOffBadge(item: MeasureDay): string {
    if (item.is_holiday) return '<span class="badge bg-danger">휴일</span>';
    return item.is_weekend ? '<span class="badge bg-warning text-dark">주말</span>' : '';
}

function dayHtml(item: MeasureDay, selectedDate: string): string {
    const klasses = ['measurement-panel-item', 'measurement-panel-item-oneline'];
    if (item.is_weekend) klasses.push('is-weekend');
    if (item.is_holiday) klasses.push('is-holiday');
    if (item.is_today) klasses.push('is-today');
    if (item.date === selectedDate) klasses.push('is-selected');
    return '<div class="' + klasses.join(' ') + '" data-date="' + escapeHtml(item.date) + '">' +
        '<div class="erp-scheduler-panel-row" role="button" tabindex="0">' +
        '<span class="measurement-panel-date">' + escapeHtml(item.date) + '</span>' +
        '<span class="measurement-panel-day">(' + escapeHtml(item.day_label) + ')</span>' +
        dayOffBadge(item) +
        renderMeasurementSchedulerCountBadges(item) +
        '</div>' +
        (item.cases && item.cases.length > 0 ? casesHtml(item.cases) : '') +
        '</div>';
}

/** 누른 날짜를 표시하고 그날의 목록을 창으로 띄운다. */
function openDay(panel: HTMLElement, el: HTMLElement): void {
    const dateStr = el.dataset.date;
    if (!dateStr) return;
    panel.querySelectorAll('.measurement-panel-item').forEach((other) => other.classList.remove('is-selected'));
    el.classList.add('is-selected');
    openMeasurementDayModal({
        date: dateStr,
        dayLabel: el.querySelector('.measurement-panel-day')?.textContent?.trim() ?? '',
        countsHtml: el.querySelector('.erp-scheduler-count-group')?.outerHTML ?? '',
        bodyHtml: el.querySelector('.measurement-cases-list')?.innerHTML
            ?? '<div class="small text-muted py-2 text-center">해당 날짜에 실측 건이 없습니다.</div>',
    });
}

function bindDays(panel: HTMLElement): void {
    panel.querySelectorAll<HTMLElement>('.measurement-panel-item').forEach((el) => {
        const header = el.querySelector<HTMLElement>('.erp-scheduler-panel-row');
        if (!header) return;
        header.addEventListener('click', () => openDay(panel, el));
        header.addEventListener('keydown', (e) => {
            if (e.key !== 'Enter' && e.key !== ' ') return;
            e.preventDefault();
            openDay(panel, el);
        });
    });
}

/** 앞으로 두 주의 실측 일정을 받아 그린다. */
export async function loadMeasurementPanel(): Promise<void> {
    const panel = document.getElementById('erp-order-measurement-panel');
    if (!panel) return;
    try {
        const res = await fetch('/api/erp/measurement/summary');
        const data = await res.json() as { success?: boolean; panel_dates?: MeasureDay[] } | null;
        if (!data?.success || !Array.isArray(data.panel_dates)) {
            panel.innerHTML = '<div class="small text-muted py-2">데이터를 불러올 수 없습니다.</div>';
            return;
        }
        const selectedDate = selectedDay(panel);
        panel.innerHTML = data.panel_dates.map((item) => dayHtml(item, selectedDate)).join('');
        panel.classList.add('measurement-panel-list');
        bindDays(panel);
    } catch (e) {
        console.error('loadMeasurementPanel:', e);
        panel.innerHTML = '<div class="small text-danger py-2">로드 실패</div>';
    }
}
