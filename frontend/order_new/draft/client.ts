/** 쓰던 주문을 저절로 저장하는 손잡이. 처음 상태와 서버에서 불러오기를 맡는다. */
import { offer } from '../../shell/hub';
import type { DraftPayload } from '../wizard/types';
import { _resend, _resetIdle, _showAutosave, bindAutosave, scheduleSave } from './autosave';
import { _body, _finish, _send, flush } from './save';
import { applyRemote, deleteDraft, markSubmitted, submitOrder } from './submit';
import type { Answer, DraftClientOptions, FlushOptions, KeptCopy, RemoteDraft, SubmitResult } from './types';

export const API_BASE = "/api/erp/order-draft";

/** 손잡이에 붙는 값과 함수. 함수는 startDraftClient 가 prototype 에 붙이고, device.ts 가 몇 개를 갈아 끼운다. */
export interface FomsDraftClient {
  root: HTMLElement;
  draftKey: string;
  getPayload: DraftClientOptions['getPayload'];
  getStep: DraftClientOptions['getStep'];
  onConflict: DraftClientOptions['onConflict'];
  onRecovered: DraftClientOptions['onRecovered'];
  updatedAt: string | null;
  _debounceTimer: ReturnType<typeof setTimeout> | null;
  _idleTimer: ReturnType<typeof setTimeout> | null;
  _saving: boolean;
  _flushPromise: Promise<boolean> | null;
  _queuedFlush: boolean;
  _lastKeepaliveAt: number;
  _submitted: boolean;
  _submitResult: SubmitResult | null;
  _unsent: boolean;
  _askedKey: string | null;
  _baseline: string | null;
  _guardOff: boolean;
  /** 아래 여덟 칸은 device.ts 가 쓴다. */
  _loading?: Promise<RemoteDraft | null> | null;
  _afterLoad?: Promise<boolean> | null;
  _unanswered: string[];
  _inFlight: string | null;
  _unsure: boolean;
  _since?: number;
  _retryTimer?: ReturnType<typeof setTimeout> | null;
  _warned?: string;

  markBaseline: () => void;
  _unchangedSinceOpen: () => boolean;
  _headers: (json?: boolean) => Record<string, string>;
  load: () => Promise<RemoteDraft | null>;
  _keep: (text: string) => Promise<number>;
  _saved: (kept: Promise<number>) => void;
  _notSaved: (kind: string, kept: Promise<number>) => boolean | Promise<boolean>;
  _stopTrying: () => void;
  _forgetKept: (since?: number) => Promise<unknown>;
  _sendInOrder: (text: string, keepalive?: boolean) => Promise<Answer>;
  _request: <T>(url: string, options: RequestInit, read: (res: Response) => T | Promise<T>) => Promise<T>;
  _send: (text: string, keepalive?: boolean) => Promise<Answer>;
  _finish: (answer: Answer, text: string, kept: Promise<number>) => boolean | Promise<boolean>;
  _body: () => { draft_key: string; step: number; payload: DraftPayload };
  flush: (options?: FlushOptions) => Promise<boolean>;
  scheduleSave: () => void;
  _resetIdle: () => void;
  _showAutosave: (text: string, warn?: boolean) => void;
  _resend: () => void;
  bindAutosave: () => void;
  deleteDraft: () => Promise<boolean>;
  _markSubmitted: () => Promise<unknown>;
  submitOrder: () => Promise<SubmitResult>;
  applyRemote: (remote: RemoteDraft | null | undefined) => void;
  _deviceKey: () => string;
  _openKept: (copy: KeptCopy) => RemoteDraft;
  _askWhichOne: (copy: KeptCopy) => Promise<RemoteDraft | null>;
}

export class FomsDraftClient {
  constructor(root: HTMLElement, options: DraftClientOptions) {
    this.root = root;
    this.draftKey = root.getAttribute("data-draft-key") || "";
    this.getPayload = options.getPayload;
    this.getStep = options.getStep;
    this.onConflict = options.onConflict;
    this.onRecovered = options.onRecovered;
    this.updatedAt = null;
    this._debounceTimer = null;
    this._idleTimer = null;
    this._saving = false;
    this._flushPromise = null;
    this._queuedFlush = false;
    this._lastKeepaliveAt = 0;
    // 등록하면 서버의 초안이 지워진다. 그 뒤 화면을 떠나며 나가는 저장이 초안을 되살리지 않게 막는다.
    this._submitted = false;
    this._submitResult = null;
    // 서버가 아직 받지 못한 내용이 있다. 다시 이어지면 그때의 화면 내용으로 저장한다.
    this._unsent = false;
    // 겹쳤다는 창을 이미 띄운 내용. 저절로 나가는 저장이 같은 물음을 되풀이하지 않게 한다.
    this._askedKey = null;
    // 연 그대로면 저장하지 않는다(빈 초안이 생기거나 [복구] 전에 저장된 초안을 덮는 일을 막는다).
    this._baseline = null;
    this._guardOff = false;
  }
}

