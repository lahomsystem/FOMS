/** 마법사에 사진과 파일을 붙인다. */
import { ask, offer } from '../../shell/hub';
import type { AttachmentReader, DraftAttachment, SaveDraft } from '../wizard/types';
import { bindPreviewModal, forgetActivePreview, openPreviewModal, renderPreview } from './attachment-preview';
import type { WizardAttachment, WizardCard } from './attachment-preview';

export type { WizardAttachment, WizardCard };

const UPLOAD_URL = "/api/erp/order-draft/attachments";

/** 다른 스크립트에 `FomsWizardAttachments` 로 내놓는 것. */
export interface WizardAttachments extends AttachmentReader {
  bindAll: (root: Element | null, draftKey: string, scheduleSave?: SaveDraft) => void;
  bindCard: (card: WizardCard | null, draftKey: string, scheduleSave?: SaveDraft) => void;
  applyAttachments: (card: WizardCard | null, attachments: unknown) => void;
  resetCard: (card: WizardCard | null) => void;
  renderPreview: (card: WizardCard) => void;
}

interface UploadReply {
  success?: boolean;
  data?: { tmp_key: string; filename: string; view_url?: string };
}

/** 저장해 둔 초안의 첨부는 칸이 빠져 있을 수 있다. */
type SavedAttachment = Partial<WizardAttachment> | null | undefined;

type Compress = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;
type PhotoCapture = { initPhotoCapture?: (scope: Element) => void };

function readAttachments(card: WizardCard | null): DraftAttachment[] {
  if (!card || !Array.isArray(card._wizardAttachments)) {
    return [];
  }
  return card._wizardAttachments.map(function (entry) {
    return { tmp_key: entry.tmp_key, filename: entry.filename };
  });
}

/** 실측 사진으로 저장되니 주문 화면과 같은 규칙으로 줄인다(긴 변 1920px, 붙여넣은 큰 PNG 는 JPG). 못 줄이면 원래 파일. */
function shrink(raw: File): Promise<File> {
  const compress = ask<Compress>("compressImageFile");
  return typeof compress === "function"
    ? compress(raw, { quality: 0.8, pngToJpeg: true }).catch(function () { return raw; })
    : Promise.resolve(raw);
}

function postFile(file: File, draftKey: string, index: number): Promise<Response> {
  const body = new FormData();
  body.append("draft_key", draftKey);
  body.append("item_index", String(index));
  body.append("file", file, file.name);
  return fetch(UPLOAD_URL, { method: "POST", credentials: "same-origin", body: body });
}

/** 서버가 받았다고 답한 파일만 카드에 더한다. */
function keepUploaded(card: WizardCard, payload: UploadReply | null): void {
  if (!payload || !payload.success || !payload.data) {
    return;
  }
  if (!Array.isArray(card._wizardAttachments)) {
    card._wizardAttachments = [];
  }
  card._wizardAttachments.push({
    tmp_key: payload.data.tmp_key,
    filename: payload.data.filename,
    view_url: payload.data.view_url || "",
  });
  renderPreview(card);
}

/** 하나씩 차례로 올린다. 하나가 실패해도 다음 파일로 넘어간다. */
function uploadFiles(card: WizardCard, draftKey: string, files: ArrayLike<File> | null, onDone?: () => void): void {
  if (!files || !files.length) {
    if (onDone) {
      onDone();
    }
    return;
  }
  const index = parseInt(card.getAttribute("data-product-index") || "0", 10);
  const queue: File[] = Array.prototype.slice.call(files);
  const next = function (): void {
    if (!queue.length) {
      if (onDone) {
        onDone();
      }
      return;
    }
    // 위에서 남은 것이 있는지 봤으니 늘 있다.
    const raw = queue.shift()!;
    shrink(raw)
      .then(function (file) {
        return postFile(file, draftKey, index);
      })
      .then(function (res) {
        return res.json();
      })
      .then(function (payload: UploadReply | null) {
        keepUploaded(card, payload);
        next();
      })
      .catch(function () {
        next();
      });
  };
  next();
}

function bindUploadInput(card: WizardCard, draftKey: string, scheduleSave?: SaveDraft): void {
  const input = card.querySelector<HTMLInputElement>("[data-wizard-attachment-input]");
  if (!input) {
    return;
  }
  input.addEventListener("change", function () {
    uploadFiles(card, draftKey, input.files, function () {
      input.value = "";
      if (scheduleSave) {
        scheduleSave();
      }
    });
  });
}

function bindThumbClicks(card: WizardCard, scheduleSave?: SaveDraft): void {
  const preview = card.querySelector("[data-wizard-attachment-preview]");
  if (!preview) {
    return;
  }
  preview.addEventListener("click", function (ev) {
    const thumb = (ev.target as Element).closest("[data-attachment-index]");
    if (!thumb) {
      return;
    }
    const idx = parseInt(String(thumb.getAttribute("data-attachment-index")), 10);
    if (isNaN(idx)) {
      return;
    }
    openPreviewModal(card, idx, scheduleSave);
  });
}

function bindCard(card: WizardCard | null, draftKey: string, scheduleSave?: SaveDraft): void {
  if (!card || card._wizardAttachmentsBound) {
    return;
  }
  card._wizardAttachmentsBound = true;
  card._wizardAttachments = card._wizardAttachments || [];
  bindUploadInput(card, draftKey, scheduleSave);
  bindThumbClicks(card, scheduleSave);
}

function bindAll(root: Element | null, draftKey: string, scheduleSave?: SaveDraft): void {
  if (!root) {
    return;
  }
  bindPreviewModal();
  root.querySelectorAll("[data-product-index]").forEach(function (card) {
    bindCard(card, draftKey, scheduleSave);
  });
  const capture = ask<PhotoCapture>("FOMSPhotoCapture");
  if (capture && typeof capture.initPhotoCapture === "function") {
    capture.initPhotoCapture(root);
  }
}

function applyAttachments(card: WizardCard | null, attachments: unknown): void {
  if (!card) {
    return;
  }
  card._wizardAttachments = [];
  if (Array.isArray(attachments)) {
    attachments.forEach(function (raw: SavedAttachment) {
      if (!raw || !raw.tmp_key) {
        return;
      }
      // 바로 위에서 빈 목록을 넣었으니 늘 있다.
      card._wizardAttachments!.push({
        tmp_key: raw.tmp_key,
        filename: raw.filename || "",
        view_url: raw.view_url || "/api/files/view/" + encodeURIComponent(raw.tmp_key),
      });
    });
  }
  renderPreview(card);
}

function resetCard(card: WizardCard | null): void {
  if (!card) {
    return;
  }
  card._wizardAttachments = [];
  renderPreview(card);
}

export function startWizardAttachments(): void {
  // 화면을 새로 열면 보고 있던 파일은 없다.
  forgetActivePreview();
  const offered: WizardAttachments = {
    readAttachments: readAttachments,
    bindAll: bindAll,
    bindCard: bindCard,
    applyAttachments: applyAttachments,
    resetCard: resetCard,
    renderPreview: renderPreview,
  };
  offer('FomsWizardAttachments', offered, { forOldScripts: true });
}
