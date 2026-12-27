/** 불량 알리기 창을 여닫고, 창 안에서 누른 것을 나눠 준다. 작업 시트와 첫 화면의 공정 탭이 함께 쓴다. */

import { stopWhenRemoved } from '../../shell/screen';
import { T } from '../lib/words';
import { attr } from '../lib/dom';
import { submit } from './defect-report-send';
import { chooseReason, clearWindow, forgetPreview, newReport, part, type Report, setPhoto, showError } from './defect-report-window';

const PAGE = '[data-foms-prod-sheet-page]';
const REASON = 'data-foms-defect-report-reason';

/** 화면을 갈아 끼우면 이 묶음이 새로 돈다. 앞 화면에서 알리던 불량을 새 창이 닫을 수 있게 브라우저 창에 둔다. */
const shared = window as Window & { fomsDefectReport?: Report };

function close(): void {
  const current = shared.fomsDefectReport;
  if (!current || current.closed) return;
  const { box, opener } = current;
  current.closed = true;
  forgetPreview(current);
  box.hidden = true;
  box.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('foms-reason-sheet-open');
  if (opener.isConnected) opener.focus();
}

function open(box: HTMLElement, opener: HTMLElement): void {
  const page = opener.closest<HTMLElement>(PAGE);
  if (!page) return;
  close();
  const current = newReport(box, page, opener);
  shared.fomsDefectReport = current;
  clearWindow(current);
  box.hidden = false;
  box.setAttribute('aria-hidden', 'false');
  document.body.classList.add('foms-reason-sheet-open');
  part(current, 'reason')?.focus();
}

function takePhoto(report: Report, input: HTMLInputElement): void {
  const photo = input.files?.[0];
  // 비워 두어야 같은 사진을 다시 골라도 알림이 온다.
  input.value = '';
  if (!photo || report.busy) return;
  if (photo.type && !photo.type.startsWith('image/')) {
    showError(report, T('사진을 다시 찍어 주세요.'));
    return;
  }
  setPhoto(report, photo);
  showError(report, '');
}

/** 창 안의 단추마다 할 일. 보내는 동안에는 [닫기]만 듣는다. */
function press(report: Report, target: Element): void {
  const on = (name: string): boolean => target.closest(`[data-foms-defect-report-${name}]`) !== null;
  if (on('close')) {
    close();
    return;
  }
  if (report.busy) return;
  const chip = target.closest(`[${REASON}]`);
  if (chip) {
    chooseReason(report, attr(chip, REASON));
    showError(report, '');
  } else if (on('pick')) part(report, 'file')?.click();
  else if (on('drop')) {
    setPhoto(report, null);
    showError(report, '');
  } else if (on('send')) void submit(report, close);
}

/** 열린 창에서 일어난 일이면 그 창을 준다. */
function openAt(target: Element): Report | null {
  const current = shared.fomsDefectReport;
  return current && !current.closed && current.box.contains(target) ? current : null;
}

/** 초점이 창 밖으로 나가지 않게 창 안에서만 돈다. */
function moveFocus(box: HTMLElement, step: number): void {
  const stops = Array.from(box.querySelectorAll<HTMLInputElement | HTMLButtonElement>('button, input[type="text"]'))
    .filter((node) => !node.disabled && !node.closest('[hidden]'));
  const now = stops.findIndex((node) => node === document.activeElement);
  stops[(now + step + stops.length) % stops.length]?.focus();
}

/** 뒤에 있는 작업 시트가 화살표나 Esc 를 듣지 않게 창 안의 자판은 밖으로 보내지 않는다. */
function onKey(event: KeyboardEvent): void {
  event.stopPropagation();
  const report = openAt(event.target as Element);
  if (!report || (event.key !== 'Escape' && event.key !== 'Tab')) return;
  event.preventDefault();
  if (event.key === 'Escape') close();
  else moveFocus(report.box, event.shiftKey ? -1 : 1);
}

export function startDefectReport(): void {
  const box = document.querySelector<HTMLElement>('[data-foms-defect-report]');
  if (!box) return;
  const onClick = (event: Event): void => {
    const target = event.target as Element;
    const opener = target.closest<HTMLElement>('[data-foms-defect-open]');
    const report = openAt(target);
    if (opener) {
      event.preventDefault();
      open(box, opener);
    } else if (report) press(report, target);
  };
  const onChange = (event: Event): void => {
    const target = event.target as Element;
    const report = openAt(target);
    if (report && target.matches('[data-foms-defect-report-file]')) takePhoto(report, target as HTMLInputElement);
  };
  box.addEventListener('keydown', onKey);
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  stopWhenRemoved(box, [
    () => document.removeEventListener('click', onClick),
    () => document.removeEventListener('change', onChange),
    () => { if (shared.fomsDefectReport) forgetPreview(shared.fomsDefectReport); },
  ]);
}
