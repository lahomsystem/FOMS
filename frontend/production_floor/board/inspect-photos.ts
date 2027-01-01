/** 검수 사진. 카드의 사진 줄, 올리기 창, [검수 완료] 창 안의 사진 칸, 관리자가 사진 지우는 창을 잇는다. */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { type InspectPhotos, type Pending, modal } from '../lib/links';
import { inspectUpload } from './inspect-upload';
import type { Draft } from './inspect-upload-draft';
import { isMade, paint, readPhotos, storePhotos } from './inspect-photos-card';
import { asked, closeDelete, deleteBox, openPhotos, removePhoto } from './inspect-photos-delete';
import { beginDraft, confirmBox, draft, drawDraft, dropDraft, hasUnsaved, mayClose, openViewer, photoViewer, upBox } from './inspect-photos-draft';
import { closeUpload, lock, openUpload, saveUpload } from './inspect-photos-window';
import { setStatus } from './parts-answer';

const WRITTEN = 'foms:prod-parts-written';
const HITS = '[data-pp-insp-see], [data-pp-insp-add], [data-pp-insp-dsee], [data-pp-insp-rm]';
const FIELDS = 'button:not([disabled]), input:not([disabled])';

const isInspectDone = (action: string | undefined): boolean => action === 'done' || action === 'check';

function takesPhotos(card: Element): boolean {
  const data = readPhotos(card);
  return !!data?.can_add && !isMade(card, data) && attr(card, 'data-state') !== 'none';
}

/** 확인 창이 열릴 때마다 불린다. 검수를 끝내는 창이면 그 안에 사진 칸을 연다. */
const offerPhotos: InspectPhotos['offer'] = (pending, action, card) => {
  dropDraft();
  const box = confirmBox?.querySelector<HTMLElement>('[data-pp-insw]');
  if (!box || !card || !takesPhotos(card) || pending.run !== '검수 완료' || !isInspectDone(action)) return;
  confirmBox?.classList.add('is-insp');
  modal()?.setText('[data-pp-modal-title]', '검수를 완료할까요?');
  beginDraft(card, box, { fin: true, pending });
};

/** 사진을 다 올린 뒤에 실행 단추를 다시 누른다. 하나라도 못 올리면 검수 완료를 하지 않는다. */
async function sendThenRun(run: HTMLElement, now: Draft, pending: Pending): Promise<void> {
  const dialog = modal();
  now.busy = true;
  pending.busy = true;
  dialog?.setText('[data-pp-modal-err]', '');
  lock(now.box, true);
  dialog?.busy(true, pending.run);
  const failed = await inspectUpload().flush(now, storePhotos).then(() => null, (error: Error) => error);
  now.busy = false;
  pending.busy = false;
  dialog?.busy(false, pending.run);
  lock(now.box, false);
  if (draft === now) drawDraft();
  if (failed) dialog?.error(failed.message);
  else run.click();
}

/** 올릴 사진이 있을 때만 확인 창의 실행을 먼저 가로챈다. 없으면 그대로 검수 완료다. */
function onRun(event: MouseEvent): void {
  const run = (event.target as Element).closest<HTMLElement>('[data-pp-modal-run]');
  const pending = draft?.pending;
  if (!run || !draft || !pending || !inspectUpload().dirty(draft)) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if (!draft.busy && !pending.busy && !pending.locked) void sendThenRun(run, draft, pending);
}

/** 사진을 고른 채 확인 창의 바깥이나 [닫기]를 누르면 먼저 묻는다. */
function onLeave(event: MouseEvent): void {
  const target = event.target as Element;
  if (target === confirmBox || target.closest('[data-pp-modal-close]')) askFirst(event);
}

function askFirst(event: Event): void {
  if (!draft?.fin || mayClose()) return;
  event.preventDefault();
  event.stopImmediatePropagation();
}

function closeIfMay(): void {
  if (mayClose()) closeUpload();
}

function takeOut(now: Draft, index: number): void {
  const [out] = now.items.splice(index, 1);
  if (out?.fresh) URL.revokeObjectURL(out.url);
  else if (out) now.removed.push(out);
  drawDraft();
}

function pressOnCard(hit: HTMLElement): boolean {
  const card = hit.closest<HTMLElement>('[data-pp-card]');
  if (!card) return false;
  if (hit.hasAttribute('data-pp-insp-see')) openPhotos(card, Number(attr(hit, 'data-pp-insp-see')), hit);
  else if (hit.hasAttribute('data-pp-insp-add')) openUpload(card);
  else return false;
  return true;
}

