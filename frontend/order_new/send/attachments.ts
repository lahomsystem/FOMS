/** 마법사에 사진과 파일을 붙인다. */
import { offer } from '../../shell/hub';

const UPLOAD_URL = "/api/erp/order-draft/attachments";
const VIDEO_RE = /\.(mp4|mov|webm|avi|mkv|m4v)$/i;
let activePreview = null;

function readAttachments(card) {
  if (!card || !Array.isArray(card._wizardAttachments)) {
    return [];
  }
  return card._wizardAttachments.map(function (entry) {
    return { tmp_key: entry.tmp_key, filename: entry.filename };
  });
}

function renderPreview(card) {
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
    preview.appendChild(thumb);
  });
}

function resolveFileType(entry) {
  if (entry.view_url && VIDEO_RE.test(entry.filename || entry.view_url)) {
    return "video";
  }
  return "image";
}

function openPreviewModal(card, idx, scheduleSave) {
  const entry = (card._wizardAttachments || [])[idx];
  if (!entry) {
    return;
  }
  const modalEl = document.getElementById("erpAttachmentPreviewModal");
  if (!modalEl || !window.bootstrap || !window.bootstrap.Modal) {
    if (entry.view_url) {
      window.open(entry.view_url, "_blank", "noopener");
    }
    return;
  }
  activePreview = { card: card, idx: idx, scheduleSave: scheduleSave };
  if (typeof window.fomsOpenErpAttachmentPreviewModal === "function") {
    window.fomsOpenErpAttachmentPreviewModal({
      viewUrl: entry.view_url || "",
      downloadUrl: entry.view_url || "#",
      filename: entry.filename || "",
      fileType: resolveFileType(entry),
      readOnly: false,
    });
    return;
  }
  if (entry.view_url) {
    window.open(entry.view_url, "_blank", "noopener");
  }
}

function bindPreviewModal() {
  const modalEl = document.getElementById("erpAttachmentPreviewModal");
  if (!modalEl || modalEl.dataset.wizardPreviewBound) {
    return;
  }
  modalEl.dataset.wizardPreviewBound = "1";
  const del = document.getElementById("erp-attachment-preview-delete");
  if (del) {
    del.addEventListener("click", function () {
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
        window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
      }
    });
  }
}

function uploadFiles(card, draftKey, files, onDone) {
  if (!files || !files.length) {
    if (onDone) {
      onDone();
    }
    return;
  }
  const index = parseInt(card.getAttribute("data-product-index") || "0", 10);
  const queue = Array.prototype.slice.call(files);
  var next = function () {
    if (!queue.length) {
      if (onDone) {
        onDone();
      }
      return;
    }
    const raw = queue.shift();
    // 실측 사진으로 저장되니 주문 화면과 같은 규칙으로 줄여 올린다(긴 변 1920px, 붙여넣은 큰 PNG 는 JPG)
    const shrink = typeof window.compressImageFile === "function"
      ? window.compressImageFile(raw, { quality: 0.8, pngToJpeg: true }).catch(function () { return raw; })
      : Promise.resolve(raw);
    shrink
      .then(function (file) {
        const body = new FormData();
        body.append("draft_key", draftKey);
        body.append("item_index", String(index));
        body.append("file", file, file.name);
        return fetch(UPLOAD_URL, { method: "POST", credentials: "same-origin", body: body });
      })
      .then(function (res) {
        return res.json();
      })
      .then(function (payload) {
        if (payload && payload.success && payload.data) {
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
        next();
      })
      .catch(function () {
        next();
      });
  };
  next();
}

function bindCard(card, draftKey, scheduleSave) {
  if (!card || card._wizardAttachmentsBound) {
    return;
  }
  card._wizardAttachmentsBound = true;
  card._wizardAttachments = card._wizardAttachments || [];

  const input = card.querySelector("[data-wizard-attachment-input]");
  if (input) {
    input.addEventListener("change", function () {
      uploadFiles(card, draftKey, input.files, function () {
        input.value = "";
        if (scheduleSave) {
          scheduleSave();
        }
      });
    });
  }

  const preview = card.querySelector("[data-wizard-attachment-preview]");
  if (preview) {
    preview.addEventListener("click", function (ev) {
      const thumb = ev.target.closest("[data-attachment-index]");
      if (!thumb) {
        return;
      }
      const idx = parseInt(thumb.getAttribute("data-attachment-index"), 10);
      if (isNaN(idx)) {
        return;
      }
      openPreviewModal(card, idx, scheduleSave);
    });
  }
}

function bindAll(root, draftKey, scheduleSave) {
  if (!root) {
    return;
  }
  bindPreviewModal();
  root.querySelectorAll("[data-product-index]").forEach(function (card) {
    bindCard(card, draftKey, scheduleSave);
  });
  if (window.FOMSPhotoCapture && typeof window.FOMSPhotoCapture.initPhotoCapture === "function") {
    window.FOMSPhotoCapture.initPhotoCapture(root);
  }
}

function applyAttachments(card, attachments) {
  if (!card) {
    return;
  }
  card._wizardAttachments = [];
  if (Array.isArray(attachments)) {
    attachments.forEach(function (raw) {
      if (!raw || !raw.tmp_key) {
        return;
      }
      card._wizardAttachments.push({
        tmp_key: raw.tmp_key,
        filename: raw.filename || "",
        view_url: raw.view_url || "/api/files/view/" + encodeURIComponent(raw.tmp_key),
      });
    });
  }
  renderPreview(card);
}

function resetCard(card) {
  if (!card) {
    return;
  }
  card._wizardAttachments = [];
  renderPreview(card);
}

export function startWizardAttachments(): void {
  offer('FomsWizardAttachments', {
    readAttachments: readAttachments,
    bindAll: bindAll,
    bindCard: bindCard,
    applyAttachments: applyAttachments,
    resetCard: resetCard,
    renderPreview: renderPreview,
  }, { forOldScripts: true });
}
