/** 도면방으로 보내기. */
import type { Answer, Reply } from './answer';
import { ORDER_ID } from './config';
import { closeDialog, openDialog } from './dialog';
import { els } from './els';
import { canSave } from './load';
import { jsonFetch, serverErrorText } from './server';
import { failureText, toast } from './toast';

/** 미리 보기와 보내기의 답. */
interface RoomAnswer extends Answer {
  files_count?: number;
  /** 담당자 개인방에도 보냈는지. */
  manager_room_sent?: boolean;
}
type RoomReply = Reply<RoomAnswer>;

/** 몇 장이 나갈지 서버에 묻는다. 서버는 진짜로 보낼 때와 같은 방법으로 고른다. */
function fetchRoomPushPreview(): Promise<RoomReply> {
  return jsonFetch('/api/channel/push-preview?order_id=' + ORDER_ID + '&push_kind=drawing_room',
    { headers: { 'Accept': 'application/json' } });
}

/** 도면방으로 한 번 보낸다. `changeNote` 가 있으면 다시 보내는 것이다. */
function sendRoomPush(changeNote: string | null, allowWithoutManager: boolean): Promise<RoomReply> {
  const payload: { order_id: number; push_kind: string; change_note?: string; allow_without_manager_room?: boolean } = { order_id: ORDER_ID, push_kind: 'drawing_room' };
  if (changeNote) { payload.change_note = changeNote; }
  if (allowWithoutManager) { payload.allow_without_manager_room = true; }
  return jsonFetch('/api/channel/push-manual', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
}

const CHANGE_NOTE_MAX = 500; // 서버가 받는 길이와 같다

/** 다시 보낼 때 무엇이 바뀌었는지 묻는 창. 취소하거나 Esc 를 누르면 null 이다. */
function askChangeNote(): Promise<string | null> {
  return new Promise(function (resolve) {
    const dlg = document.getElementById('dws-note-dialog') as HTMLDialogElement | null;
    const area = document.getElementById('dws-note-input') as HTMLTextAreaElement | null;
    const count = document.getElementById('dws-note-count');
    const err = document.getElementById('dws-note-error');
    const okBtn = document.getElementById('dws-note-send');
    const cancelBtn = document.getElementById('dws-note-cancel');
    if (!dlg || !area || !count || !err || !okBtn || !cancelBtn) { resolve(null); return; }
    let done = false;
    area.maxLength = CHANGE_NOTE_MAX;
    area.value = '';
    err.hidden = true;
    const updateCount = function () { count.textContent = area.value.length + ' / ' + CHANGE_NOTE_MAX; };
    const finish = function (val: string | null) {
      if (done) { return; }
      done = true;
      area.removeEventListener('input', onInput);
      okBtn.removeEventListener('click', onOk);
      cancelBtn.removeEventListener('click', onCancel);
      dlg.removeEventListener('cancel', onCancel);
      closeDialog(dlg);
      resolve(val);
    };
    const onInput = function () { updateCount(); if (area.value.trim()) { err.hidden = true; } };
    const onOk = function () {
      const v = area.value.trim();
      if (!v) { err.hidden = false; area.focus(); return; }   // 빈 채로 누르면 닫지 않고 적으라고 알린다
      finish(v.slice(0, CHANGE_NOTE_MAX));
    };
    const onCancel = function (e: Event) { e.preventDefault(); finish(null); };   // Esc 도 여기로 온다
    area.addEventListener('input', onInput);
    okBtn.addEventListener('click', onOk);
    cancelBtn.addEventListener('click', onCancel);
    dlg.addEventListener('cancel', onCancel);
    updateCount();
    openDialog(dlg);
    area.focus();
  });
}

/** 몇 장이 나갈지 보이고, 보낼지 묻는다. 저장 창에서 이미 골랐으면 `skipConfirm` 으로 묻지 않는다. */
function agreedToPush(pre: RoomReply, btn: HTMLButtonElement, skipConfirm: boolean): boolean {
  const count = pre.data.files_count || 0;
  if (pre.data.success !== true || !count) {
    toast(serverErrorText(pre, '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.'), undefined);
    btn.title = '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.';
    return false;
  }
  return skipConfirm || confirm('현재 전달본 도면 ' + count + '장을 도면방과 담당자 개인방으로 보냅니다. 진행할까요?');
}

/** 보내다가 서버가 되물으면 물어보고 다시 보낸다. 그만두기로 했으면 null 이다. */
function sendAsking(): Promise<RoomReply | null> {
  let allowWithoutManager = false;
  return sendRoomPush(null, false).then(function (r) {
    // 담당자가 비었거나 개인방을 못 찾으면 서버가 보내기 전에 멈춘다.
    if (r.data.success !== true && r.data.error === 'manager_room_unresolved') {
      if (!confirm(String(r.data.message || '') + '\n\n담당자를 먼저 넣으려면 [취소], 도면방에만 보내려면 [확인]을 눌러주세요.')) { return null; }
      allowWithoutManager = true;
      return sendRoomPush(null, true);
    }
    return r;
  }).then(function (r) {
    if (!r) { return null; }
    if (r.data.success !== true && String(r.data.message || '').indexOf('재전송 시 변경 내용') >= 0) {
      return askChangeNote().then(function (note) { return note ? sendRoomPush(note, allowWithoutManager) : null; });
    }
    return r;
  });
}

/** 보낸 결과를 알린다. 담당자 개인방에 못 보냈으면 서버가 준 까닭을 그대로 보인다. */
function tellPushed(r: RoomReply | null): boolean {
  if (!r) { return false; }
  if (r.data.success !== true) { toast(failureText('도면방 PUSH 실패', r), { error: true, retry: pushDrawingRoom }); return false; }
  const sentCount = r.data.files_count || 0;
  if (r.data.manager_room_sent) {
    toast('도면방과 담당자 개인방으로 도면 ' + sentCount + '장을 보냈습니다.', undefined);
  } else if (r.data.message) {
    toast(r.data.message, undefined);
  } else {
    toast('도면방으로 도면 ' + sentCount + '장을 보냈습니다.', undefined);
  }
  return true;
}

/** 전달한 도면을 도면방으로 보낸다. 보냈는지를 돌려준다. */
export function pushDrawingRoom(opts?: { skipConfirm?: boolean }): Promise<boolean> {
  const btn = els.roomPushBtn;
  if (!btn || btn.disabled) { return Promise.resolve(false); }
  btn.disabled = true;
  return fetchRoomPushPreview().then(function (pre) {
    if (!agreedToPush(pre, btn, !!opts && opts.skipConfirm === true)) { return false; }
    return sendAsking().then(tellPushed);
  }).catch(function (err: unknown) {
    console.warn('[dws] drawing room push', err);
    toast(failureText('도면방 PUSH 실패', null), { error: true, retry: pushDrawingRoom });
    return false;
  }).then(function (sent) { btn.disabled = !canSave; return sent; });
}
