/** 현장 상세의 AS 처리 완료 칸. 처리한 내용과 사진을 올리고, 그날 안에는 고치거나 취소한다. */
import { ask } from '../../shell/hub';
import { firstTime } from '../lib/kept';
import { bindDialogKeys, closeDialog, openDialog } from './as-dialog';
import { detailOf, refresh, showMsg, textBoxOf } from './as-form';
import { addChosen, removePhoto } from './as-photos';
import { cancelDone, sendForm, takeLeftMessage } from './as-send';

function openEdit(detail: HTMLElement): void {
  const edit = detail.querySelector<HTMLElement>('[data-asdone-edit]');
  if (!edit) return;
  const view = detail.querySelector<HTMLElement>('[data-asdone-view]');
  if (view) view.hidden = true;
  edit.hidden = false;
  const save = detail.querySelector<HTMLElement>('[data-asdone-act="save"]');
  if (save) save.hidden = false;
  const form = edit.querySelector('[data-asdone-form]');
  if (!form) return;
  refresh(form);
  textBoxOf(form)?.focus();
}

function goToDoneTab(detail: HTMLElement, link: HTMLElement): void {
  const tab = detail.querySelector<HTMLElement>('[data-fld-tab-key="done"]');
  if (!tab) {
    window.location.assign(link.getAttribute('href') ?? '');
    return;
  }
  tab.click();
  detail.querySelector<HTMLElement>('[data-asdone-form="new"] [data-asdone-text]')?.focus();
}

function send(detail: HTMLElement, kind: 'edit' | 'new'): void {
  const form = detail.querySelector(`[data-asdone-form="${kind}"]`);
  if (form) void sendForm(detail, form, kind === 'edit');
}

type Act = (detail: HTMLElement, button: HTMLButtonElement, event: Event) => void;

const ACTS = new Map<string | null, Act>([
  ['go', (detail, link, event) => {
    event.preventDefault();
    goToDoneTab(detail, link);
  }],
  ['photo-remove', (_detail, button) => removePhoto(button)],
  ['edit', openEdit],
  ['cancel-ask', openDialog],
  ['keep', (_detail, button) => closeDialog(button.closest<HTMLElement>('[data-asdone-dialog]'))],
  ['cancel-do', (detail, button) => {
    button.disabled = true;
    void cancelDone(detail);
  }],
  ['submit', (detail) => send(detail, 'new')],
  ['save', (detail) => send(detail, 'edit')],
]);

/** 준비하는 스크립트가 없으면 카메라만 열리게 하는 표시라도 떼어 갤러리를 고를 수 있게 한다. */
function prepPhotos(input: HTMLInputElement): void {
  const prep = ask<(box: HTMLInputElement) => void>('fomsPrepAsPhotoInput');
  if (prep) prep(input);
  else input.removeAttribute('capture');
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const input = target.closest<HTMLInputElement>('[data-asdone-file]');
  if (input) {
    prepPhotos(input);
    return;
  }
  if (target.matches('[data-asdone-dialog]')) {
    closeDialog(target as HTMLElement);
    return;
  }
  const button = target.closest<HTMLButtonElement>('[data-asdone-act]');
  const detail = button && detailOf(button);
  if (detail) ACTS.get(button.getAttribute('data-asdone-act'))?.(detail, button, event);
}

/** 적힌 글에 단추를 맞추고, 앞 화면이 남긴 말을 보인다. 문서를 새로 열었을 때 한 번만 한다. */
function prepare(root: HTMLElement): void {
  for (const form of root.querySelectorAll('[data-asdone-form]')) refresh(form);
  const note = takeLeftMessage();
  const detail = root.querySelector('[data-fld-detail]');
  if (detail && note) showMsg(detail, note);
}

export function bindAsDone(root: HTMLElement): void {
  root.addEventListener('click', onClick);
  root.addEventListener('change', (event) => {
    const input = event.target as HTMLInputElement;
    if (input.matches('[data-asdone-file]')) addChosen(input);
  });
  root.addEventListener('input', (event) => {
    const form = (event.target as Element).matches('[data-asdone-text]') && (event.target as Element).closest('[data-asdone-form]');
    if (form) refresh(form);
  });
  bindDialogKeys(root);
  if (firstTime('constructionHomeAsDoneReady')) prepare(root);
}
