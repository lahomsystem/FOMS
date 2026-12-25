/** 주문서 옆에 견적 계산 화면을 나란히 연다. */

function ready(fn: () => void): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", fn, { once: true });
  } else {
    fn();
  }
}

function getCustomerName(): string {
  const erpCustomer = document.getElementById("erp-customer-name") as HTMLInputElement | null;
  if (erpCustomer && erpCustomer.value) {
    return erpCustomer.value.trim();
  }
  const legacyCustomer = document.getElementById("customer_name") as HTMLInputElement | null;
  return legacyCustomer && legacyCustomer.value ? legacyCustomer.value.trim() : "";
}

function buildFrameSrc(frame: HTMLIFrameElement): string {
  const base = frame.getAttribute("data-src") || "/wdcalculator?embedded=1";
  const url = new URL(base, window.location.origin);
  url.searchParams.set("embedded", "1");
  const customerName = getCustomerName();
  if (customerName) {
    url.searchParams.set("customer_name", customerName);
  }
  return url.pathname + url.search + url.hash;
}

function postCustomerName(frame: HTMLIFrameElement): void {
  if (!frame || !frame.contentWindow) {
    return;
  }
  frame.contentWindow.postMessage(
    {
      type: "foms:wdc:set-customer-name",
      customerName: getCustomerName(),
    },
    window.location.origin
  );
}

interface Split {
  shell: HTMLElement;
  pane: HTMLElement;
  frame: HTMLIFrameElement;
  toggle: HTMLElement;
}

function findSplit(): Split | null {
  const shell = document.getElementById("erpEditShell");
  const pane = document.getElementById("erpWdcSplitPane");
  const frame = document.getElementById("erpWdcSplitFrame") as HTMLIFrameElement | null;
  const toggle = document.getElementById("erpWdcSplitToggle");
  return shell && pane && frame && toggle ? { shell, pane, frame, toggle } : null;
}

function setOpen({ shell, pane, frame, toggle }: Split, nextOpen: boolean): void {
  shell.classList.toggle("is-wdc-split-open", nextOpen);
  pane.classList.toggle("d-none", !nextOpen);
  toggle.setAttribute("aria-expanded", nextOpen ? "true" : "false");
  // 단추 안의 span 은 화면에 늘 있다.
  toggle.querySelector("span")!.textContent = nextOpen ? "계산기 닫기" : "계산기 같이 보기";

  if (nextOpen && !frame.getAttribute("src")) {
    frame.setAttribute("src", buildFrameSrc(frame));
  } else if (nextOpen) {
    postCustomerName(frame);
  }
}

function bindFrameLoad(frame: HTMLIFrameElement): void {
  const loadingWrap = document.getElementById("erpWdcSplitLoading");
  frame.addEventListener("load", function () {
    const frameWrap = frame.closest(".erp-wdc-split-frame-wrap");
    if (frameWrap) {
      frameWrap.classList.add("is-loaded");
    }
    if (loadingWrap) {
      loadingWrap.setAttribute("aria-hidden", "true");
    }
    postCustomerName(frame);
  });
}

function splitWhenReady(): void {
  const split = findSplit();
  if (!split) {
    return;
  }
  const { shell, frame, toggle } = split;
  const closeBtn = document.getElementById("erpWdcSplitClose");
  const customerInput = document.getElementById("erp-customer-name");

  toggle.addEventListener("click", function () {
    setOpen(split, !shell.classList.contains("is-wdc-split-open"));
  });

  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      setOpen(split, false);
    });
  }

  bindFrameLoad(frame);

  if (customerInput) {
    customerInput.addEventListener("input", function () {
      if (shell.classList.contains("is-wdc-split-open")) {
        postCustomerName(frame);
      }
    });
  }
}

export function startWdcSplit(): void {
  const page = window as Window & { __erpWdcSplitBound?: boolean };
  if (page.__erpWdcSplitBound) {
    return;
  }
  page.__erpWdcSplitBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  ready(splitWhenReady);
}
