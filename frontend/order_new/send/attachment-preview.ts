/** 붙인 파일의 작은 그림과 큰 창 미리보기. */
import { ask } from '../../shell/hub';
import type { DraftAttachment, SaveDraft } from '../wizard/types';

const VIDEO_RE = /\.(mp4|mov|webm|avi|mkv|m4v)$/i;

/** 올려 둔 파일 하나. 미리보기 주소는 화면에서만 쓴다. */
export interface WizardAttachment extends DraftAttachment {
  view_url: string;
}

/** 제품 카드. 올려 둔 파일 목록과 듣기를 묶었다는 표시를 카드에 달아 둔다. */
export interface WizardCard extends Element {
  _wizardAttachments?: WizardAttachment[];
  _wizardAttachmentsBound?: boolean;
}

type OpenPreview = (request: { viewUrl: string; downloadUrl: string; filename: string; fileType: string; readOnly: boolean }) => void;

interface ActivePreview {
  card: WizardCard;
  idx: number;
  scheduleSave?: SaveDraft;
}

/** 큰 창으로 보고 있는 파일. 창의 삭제 단추가 이것을 지운다. */
let activePreview: ActivePreview | null = null;

export function forgetActivePreview(): void {
  activePreview = null;
}

function thumbButton(entry: WizardAttachment, idx: number): HTMLButtonElement {
  const thumb = document.createElement("button");
  thumb.type = "button";
  thumb.className = "foms-wizard__attachment-thumb";
  thumb.setAttribute("data-attachment-index", String(idx));
  thumb.setAttribute("title", entry.filename || "첨부");
  thumb.setAttribute("aria-label", (entry.filename || "첨부") + " 미리보기");
  if (entry.view_url) {
    const img = document.createElement("img");
    img.src = entry.view_url;
    img.alt = entry.filename || "";
    thumb.appendChild(img);
  } else {
    const name = document.createElement("span");
    name.className = "foms-wizard__attachment-name";
    name.textContent = entry.filename || "파일";
    thumb.appendChild(name);
  }
  return thumb;
}

export function renderPreview(card: WizardCard): void {
  const preview = card.querySelector("[data-wizard-attachment-preview]");
  if (!preview) {
    return;
  }
  const entries = card._wizardAttachments || [];
  preview.innerHTML = "";
  if (!entries.length) {
    preview.setAttribute("data-empty", "true");
    return;
  }
  preview.removeAttribute("data-empty");
  entries.forEach(function (entry, idx) {
    preview.appendChild(thumbButton(entry, idx));
  });
}

function resolveFileType(entry: WizardAttachment): string {
  if (entry.view_url && VIDEO_RE.test(entry.filename || entry.view_url)) {
    return "video";
  }
  return "image";
}

/** 큰 창을 못 열 때는 새 탭에서 연다. */
function openInNewTab(entry: WizardAttachment): void {
  if (entry.view_url) {
    window.open(entry.view_url, "_blank", "noopener");
  }
}

export function openPreviewModal(card: WizardCard, idx: number, scheduleSave?: SaveDraft): void {
  const entry = (card._wizardAttachments || [])[idx];
  if (!entry) {
    return;
  }
  const modalEl = document.getElementById("erpAttachmentPreviewModal");
  if (!modalEl || !window.bootstrap || !window.bootstrap.Modal) {
    openInNewTab(entry);
    return;
  }
  activePreview = { card: card, idx: idx, scheduleSave: scheduleSave };
  const openShared = ask<OpenPreview>("fomsOpenErpAttachmentPreviewModal");
  if (typeof openShared === "function") {
    openShared({
      viewUrl: entry.view_url || "",
      downloadUrl: entry.view_url || "#",
      filename: entry.filename || "",
      fileType: resolveFileType(entry),
      readOnly: false,
    });
    return;
  }
  openInNewTab(entry);
}

function deleteActivePreview(modalEl: HTMLElement): void {
  if (!activePreview || !activePreview.card) {
    return;
  }
  const card = activePreview.card;
  if (Array.isArray(card._wizardAttachments)) {
    card._wizardAttachments.splice(activePreview.idx, 1);
    renderPreview(card);
    if (activePreview.scheduleSave) {
      activePreview.scheduleSave();
    }
  }
  activePreview = null;
  if (window.bootstrap && window.bootstrap.Modal) {
    // 부트스트랩 5 의 창에는 이 함수가 늘 있다.
    window.bootstrap.Modal.getOrCreateInstance!(modalEl).hide();
  }
}

export function bindPreviewModal(): void {
  const modalEl = document.getElementById("erpAttachmentPreviewModal");
  if (!modalEl || modalEl.dataset.wizardPreviewBound) {
    return;
  }
  modalEl.dataset.wizardPreviewBound = "1";
  const del = document.getElementById("erp-attachment-preview-delete");
  if (del) {
    del.addEventListener("click", function () {
      deleteActivePreview(modalEl);
    });
  }
}
