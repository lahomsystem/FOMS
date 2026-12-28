/** 도면을 영업에게 전달해 달라는 요청과, 전달하지 못한 까닭의 글. */
import { reasonText } from '../../shell/api';

export interface TransferAnswer { success?: boolean; cancelled?: boolean; message?: unknown; error?: unknown }

export function postJson(url: string, body: object): Promise<TransferAnswer> {
  return fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify(body)
  }).then(function (resp) {
    return (resp.json() as Promise<TransferAnswer | null>).then(
      function (data) { return data || {}; },
      function () { return { success: false, message: '응답을 해석할 수 없습니다. (' + resp.status + ')' }; }
    );
  });
}

/** 전달하지 못한 까닭. 어느 옛 도면과 바꿀지 물어야 하면 고르는 곳을 알려 준다. */
export function refusal(data: TransferAnswer): string {
  const why = reasonText(data.message) || reasonText(data.error) || '전달 실패';
  return why.indexOf('교체할 도면') >= 0 ? why + ' — 작업실 [전달하기] 에서 골라 주세요' : why;
}
