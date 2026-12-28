/** 언제 저장할지 정한다. 적는 동안, 칸을 벗어날 때, 화면을 떠날 때, 다시 이어질 때. */
import { API_BASE, type FomsDraftClient } from './client';

const DEBOUNCE_MS = 1000;
const IDLE_MS = 5 * 60 * 1000;

export function scheduleSave(this: FomsDraftClient): void {
  const self = this;
  if (self._submitted) {
    return;
  }
  clearTimeout(self._debounceTimer ?? undefined);
  self._debounceTimer = setTimeout(function () {
    self.flush();
  }, DEBOUNCE_MS);
  self._resetIdle();
}

export function _resetIdle(this: FomsDraftClient): void {
  const self = this;
  clearTimeout(self._idleTimer ?? undefined);
  self._idleTimer = setTimeout(function () {
    self.flush({ quiet: true });
  }, IDLE_MS);
}

export function _showAutosave(text: string, warn?: boolean): void {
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
export function _resend(this: FomsDraftClient): void {
  if (this._unsent && document.visibilityState !== "hidden") this.flush({ quiet: true });
}

/** 가던 저장이 화면을 떠나며 끊길 수 있어 한 번 더 보낸다. 겹쳐 가도 서버가 하나로 받는다. */
function sendAgainWhileSaving(client: FomsDraftClient, text: string): void {
  client._keep(text);
  client._queuedFlush = true;
  fetch(API_BASE, {
    method: "PUT", credentials: "same-origin", keepalive: true, headers: client._headers(true), body: text,
  }).catch(function () { /* 기기에 남긴 사본이 다음에 간다. */ });
}

/** 화면을 떠날 때의 저장. 여러 이벤트가 잇달아 와도 250밀리초 안에서는 한 번만 한다. */
function saveOnLeave(client: FomsDraftClient): void {
  const now = Date.now();
  if (client._lastKeepaliveAt && now - client._lastKeepaliveAt < 250) {
    return;
  }
  client._lastKeepaliveAt = now;
  if (!client.draftKey || client._submitted) {
    return;
  }
  if (client._unchangedSinceOpen()) {
    return; // 연 그대로 떠남 — 빈 초안도, [복구] 전 덮어쓰기도 만들지 않는다
  }
  if (client._debounceTimer) {
    clearTimeout(client._debounceTimer);
    client._debounceTimer = null;
  }
  const text = JSON.stringify(client._body());
  if (client._loading || navigator.onLine === false) {
    client._keep(text);
    client._unsent = true;
    client._queuedFlush = client._saving;
    return;
  }
  if (client._saving) {
    sendAgainWhileSaving(client, text);
    return;
  }
  client.flush({ keepalive: true, quiet: true });
}

export function bindAutosave(this: FomsDraftClient): void {
  const self = this;
  const fields = self.root.querySelectorAll("[data-wizard-field]");
  fields.forEach(function (field) {
    field.addEventListener("input", function () {
      self.scheduleSave();
    });
    field.addEventListener("blur", function () {
      clearTimeout(self._debounceTimer ?? undefined);
      self.flush({ quiet: true });
    });
  });
  // iOS Safari 는 앱을 떠날 때 beforeunload 를 빠뜨리기도 해서 pagehide · visibilitychange 도 함께 듣는다.
  const leave = function () {
    saveOnLeave(self);
  };
  window.addEventListener("beforeunload", leave);
  window.addEventListener("pagehide", leave); // perf-ok: 마법사는 문서를 새로 여는 화면이라 한 번만 묶인다. 떠날 때까지 저장해야 해서 떼지 않는다
  document.addEventListener("visibilitychange", function () { // perf-ok: 마법사는 문서를 새로 여는 화면이라 한 번만 묶인다. 떠날 때까지 저장해야 해서 떼지 않는다
    if (document.visibilityState === "hidden") {
      leave();
    } else {
      self._resend();
    }
  });
  window.addEventListener("online", function () { // perf-ok: 마법사는 문서를 새로 여는 화면이라 한 번만 묶인다. 떠날 때까지 저장해야 해서 떼지 않는다
    self._resend();
  });
}
