/** 누르면 바로 보내고, 보낸 뒤 화면을 새로 여는 단추와 폼. */
import { postJson, setStatus } from '../upload/send';

/** 도면을 받았다는 단추와 이대로 만들어 달라는 단추. 무엇을 물을지는 단추에 적혀 있다. */
export function bindApprove(button: HTMLButtonElement): void {
  button.addEventListener('click', async () => {
    const question = button.getAttribute('data-pp-approve-confirm') || '이 도면대로 제작을 시작할까요? 누르면 되돌릴 수 없습니다.';
    if (!window.confirm(question)) return;
    button.disabled = true;
    setStatus('보내는 중…');
    try {
      const key = `pp-approve-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const done = await postJson<{ push_note?: string } | null>(button.getAttribute('data-pp-approve-url')!, { idempotency_key: key });
      if (done?.push_note) window.alert(done.push_note); // 발주방에 저절로 보낸 결과
      window.location.reload();
    } catch (error) {
      setStatus((error as Error).message, true);
      button.disabled = false;
    }
  });
}

/** 한 칸만 저장하는 폼. 어느 칸인지는 폼에 적혀 있다. */
export function bindJsonForm(form: HTMLFormElement): void {
  const button = form.querySelector<HTMLButtonElement>('button[type="submit"]')!;
  const status = form.querySelector('[data-pp-status]');
  function say(text: string, isError = false): void {
    if (!status) return;
    status.textContent = text;
    status.classList.toggle('pp-status--error', isError);
  }
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (button.disabled) return;
    const key = form.getAttribute('data-pp-json-key')!;
    const value = (form.elements.namedItem(key) as HTMLInputElement | HTMLSelectElement).value.trim();
    if (!value) { say('값을 넣어 주세요.', true); return; }
    button.disabled = true;
    say('저장하는 중…');
    try {
      await postJson(form.getAttribute('data-pp-json-url')!, { [key]: value });
      window.location.reload();
    } catch (error) {
      say((error as Error).message, true);
      button.disabled = false;
    }
  });
}
