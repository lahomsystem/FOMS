/** 시험에 쓰는 AS 화면 조각. 템플릿이 그리는 것 가운데 스크립트가 찾는 자리만 담는다. */

export const TOAST = '<div id="saveToast" class="toast bg-success"><div id="toastMessage"></div></div>';

export interface Board {
  tab?: string;
  search?: string;
}

/** AS 화면 하나. 창은 뿌리 밖에 두지 않는다. 실제 화면도 본문과 함께 갈아 끼운다. */
export function board(content: string, { tab = 'incomplete', search = '' }: Board = {}): string {
  return `<div class="erp-as-dashboard"><div id="as-dashboard-config" data-current-as-tab="${tab}" data-search-query-compact="${search}"
    data-as-today="2026-12-15"></div><datalist id="datalist-construction-workers"></datalist>${content}${TOAST}</div>`;
}

/** PC 표. */
export function table(...rows: string[]): string {
  return `<div class="erp-pro-table-wrapper"><table id="as-dashboard-table"><tbody>${rows.join('')}</tbody></table></div>`;
}

export interface Row {
  id?: number;
  visit?: string;
  done?: string;
  cycle?: string;
  doneBy?: string;
  pending?: boolean;
  drawing?: boolean;
  worker?: string;
  reintake?: boolean;
  timeline?: string;
  billing?: string;
}

const REINTAKE = 'data-as-reintake-url="/edit/7?open=erp-order&amp;as_reintake=1"';

/** 저장된 시공자 한 줄. */
export function worker(name: string): string {
  return `<li class="as-construction-worker-row has-value"><span class="as-construction-worker-view">${name}</span>
    <div class="as-construction-worker-edit"><input type="text" class="form-control form-control-sm as-construction-worker-input"
      data-field="construction_workers" value="${name}" placeholder="시공자" list="datalist-construction-workers" lang="ko">
      <div class="as-construction-worker-action-stack"><button type="button" class="btn as-btn-load-saved-worker"><i class="fas fa-list"></i></button>
      <button type="button" class="btn as-btn-remove-construction-worker">&times;</button></div></div></li>`;
}

export function workers(id: number, ...names: string[]): string {
  return `<ul class="as-construction-worker-list mb-0" data-order-id="${id}" data-field="construction_workers" data-saved-value="${names.join(', ')}"
    data-placeholder="시공자" data-datalist-id="datalist-construction-workers">${names.map(worker).join('')}
    <li class="as-construction-worker-actions-row"><button type="button" class="btn as-btn-add-construction-worker">+</button></li></ul>`;
}

export function row({
  id = 7, visit = '2026-12-16', done = '', cycle = 'RECEIVED', doneBy = '', pending = false, drawing = false, worker: name = '김철수', reintake = true,
  timeline = '', billing = '',
}: Row = {}): string {
  return `<tr id="as-row-${id}" data-order-id="${id}"><td>#${id}</td><td>2026-12-01</td>
    <td class="erp-as-visit-cell ${visit ? 'erp-as-visit-cell--set' : ''}"><div class="erp-as-visit-cell-wrap"><input type="date"
      class="erp-pro-input editable-date-as" value="${visit}" data-field="as_visit_date"></div>${chip()}
      ${visit ? `<button type="button" class="erp-as-pending-btn as-pending-btn${pending ? ' erp-as-pending-btn--active' : ''}" data-as-pending="${pending ? 1 : 0}"
        title="${pending ? '미결 표시 해제' : '미결 표시'}">${pending ? '미결 해제' : '미결'}</button>` : ''}</td>
    <td class="${done ? 'erp-as-complete-cell--set' : ''}"><input type="date" class="erp-pro-input editable-date-as" value="${done}"
      data-field="as_completed_date" data-as-cycle-status="${cycle}" data-as-cycle-no="2" data-as-customer-name="홍길동" ${reintake ? REINTAKE : ''}>
      ${doneBy ? `<small class="erp-as-done-by" data-done-date="${done}">${doneBy} 처리</small>` : ''}</td><td>이영희</td>
    <td>${workers(id, ...(name ? [name] : []))}</td><td class="${pending ? 'erp-as-customer-cell--pending' : ''}">홍길동</td><td>주소</td><td>택배</td><td>사진</td>
    <td><input type="checkbox" class="form-check-input as-blueprint-checkbox" ${drawing ? 'checked' : ''}></td><td class="erp-as-content-cell">${timeline}</td>
    <td class="erp-as-status-cell"><span class="erp-pro-badge ${pending ? 'erp-pro-badge--pending' : 'erp-pro-badge--info'}">${pending ? '미결' : 'AS 접수'}</span>${billing}</td></tr>`;
}

