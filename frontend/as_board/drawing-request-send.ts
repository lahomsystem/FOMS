/** 도면팀 부탁을 저장하고, 고른 사진 · 동영상을 그 AS 기록에 붙인다. */
import { uploader, type UploadRequest, type UploadResult } from './outside';
import { showScreenToast } from './screen-toast';

/** 'AS도면' 칸에 적을 상태 글. */
export interface DrawingState {
  title?: string;
  words?: unknown[];
}

interface Answer {
  success?: boolean;
  code?: string;
  error?: string;
  data?: { state?: DrawingState; request_log_id?: number | string };
}

type Upload = (request: Omit<UploadRequest, 'asKind'>) => Promise<UploadResult>;

/** 보내는 데 쓰는 창의 자리들. */
export interface Sending {
  button: HTMLButtonElement;
  orderId: string;
  memo: HTMLTextAreaElement;
  send: HTMLButtonElement;
  status: HTMLElement;
}

/** 보내는 동안 창 쪽에 맡기는 일. */
export interface SendWindow {
  files(): File[];
  setBusy(busy: boolean): void;
  /** 창을 닫는다. `keepDraft` 가 거짓이면 적던 것을 남기지 않는다. */
  close(keepDraft?: boolean): void;
  forget(orderId: string): void;
}

/** 알림 띠에 띄운다. 칸이 좁아 칸 안에는 글을 두지 않는다. */
export function feedback(text: string, isError: boolean): void {
  if (!showScreenToast(text, isError)) window.alert(text);
}

/** 템플릿의 상태 링크와 같은 모양으로 만든다. */
function stateLink(orderId: string, state: DrawingState): HTMLAnchorElement {
  const link = document.createElement('a');
  link.className = 'd-block small lh-sm';
  link.href = '/edit/' + encodeURIComponent(orderId);
  link.title = state.title || '';
  (state.words || []).forEach((word, i) => {
    if (i) link.appendChild(document.createTextNode(' '));
    const span = document.createElement('span');
    span.className = 'text-nowrap';
    span.textContent = String(word);
    link.appendChild(span);
  });
  return link;
}

/** 부탁 단추를 지금 상태 글로 바꾼다. 상태를 모르면 단추만 없앤다. */
function settle(button: HTMLButtonElement, orderId: string, state?: DrawingState): void {
  if (state && Array.isArray(state.words) && state.words.length) button.replaceWith(stateLink(orderId, state));
  else button.remove();
}

async function post(orderId: string, memo: string): Promise<Answer> {
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/drawing/as/request', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ memo }),
    });
    let data: Answer | null = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    return data || {};
  } catch {
    return { success: false, error: '인터넷 연결을 확인해 주세요.' };
  }
}

/** 파일을 올리고 못 올린 개수를 돌려준다. */
async function upload({ orderId, status }: Sending, files: File[], logId?: number | string): Promise<number> {
  if (!files.length) return 0;
  const send = uploader() as Upload | null;
  if (!logId || !send) return files.length;
  const label = '부탁은 저장했어요. 사진 · 동영상 올리는 중… ';
  status.hidden = false;
  status.textContent = label + '(0/' + files.length + ')';
  try {
    const result = await send({
      orderId,
      files,
      folder: 'orders/' + orderId + '/attachments',
      category: 'as',
      asLogId: logId,
      sortOrders: files.map((_file, i) => i),
      useDirectUpload: true,
      onUploadProgress: (info) => {
        status.textContent = label + '(' + Math.round(info.done) + '/' + info.total + ')';
      },
    });
    return result && typeof result.ok === 'number' ? Math.max(0, result.total - result.ok) : files.length;
  } catch {
    return files.length;
  }
}

function refused(sending: Sending, pop: SendWindow, data: Answer): void {
  pop.setBusy(false);
  if (data.code === 'AS_DRAWING_OPEN') {
    // 다른 사람이 먼저 부탁했거나 도면팀이 시작했다. 칸 글자를 지금 상태로 맞춘다.
    pop.close();
    settle(sending.button, sending.orderId, data.data && data.data.state);
  } else {
    sending.send.disabled = false;
  }
  feedback(data.error || '부탁하지 못했어요. 잠시 뒤 다시 해 주세요.', true);
}

function announce(failed: number, count: number): void {
  if (failed) {
    feedback('부탁은 했어요. 사진 · 동영상 ' + failed + '개를 못 올렸어요. AS 기록의 클립 단추로 다시 올려 주세요.', true);
    return;
  }
  feedback(count ? '도면팀에 부탁했어요. 사진 · 동영상 ' + count + '개도 함께 보냈어요.'
    : '도면팀에 부탁했어요. 도면 담당 폰에 알림이 가요.', false);
}

export async function sendRequest(sending: Sending, pop: SendWindow): Promise<void> {
  const files = pop.files();
  pop.setBusy(true);
  sending.send.disabled = true;
  const data = await post(sending.orderId, sending.memo.value.trim());
  if (!data.success) {
    refused(sending, pop, data);
    return;
  }
  const failed = await upload(sending, files, data.data && data.data.request_log_id);
  pop.setBusy(false);
  pop.forget(sending.orderId);
  pop.close(false);
  settle(sending.button, sending.orderId, data.data && data.data.state);
  announce(failed, files.length);
}
