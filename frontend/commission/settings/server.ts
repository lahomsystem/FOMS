/** 프리랜서 설정을 서버에서 받고 저장한다. */

import { type Envelope, getData, postData, reasonOf, Refused } from '../../shell/api';
import type { MonthlyRate, Rate } from './rates';

export interface Freelancer {
  user_id: number;
  match_name: string;
  start_month: string;
  tax_type: string;
  active: boolean;
  name: string;
  username: string;
  user_active: boolean;
  current_rate: Rate | null;
  rates: MonthlyRate[];
}

export interface Settings {
  version: number;
  freelancers: Freelancer[];
  candidates: { user_id: number; name: string; username: string }[];
  tax_types: string[];
}

/** `stale` 은 그사이 다른 사람이 먼저 저장했다는 뜻이다. */
export type Answer = { ok: true; settings: Settings } | { ok: false; message: string; stale: boolean };

const OFFLINE = '서버에 닿지 못했어요. 인터넷 연결을 확인해 주세요.';
const FAILED = '처리하지 못했어요. 잠시 뒤 다시 해 주세요.';
const CONFLICT = 409;

function refusalText(response: Response, body: Envelope<unknown> | null): string {
  const message = body?.error ? String(body.error) : FAILED;
  return response.status === CONFLICT ? `${message} (새로 고침하면 지금 값이 보여요)` : message;
}

async function answerOf(asked: Promise<Settings | null>): Promise<Answer> {
  try {
    const settings = await asked;
    return settings ? { ok: true, settings } : { ok: false, message: FAILED, stale: false };
  } catch (error) {
    return { ok: false, message: reasonOf(error, OFFLINE), stale: error instanceof Refused && error.status === CONFLICT };
  }
}

export function loadSettings(url: string): Promise<Answer> {
  return answerOf(getData<Settings>(url, refusalText));
}

export function saveSettings(url: string, payload: object): Promise<Answer> {
  return answerOf(postData<Settings>(url, payload, refusalText));
}
