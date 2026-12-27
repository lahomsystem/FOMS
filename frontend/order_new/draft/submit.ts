/** 저장해 둔 초안을 주문으로 넘긴다. */
import type { SubmitReply } from '../send/server';
import { API_BASE, type FomsDraftClient } from './client';
import type { RemoteDraft, SubmitResult } from './types';

export function deleteDraft(this: FomsDraftClient): Promise<boolean> {
  if (!this.draftKey) return Promise.resolve(true);
  return this._request(API_BASE + "?key=" + encodeURIComponent(this.draftKey), { method: "DELETE" }, function (res) {
    return res.json() as Promise<{ success?: boolean } | null>;
  }).then(function (body) {
    return !!(body && body.success);
  }).catch(function () {
    return false;
  });
}

/** 제출 성공 뒤 남은 저장 예약을 끄고 이후 저장 경로를 닫는다(지운 초안이 되살아나지 않게). */
export function markSubmitted(this: FomsDraftClient): Promise<unknown> {
  this._submitted = true;
  clearTimeout(this._debounceTimer ?? undefined);
  clearTimeout(this._idleTimer ?? undefined);
  this._queuedFlush = false;
  return this._forgetKept();
}

export function submitOrder(this: FomsDraftClient): Promise<SubmitResult> {
  const self = this;
  // 이미 등록에 성공했으면 다시 보내지 않고 그 결과를 돌려준다(같은 초안 두 번 등록 방지).
  if (self._submitResult) {
    return Promise.resolve(self._submitResult);
  }
  return fetch(API_BASE + "/submit", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ draft_key: this.draftKey, payload: this.getPayload() }),
  })
    .then(function (res) {
      return res.json().then(function (data: SubmitReply | null) {
        const result = { status: res.status, data: data };
        if (res.ok && data && data.success) {
          self._submitResult = result;
          return self._markSubmitted().then(function () { return result; });
        }
        return result;
      });
    });
}

export function applyRemote(this: FomsDraftClient, remote: RemoteDraft | null | undefined): void {
  if (!remote) {
    return;
  }
  // 기기 사본을 되살릴 때는 load() 가 표식을 맞춰 두었고, 서버에 저장될 때까지 사본도 남긴다.
  if (!remote.kept) {
    this.updatedAt = remote.updated_at || null;
    this._forgetKept(this._since);
  }
  this._guardOff = true;
  if (this.onRecovered) {
    this.onRecovered(remote);
  }
  if (remote.kept) {
    this.scheduleSave();
  }
}
