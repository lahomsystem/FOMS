/**
 * AS 접수를 보낸다. 파일이 없으면 서버가 접수하면서 바로 AS방에 알린다.
 * 파일이 있으면 알리는 것을 미루고 접수한 뒤, 파일을 하나씩 올리고 마지막에 AS방으로 보낸다.
 * AS방에 보내지 못해도 접수는 남으므로 다시 보내는 단추를 내놓는다.
 */
import { shrinkFile } from '../upload/shrink';
import { call, postJson } from './as-receive-call';
import { pickedPhotoIds, say } from './as-receive-form';
import type { AsWindow, Mode } from './as-receive-form';

/** 접수하고 받은 답. */
interface Received { reception_log_id: string; push_sent?: boolean; push_note?: string; photo_error?: string }

/** AS방에 보낸 결과와 화면에 보일 글. */
interface Told { ok: boolean; note?: string }

const MAX_BYTES = 50 * 1024 * 1024;

/** 같은 접수가 두 번 들어가지 않게 서버가 알아보는 열쇠. */
function key(): string {
  return `pp-as-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

async function uploadOne(url: string, receptionId: string, file: File, index: number): Promise<void> {
  const small = await shrinkFile(file);
  const body = new FormData();
  body.append('file', small, small.name || file.name);
  body.append('as_log_id', receptionId);
  body.append('sort_order', String(index));
  await call(url, { method: 'POST', body });
}

/** 하나가 실패해도 나머지는 마저 올리고, 못 올린 파일과 까닭을 돌려준다. */
async function uploadAll(as: AsWindow, receptionId: string, files: readonly File[]): Promise<string[]> {
  const failed: string[] = [];
  for (const [index, file] of files.entries()) {
    say(as, `파일 올리는 중 ${index + 1} / ${files.length} …`);
    try {
      await uploadOne(`${as.base}/files`, receptionId, file, index);
    } catch (error) {
      const why = file.size > MAX_BYTES ? '50MB 를 넘습니다' : (error as Error).message;
      failed.push(`${file.name || '파일'} — ${why}`);
    }
  }
  return failed;
}

async function push(as: AsWindow, changeNote: string): Promise<Told> {
  say(as, 'AS방으로 보내는 중…');
  try {
    const { push_note: note } = await postJson<{ push_note?: string }>(`${as.base}/push`, { change_note: changeNote });
    return { ok: true, note };
  } catch (error) {
    return { ok: false, note: (error as Error).message };
  }
}

/** 모두 잘 끝났으면 글을 읽을 틈을 주고 화면을 새로 읽는다. 하나라도 어긋났으면 창에 남겨 둔다. */
function finish(as: AsWindow, told: Told, failed: readonly string[]): void {
  as.done = true;
  const lines = failed.length ? [`못 올린 파일: ${failed.join(', ')}`] : [];
  say(as, [...lines, told.note || ''].join('\n'), !told.ok || failed.length > 0);
  as.retry.hidden = told.ok;
  as.submit.disabled = true;
  if (told.ok && !failed.length) window.setTimeout(() => { window.location.reload(); }, 900);
}

/** 꼭 적어야 하는데 비어 있는 칸과 그때 보일 글. */
function missing(as: AsWindow, mode: Mode): [HTMLElement, string] | null {
  if (!as.content.value.trim()) return [as.content, 'AS 내용을 적어 주세요.'];
  if (mode === 'edit' && !as.note.value.trim()) return [as.note, '바뀐 내용을 한 줄 적어 주세요.'];
  return null;
}

function bodyOf(as: AsWindow, mode: Mode, hasFiles: boolean): FormData {
  const body = new FormData();
  body.append('content', as.content.value.trim());
  body.append('idempotency_key', key());
  if (mode === 'edit') body.append('change_note', as.note.value.trim());
  if (mode === 'reintake' && as.recurrence.checked) body.append('recurrence', '1');
  pickedPhotoIds(as.modal).forEach((id) => { body.append('construction_photo_ids', id); });
  if (hasFiles) body.append('defer_push', '1');
  return body;
}

async function receive(as: AsWindow, mode: Mode): Promise<void> {
  const files = as.attachments?.getFiles() ?? [];
  const changeNote = as.note.value.trim();
  const url = as.base + (mode === 'edit' ? '/edit' : '');
  const received = await call<Received>(url, { method: 'POST', body: bodyOf(as, mode, files.length > 0) });
  as.retryNote = changeNote;
  if (files.length) {
    const failed = await uploadAll(as, received.reception_log_id, files);
    finish(as, await push(as, changeNote), failed);
  } else {
    finish(as, { ok: received.push_sent === true, note: received.push_note }, received.photo_error ? [received.photo_error] : []);
  }
}

export async function submit(as: AsWindow): Promise<void> {
  if (as.busy || !as.view) return;
  const { mode } = as.view;
  const empty = missing(as, mode);
  if (empty) {
    const [box, text] = empty;
    say(as, text, true);
    box.focus();
    return;
  }
  as.busy = true;
  as.submit.disabled = true;
  say(as, mode === 'edit' ? '고친 내용을 저장하는 중…' : '접수하는 중…');
  try {
    await receive(as, mode);
  } catch (error) {
    say(as, (error as Error).message, true);
    as.submit.disabled = false;
  } finally {
    as.busy = false;
  }
}

export async function retry(as: AsWindow): Promise<void> {
  if (as.busy) return;
  as.busy = true;
  as.retry.disabled = true;
  const told = await push(as, as.retryNote);
  as.busy = false;
  as.retry.disabled = false;
  finish(as, told, []);
}
