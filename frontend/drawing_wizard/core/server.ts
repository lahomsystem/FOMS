/** 서버와 주고받기. */
import { reasonText } from '../../shell/api';
import type { Answer, Reply } from './answer';
import { API_BASE, ORDER_ID } from './config';
import { wiz } from './state';
import { toast } from './toast';

/** 서버가 적은 까닭. 화면이 부르는 주소는 `message` 에, 쓰기를 막는 문은 `error` 에만 적는다.
    한쪽만 읽으면 다시 로그인하라는 안내 같은 것이 통째로 사라진다. */
export function serverErrorText(r: Reply | null | undefined, fallback: string): string {
  const d: Answer = (r && r.data) || {};
  return reasonText(d.message || d.error) || fallback;
}

/** 요청을 보내고 상태 번호와 받은 글을 함께 준다. JSON 이 아닌 답은 실패로 바꾼다. 끊겨서 답이 없을 때만 실패한다.
    `data` 에 무엇이 들었는지는 받는 쪽이 `Reply<Answer<…>>` 로 적는다. */
export function jsonFetch<A extends Answer = Answer<never>>(url: string, opts?: RequestInit): Promise<Reply<A>> {
  opts = opts || {};
  opts.credentials = 'same-origin';
  return fetch(url, opts).then(function (resp) {
    return resp.json().then(
      function (data) { return { status: resp.status, data: data || {} }; },
      function () { return { status: resp.status, data: { success: false, message: '응답을 해석할 수 없습니다.' } as A }; }
    );
  });
}

/** 시공이 끝난 주문에서 서버가 지킨 시트와 버린 시트. */
export interface SheetLock { kept?: unknown[]; dropped?: unknown[] }

/** 시공이 끝난 주문이면 서버는 원래 시트를 저장된 그대로 지키고 새 시트를 버린다. 그러면 화면이 서버와 달라지므로
    알리고 다시 불러온다. 다시 불러오기로 했으면 참이고, 부른 쪽은 이어서 하려던 그림 저장을 멈춘다. */
export function reloadIfSheetsLocked(report: SheetLock | null | undefined): boolean {
  if (!report || !((report.kept || []).length || (report.dropped || []).length)) { return false; }
  wiz.dirty = false;
  wiz.userDirty = false;
  toast('시공이 끝난 주문이라 원래 도면은 바뀌지 않아요. AS 시트에 그려 주세요. 화면을 다시 불러올게요.');
  window.setTimeout(function () { window.location.reload(); }, 2500);
  return true;
}

export function viewUrl(key: string): string { return API_BASE + '/drawing-wizard/asset-raw?key=' + encodeURIComponent(key); }

export let leaving = false; // [나가기]에서 이미 물었다. 화면을 떠날 때 브라우저가 또 묻지 않게 한다

/** 작업실의 이 주문으로 나간다. 주문 번호가 없으면 앞 화면으로, 앞 화면도 없으면 작업실 목록으로 간다. */
export function exitWizard(): void {
  if (wiz.dirty && !confirm('저장하지 않은 변경사항이 있습니다. 저장하지 않고 나가시겠습니까?')) { return; }
  leaving = true;
  if (ORDER_ID) {
    window.location.href = '/erp/drawing-workbench/' + ORDER_ID;
  } else if (window.history.length > 1) {
    window.history.back();
  } else {
    window.location.href = '/erp/drawing-workbench';
  }
}
