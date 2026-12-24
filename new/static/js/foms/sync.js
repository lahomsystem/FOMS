/**
 * 끊긴 동안 누른 저장을 기기(IndexedDB)에 넣고 지우는 곳 + 서비스 워커 등록.
 * 넣어 둔 것을 다시 보내는 일은 offline-queue.js 가 한다.
 */
(function () {
  "use strict";

  var DB_NAME = "foms-offline-v1";
  var STORE = "pending-writes";
  var HOLD_LOCK = "foms-offline-hold:";
  var STORE_WAIT_MS = 1000;
  var heldHere = {};
  // 초안을 적는 화면이 열려 있는 동안 열어 두는 DB. 떠나는 순간에는 새로 열 틈이 없어 적은 글을 놓친다.
  var kept = null;

  function openDb() {
    return new Promise(function (resolve, reject) {
      var req = indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = function () {
        req.result.createObjectStore(STORE, { keyPath: "id", autoIncrement: true });
      };
      req.onsuccess = function () {
        resolve(req.result);
      };
      req.onerror = function () {
        reject(req.error);
      };
    });
  }

  function closeKept() {
    if (kept) kept.close();
    kept = null;
  }

  function keepDbOpen() {
    return openDb().then(function (db) {
      closeKept();
      kept = db;
      db.onversionchange = closeKept;
      db.onclose = function () { kept = null; };
    }).catch(function () {
      /* 미리 열지 못하면 넣을 때마다 연다. */
    });
  }

  /** 열어 둔 DB 가 있으면 그것으로, 없거나 끊겼으면 새로 열어 트랜잭션을 만든다. */
  function begin(mode) {
    if (kept) {
      try {
        return Promise.resolve({ tx: kept.transaction(STORE, mode), db: null });
      } catch (e) {
        closeKept();
      }
    }
    return openDb().then(function (db) {
      return { tx: db.transaction(STORE, mode), db: db };
    });
  }

  /** 트랜잭션 하나를 열어 work(store) 를 하고, 끝난 뒤 work 가 돌려준 요청의 결과를 준다. */
  function inStore(mode, work) {
    return begin(mode).then(function (opened) {
      return new Promise(function (resolve, reject) {
        var tx = opened.tx;
        var req = work(tx.objectStore(STORE));
        tx.oncomplete = function () {
          resolve(req ? req.result : undefined);
        };
        tx.onerror = tx.onabort = function () {
          reject(tx.error);
        };
      }).finally(function () {
        if (opened.db) opened.db.close();
      });
    });
  }

  /** 기기 저장소는 드물게 끝내 답하지 않는다. ms 안에 끝나지 않으면 실패로 쳐서 기다리던 일이 이어지게 한다. */
  function within(promise, ms) {
    return Promise.race([promise, new Promise(function (resolve, reject) {
      setTimeout(reject, ms, new Error("no answer in " + ms + "ms"));
    })]);
  }

  function inStoreSoon(mode, work) {
    return within(inStore(mode, work), STORE_WAIT_MS);
  }

  function currentSubject() {
    var cfg = document.getElementById("foms-sw-config");
    return (cfg && cfg.getAttribute("data-foms-subject")) || "";
  }

  /** 기기에 넣을 수 있는 보통 객체로 바꾼다. CSRF 값은 보낼 때 새로 붙으므로 뺀다. */
  function plainHeaders(headers) {
    var out = {};
    new Headers(headers || {}).forEach(function (value, name) {
      if (name !== "x-csrf-token") out[name] = value;
    });
    return out;
  }

  function notify(failed) {
    try {
      window.dispatchEvent(new CustomEvent("foms:sync-changed", {
        detail: { source: "flush", failed: failed },
      }));
    } catch (e) {
      /* CustomEvent 미지원 — 배지 갱신만 빠진다. */
    }
  }

  /** key 가 같은 내 것을 지운다. upto 를 주면 그 번호까지만, since 를 주면 그 시각부터 넣은 것만 지운다. */
  function dropKey(store, key, upto, since) {
    var subject = currentSubject();
    store.openCursor().onsuccess = function (ev) {
      var cursor = ev.target.result;
      if (!cursor) return;
      var item = cursor.value;
      var mine = item.key === key && item.subject === subject;
      if (mine && !(item.id > upto) && !(item.createdAt < since)) cursor.delete();
      cursor.continue();
    };
  }

  /** 기기에 넣고, 다 넣은 뒤 그 번호를 준다. */
  window.fomsOfflineQueueWrite = function (entry) {
    var item = Object.assign({ createdAt: Date.now(), subject: currentSubject() }, entry || {});
    item.headers = plainHeaders(item.headers);
    return inStore("readwrite", function (store) {
      var req = store.add(item);
      if (item.key) {
        req.onsuccess = function () {
          dropKey(store, item.key, req.result - 1, item.since);
        };
      }
      return req;
    }).then(function (id) {
      if (window.fomsOfflineStore.onAdded) window.fomsOfflineStore.onAdded();
      return id;
    });
  };

  window.fomsOfflineEnabled = function () {
    return window.FOMS_OFFLINE_SW_ENABLED === true || !!document.querySelector("[data-offline-sw='true']");
  };

  /**
   * options.key 를 주면 같은 key 로 넣어 둔 옛것을 새것으로 갈아 끼운다(options.since 앞의 것은 남긴다).
   * options.earlier 는 보냈지만 답을 받지 못한 앞 본문들이다.
   */
  window.fomsOfflineEnqueueRequest = function (url, options) {
    if (!window.fomsOfflineEnabled() || !window.fomsOfflineQueueWrite) {
      return Promise.reject(new Error("offline queue disabled"));
    }
    options = options || {};
    return window.fomsOfflineQueueWrite({
      url: url,
      method: options.method || "GET",
      headers: options.headers || {},
      body: options.body || null,
      key: options.key || null,
      earlier: options.earlier || [],
      since: options.since || 0,
    });
  };

  /** key 로 넣어 둔 것을 지운다. upto 와 since 는 dropKey 와 같다. */
  window.fomsOfflineForget = function (key, upto, since) {
    return inStore("readwrite", function (store) {
      dropKey(store, key, upto, since);
    }).then(function () {
      notify(false);
    }).catch(function (err) {
      console.warn("[foms-sync] forget failed", err);
    });
  };

  function readAll() {
    return inStoreSoon("readonly", function (store) { return store.getAll(); });
  }

  function remove(id) {
    return inStoreSoon("readwrite", function (store) { store.delete(id); });
  }

  /** 아직 남아 있는 것에만 표시를 남긴다. 그사이 지워진 것을 되살리지 않는다. */
  function mark(id, changes) {
    return inStoreSoon("readwrite", function (store) {
      store.get(id).onsuccess = function (ev) {
        if (ev.target.result) store.put(Object.assign(ev.target.result, changes));
      };
    });
  }

  /** key 로 넣어 둔 내 것 가운데 가장 나중 것. 없으면 null. */
  function newest(key) {
    return readAll().then(function (items) {
      return items.filter(function (item) {
        return item.key === key && item.subject === currentSubject();
      }).pop() || null;
    });
  }

  /**
   * 화면이 스스로 저장할 key 라서 큐가 보내지 않게 잡아 둔다. 다른 탭도 알도록 Web Lock 을 함께 잡고,
   * 탭이 닫히면 저절로 풀린다.
   */
  window.fomsOfflineHold = function (key) {
    if (heldHere[key]) return;
    heldHere[key] = true;
    if (!navigator.locks) return;
    navigator.locks.request(HOLD_LOCK + key, { mode: "shared" }, function () {
      return new Promise(function () {});
    }).catch(function () {
      /* 잠금을 못 잡아도 이 탭 안에서는 held 가 막는다. */
    });
  };

  function isHeld(key) {
    if (!key) return Promise.resolve(false);
    if (heldHere[key]) return Promise.resolve(true);
    if (!navigator.locks) return Promise.resolve(false);
    return navigator.locks.query().then(function (found) {
      return (found.held || []).some(function (lock) {
        return lock.name === HOLD_LOCK + key;
      });
    });
  }

  /** offline-queue.js 와 draft-device.js 가 함께 쓰는 도구. onAdded 는 offline-queue.js 가 채운다. */
  window.fomsOfflineStore = Object.assign(window.fomsOfflineStore || {}, {
    run: inStoreSoon, within: within, keepOpen: keepDbOpen, subject: currentSubject, plainHeaders: plainHeaders, notify: notify,
    all: readAll, remove: remove, mark: mark, newest: newest, isHeld: isHeld,
  });

  // SW 등록 SSOT — 전 페이지(데스크톱 포함)에서 이 helper 한 곳만
  // navigator.serviceWorker.register 를 호출한다(a2hs-prompt / mobile-push 는 경유).
  // Promise<ServiceWorkerRegistration|null> 을 반환하고, 진행 중/완료된 등록
  // Promise 를 window 스코프에 캐시해 중복 register 와 fragment 재실행 재등록을 막는다.
  // offline flag 와 독립적으로 호출 가능(web push 켜기 flow 가 직접 확보).
  window.fomsRegisterServiceWorker = function () {
    if (!("serviceWorker" in navigator)) return Promise.resolve(null);
    if (window.__fomsSwRegistrationPromise) return window.__fomsSwRegistrationPromise;
    window.__fomsSwRegistrationPromise = navigator.serviceWorker
      .register("/static/sw.js", { scope: "/" })
      .then(function (registration) {
        // 구 SW 잔존 창 단축(iOS 완화): register() 는 기존 등록이 있으면 그대로 반환하므로
        // update() 로 새 sw.js 바이트 검사를 명시 트리거해야 구 SW 가 브라우저 기본 갱신
        // 주기까지 살아남는 창(무스타일 렌더 잔존 구멍 2)을 단축한다. best-effort —
        // 실패해도 등록 자체는 유효하므로 삼킨다(등록 SSOT 는 그대로 register 1회 유지).
        if (registration && typeof registration.update === "function") {
          Promise.resolve(registration.update()).catch(function () {
            /* 갱신 실패는 등록 유효성과 무관 — 무시 */
          });
        }
        return registration;
      })
      .catch(function (err) {
        // 실패 시 캐시를 비워 다음 호출에서 재시도 가능하게 한다(무등록 방지).
        window.__fomsSwRegistrationPromise = null;
        console.warn("[foms-sync] service worker registration failed", err);
        return null;
      });
    return window.__fomsSwRegistrationPromise;
  };

  if (window.__FOMS_SYNC_BOUND) return;
  window.__FOMS_SYNC_BOUND = true;

  // Subject(로그인 사용자) 통지 — SW 가 subject 변경 시 API 캐시를 purge 한다(공유 기기에서
  // 이전 사용자 PII 잔존 0). subject 는 layout 이 노출한 #foms-sw-config[data-foms-subject]
  // 에서 읽는다. controller/구성 미노출 페이지에서는 no-op(구성 없으면 거짓 purge 방지 위해
  // 전송 생략). 로그인→다른 사용자 로그인 전이는 subject 변화로 SW 가 감지한다.
  function fomsPostSubjectToSw() {
    if (!("serviceWorker" in navigator)) return;
    var cfg = document.getElementById("foms-sw-config");
    if (!cfg) return;
    var controller = navigator.serviceWorker.controller;
    if (!controller) return;
    controller.postMessage({
      type: "foms-subject",
      subject: cfg.getAttribute("data-foms-subject") || "",
    });
  }

  document.addEventListener("DOMContentLoaded", fomsPostSubjectToSw);
  if ("serviceWorker" in navigator) {
    // 새 SW 가 제어권을 잡는 순간(controller null→활성)에도 subject 를 재통지한다.
    navigator.serviceWorker.addEventListener("controllerchange", fomsPostSubjectToSw);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var root = document.querySelector("[data-erp-mobile-shell][data-offline-sw='true']");
    if (!root) return;
    window.fomsRegisterServiceWorker();
  });
})();
