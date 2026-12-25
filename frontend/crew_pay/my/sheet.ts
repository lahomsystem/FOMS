/** 문의 창. 문의 단추가 실어 둔 글을 채워 열고, 사유를 골라 보내면 그 자리에 '문의함' 상자를 세운다. */

import { postData, reasonOf } from '../../shell/api';
import { markAsked, type Inquiry } from './boxes';

const MSG_PICK = '무엇이 이상한지 하나를 골라 주세요.';
const MSG_FAIL = '보내지 못했습니다. 잠시 뒤 다시 해 주세요.';

/** 창 안에서 채우고 읽는 자리. */
interface Parts {
  what1: HTMLElement;
  what2: HTMLElement;
  message: HTMLTextAreaElement;
  error: HTMLElement;
  send: HTMLButtonElement;
  reasons: HTMLElement[];
}

/** 단추에 실린 줄 정보. JSON 객체가 아니면 달 전체로 본다. */
function readRef(value: string | null): object {
  try {
    const parsed: unknown = JSON.parse(String(value || '').trim());
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function partsOf(sheet: HTMLElement): Parts {
  const part = <T extends HTMLElement>(selector: string): T => sheet.querySelector(selector) as T;
  return {
    what1: part('[data-ip-what1]'),
    what2: part('[data-ip-what2]'),
    message: part<HTMLTextAreaElement>('[data-ip-message]'),
    error: part('[data-ip-error]'),
    send: part<HTMLButtonElement>('[data-ip-send]'),
    reasons: Array.from(sheet.querySelectorAll<HTMLElement>('[data-ip-reason]')),
  };
}

export class InquirySheet {
  /** 지금 문의 창을 연 단추. */
  private current: HTMLElement | null = null;

  private busy = false;

  private readonly parts: Parts;

  constructor(private readonly root: HTMLElement, private readonly sheet: HTMLElement) {
    this.parts = partsOf(sheet);
    for (const reason of this.parts.reasons) {
      reason.addEventListener('click', () => {
        this.pick(reason.getAttribute('data-ip-reason'));
        this.showError('');
      });
    }
    this.parts.send.addEventListener('click', () => void this.submit());
    sheet.addEventListener('click', (event) => { if (event.target === sheet) this.close(); });
  }

  open(button: HTMLElement): void {
    const { what1, what2, message } = this.parts;
    this.current = button;
    what1.textContent = button.getAttribute('data-what1') || '';
    what2.textContent = button.getAttribute('data-what2') || '';
    what2.hidden = !what2.textContent;
    message.value = '';
    this.showError('');
    this.pick(button.getAttribute('data-reason') || '');
    this.sheet.hidden = false;
    document.body.classList.add('foms-ip-sheet-open');
  }

  closeOnEscape(event: KeyboardEvent): void {
    if (event.key === 'Escape' && !this.sheet.hidden) this.close();
  }

  private close(): void {
    this.sheet.hidden = true;
    document.body.classList.remove('foms-ip-sheet-open');
    this.current?.focus();
    this.current = null;
  }

  private pick(code: string | null): void {
    for (const reason of this.parts.reasons) {
      const on = reason.getAttribute('data-ip-reason') === code;
      reason.classList.toggle('is-on', on);
      reason.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
  }

  private picked(): string | null {
    const hit = this.parts.reasons.find((reason) => reason.classList.contains('is-on'));
    return hit ? hit.getAttribute('data-ip-reason') : '';
  }

  private showError(text: string): void {
    this.parts.error.textContent = text;
    this.parts.error.hidden = !text;
  }

  private async submit(): Promise<void> {
    if (this.busy || !this.current) return;
    const reason = this.picked();
    if (!reason) {
      this.showError(MSG_PICK);
      return;
    }
    const payload = {
      month: this.root.getAttribute('data-month') || '',
      line_ref: readRef(this.current.getAttribute('data-ref')),
      reason,
      message: this.parts.message.value.trim(),
    };
    this.setBusy(true);
    this.showError('');
    try {
      await this.send(reason, payload);
    } catch (error) {
      this.showError(reasonOf(error, MSG_FAIL));
    } finally {
      this.setBusy(false);
    }
  }

  private async send(reason: string, payload: object): Promise<void> {
    const data = await postData<{ inquiry?: Inquiry }>(this.root.getAttribute('data-api') as string, payload,
      (_response, body) => (body?.error ? String(body.error) : MSG_FAIL));
    const chip = this.parts.reasons.find((one) => one.getAttribute('data-ip-reason') === reason);
    const button = this.current as HTMLElement;
    this.close();
    markAsked(this.root, button, data?.inquiry || null, chip?.textContent || '');
  }

  private setBusy(busy: boolean): void {
    this.busy = busy;
    this.parts.send.disabled = busy;
  }
}
