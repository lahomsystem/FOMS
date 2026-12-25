/**
 * 초안을 저장할 때마다 이 기기에 사본을 두고, 서버가 받았다고 답하면 지운다.
 *
 * 답을 못 받으면 사본을 남기고, 다시 이어지면 지금 화면 내용으로 저장한다. 마법사가 열려 있는 동안에는
 * 기기의 보내기 줄(offline-queue.js)이 같은 초안을 보내지 않게 잡아 두어, 둘이 서로 부딪히지 않는다.
 */
import { ask } from '../../shell/hub';
import { API_BASE, _headers as headers, load as loadFromServer, type FomsDraftClient } from './client';
import { deleteDraft as deleteOnServer } from './submit';
import type { Answer, KeptCopy, RemoteDraft } from './types';

/** 옛 스크립트가 내놓는 기기 저장소 가운데 여기서 쓰는 것. */
interface OfflineStore {
  within: <T>(promise: Promise<T>, ms: number) => Promise<T>;
}

interface KeepRequest {
  method: string;
  headers: Record<string, string>;
  body: string;
  key: string;
  earlier: string[];
  since?: number;
}

type SendKey = (key: string, waitMs: number) => Promise<KeptCopy | null | undefined>;
type Hold = (key: string) => void;
type Enqueue = (url: string, request: KeepRequest) => Promise<number>;
type Forget = (key: string, id?: number, since?: number) => Promise<unknown>;

const DAY_MS = 24 * 60 * 60 * 1000;
const RETRY_MS = 60 * 1000;
const SEND_TIMEOUT_MS = 15 * 1000;
const REOPEN_SEND_MS = 4000;
const KEEP_WAIT_MS = 1000;
const FORGET_WAIT_MS = 500;
const NOT_SAVED = "저장 안 됨";
// 못 보낸 까닭마다 [기기에 넣었을 때, 못 넣었을 때] 알리는 글.
const WORDS: Record<string, [string, string]> & { other: [string, string] } = {
  offline: ["인터넷이 끊겨 이 기기에 보관했습니다. 다시 연결되면 저장합니다.",
    "저장되지 않았습니다. 인터넷 연결을 확인해 주세요."],
  loggedOut: ["로그인이 풀려 이 기기에 보관했습니다. 다시 로그인하면 저장합니다.",
    "로그인이 풀려 저장되지 않았습니다. 다시 로그인해 주세요."],
  other: ["서버에 저장하지 못해 이 기기에 보관했습니다. 잠시 뒤 다시 저장합니다.",
    "저장되지 않았습니다. 잠시 뒤 다시 저장합니다."],
};

// 기기 저장소와 잊기 · 잡아 두기 함수는 startDraftDevice 가 있는 것을 확인한 뒤에만 쓰인다.
const within = <T>(promise: Promise<T>, ms: number): Promise<T> => ask<OfflineStore>('fomsOfflineStore')!.within(promise, ms);
const forget: Forget = (key, id, since) => ask<Forget>('fomsOfflineForget')!(key, id, since);

function lateHeaders(this: FomsDraftClient): Record<string, string> {
  const out = headers.call(this);
  if (!this.updatedAt && this._unsure) out["X-Foms-Late"] = "1";
  return out;
}

/** 답이 오지 않는 요청에 묶이지 않게 시간을 정해 둔다. */
function _request<T>(url: string, options: RequestInit, read: (res: Response) => T | Promise<T>): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(function () {
    controller.abort();
  }, SEND_TIMEOUT_MS);
  return fetch(url, Object.assign({ credentials: "same-origin", signal: controller.signal }, options))
    .then(read)
    .finally(function () {
      clearTimeout(timer);
    });
}

