/** 쓰던 주문을 저절로 저장한다. */
import { offer } from '../../shell/hub';
import { _markSubmitted, applyRemote, deleteDraft, submitOrder } from './submit';

const DEBOUNCE_MS = 1000;
const IDLE_MS = 5 * 60 * 1000;
export const API_BASE = "/api/erp/order-draft";

function FomsDraftClient(root, options) {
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
  // 충돌 창을 이미 띄운 내용. 저절로 나가는 저장이 같은 물음을 되풀이하지 않게 한다.
  this._askedKey = null;
  // 연 그대로면 저장하지 않는다(빈 초안이 생기거나 [복구] 전에 저장된 초안을 덮는 일을 막는다).
  this._baseline = null;
  this._guardOff = false;
}

/** 지금 화면 내용을 "연 그대로" 기준으로 찍는다(wizard.js init 끝에서 1회). */
function markBaseline() {
  const payload = this.getPayload() || {};
  this._baseline = JSON.stringify(payload.data || {});
}

/** 연 뒤로 아무것도 안 바뀌어 보낼 것이 없는가. */
function _unchangedSinceOpen() {
  if (this._unsent || this._guardOff || this._baseline === null) {
    return false;
  }
  const payload = this.getPayload() || {};
  return JSON.stringify(payload.data || {}) === this._baseline;
}

function _headers(json) {
  const headers = { "Content-Type": "application/json" };
  if (this.updatedAt) {
    headers["X-If-Match"] = this.updatedAt;
  }
  return headers;
}

