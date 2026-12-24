/**
 * OrderDraft autosave client (P1-03).
 * debounce 1000ms + blur + sendBeacon on unload + 5min idle safety.
 */
(function () {
  "use strict";

  var DEBOUNCE_MS = 1000;
  var IDLE_MS = 5 * 60 * 1000;
  var API_BASE = "/api/erp/order-draft";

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
  FomsDraftClient.prototype.markBaseline = function () {
    var payload = this.getPayload() || {};
    this._baseline = JSON.stringify(payload.data || {});
  };

  /** 연 뒤로 아무것도 안 바뀌어 보낼 것이 없는가. */
  FomsDraftClient.prototype._unchangedSinceOpen = function () {
    if (this._unsent || this._guardOff || this._baseline === null) {
      return false;
    }
    var payload = this.getPayload() || {};
    return JSON.stringify(payload.data || {}) === this._baseline;
  };

  FomsDraftClient.prototype._headers = function (json) {
    var headers = { "Content-Type": "application/json" };
    if (this.updatedAt) {
      headers["X-If-Match"] = this.updatedAt;
    }
    return headers;
  };

  FomsDraftClient.prototype.load = function () {
    var self = this;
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
  };

  // 기기에 사본을 두고 다시 보내는 일은 draft-device.js 가 아래 것들을 갈아 끼워 한다.
  FomsDraftClient.prototype._keep = function () { return Promise.resolve(0); };
  FomsDraftClient.prototype._saved = function () { this._unsent = false; };
  FomsDraftClient.prototype._notSaved = function () {
    this._unsent = true;
    this._showAutosave("저장 안 됨", true);
    return false;
  };
  FomsDraftClient.prototype._stopTrying = function () { this._unsent = false; };
  FomsDraftClient.prototype._forgetKept = function () { this._unsent = false; return Promise.resolve(); };

  FomsDraftClient.prototype._sendInOrder = function (text, keepalive) { return this._send(text, keepalive); };
  FomsDraftClient.prototype._request = function (url, options, read) {
    return fetch(url, Object.assign({ credentials: "same-origin" }, options)).then(read);
  };

  /** 본문 하나를 보내고 답을 {kind, data} 로 가른다. */
  FomsDraftClient.prototype._send = function (text, keepalive) {
    var self = this;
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
        var trouble = res.status >= 500 || res.status === 408 || res.status === 429;
        return { kind: trouble ? "trouble" : "refused" };
      }, function (err) {
        return { kind: res.ok && err.name === "SyntaxError" ? "loggedOut" : "trouble" };
      });
    }).catch(function (err) {
      return { kind: err && err.name === "AbortError" ? "trouble" : "offline" };
    });
  };

  /** 답에 맞게 화면과 기기 사본을 정리하고 저장됐는지 돌려준다. kept 는 text 를 기기에 넣은 번호의 약속이다. */
  FomsDraftClient.prototype._finish = function (answer, text, kept) {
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
  };

  FomsDraftClient.prototype._body = function () {
    return {
      draft_key: this.draftKey,
      step: this.getStep(),
      payload: this.getPayload(),
    };
  };

  FomsDraftClient.prototype.flush = function (options) {
    var self = this;
    var opts = options || {};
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
    var text = JSON.stringify(self._body());
    if (opts.quiet && self._askedKey === self.updatedAt + text) {
      return Promise.resolve(false);
    }
    var kept = self._keep(text);
    if (self._saving) {
      self._queuedFlush = true;
      return self._flushPromise || Promise.resolve(false);
    }
    self._saving = true;
    function release(ok) {
      self._saving = false;
      var again = self._queuedFlush;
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
  };

  FomsDraftClient.prototype.scheduleSave = function () {
    var self = this;
    if (self._submitted) {
      return;
    }
    clearTimeout(self._debounceTimer);
    self._debounceTimer = setTimeout(function () {
      self.flush();
    }, DEBOUNCE_MS);
    self._resetIdle();
  };

  FomsDraftClient.prototype._resetIdle = function () {
    var self = this;
    clearTimeout(self._idleTimer);
    self._idleTimer = setTimeout(function () {
      self.flush({ quiet: true });
    }, IDLE_MS);
  };

  FomsDraftClient.prototype._showAutosave = function (text, warn) {
    var el = document.getElementById("foms-wizard-autosave");
    if (!el) {
      return;
    }
    el.textContent = text;
    el.classList.toggle("is-warning", !!warn);
    el.classList.add("is-visible");
    setTimeout(function () {
      el.classList.remove("is-visible");
    }, 2500);
  };

  /** 못 보낸 것이 있으면 지금 화면 내용으로 다시 저장한다. */
  FomsDraftClient.prototype._resend = function () {
    if (this._unsent && document.visibilityState !== "hidden") this.flush({ quiet: true });
  };

  FomsDraftClient.prototype.bindAutosave = function () {
    var self = this;
    var fields = self.root.querySelectorAll("[data-wizard-field]");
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
      var now = Date.now();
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
      var text = JSON.stringify(self._body());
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
  };

  FomsDraftClient.prototype.deleteDraft = function () {
    if (!this.draftKey) return Promise.resolve(true);
    return this._request(API_BASE + "?key=" + encodeURIComponent(this.draftKey), { method: "DELETE" }, function (res) {
      return res.json();
    }).then(function (body) {
      return !!(body && body.success);
    }).catch(function () {
      return false;
    });
  };

  /** 제출 성공 뒤 남은 저장 예약을 끄고 이후 저장 경로를 닫는다(유령 초안 방지). */
  FomsDraftClient.prototype._markSubmitted = function () {
    this._submitted = true;
    clearTimeout(this._debounceTimer);
    clearTimeout(this._idleTimer);
    this._queuedFlush = false;
    return this._forgetKept();
  };

  FomsDraftClient.prototype.submitOrder = function () {
    var self = this;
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
        return res.json().then(function (data) {
          var result = { status: res.status, data: data };
          if (res.ok && data && data.success) {
            self._submitResult = result;
            return self._markSubmitted().then(function () { return result; });
          }
          return result;
        });
      });
  };

  FomsDraftClient.prototype.applyRemote = function (remote) {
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
  };

  window.FomsDraftClient = FomsDraftClient;
})();