/** 지금 화면 내용을 "연 그대로" 기준으로 찍는다. 마법사가 화면을 다 꾸민 뒤 한 번 부른다. */
export function markBaseline(this: FomsDraftClient): void {
  const payload: Partial<DraftPayload> = this.getPayload() || {};
  this._baseline = JSON.stringify(payload.data || {});
}

/** 연 뒤로 아무것도 안 바뀌어 보낼 것이 없는가. */
export function _unchangedSinceOpen(this: FomsDraftClient): boolean {
  if (this._unsent || this._guardOff || this._baseline === null) {
    return false;
  }
  const payload: Partial<DraftPayload> = this.getPayload() || {};
  return JSON.stringify(payload.data || {}) === this._baseline;
}

export function _headers(this: FomsDraftClient): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (this.updatedAt) {
    headers["X-If-Match"] = this.updatedAt;
  }
  return headers;
}

export function load(this: FomsDraftClient): Promise<RemoteDraft | null> {
  const self = this;
  if (!self.draftKey) {
    return Promise.resolve(null);
  }
  return self._request(API_BASE + "?key=" + encodeURIComponent(self.draftKey), {}, function (res) {
    return res.json() as Promise<{ success?: boolean; draft?: RemoteDraft } | null>;
  })
    .then(function (body) {
      if (!body || !body.success || !body.draft) {
        return null;
      }
      self.updatedAt = body.draft.updated_at || null;
      return body.draft;
    })
    .catch(function () {
      return null;
    });
}

// 기기에 사본을 두고 다시 보내는 일은 device.ts 가 아래 것들을 갈아 끼워 한다.
export function _keep(): Promise<number> { return Promise.resolve(0); }

export function _saved(this: FomsDraftClient): void { this._unsent = false; }

export function _notSaved(this: FomsDraftClient): boolean {
  this._unsent = true;
  this._showAutosave("저장 안 됨", true);
  return false;
}

export function _stopTrying(this: FomsDraftClient): void { this._unsent = false; }

export function _forgetKept(this: FomsDraftClient): Promise<void> { this._unsent = false; return Promise.resolve(); }

export function _sendInOrder(this: FomsDraftClient, text: string, keepalive?: boolean): Promise<Answer> {
  return this._send(text, keepalive);
}

export function _request<T>(url: string, options: RequestInit, read: (res: Response) => T | Promise<T>): Promise<T> {
  return fetch(url, Object.assign({ credentials: "same-origin" }, options)).then(read);
}

export function startDraftClient(): void {
  FomsDraftClient.prototype.markBaseline = markBaseline;

  FomsDraftClient.prototype._unchangedSinceOpen = _unchangedSinceOpen;

  FomsDraftClient.prototype._headers = _headers;

  FomsDraftClient.prototype.load = load;

  FomsDraftClient.prototype._keep = _keep;
  FomsDraftClient.prototype._saved = _saved;
  FomsDraftClient.prototype._notSaved = _notSaved;
  FomsDraftClient.prototype._stopTrying = _stopTrying;
  FomsDraftClient.prototype._forgetKept = _forgetKept;

  FomsDraftClient.prototype._sendInOrder = _sendInOrder;
  FomsDraftClient.prototype._request = _request;

  FomsDraftClient.prototype._send = _send;

  FomsDraftClient.prototype._finish = _finish;

  FomsDraftClient.prototype._body = _body;

  FomsDraftClient.prototype.flush = flush;

  FomsDraftClient.prototype.scheduleSave = scheduleSave;

  FomsDraftClient.prototype._resetIdle = _resetIdle;

  FomsDraftClient.prototype._showAutosave = _showAutosave;

  FomsDraftClient.prototype._resend = _resend;

  FomsDraftClient.prototype.bindAutosave = bindAutosave;

  FomsDraftClient.prototype.deleteDraft = deleteDraft;

  FomsDraftClient.prototype._markSubmitted = markSubmitted;

  FomsDraftClient.prototype.submitOrder = submitOrder;

  FomsDraftClient.prototype.applyRemote = applyRemote;

  offer('FomsDraftClient', FomsDraftClient, { forOldScripts: true });
}
