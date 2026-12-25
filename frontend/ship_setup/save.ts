/** 저장 단추. 다른 사람이 먼저 저장했으면 덮어쓰지 않도록 판 번호를 함께 보낸다. */
import { reasonText } from '../shell/api';
import { need } from './need';
import { collectSettings } from './read-lists';

interface Answer {
  success?: boolean;
  data?: { version?: unknown };
  error?: string;
  message?: string;
}

const TAKEN = '다른 사용자가 먼저 저장했습니다. 새로고침 후 다시 시도하세요.';

function post(version: number): Promise<Response> {
  return fetch('/api/erp/shipment-settings', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'XMLHttpRequest',
      'If-Match': String(version),
    },
    body: JSON.stringify({ ...collectSettings(), settings_version: version }),
  });
}

function refusal(status: number, answer: Answer | null): string {
  if (status === 409) return TAKEN;
  return reasonText(answer?.error) || answer?.message || '저장 실패';
}

export function startSaving(screen: HTMLElement): void {
  const status = need(screen, '#save-status');
  let version = parseInt(screen.dataset.settingsVersion ?? '', 10) || 0;

  function say(text: string, look: string): void {
    status.textContent = text;
    status.classList.add(look);
  }

  async function save(): Promise<void> {
    status.textContent = '저장 중...';
    status.classList.remove('text-danger', 'text-success');
    try {
      const response = await post(version);
      const answer = (await response.json()) as Answer | null;
      if (!response.ok || !answer?.success) {
        say(refusal(response.status, answer), 'text-danger');
        return;
      }
      const saved = answer.data?.version;
      version = typeof saved === 'number' ? saved : version + 1;
      screen.dataset.settingsVersion = String(version);
      say('저장되었습니다.', 'text-success');
    } catch {
      say('오류가 발생했습니다.', 'text-danger');
    }
  }

  need(screen, '#btn-save-settings').addEventListener('click', () => { void save(); });
}