/** 답을 못 받은 앞 본문부터 차례로 보내고 마지막에 text 를 보낸다. 또 답이 없으면 거기서 멈춘다. */
function _sendInOrder(this: FomsDraftClient, text: string, keepalive?: boolean): Promise<Answer> {
  const self = this;
  const body = self._unanswered[0] ?? text;
  self._inFlight = text;
  return self._send(body, keepalive).then(function (answer) {
    const noAnswer = answer.kind === "trouble" || answer.kind === "offline";
    if (noAnswer) {
      self._unsure = true;
      if (!self._unanswered.length) self._unanswered = [text];
    }
    if (noAnswer || answer.kind === "loggedOut") {
      self._inFlight = null;
      return answer;
    }
    if (answer.kind === "saved") self._unsure = false;
    self._unanswered = self._unanswered.slice(1);
    if (body !== text || self._unanswered.length) return self._sendInOrder(text, keepalive);
    self._inFlight = null;
    return answer;
  });
}

function _deviceKey(this: FomsDraftClient): string {
  return "order-draft:" + this.draftKey;
}

/** 화면 내용을 기기에 넣고 그 번호를 준다. 넣지 못했으면 0. */
function _keep(this: FomsDraftClient, text: string): Promise<number> {
  const self = this;
  if (self._submitted || !ask<SendKey>('fomsOfflineSendKey')) return Promise.resolve(0);
  ask<Hold>('fomsOfflineHold')!(self._deviceKey());
  return ask<Enqueue>('fomsOfflineEnqueueRequest')!(API_BASE, {
    method: "PUT",
    headers: self._headers(true),
    body: text,
    key: self._deviceKey(),
    earlier: self._unanswered.concat(self._inFlight || []).filter(function (body) {
      return body !== text;
    }),
    since: self._since,
  }).catch(function (err) {
    console.warn("[foms-draft] 기기에 넣지 못함", err);
    return 0;
  });
}

function _stopTrying(this: FomsDraftClient): void {
  this._unsent = false;
  this._warned = "";
  clearTimeout(this._retryTimer ?? undefined);
  this._retryTimer = null;
}

/** 서버가 받은 그 사본만 지운다. 보내는 사이에 새로 넣은 사본은 남는다. */
function _saved(this: FomsDraftClient, kept: Promise<number>): void {
  const key = this._deviceKey();
  const since = this._since;
  this._stopTrying();
  kept.then(function (id) {
    if (id) forget(key, id, since);
  });
}

/** 더는 필요 없는 사본을 지운다(since 를 주면 그때부터 넣은 것만). 확인하고 끝나되 오래 붙잡지 않는다. */
function _forgetKept(this: FomsDraftClient, since?: number): Promise<unknown> {
  this._stopTrying();
  this._unanswered = [];
  return within(forget(this._deviceKey(), undefined, since), FORGET_WAIT_MS)
    .catch(function () {
      /* 늦게라도 지워진다. */
    });
}

/** 서버가 못 받았다고 알리고, 잠시 뒤 다시 저장해 본다. 발송이 옛 내용으로 나가지 않게 false 를 준다. */
function _notSaved(this: FomsDraftClient, kind: string, kept: Promise<number>): Promise<boolean> {
  const self = this;
  self._unsent = true;
  return within(kept, KEEP_WAIT_MS).catch(function () {
    return 0;
  }).then(function (id) {
    if (self._submitted) return false;
    const message = (WORDS[kind] || WORDS.other)[id ? 0 : 1];
    self._showAutosave(kind === "offline" && id ? "기기에 보관됨" : NOT_SAVED, true);
    const showToast = ask<(text: string) => void>('fomsShowToast');
    if (self._warned !== message && showToast) showToast(message);
    self._warned = message;
    clearTimeout(self._retryTimer ?? undefined);
    self._retryTimer = setTimeout(function () {
      self._resend();
    }, RETRY_MS);
    return false;
  });
}