function pressInDraft(hit: HTMLElement): boolean {
  if (!draft || draft.busy) return false;
  if (hit.hasAttribute('data-pp-insp-dsee')) openViewer(draft.card, draft.items, Number(attr(hit, 'data-pp-insp-dsee')), hit);
  else if (hit.hasAttribute('data-pp-insp-rm')) takeOut(draft, Number(attr(hit, 'data-pp-insp-rm')));
  else return false;
  return true;
}

/** 창의 바깥이나 [닫기]를 누르면 `close`, `goes` 단추를 누르면 `go` 를 한다. */
function pressInWindow(box: Element, target: Element, close: () => void, goes: string, go: () => unknown): void {
  if (target === box || target.closest('[data-pp-insp-close]')) close();
  else if (target.closest(goes)) go();
}

function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const hit = target.closest<HTMLElement>(HITS);
  if (hit && (pressOnCard(hit) || pressInDraft(hit))) return;
  if (upBox?.contains(target)) pressInWindow(upBox, target, closeIfMay, '[data-pp-insp-save]', saveUpload);
  else if (deleteBox?.contains(target)) pressInWindow(deleteBox, target, closeDelete, '[data-pp-insp-delok]', removePhoto);
}

function onChoose(event: Event): void {
  const input = event.target as HTMLInputElement;
  if (!draft || draft.busy || !input.hasAttribute('data-pp-insp-file')) return;
  for (const file of input.files ?? []) draft.items.push({ file, url: URL.createObjectURL(file), fresh: true });
  // 칸을 계속 쓰므로 비워야 같은 사진을 다시 고를 수 있다.
  input.value = '';
  drawDraft();
}

/** 카드를 저장하는 부품이 알림을 띄운 바로 뒤에 검수에 맞는 글로 바꾼다. */
function onWritten(event: Event): void {
  const { detail } = event as CustomEvent<{ action?: string } | null>;
  if (!draft?.fin || !isInspectDone(detail?.action)) return;
  window.setTimeout(() => {
    const text = root.querySelector('[data-foms-home-status]')?.textContent ?? '';
    if (text.startsWith('검수 완료했어요')) setStatus(text.replace('검수 완료했어요', '검수를 완료했습니다'), false);
  }, 0);
}

/** 자판을 받을 창. 크게 보기는 제 자판을 스스로 받고, 확인 창은 그 창을 맡은 부품이 받는다. */
function topWindow(): HTMLElement | null {
  if (asked) return deleteBox;
  return photoViewer()?.box() || !draft || draft.fin ? null : upBox;
}

/** Tab 이 열린 창 밖으로 나가지 않게 한다. */
function keepInside(event: KeyboardEvent, box: Element): void {
  const fields = Array.from(box.querySelectorAll<HTMLElement>(FIELDS));
  const first = fields[0];
  const last = fields[fields.length - 1];
  const [edge, next] = event.shiftKey ? [first, last] : [last, first];
  const now = document.activeElement;
  if (!next || (now !== edge && box.contains(now))) return;
  event.preventDefault();
  next.focus();
}

function onKey(event: KeyboardEvent): void {
  const box = topWindow();
  if (!box) {
    if (event.key === 'Escape' && !photoViewer()?.box()) askFirst(event);
    return;
  }
  if (event.key === 'Tab') keepInside(event, box);
  if (event.key !== 'Escape') return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if (asked) closeDelete();
  else closeIfMay();
}

/** 확인 창이 제작 완료를 묻는 창으로 바뀌거나 닫히면 사진 칸을 비운다. */
function watchConfirm(): void {
  const dialog = modal();
  if (!confirmBox || !dialog) return;
  const { complete, close } = dialog;
  confirmBox.addEventListener('click', onRun, true);
  confirmBox.addEventListener('click', onLeave, true);
  dialog.complete = (...values) => {
    dropDraft();
    complete(...values);
  };
  dialog.close = () => {
    dropDraft();
    close();
  };
}

/** 확인 창을 맡은 부품보다 나중에 시작한다. */
export function startInspectPhotos(): void {
  root.addEventListener('click', onClick);
  root.addEventListener('change', onChoose);
  watchConfirm();
  document.addEventListener('keydown', onKey, true);
  document.addEventListener(WRITTEN, onWritten);
  const host = window as { fomsUnsaved?: Record<string, () => boolean> };
  (host.fomsUnsaved ??= {}).photos = hasUnsaved;
  offer<InspectPhotos>('FomsInspectPhotos', { offer: offerPhotos, paint });
  const watch = new MutationObserver(paint);
  watch.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-state', 'data-pp-block', 'data-pp-insp'] });
  paint();
  stopWhenRemoved(root, [
    () => document.removeEventListener('keydown', onKey, true),
    () => document.removeEventListener(WRITTEN, onWritten),
    () => watch.disconnect(),
  ]);
}
