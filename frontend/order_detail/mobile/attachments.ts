/** 휴대폰 주문 상세의 사진과 파일. */
import { ask, offer } from '../../shell/hub';

interface Preview {
  viewUrl: string;
  label: string;
  downloadUrl: string;
}

type Gallery = HTMLElement & { _fomsAttachmentPreviewBound?: boolean };

let listening = false;

function escapeHtml(text: string): string {
  if (!text) return "";
  const div = document.createElement("div");
  div.textContent = String(text);
  return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function ensureModalLifecycle(modalEl: Element | null): void {
  const bind = ask<(modal: Element, bodyId: string, options: object) => void>("fomsBindAttachmentPreviewModalZoomReset");
  if (!modalEl || typeof bind !== "function") return;
  bind(modalEl, "erp-attachment-preview-body", {});
}

function fillPreview(body: HTMLElement, viewUrl: string, label: string): void {
  body.innerHTML =
    '<img src="' +
    escapeHtml(viewUrl) +
    '" alt="' +
    escapeHtml(label) +
    '" class="img-fluid rounded erp-attachment-preview-img" draggable="false">' +
    '<div class="small text-muted mt-2 erp-attachment-preview-caption">' +
    escapeHtml(label) +
    "</div>";
}

/** 휴대폰에서는 사진 보기 전용 창(흐린 바탕 · 부드러운 확대)으로 연다. 열었으면 true. */
function openInPhoneViewer(viewUrl: string, downloadUrl: string, label: string): boolean {
  const isPhoneViewer = ask<() => boolean>("fomsIsMobileImageViewer");
  if (!isPhoneViewer || !isPhoneViewer()) return false;
  const files = [{ view_url: viewUrl, download_url: downloadUrl, filename: label }];
  // 휴대폰 뷰어라고 답하는 화면에는 뷰어도 실려 있다.
  window.GlobalImageViewer!.open!(files, 0);
  return true;
}

function openAttachmentPreview(opts: Preview): void {
  const modalEl = document.getElementById("erpAttachmentPreviewModal");
  const body = document.getElementById("erp-attachment-preview-body");
  const dl = document.getElementById("erp-attachment-preview-download") as HTMLAnchorElement | null;
  if (!modalEl || !body || !dl) return;

  const viewUrl = opts.viewUrl || "";
  if (!viewUrl) return;

  const label = opts.label || "";
  const downloadUrl = opts.downloadUrl || viewUrl;
  if (openInPhoneViewer(viewUrl, downloadUrl, label)) return;

  dl.href = downloadUrl;
  dl.classList.toggle("d-none", !downloadUrl || downloadUrl === "#");
  fillPreview(body, viewUrl, label);

  ensureModalLifecycle(modalEl);
  const bindZoom = ask<(body: Element, options: object) => void>("fomsBindAttachmentPreviewImageZoom");
  if (bindZoom) {
    bindZoom(body, { ensureModalReset: ensureModalLifecycle });
  }

  // 틀 화면이 부트스트랩을 늘 먼저 싣는다.
  const modal = window.bootstrap!.Modal!.getOrCreateInstance!(modalEl);
  modal.show();
}

function attachViewUrl(btn: Element): string {
  return (
    btn.getAttribute("data-foms-attachment-view-url") ||
    btn.getAttribute("data-foms-lightbox-src") ||
    ""
  );
}

/** 여러 장이면 넘겨 볼 수 있는 창으로 연다(휴대폰은 밀기, 컴퓨터는 화살표). 열었으면 true. */
function openSwipeViewer(btns: Element[], btn: Element): boolean {
  const viewer = window.GlobalImageViewer;
  if (!viewer || !viewer.open) return false;
  const files = btns
    .map(function (n) {
      return {
        view_url: attachViewUrl(n),
        download_url: n.getAttribute("data-foms-attachment-download-url") || "",
        filename:
          n.getAttribute("data-foms-attachment-label") || n.getAttribute("title") || "이미지",
      };
    })
    .filter(function (f) {
      return !!f.view_url;
    });
  if (files.length <= 1) return false;
  const clickedUrl = attachViewUrl(btn);
  const startIndex = files.findIndex(function (f) {
    return f.view_url === clickedUrl;
  });
  viewer.open(files, startIndex >= 0 ? startIndex : 0);
  return true;
}

function bindGallery(galleryEl: Element): void {
  // 사진 하나를 눌러도 넘겨 볼 수 있게 묶음의 사진을 모두 잡아 둔다.
  const btns = Array.from(galleryEl.querySelectorAll<HTMLElement>("[data-foms-attachment-preview]"));
  btns.forEach(function (btn) {
    if (btn.dataset.fomsAttachmentPreviewBound === "1") return;
    btn.dataset.fomsAttachmentPreviewBound = "1";
    btn.addEventListener("click", function (ev) {
      ev.preventDefault();
      if (openSwipeViewer(btns, btn)) return;
      openAttachmentPreview({
        viewUrl: attachViewUrl(btn),
        label:
          btn.getAttribute("data-foms-attachment-label") || btn.getAttribute("title") || "",
        downloadUrl: btn.getAttribute("data-foms-attachment-download-url") || "",
      });
    });
  });
}

function activateAttachTab(panel: Element, tabKey: string): void {
  panel.querySelectorAll("[data-foms-mobile-attach-tab]").forEach(function (tabBtn) {
    const active = tabBtn.getAttribute("data-foms-mobile-attach-tab") === tabKey;
    tabBtn.classList.toggle("is-active", active);
    tabBtn.setAttribute("aria-selected", active ? "true" : "false");
  });
  panel.querySelectorAll("[data-foms-mobile-attach-tabpanel]").forEach(function (tabPanel) {
    const active = tabPanel.getAttribute("data-foms-mobile-attach-tabpanel") === tabKey;
    tabPanel.classList.toggle("is-hidden", !active);
  });
}

function bindAttachPanel(panel: HTMLElement): void {
  if (panel.dataset.fomsMobileAttachPanelBound === "1") return;
  panel.dataset.fomsMobileAttachPanelBound = "1";

  const toggle = panel.querySelector("[data-foms-mobile-attach-panel-toggle]");
  if (toggle) {
    toggle.addEventListener("click", function () {
      const collapsed = panel.classList.toggle("foms-mobile-attach-panel--collapsed");
      toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
      if (!collapsed) {
        panel.querySelectorAll("[data-foms-attachment-preview-gallery]").forEach(bindGallery);
      }
    });
  }

  panel.querySelectorAll("[data-foms-mobile-attach-tab]").forEach(function (tabBtn) {
    tabBtn.addEventListener("click", function (ev) {
      ev.preventDefault();
      activateAttachTab(panel, tabBtn.getAttribute("data-foms-mobile-attach-tab") || "");
    });
  });
}

function mountAll(root?: ParentNode | null): void {
  (root || document).querySelectorAll<HTMLElement>("[data-foms-mobile-attach-panel]").forEach(bindAttachPanel);
  (root || document).querySelectorAll<Gallery>("[data-foms-attachment-preview-gallery]").forEach(function (gallery) {
    if (gallery._fomsAttachmentPreviewBound) return;
    gallery._fomsAttachmentPreviewBound = true;
    bindGallery(gallery);
  });
}

export function startMobileAttachments(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
      mountAll(document);
    });
  } else {
    mountAll(document);
  }
  if (!listening) {
    listening = true;
    document.body.addEventListener("htmx:afterSwap", function () { // perf-ok: 이 화면은 셸이 갈아 끼우지 않고 문서를 새로 연다. 그래서 한 번만 묶인다
      mountAll(document);
    });
    document.addEventListener("foms:main-content-swapped", function () { // perf-ok: 이 화면은 셸이 갈아 끼우지 않고 문서를 새로 연다. 그래서 한 번만 묶인다
      mountAll(document);
    });
  }
  offer('fomsMountMobileDetailAttachmentPreview', mountAll, { forOldScripts: true });
}
