/** 사진을 보이고 올린다. */
import { escapeHtml } from './amounts';
import { attachmentsUploadUrl, attachmentsUrl, formEl, isEditable, setStatus, state } from './state';

// ── 사진(갤러리 + 업로드) ───────────────────────────────────────────
export function renderPhotos() {
  const host = formEl() ? formEl().querySelector("[data-tmf-photos]") : null;
  if (!host) return;
  const orderId = state.orderId;
  fetch(attachmentsUrl(orderId), { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (data) {
      if (!state || state.orderId !== orderId) return;
      const host2 = formEl() ? formEl().querySelector("[data-tmf-photos]") : null;
      if (!host2) return;
      const list = data && data.success && Array.isArray(data.attachments) ? data.attachments : [];
      state.photos = list;
      if (!list.length) {
        host2.innerHTML = '<div class="foms-tmf__photo-empty">등록된 실측 사진이 없습니다.</div>';
        return;
      }
      host2.innerHTML = list
        .map(function (att, idx) {
          const url = att.view_url || att.url || "";
          const name = att.filename || "사진";
          const isVideo = /\.(mp4|webm|ogg|mov)$/i.test(url) || /\.(mp4|webm|ogg|mov)$/i.test(name);
          // 칸(110px~ 4:3) = 320px 작은 그림(small_url, SPEC 2026-11-19). 눌러 크게 보기(openPhoto)는 view_url 원본.
          const inner = isVideo
            ? '<span class="foms-tmf__photo-video"><i class="fas fa-play" aria-hidden="true"></i></span>'
            : '<img src="' + escapeHtml(att.small_url || url) + '" alt="' + escapeHtml(name) + '" loading="lazy">';
          return (
            '<button type="button" class="foms-tmf__photo" data-tmf-photo="' +
            idx +
            '" title="' +
            escapeHtml(name) +
            '">' +
            inner +
            "</button>"
          );
        })
        .join("");
    })
    .catch(function () {
      if (!state || state.orderId !== orderId) return;
      const host3 = formEl() ? formEl().querySelector("[data-tmf-photos]") : null;
      if (host3) host3.innerHTML = '<div class="foms-tmf__photo-empty">사진을 불러오지 못했습니다.</div>';
    });
}

function openPhoto(idx) {
  const list = state && Array.isArray(state.photos) ? state.photos : [];
  if (!list.length) return;
  if (window.GlobalImageViewer && typeof window.GlobalImageViewer.open === "function") {
    const files = list.map(function (att) {
      return {
        url: att.view_url || att.url || "",
        view_url: att.view_url || att.url || "",
        download_url: att.download_url || "",
        filename: att.filename || "사진",
        key: att.key || att.storage_key || null,
      };
    });
    window.GlobalImageViewer.open(files, idx);
    return;
  }
  const one = list[idx];
  if (one && (one.view_url || one.url)) window.open(one.view_url || one.url, "_blank", "noopener");
}

// 카메라/갤러리 파일 → 순차 업로드(멀티파트). scene=현장 사진(카테고리 select), item=활성 항목(item_index).
function uploadFiles(input) {
  if (!state || !isEditable()) return;
  const files = input && input.files ? Array.prototype.slice.call(input.files) : [];
  if (!files.length) return;
  const kind = input.getAttribute("data-tmf-upload");
  const orderId = state.orderId;
  const form = formEl();
  const catEl = form ? form.querySelector("[data-tmf-photo-cat]") : null;
  const category = kind === "item" ? "measurement" : (catEl && catEl.value) || "measurement";
  const itemIndex = kind === "item" ? state.activeItem : null;
  const total = files.length;
  let done = 0;
  let failed = 0;
  setStatus("사진 업로드 중… (0/" + total + ")", "saving");

  // 도면팀 최종본이 있는 주문의 '도면' 업로드는 서버가 409 로 확인을 요구한다 — 한 번 묻고
  // 승인하면 남은 파일까지 확인 플래그를 싣는다(drawing_upload_guard).
  let ackDrawingFinal = false;
  // 폰 · 태블릿 원본(3~8MB)을 그대로 올리던 길 — 다른 화면과 같이 줄여 올린다(긴 변 1920px · 품질 0.8, 사진 종류의 큰 PNG 는 JPG).
  const shrunk = [];
  function shrinkOne(i) {
    if (shrunk[i]) return Promise.resolve(shrunk[i]);
    if (typeof window.compressImageFile !== "function") return Promise.resolve(files[i]);
    const photo = !!(window.fomsIsPhotoCategory && window.fomsIsPhotoCategory(category));
    return window.compressImageFile(files[i], { quality: 0.8, pngToJpeg: photo })
      .catch(function () { return files[i]; })
      .then(function (f) { shrunk[i] = f || files[i]; return shrunk[i]; });
  }
  function uploadOne(i) {
    if (i >= files.length) {
      input.value = "";
      if (!state || state.orderId !== orderId) return;
      if (failed) setStatus("사진 " + (total - failed) + "/" + total + " 업로드 (실패 " + failed + ")", failed === total ? "error" : "saved");
      else setStatus("사진 " + total + "장 업로드 완료", "saved");
      renderPhotos();
      return;
    }
    shrinkOne(i)
      .then(function (file) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("category", category);
        if (itemIndex != null) fd.append("item_index", String(itemIndex));
        if (ackDrawingFinal) fd.append("ack_drawing_final", "1");
        return fetch(attachmentsUploadUrl(orderId), { method: "POST", credentials: "same-origin", body: fd });
      })
      .then(function (res) {
        return res.json().then(function (d) {
          return { ok: res.ok, data: d };
        });
      })
      .then(function (r) {
        if (r.data && r.data.error === "DRAWING_FINAL_EXISTS" && !ackDrawingFinal) {
          const askText = (r.data.message || "도면팀 최종 도면이 이미 있습니다.") + " 그래도 올릴까요?";
          if (window.confirm(askText)) {
            ackDrawingFinal = true;
            uploadOne(i);
            return;
          }
        }
        if (!r.data || !r.data.success) failed += 1;
        done += 1;
        if (state && state.orderId === orderId) {
          setStatus("사진 업로드 중… (" + done + "/" + total + ")", "saving");
        }
        uploadOne(i + 1);
      })
      .catch(function () {
        failed += 1;
        done += 1;
        uploadOne(i + 1);
      });
  }
  uploadOne(0);
}