/** 지난번에 남은 사본을 [복구]할 내용으로 바꾼다. 표식과 답 못 받은 본문도 사본의 것으로 맞춘다. */
function _openKept(this: FomsDraftClient, copy: KeptCopy): RemoteDraft {
  const body = JSON.parse(copy.body);
  const fresh = !copy.state && Date.now() - copy.createdAt < DAY_MS;
  this.updatedAt = copy.headers["x-if-match"] || null;
  this._unanswered = fresh ? (copy.earlier || []).concat([copy.body]) : [];
  this._unsure = true;
  return { payload: body.payload, updated_at: this.updatedAt, kept: true };
}

/** 다른 기기 내용과 부딪힌 사본이면, 화면이 연 그대로일 때 사본을 얹고 어느 쪽을 쓸지 묻는다. */
function _askWhichOne(this: FomsDraftClient, copy: KeptCopy): Promise<RemoteDraft | null> {
  const self = this;
  return loadFromServer.call(self).then(function (server) {
    const remote = self._openKept(copy);
    if (!server || !self.onConflict || !self._unchangedSinceOpen()) return remote;
    self._guardOff = true;
    if (self.onRecovered) self.onRecovered(remote);
    self._askedKey = self.updatedAt + JSON.stringify(self._body());
    self.onConflict(server);
    return null;
  });
}

/** 지난번에 못 보낸 사본을 먼저 보내 보고, 그래도 남아 있으면 그것을 [복구]할 내용으로 준다. */
function load(this: FomsDraftClient): Promise<RemoteDraft | null> {
  const self = this;
  const sendKey = ask<SendKey>('fomsOfflineSendKey');
  if (!self.draftKey || !sendKey) return loadFromServer.call(self);
  self._since = Date.now();
  self._loading = sendKey(self._deviceKey(), REOPEN_SEND_MS).then(function (copy) {
    if (self._unsent) return loadFromServer.call(self);
    self._since = 0;
    if (!copy) return loadFromServer.call(self);
    return copy.state === "conflict" ? self._askWhichOne(copy) : self._openKept(copy);
  }).catch(function (err) {
    console.warn("[foms-draft] 기기 사본을 읽지 못함", err);
    return loadFromServer.call(self);
  }).then(function (remote) {
    self._loading = null;
    self._resend();
    return remote;
  });
  return self._loading;
}

/** 초안을 버린다. 서버에서 지워진 뒤에 기기 사본도 지우고, 새로 적기 전에는 다시 저장하지 않는다. */
function deleteDraft(this: FomsDraftClient): Promise<boolean> {
  const self = this;
  return deleteOnServer.call(self).then(function (done) {
    if (!done || !self.draftKey) return done;
    self.updatedAt = null;
    self._unsure = self._guardOff = false;
    self.markBaseline();
    return self._forgetKept().then(function () {
      return true;
    });
  });
}

export function startDraftDevice(): void {
  const proto = ask<typeof FomsDraftClient>('FomsDraftClient')?.prototype;
  const device = ask<OfflineStore>('fomsOfflineStore');
  if (!proto || !proto._sendInOrder || !device || !device.within) return;

  // 보냈지만 답을 받지 못한 본문들. 서버가 받았는지 몰라, 새 내용보다 먼저 그대로 다시 보낸다.
  proto._unanswered = [];
  proto._inFlight = null;
  // 표식(updatedAt) 없이 보낸 저장을 서버가 이미 받았을 수 있다. 다른 내용을 덮지 말라고 함께 알린다.
  proto._unsure = false;
  // 지난번 사본을 아직 살피지 못했으면 화면을 연 시각. 그 앞에 넣은 사본은 다음에 열 때 묻도록 지우지 않는다.
  proto._since = 0;

  proto._headers = lateHeaders;
  proto._request = _request;
  proto._sendInOrder = _sendInOrder;
  proto._deviceKey = _deviceKey;
  proto._keep = _keep;
  proto._stopTrying = _stopTrying;
  proto._saved = _saved;
  proto._forgetKept = _forgetKept;
  proto._notSaved = _notSaved;
  proto._openKept = _openKept;
  proto._askWhichOne = _askWhichOne;
  proto.load = load;
  proto.deleteDraft = deleteDraft;
}