function load() {
  const self = this;
  if (!self.draftKey) {
    return Promise.resolve(null);
  }
  return self._request(API_BASE + "?key=" + encodeURIComponent(self.draftKey), {}, function (res) {
    return res.json();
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

// 기기에 사본을 두고 다시 보내는 일은 draft-device.js 가 아래 것들을 갈아 끼워 한다.
function _keep() { return Promise.resolve(0); }

function _saved() { this._unsent = false; }

function _notSaved() {
  this._unsent = true;
  this._showAutosave("저장 안 됨", true);
  return false;
}

function _stopTrying() { this._unsent = false; }

function _forgetKept() { this._unsent = false; return Promise.resolve(); }

function _sendInOrder(text, keepalive) { return this._send(text, keepalive); }

function _request(url, options, read) {
  return fetch(url, Object.assign({ credentials: "same-origin" }, options)).then(read);
}

/** 본문 하나를 보내고 답을 {kind, data} 로 가른다. */
function _send(text, keepalive) {
  const self = this;
  return self._request(API_BASE, {
    method: "PUT",
    keepalive: !!keepalive,
    headers: self._headers(true),
    body: text,
  }, function (res) {
    if (res.redirected || res.status === 401 || res.status === 403) {
      return { kind: "loggedOut" };
    }
    return res.json().then(function (data) {
      if (data && data.success) {
        self.updatedAt = data.updated_at || self.updatedAt;
        return { kind: "saved", data: data };
      }
      if (res.status === 409) {
        return { kind: "conflict", data: data || {} };
      }
      const trouble = res.status >= 500 || res.status === 408 || res.status === 429;
      return { kind: trouble ? "trouble" : "refused" };
    }, function (err) {
      return { kind: res.ok && err.name === "SyntaxError" ? "loggedOut" : "trouble" };
    });
  }).catch(function (err) {
    return { kind: err && err.name === "AbortError" ? "trouble" : "offline" };
  });
}

/** 답에 맞게 화면과 기기 사본을 정리하고 저장됐는지 돌려준다. kept 는 text 를 기기에 넣은 번호의 약속이다. */
function _finish(answer, text, kept) {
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

function _body() {
  return {
    draft_key: this.draftKey,
    step: this.getStep(),
    payload: this.getPayload(),
  };
}

function flush(options) {
  const self = this;
  const opts = options || {};
  if (!self.draftKey || self._submitted) {
    return Promise.resolve(false);
  }
  if (self._unchangedSinceOpen()) {
    // 보낼 것이 없다 = 서버와 같다. 4단계 발송의 강제 저장도 성공으로 받는다.
    return Promise.resolve(true);
  }
  if (self._loading) {
    self._afterLoad = self._afterLoad || self._loading.then(function () {
      self._afterLoad = null;
      return self.flush(opts);
    });
    return self._afterLoad;
  }
  const text = JSON.stringify(self._body());
  if (opts.quiet && self._askedKey === self.updatedAt + text) {
    return Promise.resolve(false);
  }
  const kept = self._keep(text);
  if (self._saving) {
    self._queuedFlush = true;
    return self._flushPromise || Promise.resolve(false);
  }
  self._saving = true;
  function release(ok) {
    self._saving = false;
    const again = self._queuedFlush;
    self._queuedFlush = false;
    self._flushPromise = null;
    if (again) {
      return self.flush({ keepalive: opts.keepalive, quiet: true });
    }
    return ok;
  }
  self._flushPromise = self._sendInOrder(text, opts.keepalive)
    .then(function (answer) {
      return self._finish(answer, text, kept);
    })
    .then(release, function (err) {
      console.warn("[foms-draft] 답을 다루다 실패", err);
      return release(false);
    });
  return self._flushPromise;
}

function scheduleSave() {
  const self = this;
  if (self._submitted) {
    return;
  }
  clearTimeout(self._debounceTimer);
  self._debounceTimer = setTimeout(function () {
    self.flush();
  }, DEBOUNCE_MS);
  self._resetIdle();
}

function _resetIdle() {
  const self = this;
  clearTimeout(self._idleTimer);
  self._idleTimer = setTimeout(function () {
    self.flush({ quiet: true });
  }, IDLE_MS);
}

function _showAutosave(text, warn) {
  const el = document.getElementById("foms-wizard-autosave");
  if (!el) {
    return;
  }
  el.textContent = text;
  el.classList.toggle("is-warning", !!warn);
  el.classList.add("is-visible");
  setTimeout(function () {
    el.classList.remove("is-visible");
  }, 2500);
}

/** 못 보낸 것이 있으면 지금 화면 내용으로 다시 저장한다. */
function _resend() {
  if (this._unsent && document.visibilityState !== "hidden") this.flush({ quiet: true });
}

function bindAutosave() {
  const self = this;
  const fields = self.root.querySelectorAll("[data-wizard-field]");
  fields.forEach(function (field) {
    field.addEventListener("input", function () {
      self.scheduleSave();
    });
    field.addEventListener("blur", function () {
      clearTimeout(self._debounceTimer);
      self.flush({ quiet: true });
    });
  });
  // iOS Safari 는 앱을 떠날 때 beforeunload 를 빠뜨리기도 해서 pagehide · visibilitychange 도 함께 듣는다.
  function keepaliveSave() {
    const now = Date.now();
    if (self._lastKeepaliveAt && now - self._lastKeepaliveAt < 250) {
      return;
    }
    self._lastKeepaliveAt = now;
    if (!self.draftKey || self._submitted) {
      return;
    }
    if (self._unchangedSinceOpen()) {
      return; // 연 그대로 떠남 — 빈 행도, [복구] 전 덮어쓰기도 만들지 않는다
    }
    if (self._debounceTimer) {
      clearTimeout(self._debounceTimer);
      self._debounceTimer = null;
    }
    const text = JSON.stringify(self._body());
    if (self._loading || navigator.onLine === false) {
      self._keep(text);
      self._unsent = true;
      self._queuedFlush = self._saving;
      return;
    }
    if (self._saving) {
      // 가던 저장이 화면을 떠나며 끊길 수 있어 한 번 더 보낸다. 겹쳐 가도 서버가 하나로 받는다.
      self._keep(text);
      self._queuedFlush = true;
      fetch(API_BASE, {
        method: "PUT", credentials: "same-origin", keepalive: true, headers: self._headers(true), body: text,
      }).catch(function () { /* 기기에 남긴 사본이 다음에 간다. */ });
      return;
    }
    self.flush({ keepalive: true, quiet: true });
  }
  window.addEventListener("beforeunload", keepaliveSave);
  window.addEventListener("pagehide", keepaliveSave);
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") {
      keepaliveSave();
    } else {
      self._resend();
    }
  });
  window.addEventListener("online", function () {
    self._resend();
  });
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

  FomsDraftClient.prototype._markSubmitted = _markSubmitted;

  FomsDraftClient.prototype.submitOrder = submitOrder;

  FomsDraftClient.prototype.applyRemote = applyRemote;

  offer('FomsDraftClient', FomsDraftClient, { forOldScripts: true });
}
