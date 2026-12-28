/** 폰 시공 화면의 [재시공 접수] 창. 화면을 갈아 끼워도 살아 있게 문서에서 듣는다. */

import { prepPhotoInput } from '../../shell/bridges/photos';
import { addPhotos, removePhoto } from './photos';
import { closeSheet, openSheet, refresh, submit } from './sheet';
import { sheet, showMessage, state } from './state';

type SharedWindow = Window & { __FOMS_REMAKE_REPORT_BOUND?: boolean };

const ACTS: Record<string, (button: Element) => void> = {
  close: closeSheet,
  'photo-remove': (button) => {
    removePhoto(button);
    state.key = '';
  },
  submit: () => { void submit(); },
};

/** 창 안의 단추. 위에서부터 맞는 것 하나만 한다. */
const BUTTONS: [selector: string, act: (found: HTMLElement) => void][] = [
  ['[data-remake-file]', (input) => { prepPhotoInput(input as HTMLInputElement); }],
  ['[data-remake-reason]', (button) => {
    state.reason = button.getAttribute('data-remake-reason') ?? '';
    state.key = '';
    showMessage('');
    refresh();
  }],
  ['[data-remake-rest]', (button) => {
    state.rest = button.getAttribute('data-remake-rest') === '1';
    state.key = '';
    refresh();
  }],
  ['[data-remake-act]', (button) => { ACTS[button.getAttribute('data-remake-act') ?? '']?.(button); }],
];

function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const opener = target.closest<HTMLElement>('[data-remake-open]');
  if (opener) {
    event.preventDefault();
    void openSheet(opener.getAttribute('data-remake-open'), opener);
    return;
  }
  const dim = sheet();
  if (!dim || dim.hidden) return;
  if (target === dim) {
    closeSheet();
    return;
  }
  for (const [selector, act] of BUTTONS) {
    const found = target.closest<HTMLElement>(selector);
    if (found) {
      act(found);
      return;
    }
  }
}

function onChange(event: Event): void {
  const target = event.target as Element;
  if (target.matches('[data-remake-file]')) {
    addPhotos(target as HTMLInputElement);
    state.key = '';
  } else if (target.matches('[data-remake-item]')) {
    state.key = '';
    showMessage('');
    refresh();
  }
}

const shared = window as SharedWindow;
if (!shared.__FOMS_REMAKE_REPORT_BOUND) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__FOMS_REMAKE_REPORT_BOUND = true;
  document.addEventListener('click', onClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('change', onChange); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('input', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    if ((event.target as Element).matches('[data-remake-note]')) state.key = '';
  });
  document.addEventListener('keydown', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    if (event.key === 'Escape') closeSheet();
  });
}
