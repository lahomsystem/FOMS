/** 목록에 빈 줄을 더하고, 줄을 지운다. */
import type { Html } from '../shell/html';
import { html, setHtml } from '../shell/html';
import { initWorkerCalendar } from './off-days';

interface NewRow {
  className: string;
  content: Html;
}

const LINE = 'list-group-item d-flex gap-2 align-items-center px-0';

const REMOVE = html`<button type="button" class="btn btn-sm btn-outline-danger btn-remove-setting" title="삭제">&times;</button>`;

const PLACEHOLDERS: Record<string, string> = {
  construction_time: '예: 10:00',
  as_technicians: 'AS 기사 이름',
  orderer_options: '발주사 이름',
};

let sepSeq = 0;

function workerRow(): NewRow {
  return {
    className: 'list-group-item',
    content: html`<div class="worker-row-compact">
      <div class="worker-top">
        <input type="text" class="form-control form-control-sm setting-input setting-worker-name" data-key="construction_workers" value="" placeholder="시공자">
        <input type="number" class="form-control form-control-sm setting-worker-capacity" value="" placeholder="자수" min="0" step="1">
        ${REMOVE}
      </div>
      <input type="text" class="form-control form-control-sm setting-worker-phone" value="" placeholder="전화번호" inputmode="tel" autocomplete="tel">
      <input type="hidden" class="setting-worker-off-dates" value="">
      <div class="worker-calendar-panel d-flex flex-column gap-1">
        <div class="worker-cal-toolbar">
          <button type="button" class="worker-cal-nav btn-cal-prev" title="이전 달">&lsaquo;</button>
          <span class="worker-cal-label"></span>
          <button type="button" class="worker-cal-nav btn-cal-next" title="다음 달">&rsaquo;</button>
        </div>
        <div class="worker-cal-grid"></div>
        <div class="small text-muted worker-off-count">휴무 0일</div>
      </div>
    </div>`,
  };
}

function measurementRow(): NewRow {
  return {
    className: `${LINE} measurement-mm-row`,
    content: html`<input type="text" class="form-control form-control-sm setting-input setting-mm-name" data-key="measurement_manager" value="" placeholder="담당자">
      <input type="text" class="form-control form-control-sm setting-mm-phone" value="" placeholder="전화번호" inputmode="tel" autocomplete="tel">
      <input type="number" class="form-control form-control-sm setting-mm-sort" value="" placeholder="순서" min="0" step="1" title="정렬순서 (숫자가 작을수록 위)">
      ${REMOVE}`,
  };
}

function drawingRow(): NewRow {
  return {
    className: `${LINE} drawing-manager-row`,
    content: html`<input type="text" class="form-control form-control-sm setting-input setting-dm-name" data-key="drawing_manager" value="" placeholder="도면담당자">
      <input type="text" class="form-control form-control-sm setting-dm-en" value="" placeholder="영문 이름 (DREW 표기)">
      <input type="text" class="form-control form-control-sm setting-dm-phone" value="" placeholder="전화번호" inputmode="tel" autocomplete="tel">
      ${REMOVE}`,
  };
}

/** 종류를 고르는 단추는 이름이 같으면 한 묶음이 되므로, 새 줄마다 번호를 올려 다른 이름을 준다. */
function separateRow(): NewRow {
  sepSeq += 1;
  const group = `sep-kind-new-${sepSeq}`;
  return {
    className: `${LINE} separate-installer-row`,
    content: html`<input type="text" class="form-control form-control-sm setting-input setting-sep-name" data-key="separate_installers" value="" placeholder="이름 (예: 행거 외주팀)" aria-label="별도 시공 이름">
      <fieldset class="sep-kind-choice">
        <legend class="visually-hidden">종류</legend>
        <label class="sep-kind" data-kind="partner"><input type="radio" name="${group}" value="partner">협력사 지방 시공</label>
        <label class="sep-kind" data-kind="outsource"><input type="radio" name="${group}" value="outsource" checked>외주 시공</label>
      </fieldset>
      ${REMOVE}`,
  };
}

function textRow(key: string): NewRow {
  return {
    className: LINE,
    content: html`<input type="text" class="form-control form-control-sm setting-input" data-key="${key}" value="" placeholder="${PLACEHOLDERS[key] ?? '추가 주소'}">
      ${REMOVE}`,
  };
}

const ROWS: Record<string, () => NewRow> = {
  construction_workers: workerRow,
  measurement_manager: measurementRow,
  drawing_manager: drawingRow,
  separate_installers: separateRow,
};

function bindRemove(row: HTMLElement): void {
  row.querySelector('.btn-remove-setting')?.addEventListener('click', () => row.remove());
}

function addRow(list: HTMLElement, key: string): void {
  const { className, content } = ROWS[key]?.() ?? textRow(key);
  const row = document.createElement('li');
  row.className = className;
  setHtml(row, content);
  list.append(row);
  bindRemove(row);
  if (key === 'construction_workers') initWorkerCalendar(row);
}

/** 이미 있는 줄과 추가 단추를 켠다. */
export function startRows(screen: HTMLElement): void {
  sepSeq = 0;
  screen.querySelectorAll<HTMLElement>('.btn-add-setting').forEach((button) => {
    const key = button.dataset.key ?? '';
    const list = document.getElementById(`list-${key}`);
    if (list) button.addEventListener('click', () => addRow(list, key));
  });
  screen.querySelectorAll('li').forEach(bindRemove);
  screen.querySelectorAll<HTMLElement>('#list-construction_workers > li').forEach(initWorkerCalendar);
}
