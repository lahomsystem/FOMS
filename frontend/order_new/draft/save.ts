/** 화면 내용을 서버에 보내고 답에 맞게 정리한다. */
import { API_BASE, type FomsDraftClient } from './client';
import type { Answer, FlushOptions, SaveReply } from './types';

/** 저장 요청의 답을 {kind, data} 로 가른다. */
function readAnswer(client: FomsDraftClient, res: Response): Answer | Promise<Answer> {
  if (res.redirected || res.status === 401 || res.status === 403) {
    return { kind: "loggedOut" };
  }
  return res.json().then(function (data: SaveReply | null): Answer {
    if (data && data.success) {
      client.updatedAt = data.updated_at || client.updatedAt;
      return { kind: "saved", data: data };
    }
    if (res.status === 409) {
      return { kind: "conflict", data: data || {} };
    }
    const trouble = res.status >= 500 || res.status === 408 || res.status === 429;
    return { kind: trouble ? "trouble" : "refused" };
  }, function (err: Error): Answer {
    return { kind: res.ok && err.name === "SyntaxError" ? "loggedOut" : "trouble" };
  });
}

/** 본문 하나를 보낸다. */
export function _send(this: FomsDraftClient, text: string, keepalive?: boolean): Promise<Answer> {
  const self = this;
  return self._request(API_BASE, {
    method: "PUT",
    keepalive: !!keepalive,
    headers: self._headers(true),
    body: text,
  }, function (res) {
    return readAnswer(self, res);
  }).catch(function (err): Answer {
    return { kind: err && err.name === "AbortError" ? "trouble" : "offline" };
  });
}

/** 답에 맞게 화면과 기기 사본을 정리하고 저장됐는지 돌려준다. kept 는 text 를 기기에 넣은 번호의 약속이다. */
export function _finish(this: FomsDraftClient, answer: Answer, text: string, kept: Promise<number>): boolean | Promise<boolean> {
  if (answer.kind === "saved") {
    this._saved(kept);
    // saved === false: 값이 하나도 없어 서버가 행을 만들지 않았다 — 저장 표시를 띄우지 않는다.
    if (answer.data.saved !== false) {
      this._guardOff = true;
      this._showAutosave("✓ 자동저장됨");
    }
    return true;
  }
  if (answer.kind === "conflict" && this.onConflict) {
    this._stopTrying();
    this._askedKey = this.updatedAt + text;
    this.onConflict(answer.data.current);
    return false;
  }
  return this._notSaved(answer.kind, kept);
}

export function _body(this: FomsDraftClient) {
  return {
    draft_key: this.draftKey,
    step: this.getStep(),
    payload: this.getPayload(),
  };
}

/** 지난번 사본을 살피는 중이면 다 살핀 뒤에 한 번만 저장한다. */
function flushAfterLoad(client: FomsDraftClient, loading: Promise<unknown>, opts: FlushOptions): Promise<boolean> {
  client._afterLoad = client._afterLoad || loading.then(function () {
    client._afterLoad = null;
    return client.flush(opts);
  });
  return client._afterLoad;
}

/** 저장이 도는 중이면 끝난 뒤에 한 번 더 저장하게 표시하고, 아니면 바로 보낸다. */
function sendOrQueue(client: FomsDraftClient, text: string, opts: FlushOptions): Promise<boolean> {
  const kept = client._keep(text);
  if (client._saving) {
    client._queuedFlush = true;
    return client._flushPromise || Promise.resolve(false);
  }
  client._saving = true;
  function release(ok: boolean): boolean | Promise<boolean> {
    client._saving = false;
    const again = client._queuedFlush;
    client._queuedFlush = false;
    client._flushPromise = null;
    if (again) {
      return client.flush({ keepalive: opts.keepalive, quiet: true });
    }
    return ok;
  }
  client._flushPromise = client._sendInOrder(text, opts.keepalive)
    .then(function (answer) {
      return client._finish(answer, text, kept);
    })
    .then(release, function (err) {
      console.warn("[foms-draft] 답을 다루다 실패", err);
      return release(false);
    });
  return client._flushPromise;
}

export function flush(this: FomsDraftClient, options?: FlushOptions): Promise<boolean> {
  const opts = options || {};
  if (!this.draftKey || this._submitted) {
    return Promise.resolve(false);
  }
  if (this._unchangedSinceOpen()) {
    // 보낼 것이 없다 = 서버와 같다. 4단계 발송 앞의 저장도 성공으로 받는다.
    return Promise.resolve(true);
  }
  if (this._loading) {
    return flushAfterLoad(this, this._loading, opts);
  }
  const text = JSON.stringify(this._body());
  if (opts.quiet && this._askedKey === this.updatedAt + text) {
    return Promise.resolve(false);
  }
  return sendOrQueue(this, text, opts);
}
