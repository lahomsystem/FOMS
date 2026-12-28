/** 누르면 바로 보내고, 보낸 뒤 화면을 새로 여는 단추와 폼. */
import { commonJobs } from '../upload/photos';
import { post, postJson, setStatus, uploadFiles } from '../upload/send';
import { shrinkForm } from '../upload/shrink';

/** 상태 줄에 글을 적는 함수를 돌려준다. 줄이 없는 화면에서는 아무 일도 하지 않는다. */
export function teller(line: Element | null): (text: string, isError?: boolean) => void {
  return (text, isError = false) => {
    if (!line) return;
    line.textContent = text;
    line.classList.toggle('pp-status--error', isError);
  };
}

/** 같은 요청이 두 번 가도 서버가 한 번만 받아들이게 하는 표. */
const onceKey = (prefix: string): string => `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

/** 보내는 동안 단추를 잠근다. 받아들여지면 화면을 새로 열고, 거절되면 까닭을 적은 뒤 단추를 다시 푼다. */
async function sendThenReload(
  button: HTMLButtonElement, say: (text: string, isError?: boolean) => void, waiting: string, send: () => Promise<unknown>,
): Promise<void> {
  button.disabled = true;
  say(waiting);
  try {
    await send();
    window.location.reload();
  } catch (error) {
    say((error as Error).message, true);
    button.disabled = false;
  }
}

/** 도면을 받았다는 단추와 이대로 만들어 달라는 단추. 무엇을 물을지는 단추에 적혀 있다. */
export function bindApprove(button: HTMLButtonElement): void {
  button.addEventListener('click', () => {
    const question = button.getAttribute('data-pp-approve-confirm') || '이 도면대로 제작을 시작할까요? 누르면 되돌릴 수 없습니다.';
    if (!window.confirm(question)) return;
    void sendThenReload(button, setStatus, '보내는 중…', async () => {
      const done = await postJson<{ push_note?: string } | null>(button.getAttribute('data-pp-approve-url')!, { idempotency_key: onceKey('pp-approve') });
      if (done?.push_note) window.alert(done.push_note); // 발주방에 저절로 보낸 결과
    });
  });
}

/** 폼을 보내려 할 때마다 부른다. 이미 보내는 중이면 부르지 않는다. */
function onSubmit(form: HTMLFormElement, act: (button: HTMLButtonElement) => void): void {
  const button = form.querySelector<HTMLButtonElement>('button[type="submit"]')!;
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    if (!button.disabled) act(button);
  });
}

/** 한 칸만 저장하는 폼. 어느 칸인지는 폼에 적혀 있다. */
export function bindJsonForm(form: HTMLFormElement): void {
  const say = teller(form.querySelector('[data-pp-status]'));
  onSubmit(form, (button) => {
    const key = form.getAttribute('data-pp-json-key')!;
    const value = (form.elements.namedItem(key) as HTMLInputElement | HTMLSelectElement).value.trim();
    if (!value) { say('값을 넣어 주세요.', true); return; }
    void sendThenReload(button, say, '저장하는 중…', () => postJson(form.getAttribute('data-pp-json-url')!, { [key]: value }));
  });
}

/** 주문에 파일을 더 보내는 폼. 하나라도 실패하면 까닭을 보이고 화면을 그대로 둔다. */
export function bindMoreFiles(form: HTMLFormElement): void {
  onSubmit(form, async (button) => {
    button.disabled = true;
    const failed = await uploadFiles(form, form.getAttribute('data-upload-url')!, [], commonJobs());
    if (failed.length) {
      setStatus(failed.join(' / '), true);
      button.disabled = false;
      return;
    }
    window.location.reload();
  });
}

/** 글과 사진을 한 번에 보내는 폼(수정 요청). */
export function bindPostForm(form: HTMLFormElement): void {
  const say = teller(form.querySelector('[data-pp-status]'));
  onSubmit(form, (button) => {
    const text = form.querySelector('textarea');
    if (text && !text.value.trim()) { say('내용을 적어 주세요.', true); return; }
    if (!window.confirm(form.getAttribute('data-pp-confirm') || '보낼까요?')) return;
    void sendThenReload(button, say, '보내는 중…', async () => {
      const body = await shrinkForm(form);
      body.append('idempotency_key', onceKey('pp'));
      const done = await post<{ photo_error?: string } | null>(form.getAttribute('data-pp-post-url')!, { body },
        (reason) => reason || '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
      if (done?.photo_error) window.alert(`접수는 됐지만 사진을 올리지 못했습니다: ${done.photo_error}`);
    });
  });
}
