/**
 * 목록 옆에 주문 화면을 여는 나눠 보기(폭 992~1365 의 PC 창). 주문 화면은 iframe 에 연다 — 화면 조각을 이 문서에 끼워
 * 넣으면 주문 화면 스크립트가 준비를 못 해 [저장] · [AS 접수]가 눌리지 않는다(2026-12-25).
 */
(function () {
  "use strict";

  function init() {
    var root = document.querySelector("[data-foms-split-shell]");
    if (!root) return;

    var list = root.querySelector("[data-foms-master-list]");
    var detail = root.querySelector("[data-foms-split-detail]");
    var frame = root.querySelector("[data-foms-split-frame]");
    if (!list || !detail || !frame) return;

    function say(text) {
      var line = detail.querySelector("[data-foms-split-detail-placeholder] p");
      if (line) line.textContent = text;
    }

    list.addEventListener("click", function (ev) {
      var card = ev.target.closest("[data-foms-master-card]");
      if (!card) return;
      // Ctrl · 가운데 클릭은 새 탭으로 여는 손짓이라 브라우저에 맡긴다(card 의 href 는 온전한 주문 화면).
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
      ev.preventDefault();

      var kv = detail.querySelector("[data-foms-split-detail-kv]");
      if (kv) {
        kv.hidden = false;
        var map = {
          customer: card.getAttribute("data-customer"),
          stage: card.getAttribute("data-stage"),
          phone: card.getAttribute("data-phone"),
          address: card.getAttribute("data-address"),
          manager: card.getAttribute("data-manager"),
        };
        Object.keys(map).forEach(function (key) {
          var node = kv.querySelector('[data-foms-split-kv="' + key + '"]');
          if (node) node.textContent = map[key] || "-";
        });
      }

      list.querySelectorAll("[data-foms-master-card].is-active").forEach(function (el) {
        el.classList.remove("is-active");
      });
      card.classList.add("is-active");

      // 옆 칸이 저장한 뒤 이 화면(document.referrer)으로 돌아오므로, 고른 주문을 주소에 먼저 적는다.
      var url = new URL(window.location.href);
      url.searchParams.set("order", card.getAttribute("data-order-id"));
      window.history.replaceState({}, "", url.toString());

      var href = card.getAttribute("data-detail-href");
      if (!href) {
        say("주문 화면을 열 권한이 없어 요약만 보여 줍니다.");
        return;
      }
      say("주문 상세 로딩 중…");
      detail.classList.remove("is-loaded");
      // src 를 바꾸면 주문을 고를 때마다 [뒤로]에 한 칸씩 쌓인다.
      frame.contentWindow.location.replace(href);
    });

    // 옆 칸 안에서 다른 화면(계산기 · 대시보드 · 로그인 …)으로 옮겨 가면 창 전체를 그 화면으로 옮긴다.
    // 칸이 옮겨 간 기록을 갈아 끼운다(replace) — 그대로 두면 [뒤로]를 눌러도 다시 그 화면으로 간다.
    frame.addEventListener("load", function () {
      var at = frame.contentWindow.location;
      if (at.href === "about:blank") return;
      if (new URLSearchParams(at.search).get("pane") === "1") detail.classList.add("is-loaded");
      else if (detail.classList.contains("is-loaded") || at.pathname === "/login") window.location.replace(at.href);
      // 주문 화면이 열리지 않고 되돌려졌다(그사이 지워진 주문 등). 창까지 옮기면 목록을 쓸 수 없다.
      else say("이 주문은 열 수 없습니다. 목록을 새로 고쳐 주세요.");
    });

    var params = new URLSearchParams(window.location.search);
    var activeId = params.get("order");

    // Populate the detail pane on load so no tablet size shows an empty
    // placeholder: select the ?order card if present, else the first card.
    // Guarded to when the split is actually visible (tablet band) — on phone
    // and desktop the split shell is display:none (offsetParent null), so skip
    // and avoid a wasted detail fetch.
    function selectInitial() {
      if (root.offsetParent === null) return;
      var target = activeId
        ? list.querySelector('[data-order-id="' + activeId + '"]')
        : null;
      if (!target) target = list.querySelector("[data-foms-master-card]");
      if (target) target.click();
    }
    selectInitial();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
