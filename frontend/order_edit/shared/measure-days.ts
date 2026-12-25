/** 실측 일정을 날짜별로 보여 준다. */
import { escapeHtml } from './words';

// ============================================
// ERP Order: 실측 일정 미러링 패널 (14일, 30초 갱신, 클릭 시 실측일 입력)
// ============================================
export function renderMeasurementSchedulerCountBadges(item) {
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

/**
 * 실측 일정 패널의 날짜별 건 목록 모달을 생성(최초 1회)하고 반환한다.
 * 패널 카드 안에서 펼치면 컨테이너 폭에 눌려 읽기 어려워 body 직속 모달로 띄운다.
 * @returns {HTMLElement} 모달 루트 엘리먼트
 */
function getMeasurementDayModal() {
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
    modal.addEventListener('click', function (e) {
        // 빈 곳(백드롭) 또는 닫기 버튼 클릭 시 닫는다.
        if (e.target.closest('[data-erp-measure-day-close]')) closeMeasurementDayModal();
    });
    return modal;
}

/**
 * 실측 일정 모달을 닫는다.
 * @returns {void}
 */
export function closeMeasurementDayModal() {
    const modal = document.getElementById('erp-measurement-day-modal');
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    document.body.classList.remove('erp-measure-day-modal-open');
    document.removeEventListener('keydown', handleMeasurementDayModalKeydown, true);
}

/**
 * 모달 열림 중 ESC 키 처리.
 * @param {KeyboardEvent} e 키 이벤트
 * @returns {void}
 */
function handleMeasurementDayModalKeydown(e) {
    if (e.key === 'Escape' || e.key === 'Esc') {
        e.stopPropagation();
        closeMeasurementDayModal();
    }
}

/**
 * 실측 일정 모달을 화면 정중앙에 띄운다(주변은 블러 처리).
 * @param {{date: string, dayLabel: string, countsHtml: string, bodyHtml: string}} payload 표시 내용
 * @returns {void}
 */
export function openMeasurementDayModal(payload) {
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
    const closeBtn = modal.querySelector('.btn-close');
    if (closeBtn) closeBtn.focus();
}

export async function loadMeasurementPanel() {
    const panel = document.getElementById('erp-order-measurement-panel');
    if (!panel) return;
    try {
        const url = '/api/erp/measurement/summary';
        const res = await fetch(url);
        const data = await res.json();
        if (!data || !data.success || !Array.isArray(data.panel_dates)) {
            panel.innerHTML = '<div class="small text-muted py-2">데이터를 불러올 수 없습니다.</div>';
            return;
        }
        let selectedDate = (panel.dataset.selectedDate || '').trim();
        if (!selectedDate && window._erpMeasurementDatePicker && window._erpMeasurementDatePicker.selectedDates && window._erpMeasurementDatePicker.selectedDates.length > 0) {
            const d = window._erpMeasurementDatePicker.selectedDates[0];
            selectedDate = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
        }
        let html = '';
        data.panel_dates.forEach(function (item) {
            const klasses = ['measurement-panel-item', 'measurement-panel-item-oneline'];
            if (item.is_weekend) klasses.push('is-weekend');
            if (item.is_holiday) klasses.push('is-holiday');
            if (item.is_today) klasses.push('is-today');
            if (item.date === selectedDate) klasses.push('is-selected');
            const badges = [];
            if (item.is_holiday) badges.push('<span class="badge bg-danger">휴일</span>');
            else if (item.is_weekend) badges.push('<span class="badge bg-warning text-dark">주말</span>');
            html += '<div class="' + klasses.join(' ') + '" data-date="' + escapeHtml(item.date) + '">';
            html += '<div class="erp-scheduler-panel-row" role="button" tabindex="0">';
            html += '<span class="measurement-panel-date">' + escapeHtml(item.date) + '</span>';
            html += '<span class="measurement-panel-day">(' + escapeHtml(item.day_label) + ')</span>';
            html += badges.join('');
            html += renderMeasurementSchedulerCountBadges(item);
            html += '</div>';
            
            if (item.cases && item.cases.length > 0) {
                html += '<div class="measurement-cases-list d-none mt-2 pt-2 border-top">';
                // 서버가 지역(시/도·시군구) 묶음 → 방문시각 이른 순으로 내려준다.
                // 같은 지역 구간의 첫 건 앞에 지역 제목을 넣어 묶음이 눈에 보이게 한다.
                const regionCounts = {};
                const scopeCounts = {};
                item.cases.forEach(function (c) {
                    const key = c.region_label || '지역 미상';
                    regionCounts[key] = (regionCounts[key] || 0) + 1;
                    const scope = c.scope_label || '수도권';
                    scopeCounts[scope] = (scopeCounts[scope] || 0) + 1;
                });
                let lastRegion = null;
                let lastScope = null;
                item.cases.forEach(function(c) {
                    const scope = c.scope_label || '수도권';
                    if (scope !== lastScope) {
                        lastScope = scope;
                        // 권역 색점은 패널 건수 뱃지 범례(지방=주황, 수도권=초록)와 같은 규약.
                        const scopeMod = scope === '지방' ? 'regional' : 'metro';
                        html += '<div class="erp-measure-day-scope erp-measure-day-scope--' + scopeMod + '">' +
                            escapeHtml(scope) +
                            '<span class="erp-measure-day-scope__count">' + scopeCounts[scope] + '건</span></div>';
                    }
                    const region = c.region_label || '지역 미상';
                    if (region !== lastRegion) {
                        lastRegion = region;
                        html += '<div class="erp-measure-day-region">' + escapeHtml(region) +
                            '<span class="erp-measure-day-region__count">' + regionCounts[region] + '건</span></div>';
                    }
                    const t = escapeHtml(c.time || '');
                    const n = escapeHtml(c.customer_name || '이름없음');
                    const a = escapeHtml(c.address || '-');
                    const timeBadge = t
                        ? `<span class="erp-measure-day-time">${t}</span>`
                        : '<span class="erp-measure-day-time erp-measure-day-time--unknown">시간미정</span>';
                    // 시각 뱃지 폭이 문구마다 달라도 이름·주소 왼쪽선이 흔들리지 않도록
                    // 래퍼 없이 grid 셀 3개로 배치한다(CSS: auto 1fr 2행).
                    html += `<div class="erp-measure-day-case">${timeBadge}` +
                        `<span class="erp-measure-day-case__name">${n}</span>` +
                        `<span class="erp-measure-day-case__addr">${a}</span>` +
                        `</div>`;
                });
                html += '</div>';
            }
            
            html += '</div>';
        });
        panel.innerHTML = html;
        panel.classList.add('measurement-panel-list');
        panel.querySelectorAll('.measurement-panel-item').forEach(function (el) {
            const header = el.querySelector('.erp-scheduler-panel-row');
            if (header) {
                const openDay = function () {
                    const dateStr = el.dataset.date;
                    if (!dateStr) return;

                    // 어느 날짜를 눌렀는지 패널에서도 보이도록 선택 표시를 유지한다.
                    panel.querySelectorAll('.measurement-panel-item').forEach(function (x) { x.classList.remove('is-selected'); });
                    el.classList.add('is-selected');

                    // 목록은 카드 폭에 눌리지 않도록 화면 정중앙 모달로 띄운다.
                    const casesList = el.querySelector('.measurement-cases-list');
                    const dayEl = el.querySelector('.measurement-panel-day');
                    const countsEl = el.querySelector('.erp-scheduler-count-group');
                    openMeasurementDayModal({
                        date: dateStr,
                        dayLabel: dayEl ? dayEl.textContent.trim() : '',
                        countsHtml: countsEl ? countsEl.outerHTML : '',
                        bodyHtml: casesList
                            ? casesList.innerHTML
                            : '<div class="small text-muted py-2 text-center">해당 날짜에 실측 건이 없습니다.</div>'
                    });
                };
                header.addEventListener('click', openDay);
                header.addEventListener('keydown', function (e) {
                    if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        openDay();
                    }
                });
            }
        });
    } catch (e) {
        console.error('loadMeasurementPanel:', e);
        panel.innerHTML = '<div class="small text-danger py-2">로드 실패</div>';
    }
}
