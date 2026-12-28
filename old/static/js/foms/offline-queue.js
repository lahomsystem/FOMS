/**
 * 끊긴 동안 기기에 모아 둔 저장(sync.js)을 다시 이어지면 보낸다.
 *
 * 지금은 초안만 넣는다. 두 번 가면 두 건이 되는 저장은 넣지 않는다.
 * 누른 차례대로 하나씩 보내고, 서버가 받았다고 답한 것만 지운다. 보내지 않기로 한 것은 알리고
 * [확인]을 받은 뒤에 지운다. 여러 탭이 함께 이어져도 잠금(Web Locks)을 잡은 한 탭만 보낸다.
 */
(function () {
  "use strict";

  var device = window.fomsOfflineStore;
  if (!device || !device.within || window.__FOMS_OFFLINE_QUEUE_BOUND) return;
  window.__FOMS_OFFLINE_QUEUE_BOUND = true;

  var DAY_MS = 24 * 60 * 60 * 1000;
  var RETRY_MS = 60 * 1000;
  var SEND_TIMEOUT_MS = 15 * 1000;
  var FLUSH_LOCK = "foms-offline-flush";
  var DRAFT_API = "/api/erp/order-draft";
  var OLD_AUTOSAVE = "/api/orders/erp/draft/autosave";

  var running = null;
  var askedAgain = false;
  var retryTimer = null;
  var sentCount = 0;

  /** 답을 "sent"(받았다) · "conflict"(다른 내용이 있다) · "refused"(받지 않았다) · "stop"(남기고 멈춘다)으로 가른다. */
  function readAnswer(res) {
    var later = res.status === 401 || res.status === 403 || res.status === 408 ||
      res.status === 429 || res.status >= 500;
    if (res.redirected || later) return { kind: "stop" };
    if (!res.ok) return { kind: res.status === 409 ? "conflict" : "refused" };
    return res.json().then(function (data) {
      if (!data || data.success === false) return { kind: "refused" };
      return { kind: "sent", unchanged: data.unchanged === true, updatedAt: data.updated_at };
    }, function () {
      return { kind: "stop" };
    });
  }

  function send(item, body, ifMatch, deadline) {
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, Math.min(SEND_TIMEOUT_MS, deadline - Date.now()));
    var headers = Object.assign({ "content-type": "application/json" }, device.plainHeaders(item.headers));
    if (ifMatch) headers["x-if-match"] = ifMatch;
    headers["x-foms-late"] = "1";
    return fetch(item.url, {
      method: item.method || "PUT",
      headers: headers,
      body: body || null,
      credentials: "same-origin",
      signal: controller.signal,
    }).then(readAnswer).catch(function () {
      return { kind: "stop" };
    }).finally(function () {
      clearTimeout(timer);
    });
  }

  /**
   * 답을 못 받은 앞 본문이 있으면 그것부터 다시 보내고 마지막에 item 의 본문을 보낸다.
   * 서버가 앞 본문을 이미 갖고 있으면 새 표식을 받으므로, 내 글끼리 충돌하지 않는다.
   */
  function sendInOrder(item, deadline) {
    var bodies = (item.earlier || []).filter(function (body) { return body !== item.body; }).concat(item.body);
    var ifMatch = null;
    return bodies.reduce(function (chain, body) {
      return chain.then(function (before) {
        if (before && before.kind === "stop") return before;
        return send(item, body, ifMatch, deadline).then(function (answer) {
          if (answer.updatedAt) ifMatch = answer.updatedAt;
          return answer;
        });
      });
    }, Promise.resolve(null));
  }

  function settle(item, answer, ctx) {
    var ids = [item.id].concat(item.older || []);
    if (answer.kind === "stop") {
      ctx.failed = true;
      ctx.left += 1;
      return null;
    }
    if (answer.kind === "sent") {
      if (!answer.unchanged) sentCount += 1;
      return Promise.all(ids.map(device.remove));
    }
    var state = answer.kind === "conflict" && item.key ? "conflict" : "refused";
    return Promise.all(ids.map(function (id) {
      ctx.notices[id] = item.subject ? state : "unknown";
      return device.mark(id, { state: state, told: false });
    }));
  }

  function sendIfStillThere(item, ctx) {
    return device.run("readonly", function (store) { return store.get(item.id); }).then(function (still) {
      if (!still) return null;
      if (ctx.failed || Date.now() >= ctx.deadline) {
        ctx.left += 1;
        return null;
      }
      return sendInOrder(item, ctx.deadline).then(function (answer) {
        return settle(item, answer, ctx);
      });
    });
  }

  function isExpired(item) {
    return !(Date.now() - item.createdAt < DAY_MS);
  }

  function bodyOf(item) {
    try {
      return JSON.parse(item.body) || {};
    } catch (e) {
      return {};
    }
  }

  /**
   * 새 코드로 바뀌기 전에 연 화면은 초안을 사람 표시 없이, 저장할 때마다 하나씩 쌓았다. 초안마다 마지막 것
   * 하나로 묶고, 서버가 앞의 것을 이미 받았을 수 있어 앞 본문부터 보낸다. 남의 초안이면 서버가 받지 않는다.
   */
  function joinOldDrafts(items) {
    var last = {};
    items.forEach(function (item) {
      var draftKey = bodyOf(item).draft_key;
      var known = item.subject || item.state || isExpired(item);
      if (known || item.url !== DRAFT_API || !draftKey) return;
      if (!device.plainHeaders(item.headers)["x-if-match"]) return;
      var before = last[draftKey];
      item.key = "order-draft:" + draftKey;
      item.older = before ? before.older.concat(before.id) : [];
      item.earlier = before ? before.earlier.concat(before.body) : [];
      if (before) before.joined = true;
      last[draftKey] = item;
    });
    return items.filter(function (item) { return !item.joined; });
  }

  /** 하나를 살펴 보내거나, 알릴 것에 넣거나, 남긴다. 한번 멈추면 뒤의 것은 차례를 지키려고 보내지 않는다. */
  function handle(item, ctx) {
    var expired = isExpired(item);
    if (!item.subject && !item.older) {
      if (String(item.url).indexOf(OLD_AUTOSAVE) !== -1) return device.remove(item.id);
      ctx.notices[item.id] = "unknown";
      return null;
    }
    if (item.subject && item.subject !== ctx.subject) return expired ? device.remove(item.id) : null;
    if (ctx.only && item.key !== ctx.only) return null;
    return device.isHeld(item.key).then(function (held) {
      if (held) return null;
      if (!expired && !item.state) return sendIfStillThere(item, ctx);
      if (expired) ctx.notices[item.id] = "old";
      else if (!item.told) ctx.notices[item.id] = item.state;
      return null;
    });
  }

  function customerName(item) {
    var payload = bodyOf(item).payload || {};
    return String((payload.data || {}).customer_name || "").trim();
  }

  /** 어느 주문인지까지 적은 알림 글. 사람 표시가 없는 것은 남의 것일 수 있어 이름을 적지 않는다. */
  function notSavedText(items, kinds) {
    function line(wanted, before, after) {
      var found = items.filter(function (item) { return wanted.indexOf(kinds[item.id]) !== -1; });
      var names = found.map(customerName).filter(function (name, i, all) {
        return name && all.indexOf(name) === i;
      });
      if (!found.length) return "";
      if (!after) return before.replace("#", found.length);
      return before.replace("#", found.length) + " " +
        (names.length ? names.join(", ") + " 님 주문을" : "적던 주문을") + after;
    }
    return [
      line(["conflict", "refused"], "저장하지 못한 내용이 #건 있습니다.", " 확인해 주세요."),
      line(["old"], "하루가 지난 내용 #건은 저장하지 않았습니다.", " 확인하고, 빠진 내용이 있으면 다시 적어 주세요."),
      line(["unknown"], "예전에 저장하지 못한 내용 #건은 누가 적었는지 알 수 없어 저장하지 않았습니다."),
    ].filter(Boolean).join("\n");
  }

  /** 보내지 않은 것을 알리고, [확인]을 받은 뒤에 지운다. 충돌한 것은 열어서 고를 수 있게 하루 동안 남긴다. */
  function tellNotSaved(ctx) {
    if (ctx.only || document.visibilityState !== "visible" || !Object.keys(ctx.notices).length) return null;
    return device.all().then(function (items) {
      var left = items.filter(function (item) { return ctx.notices[item.id]; });
      if (!left.length) return null;
      window.alert(notSavedText(left, ctx.notices));
      return Promise.all(left.map(function (item) {
        return ctx.notices[item.id] === "conflict" ? device.mark(item.id, { told: true }) : device.remove(item.id);
      }));
    });
  }

  function drain(only, deadline) {
    var ctx = { failed: false, left: 0, notices: {}, only: only, deadline: deadline, subject: device.subject() };
    return device.all().then(function (items) {
      return joinOldDrafts(items).reduce(function (chain, item) {
        return chain.then(function () { return handle(item, ctx); });
      }, Promise.resolve());
    }).then(function () {
      return tellNotSaved(ctx);
    }).then(function () { return ctx; });
  }

  /** 잘 보낸 것은 잠깐 뜨는 글로만 알린다. 안 보이는 탭이면 다시 볼 때까지 미룬다. */
  function tellSent() {
    if (!sentCount || document.visibilityState !== "visible") return;
    var text = "인터넷이 끊긴 동안 적은 내용 " + sentCount + "건을 저장했습니다.";
    sentCount = 0;
    if (window.fomsShowToast) window.fomsShowToast(text);
  }

  function retryLater() {
    if (retryTimer) return;
    retryTimer = setTimeout(function () {
      retryTimer = null;
      if (document.visibilityState === "visible") flush();
    }, RETRY_MS);
  }

  function run(only, deadline) {
    function work(lock) {
      return lock === null ? { failed: false, left: 1 } : drain(only, deadline);
    }
    var locked = navigator.locks
      ? navigator.locks.request(FLUSH_LOCK, only ? {} : { ifAvailable: true }, work)
      : work();
    return Promise.resolve(locked).catch(function (err) {
      console.warn("[foms-sync] flush failed", err);
      return { failed: true, left: 1 };
    }).then(function (result) {
      running = null;
      if (only) window.fomsOfflineHold(only);
      if (result.left) retryLater();
      tellSent();
      device.notify(result.failed);
      // 보내는 사이에 다시 이어졌으면 앞의 끊김에 걸려 남은 것이 있을 수 있어 한 번 더 본다.
      if (askedAgain) {
        askedAgain = false;
        flush();
      }
      return result;
    });
  }

  function flush(only, deadline) {
    if (!navigator.onLine) retryLater();
    if (!navigator.onLine || !device.subject() || !("indexedDB" in window)) {
      return Promise.resolve({ failed: false, left: 1 });
    }
    if (running) {
      if (!only) {
        askedAgain = true;
        return running;
      }
      return running.then(function () { return flush(only, deadline); });
    }
    running = run(only, deadline || Infinity);
    return running;
  }

  /**
   * 화면을 열 때 부른다. key 하나를 waitMs 안에서 보내 보고, 이 화면이 맡은 뒤 남아 있는 사본을 준다.
   * 남은 것이 없으면 null 이고, 제때 못 읽었거나 다른 탭이 같은 것을 열어 두었으면 실패한다. 반드시 끝난다.
   */
  window.fomsOfflineSendKey = function (key, waitMs) {
    var elsewhere = false;
    device.keepOpen();
    var tried = device.isHeld(key).then(function (held) {
      elsewhere = held;
      return held ? null : flush(key, Date.now() + waitMs);
    });
    return device.within(tried, waitMs).catch(function () {
      /* 시간 안에 못 보냈다. 남은 사본을 화면에 준다. */
    }).then(function () {
      window.fomsOfflineHold(key);
      if (elsewhere) throw new Error("open in another tab");
      return device.newest(key);
    });
  };

  device.onAdded = retryLater;

  window.addEventListener("online", function () { flush(); });
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState !== "visible") return;
    tellSent();
    flush();
  });
  document.addEventListener("DOMContentLoaded", function () {
    if (window.requestIdleCallback) window.requestIdleCallback(function () { flush(); }, { timeout: 5000 });
    else setTimeout(flush, 1500);
  });
})();
