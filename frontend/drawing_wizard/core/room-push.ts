// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면방으로 보내기. */
import { ORDER_ID } from './config';
import { els } from './els';
import { canSave } from './load';
import { jsonFetch, serverErrorText } from './server';
import { failureText, toast } from './toast';

/** 나갈 도면 장수를 서버에 물어본다(미리보기 = 실제 전송과 같은 선택자). */
function fetchRoomPushPreview() {
  return jsonFetch('/api/channel/push-preview?order_id=' + ORDER_ID + '&push_kind=drawing_room',
    { headers: { 'Accept': 'application/json' } });
}

/** 도면방 PUSH 1회 전송. changeNote 가 있으면 재전송으로 보낸다. */
function sendRoomPush(changeNote, allowWithoutManager) {
  const payload = { order_id: ORDER_ID, push_kind: 'drawing_room' };
  if (changeNote) { payload.change_note = changeNote; }
  if (allowWithoutManager) { payload.allow_without_manager_room = true; }
  return jsonFetch('/api/channel/push-manual', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
}

/* ---- 재전송 변경 내용 입력 모달 (window.prompt 대체) ---- */
const CHANGE_NOTE_MAX = 500; // 서버 _MAX_CHANGE_NOTE_LEN(channel_integration.py)과 같은 값

/** 변경 내용 모달을 열고, 보내기 → 입력 문자열 / 취소·Esc → null 로 끝나는 Promise 를 돌려준다. */
function askChangeNote() {
  return new Promise(function (resolve) {
    const dlg = document.getElementById('dws-note-dialog');
    const area = document.getElementById('dws-note-input');
    const count = document.getElementById('dws-note-count');
    const err = document.getElementById('dws-note-error');
    const okBtn = document.getElementById('dws-note-send');
    const cancelBtn = document.getElementById('dws-note-cancel');
    if (!dlg || !area || !count || !err || !okBtn || !cancelBtn) { resolve(null); return; }
    let done = false;
    area.maxLength = CHANGE_NOTE_MAX;
    area.value = '';
    err.hidden = true;
    function updateCount() { count.textContent = area.value.length + ' / ' + CHANGE_NOTE_MAX; }
    function finish(val) {
      if (done) { return; }
      done = true;
      area.removeEventListener('input', onInput);
      okBtn.removeEventListener('click', onOk);
      cancelBtn.removeEventListener('click', onCancel);
      dlg.removeEventListener('cancel', onCancel);
      if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
      resolve(val);
    }
    function onInput() { updateCount(); if (area.value.trim()) { err.hidden = true; } }
    function onOk() {
      const v = area.value.trim();
      if (!v) { err.hidden = false; area.focus(); return; }   // 빈 입력은 조용히 취소하지 않고 안내한다
      finish(v.slice(0, CHANGE_NOTE_MAX));
    }
    function onCancel(e) { if (e && e.preventDefault) { e.preventDefault(); } finish(null); }   // Esc(cancel 이벤트) 포함
    area.addEventListener('input', onInput);
    okBtn.addEventListener('click', onOk);
    cancelBtn.addEventListener('click', onCancel);
    dlg.addEventListener('cancel', onCancel);
    updateCount();
    if (dlg.showModal) { try { dlg.showModal(); } catch (_) { dlg.setAttribute('open', ''); } } else { dlg.setAttribute('open', ''); }
    area.focus();
  });
}

/** 앱바 [도면방 PUSH] 클릭 — 사전 점검 → 확인 → 전송(재전송이면 변경 내용 1회 회수).
    opts.skipConfirm = 저장 창(save-send.js)에서 이미 골랐다 — 첫 확인만 건너뛴다. 돌려주는 값 = 보냈는지. */
export function pushDrawingRoom(opts) {
  const btn = els.roomPushBtn;
  if (!btn || btn.disabled) { return Promise.resolve(false); }
  btn.disabled = true;
  return fetchRoomPushPreview().then(function (pre) {
    const count = (pre.data && pre.data.files_count) || 0;
    if (!pre.data || pre.data.success !== true || !count) {
      toast(serverErrorText(pre, '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.'));
      btn.title = '전달된 도면이 없습니다. 도면을 먼저 전달해주세요.';
      return;   // finally 에서 다시 열린다
    }
    if (!(opts && opts.skipConfirm === true) &&
        !confirm('현재 전달본 도면 ' + count + '장을 도면방과 담당자 개인방으로 보냅니다. 진행할까요?')) { return; }
    let allowWithoutManager = false;
    return sendRoomPush(null).then(function (r) {
      // 담당자 개인방을 못 찾으면(담당자 비었음·계정 없는 이름) 서버가 보내기 전에 멈춘다.
      if (r.data && r.data.success !== true && r.data.error === 'manager_room_unresolved') {
        if (!confirm(String(r.data.message || '') + '\n\n담당자를 먼저 넣으려면 [취소], 도면방에만 보내려면 [확인]을 눌러주세요.')) { return null; }
        allowWithoutManager = true;
        return sendRoomPush(null, true);
      }
      return r;
    }).then(function (r) {
      if (!r) { return null; }
      const msg = String((r.data && r.data.message) || '');
      if (r.data && r.data.success !== true && msg.indexOf('재전송 시 변경 내용') >= 0) {
        return askChangeNote().then(function (note) {
          if (!note) { return null; }
          return sendRoomPush(note, allowWithoutManager);
        });
      }
      return r;
    }).then(function (r) {
      if (!r) { return; }
      if (!r.data || r.data.success !== true) { toast(failureText('도면방 PUSH 실패', r), { error: true, retry: pushDrawingRoom }); return; }
      // 담당자 개인방까지 나갔는지는 서버가 말한다. 못 보냈으면 그 사유를 그대로 띄운다.
      const sentCount = r.data.files_count || 0;
      if (r.data.manager_room_sent) {
        toast('도면방과 담당자 개인방으로 도면 ' + sentCount + '장을 보냈습니다.');
      } else if (r.data.message) {
        toast(r.data.message);
      } else {
        toast('도면방으로 도면 ' + sentCount + '장을 보냈습니다.');
      }
      return true;
    });
  }).catch(function (err) {
    console.warn('[dws] drawing room push', err);
    toast(failureText('도면방 PUSH 실패', null), { error: true, retry: pushDrawingRoom });
  }).then(function (sent) { btn.disabled = !canSave; return sent === true; });
}
