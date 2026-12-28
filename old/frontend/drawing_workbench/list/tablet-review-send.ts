/** 판정을 서버에 보내고, 안 됐을 때 보일 글을 정한다. */
import { reasonText } from '../../shell/api';

interface Answer {
  success?: boolean;
  message?: unknown;
}

interface Outcome {
  ok: boolean;
  message: string;
}

function refusalText(status: number, message: unknown): string {
  const reason = reasonText(message);
  if (reason) return reason;
  if (status === 403) return '권한이 없습니다';
  if (status === 400) return '이미 처리된 도면입니다 — 목록을 새로고침하세요';
  return '전송 실패 — 다시 시도';
}

/** 받아들였으면 서버가 준 글을, 그 글이 없으면 `done` 을 돌려준다. 끊기거나 답이 깨졌으면 던진다. */
export async function postJudgment(url: string, payload: object, done: string): Promise<Outcome> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const answer = await response.json() as Answer | null;
  if (answer?.success) return { ok: true, message: reasonText(answer.message) || done };
  return { ok: false, message: refusalText(response.status, answer?.message) };
}
