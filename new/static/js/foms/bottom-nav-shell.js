/**
 * P3-01: ERP mobile bottom-nav tap feedback + active tab · header sync after fragment swap.
 */
(function () {
  "use strict";

  var NAV_PATH_MAP = [
    { id: "dashboard", prefix: "/erp/dashboard" },
    { id: "measurement", prefix: "/erp/measurement" },
    { id: "drawing_workbench", prefix: "/erp/drawing-workbench" },
    { id: "production", prefix: "/erp/production" },
    { id: "shipment", prefix: "/erp/shipment" },
    { id: "as", prefix: "/erp/as" },
    { id: "construction", prefix: "/erp/construction" },
    { id: "completion", prefix: "/erp/completion" },
    { id: "history", prefix: "/erp/history" },
    // 프리랜서 아래 탭 "내 수수료"(D30) — 빠져 있으면 화면을 읽은 뒤 강조가 지워졌다(11-08 점검).
    { id: "my_commission", prefix: "/erp/my-commission" },
  ];

  var NAV_LABELS = {
    dashboard: "대시보드",
    measurement: "실측",
    drawing_workbench: "도면",
    production: "생산",
    shipment: "출고",
    as: "AS",
    construction: "시공",
    completion: "완료",
    history: "이력",
    my_commission: "내 수수료",
  };

  function pathToNavId(pathname) {
    var best = null;
    NAV_PATH_MAP.forEach(function (row) {
      if (pathname === row.prefix || pathname.indexOf(row.prefix + "/") === 0) {
        if (!best || row.prefix.length > best.prefix.length) {
          best = row;
        }
      }
    });
    return best ? best.id : null;
  }

  function prefersReducedMotion() {
    try {
      return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (e) {
      return false;
    }
  }

  function playTapAck(el) {
    if (!el || prefersReducedMotion()) return;
    el.classList.remove("is-tap-ack");
    void el.offsetWidth;
    el.classList.add("is-tap-ack");
    function onEnd() {
      el.classList.remove("is-tap-ack");
      el.removeEventListener("animationend", onEnd);
    }
    el.addEventListener("animationend", onEnd);
    window.setTimeout(function () {
      el.classList.remove("is-tap-ack");
    }, 320);
  }

  function initBottomNavTapFeedback() {
    var nav = document.querySelector(".erp-mobile-bottom-nav");
    if (!nav || nav.getAttribute("data-tap-feedback") === "1") return;
    nav.setAttribute("data-tap-feedback", "1");
    nav.addEventListener(
      "pointerdown",
      function (ev) {
        if (ev.button !== 0) return;
        var item = ev.target.closest(".erp-mobile-bottom-nav__item");
        if (!item) return;
        playTapAck(item);
      },
      { passive: true }
    );
  }

  function syncMobileChrome(activeId, pathname) {
    var nav = document.querySelector(".erp-mobile-bottom-nav");
    if (nav) {
      nav.querySelectorAll(".erp-mobile-bottom-nav__item").forEach(function (el) {
        el.classList.remove("is-active");
        el.setAttribute("aria-current", "false");
      });
      if (activeId) {
        var link = nav.querySelector('[data-foms-nav-id="' + activeId + '"]');
        if (link) {
          link.classList.add("is-active");
          link.setAttribute("aria-current", "page");
        }
      }
    }
    var title = document.querySelector(".erp-mobile-shell-header__title");
    if (title && activeId && NAV_LABELS[activeId]) {
      title.textContent = NAV_LABELS[activeId];
    }
    if (pathname) {
      document.documentElement.setAttribute("data-foms-active-nav", activeId || "");
    }
  }

  function onFragmentSwapped(ev) {
    var shell = document.querySelector("[data-erp-mobile-shell]");
    if (!shell) return;
    // 하단 탭은 셸 조각 안에 있어 스왑마다 새로 들어온다 — 누름 반응도 새 탭 막대에 다시 단다.
    initBottomNavTapFeedback();
    var url = (ev && ev.detail && ev.detail.url) || window.location.href;
    var pathname = "";
    try {
      pathname = new URL(url, window.location.origin).pathname;
    } catch (e) {
      pathname = window.location.pathname;
    }
    syncMobileChrome(pathToNavId(pathname), pathname);
  }

  window.fomsSyncMobileBottomNav = syncMobileChrome;

  if (window.__FOMS_BOTTOM_NAV_SHELL_BOUND) return;
  window.__FOMS_BOTTOM_NAV_SHELL_BOUND = true;

  document.addEventListener("foms:erp-shell-fragment-swapped", onFragmentSwapped);
  document.addEventListener("DOMContentLoaded", function () {
    initBottomNavTapFeedback();
    syncMobileChrome(pathToNavId(window.location.pathname), window.location.pathname);
  });
  window.addEventListener("popstate", function () {
    syncMobileChrome(pathToNavId(window.location.pathname), window.location.pathname);
  });
})();