/** 방문 가능시간 칩. */
export function chip({ days = '', time = '', note = '', label = '가능시간' } = {}): string {
  return `<button type="button" class="erp-as-avail-chip${days ? ' erp-as-avail-chip--set' : ''}" data-avail-days="${days}" data-avail-time="${time}"
    data-avail-note="${note}"><i class="far fa-clock"></i><span class="erp-as-avail-chip__label">${label}</span></button>`;
}

function tile(kind: 'visit' | 'complete', value: string, id: number, overdue: number): string {
  const mark = overdue ? `<span class="erp-as-date-tile__overdue" id="as-${kind}-overdue-${id}">${overdue}일 지남</span>` : '';
  return `<label class="erp-as-date-tile erp-as-date-tile--${kind} ${value ? 'is-set' : 'is-empty'}"><span class="erp-as-date-tile__head">
    <span class="erp-as-date-tile__label">${kind === 'visit' ? '방문' : '완료'}</span><span class="erp-as-date-tile__meta">${mark}</span></span>
    <span class="erp-as-date-tile__value" aria-hidden="true"><i class="erp-as-date-tile__empty-icon"></i><span class="erp-as-date-tile__text">${value || '날짜 선택'}</span></span>
    <input type="date" class="erp-pro-input editable-date-as erp-as-date-tile__input" value="${value}"
      data-field="${kind === 'visit' ? 'as_visit_date' : 'as_completed_date'}"${overdue ? ` aria-describedby="as-${kind}-overdue-${id}"` : ''}></label>`;
}

export interface Card {
  id?: number;
  visit?: string;
  done?: string;
  overdue?: number;
  pending?: boolean;
  more?: string;
}

/** 휴대폰 카드. */
export function card({ id = 7, visit = '2026-12-10', done = '', overdue = 5, pending = false, more = '' }: Card = {}): string {
  return `<article id="as-card-${id}" class="erp-pro-order-card erp-as-mobile-card erp-as-mobile-card--v2${pending ? ' erp-as-mobile-card--pending' : ''}"
    data-order-id="${id}"><header class="erp-as-mobile-card__head"><span class="foms-stage-badge foms-stage-badge--cs">AS 접수</span></header>
    <div class="erp-as-mobile-card__date-grid">${tile('visit', visit, id, overdue)}${tile('complete', done, id, 0)}</div>
    <button type="button" class="erp-as-avail-chip erp-as-mobile-card__avail" data-avail-days="" data-avail-time="" data-avail-note=""
      data-avail-label-prefix="방문 가능 · " data-avail-label-empty="방문 가능 시간 입력"><span class="erp-as-avail-chip__label">방문 가능 시간 입력</span></button>
    <footer class="erp-as-mobile-card__actions"><button type="button" class="erp-as-mobile-card__action as-photos-btn"><span>사진</span></button>
    ${visit ? `<button type="button" class="erp-as-mobile-card__action erp-as-mobile-card__action--pending as-pending-btn${pending ? ' erp-as-pending-btn--active' : ''}"
      data-as-pending="${pending ? 1 : 0}"><i class="fas fa-pause"></i><span>${pending ? '미결 해제' : '미결'}</span></button>` : ''}</footer>${more}</article>`;
}
