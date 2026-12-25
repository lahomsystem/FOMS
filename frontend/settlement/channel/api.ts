/** 네이버 정산 탭이 서버를 부르는 길. 거절당했을 때 이 탭만의 글을 붙인다. */

import * as api from '../lib/api';

function refusalText(response: Response, body: api.Envelope<unknown> | null): string {
  if (response.status === 403) return '이 화면을 볼 권한이 없습니다. 회계팀 권한을 관리자에게 요청하세요.';
  if (response.status === 401 || response.redirected) {
    return '로그인이 풀렸습니다. 페이지를 새로고침한 뒤 다시 시도하세요.';
  }
  return api.reasonOrStatus(body?.error || body?.message, response);
}

export function getData<T>(url: string): Promise<T> {
  return api.getData<T>(url, refusalText);
}

export function postData<T>(url: string, payload: Record<string, string>): Promise<T | null> {
  return api.postData<T>(url, payload, refusalText);
}
